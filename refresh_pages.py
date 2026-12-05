import json
import os
from datetime import datetime, timezone
from pathlib import Path
from time import sleep
from urllib.parse import urlsplit
from urllib.request import urlopen

from groq import Groq

from radar_pipeline import DEFAULT_MODEL, classify_article, get_action, get_quadrant, run_scout


def main():
    key = os.getenv("GROQ_API_KEY")
    if not key:
        print("No GROQ_API_KEY configured. Publishing the dashboard without a scored snapshot.")
        return
    model = os.getenv("GROQ_MODEL") or DEFAULT_MODEL
    if model in {"llama-3.3-70b-versatile", "llama-3.1-8b-instant"}:
        model = DEFAULT_MODEL
    print(f"Scoring with Groq model {model}.")
    client = Groq(api_key=key, timeout=25, max_retries=1)
    signals = []
    articles = run_scout()[:30]
    print(f"Found {len(articles)} candidate articles.")
    for article in articles:
        try:
            report = classify_article(client, article, model)
            if "error" in report or not 1 <= int(report["risk_score"]) <= 10:
                continue
            score = int(report["risk_score"])
            timeline = report.get("enforcement_timeline", "Unclear")
            if timeline not in {"Immediate", "6mo", "1yr", "2yr+", "Unclear"}:
                timeline = "Unclear"
            quadrant = get_quadrant(score, timeline)
            signal = {key: str(report.get(key) or "") for key in (
                "regulation_name", "jurisdiction", "affected_product_area",
                "risk_level", "summary",
            )}
            url = urlsplit(article["link"])
            signal.update(
                title=article["title"], source=article["source"], published=article["published"],
                link=article["link"] if url.scheme in {"http", "https"} and url.hostname else "",
                risk_score=score, enforcement_timeline=timeline,
                quadrant=quadrant, action=get_action(quadrant),
            )
            signals.append(signal)
        except Exception as error:
            print(f"Analysis failed ({type(error).__name__})")
        finally:
            sleep(0.4)
    if not signals:
        print("No signals were scored. Trying the last published snapshot.")
        try:
            with urlopen("https://codegeekabhi.github.io/regulation-radar/signals.json", timeout=12) as response:
                previous = json.load(response)
            if previous.get("signals") and previous.get("updated"):
                Path("site/signals.json").write_text(json.dumps(previous), encoding="utf-8")
        except (OSError, ValueError, AttributeError) as error:
            print(f"No prior snapshot available ({type(error).__name__}). Publishing the dashboard.")
        return
    payload = {
        "updated": datetime.now(timezone.utc).isoformat(),
        "signals": sorted(signals, key=lambda item: item["risk_score"], reverse=True),
    }
    Path("site/signals.json").write_text(json.dumps(payload), encoding="utf-8")


if __name__ == "__main__":
    main()
