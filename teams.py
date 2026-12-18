"""Post Adaptive Cards to a Microsoft Teams Workflows webhook."""
import json
import logging
import os
import time

import requests

log = logging.getLogger("teams")
MAX_BYTES = 22000  # Teams cards fail above ~28 KB; stay well under


def _story(headline, summary, source, url, image, why=None):
    text = [{"type": "TextBlock", "text": headline, "weight": "Bolder", "wrap": True, "size": "Medium"},
            {"type": "TextBlock", "text": summary, "wrap": True, "spacing": "Small"}]
    if why:
        text.append({"type": "TextBlock", "text": f"**Why it matters:** {why}", "wrap": True,
                     "isSubtle": True, "spacing": "Small"})
    text.append({"type": "TextBlock", "text": f"{source} · [Read full story]({url})", "wrap": True,
                 "isSubtle": True, "size": "Small", "spacing": "Small"})
    cols = []
    if image:
        cols.append({"type": "Column", "width": "96px",
                     "items": [{"type": "Image", "url": image, "size": "Stretch", "altText": headline}]})
    cols.append({"type": "Column", "width": "stretch", "items": text})
    return {"type": "ColumnSet", "columns": cols, "separator": True, "spacing": "Medium"}


def _card(body, actions=None):
    card = {"type": "AdaptiveCard", "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
            "version": "1.4", "msteams": {"width": "Full"}, "body": body}
    if actions:
        card["actions"] = actions
    return {"type": "message", "attachments": [{"contentType": "application/vnd.microsoft.card.adaptive",
                                                 "contentUrl": None, "content": card}]}


def build_cards(report, markets, date_label, public_url=None):
    actions = [{"type": "Action.OpenUrl", "title": "Open web edition", "url": public_url}] if public_url else None
    head = [{"type": "TextBlock", "text": f"⚡ Energy Daily · {date_label}", "size": "ExtraLarge",
             "weight": "Bolder", "wrap": True, "color": "Accent"}]
    if report["overview"]:
        head.append({"type": "TextBlock", "text": report["overview"], "wrap": True})
    if report["africa_overview"]:
        head.append({"type": "TextBlock", "text": f"**Africa:** {report['africa_overview']}", "wrap": True})
    if markets:
        facts = [{"title": f"{m['label']} ({m['unit']})",
                  "value": f"{m['price']}  ({'▲' if m['change_pct'] >= 0 else '▼'} {m['change_pct']}%)"}
                 for m in markets]
        head.append({"type": "FactSet", "facts": facts})
    cards = [_card(head, actions)]

    top = [{"type": "TextBlock", "text": "Top stories", "size": "Large", "weight": "Bolder"}]
    if report["top_stories"] and report["top_stories"][0].get("image"):
        top.append({"type": "Image", "url": report["top_stories"][0]["image"], "size": "Stretch"})
    for s in report["top_stories"]:
        top.append(_story(s["headline"], s["summary"], s["source"], s["url"],
                          None if s is report["top_stories"][0] else s.get("image"), s.get("why_it_matters")))
    cards.append(_card(top))

    for cat, items in report["sections"].items():
        body = [{"type": "TextBlock", "text": cat, "size": "Large", "weight": "Bolder"}]
        for s in items:
            body.append(_story(s["title"], s["summary"], s["source"], s["url"], s.get("image")))
        cards.append(_card(body))

    for c in cards:  # safety: trim until under the size limit
        body = c["attachments"][0]["content"]["body"]
        while len(json.dumps(c)) > MAX_BYTES and len(body) > 2:
            body.pop()
    return cards


def post(cards):
    url = os.environ["TEAMS_WEBHOOK_URL"]
    for i, c in enumerate(cards, 1):
        r = requests.post(url, json=c, timeout=30)
        if not r.ok:
            raise RuntimeError(f"Teams post {i}/{len(cards)} failed: {r.status_code} {r.text[:300]}")
        log.info("Teams card %d/%d posted", i, len(cards))
        time.sleep(2)


def alert(text):
    url = os.getenv("TEAMS_WEBHOOK_URL")
    if url:
        try:
            requests.post(url, json=_card([{"type": "TextBlock", "text": f"⚠️ Energy Daily problem: {text}",
                                             "wrap": True, "color": "Attention"}]), timeout=20)
        except Exception:
            pass
