import json
import os
from datetime import datetime, timezone
from pathlib import Path
from time import sleep
from urllib.parse import urlsplit

from groq import Groq

from radar_pipeline import classify_article, get_action, get_quadrant, run_scout


def main():
    key = os.getenv("GROQ_API_KEY")
    if not key:
        print("No GROQ_API_KEY configured. Publishing the dashboard without a scored snapshot.")
        return
    model = os.getenv("GROQ_MODEL") or "llama-3.3-70b-versatile"
    client = Groq(api_key=key, timeout=25, max_retries=1)
    signals = []
    for article in run_scout()[:30]:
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
        raise SystemExit("No signals were scored. The previous Pages deployment remains available.")
    payload = {
        "updated": datetime.now(timezone.utc).isoformat(),
        "signals": sorted(signals, key=lambda item: item["risk_score"], reverse=True),
    }
    Path("site/signals.json").write_text(json.dumps(payload), encoding="utf-8")


if __name__ == "__main__":
    main()
