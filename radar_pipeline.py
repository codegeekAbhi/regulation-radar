import html
import json
import re
from datetime import datetime, timezone, timedelta
from urllib.error import URLError
from urllib.request import Request, urlopen

import feedparser


PRODUCT_DEFINITION = (
    "A consent-based ad personalization API that uses behavioral signals and "
    "first-party data to serve relevant ads across Google surfaces, operating "
    "under user-granted permissions and subject to EU and US privacy frameworks."
)

RSS_FEEDS = {
    "EDPB":       "https://www.edpb.europa.eu/feed/news_en",
    "FTC":        "https://www.ftc.gov/feeds/press-release-consumer-protection.xml",
    "IAPP":       "https://iapp.org/feed/",
    "FPF":        "https://fpf.org/feed/",
    "TechCrunch": "https://techcrunch.com/tag/ai-policy/feed/",
    "EPIC":       "https://epic.org/feed/",
    "EFF":        "https://www.eff.org/rss/updates.xml",
}

STRONG_KEYWORDS = [
    "ai act", "gdpr", "ccpa", "cpra", "virginia cdpa", "texas tdpsa",
    "colorado privacy", "connecticut ai", "ai law", "ai regulation",
    "ai policy", "ai ban", "privacy law", "privacy regulation",
    "data protection law", "ftc", "dark pattern", "data broker",
    "ad targeting", "targeted ad", "behavioral tracking",
    "consent framework", "lawful basis", "first-party data",
    "surveillance pricing", "algorithmic", "enforcement",
]

WEAK_KEYWORDS = [
    "privacy", "consent", "transparency", "tracking",
    "ban", "fine", "penalty", "ruling", "bill", "amendment",
    "legislature", "regulation", "surveillance", "data",
]

BLOCKLIST = [
    "career", "job", "hiring", "workforce", "professional development",
    "women in ai", "interview", "podcast", "event", "conference",
    "webinar", "course", "certification", "award", "fellowship",
]

DAYS_BACK = 14

def clean_summary(text):
    text = html.unescape(text)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()[:300]

def is_recent(entry, days=DAYS_BACK):
    for attr in ("published_parsed", "updated_parsed"):
        t = getattr(entry, attr, None)
        if t:
            pub = datetime(*t[:6], tzinfo=timezone.utc)
            return pub >= datetime.now(timezone.utc) - timedelta(days=days)
    return True

def matches_keywords(title):
    title_lower = title.lower()
    if any(kw in title_lower for kw in STRONG_KEYWORDS):
        return True
    weak_matches = sum(1 for kw in WEAK_KEYWORDS if kw in title_lower)
    return weak_matches >= 2

def is_blocked(title):
    return any(term in title.lower() for term in BLOCKLIST)

def run_scout():
    seen_titles = set()
    articles = []
    for source, url in RSS_FEEDS.items():
        try:
            request = Request(url, headers={"User-Agent": "RegulationRadar/1.0", "Accept": "application/rss+xml, application/xml, text/xml, */*"})
            with urlopen(request, timeout=12) as response:
                feed = feedparser.parse(response.read(2_000_000))
        except (URLError, OSError) as error:
            print(f"{source} feed unavailable ({type(error).__name__})")
            continue
        for entry in feed.entries:
            title = entry.get("title", "").strip()
            link  = entry.get("link", "")
            if not title or title in seen_titles:
                continue
            if not is_recent(entry):
                continue
            if is_blocked(title):
                continue
            summary = clean_summary(entry.get("summary", ""))
            if not matches_keywords(title + " " + summary):
                continue
            seen_titles.add(title)
            articles.append({
                "source":    source,
                "title":     title,
                "link":      link,
                "published": entry.get("published", "Unknown"),
                "summary":   summary,
            })
    return articles

DEFAULT_MODEL = "openai/gpt-oss-120b"


def classify_article(client, article, model=DEFAULT_MODEL):
    prompt = f"""
You are a regulatory risk analyst for an ad-tech product.

Product definition:
{PRODUCT_DEFINITION}

Your task: classify the article below and return ONLY a JSON object.
Do NOT summarize the article text. Use the article content only as context for classification.

{{
  "regulation_name": "one of: EU AI Act / GDPR / CCPA / CPRA / Virginia CDPA / Texas TDPSA / Colorado AI Act / Connecticut AI Law / FTC Action / Other",
  "jurisdiction": "one of: EU / US-Federal / US-State / Global",
  "affected_product_area": "one or two of: Ad targeting / Consent UI / Data collection / Model training / First-party data / Transparency obligations / Enforcement",
  "risk_level": "one of: High / Medium / Low",
  "risk_score": "integer 1-10 reflecting impact on the product definition above",
  "enforcement_timeline": "one of: Immediate / 6mo / 1yr / 2yr+ / Unclear",
  "summary": "one sentence YOU write: what this article means for the product defined above"
}}

Article title: {article["title"]}
Article context: {article.get("summary", "Not available")}
Source: {article["source"]}

CRITICAL: Return ONLY the JSON object. No explanation, no markdown, no preamble. Start your response with {{
"""
    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.2,
    )
    raw = response.choices[0].message.content.strip()
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if match:
            try:
                parsed = json.loads(match.group())
            except:
                parsed = {"error": "parse_failed"}
        else:
            parsed = {"error": "parse_failed"}
    return {**article, **parsed} if isinstance(parsed, dict) else {**article, "error": "parse_failed"}

def get_quadrant(risk_score, timeline):
    high_impact = risk_score >= 6
    near_term   = timeline in ["Immediate", "6mo", "1yr"]
    if high_impact and near_term:
        return "🔴 Act Now"
    elif high_impact and not near_term:
        return "🟡 Plan Ahead"
    elif not high_impact and near_term:
        return "🟠 Monitor"
    else:
        return "⚪ Park It"

def get_action(quadrant):
    return {
        "🔴 Act Now":    "Escalate to legal + eng. Immediate roadmap impact.",
        "🟡 Plan Ahead": "Add to 6-month planning cycle. Assign owner.",
        "🟠 Monitor":    "Track weekly. No action yet.",
        "⚪ Park It":    "Log and revisit quarterly.",
    }.get(quadrant, "Review manually.")

