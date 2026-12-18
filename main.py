"""Energy Daily: collect -> AI edit -> web page + Teams cards.
Usage:
  python main.py                  full run (needs keys)
  python main.py --demo           offline-ish test: real feeds if reachable, no AI key needed
  python main.py --no-teams       build web page only
  python main.py --list-gemini-models
"""
import argparse
import json
import logging
import os
import sys
from datetime import datetime, timezone

from dotenv import load_dotenv

import collect, markets, render, summarize, teams

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("main")


def sample_articles():
    now = datetime.now(timezone.utc)
    mk = lambda i, t, s, src, reg, img: {"id": i, "title": t, "snippet": s, "source": src, "feed": src,
                                         "url": f"https://example.com/story-{i}", "region": reg,
                                         "published": now, "image": img, "score": 3}
    pic = "https://picsum.photos/seed/{}/600/400"
    return [
        mk(1, "OPEC+ weighs output decision as crude holds near highs", "Ministers meet this week.", "OilPrice.com", "global", pic.format(1)),
        mk(2, "Nigeria's Dangote refinery lifts petrol output", "Refinery ramps up supply to the domestic market.", "Energy Capital & Power", "africa", pic.format(2)),
        mk(3, "Record solar additions push grids toward storage build-out", "Utilities accelerate battery procurement.", "Utility Dive", "global", pic.format(3)),
        mk(4, "Mozambique LNG project timeline updated", "Developers outline restart milestones.", "Rigzone", "africa", pic.format(4)),
        mk(5, "EU gas storage levels ease winter supply concerns", "Storage remains above seasonal average.", "Energy Monitor", "global", pic.format(5)),
        mk(6, "New offshore wind auction opens bids", "Regulators set capacity targets.", "Offshore Technology", "global", None),
        mk(7, "Ghana expands solar mini-grids for rural communities", "Programme targets underserved districts.", "Energy Capital & Power", "africa", pic.format(7)),
        mk(8, "Nuclear restart schedules firm up in Asia", "Utilities confirm restart plans.", "World Nuclear News", "global", pic.format(8)),
    ]


def run(args):
    load_dotenv()
    if args.list_gemini_models:
        return summarize.list_gemini_models()

    failed = []
    if args.sample:
        picked = sample_articles()
    else:
        articles, failed = collect.collect()
        log.info("%d fresh articles, %d feeds failed: %s", len(articles), len(failed), failed)
        picked = collect.select_for_ai(collect.dedupe(collect.tag_and_rank(articles)))
        log.info("%d articles go to the AI", len(picked))
    if not picked:
        raise RuntimeError("No articles collected. Check feeds / network.")

    report, _ = summarize.summarize(picked, demo=args.demo or args.sample)
    for group in [report["top_stories"], *report["sections"].values()]:
        collect.fill_images(group)

    mk = [] if args.sample else markets.snapshot()
    day = render.render_site(report, mk)
    log.info("Web edition written to docs/%s.html", day)

    base = os.getenv("PUBLIC_BASE_URL", "").rstrip("/")
    cards = teams.build_cards(report, mk, datetime.now(timezone.utc).strftime("%a %d %b %Y"),
                              f"{base}/{day}.html" if base else None)
    os.makedirs("out", exist_ok=True)
    json.dump(cards, open("out/teams_cards.json", "w"), indent=2)
    log.info("Teams payloads saved to out/teams_cards.json (%d cards)", len(cards))

    if not args.no_teams and os.getenv("TEAMS_WEBHOOK_URL"):
        teams.post(cards)
    else:
        log.info("Teams skipped (flag or no TEAMS_WEBHOOK_URL)")
    if failed:
        log.warning("Feeds that failed today: %s", failed)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true", help="skip the AI call (heuristic summaries)")
    ap.add_argument("--sample", action="store_true", help="use built-in sample articles, no network")
    ap.add_argument("--no-teams", action="store_true")
    ap.add_argument("--list-gemini-models", action="store_true")
    a = ap.parse_args()
    try:
        run(a)
    except Exception as exc:
        log.exception("Run failed")
        teams.alert(str(exc)[:500])
        sys.exit(1)
