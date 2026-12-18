"""Fetch feeds, filter to the last 24h, tag region, dedupe, rank, and find images."""
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
from html import unescape
from urllib.parse import urlsplit, urlunsplit

import feedparser
import requests

import config

log = logging.getLogger("collect")
UA = {"User-Agent": "Mozilla/5.0 (compatible; EnergyDigestBot/1.0)"}


def _clean(text, limit=400):
    text = re.sub(r"<[^>]+>", " ", text or "")
    text = re.sub(r"\s+", " ", unescape(text)).strip()
    return text[:limit]


def _entry_time(e):
    t = e.get("published_parsed") or e.get("updated_parsed")
    return datetime(*t[:6], tzinfo=timezone.utc) if t else None


def _feed_image(e):
    for key in ("media_content", "media_thumbnail"):
        for m in e.get(key) or []:
            if m.get("url"):
                return m["url"]
    for link in e.get("links", []):
        if link.get("rel") == "enclosure" and str(link.get("type", "")).startswith("image"):
            return link.get("href")
    blobs = [e.get("summary", "")] + [c.get("value", "") for c in e.get("content", []) or []]
    for b in blobs:
        m = re.search(r'<img[^>]+src=["\']([^"\']+)', b or "")
        if m:
            return m.group(1)
    return None


def _norm_url(u):
    p = urlsplit(u)
    return urlunsplit((p.scheme, p.netloc.lower(), p.path.rstrip("/"), "", ""))


def _norm_title(t):
    return re.sub(r"[^a-z0-9 ]", "", t.lower())


def fetch_feed(feed):
    name, url, region = feed
    try:
        resp = requests.get(url, headers=UA, timeout=20)
        resp.raise_for_status()
        parsed = feedparser.parse(resp.content)
    except Exception as exc:
        log.warning("FEED FAILED %s: %s", name, exc)
        return name, None
    cutoff = datetime.now(timezone.utc) - timedelta(hours=config.HOURS_BACK)
    items = []
    for e in parsed.entries:
        when = _entry_time(e)
        if not when or when < cutoff:
            continue
        title = _clean(e.get("title"), 200)
        link = e.get("link")
        if not title or not link:
            continue
        src = name
        if name.startswith("Google News") and e.get("source", {}).get("title"):
            src = e["source"]["title"]
            title = re.sub(r"\s+-\s+" + re.escape(src) + r"$", "", title)
        items.append({
            "title": title, "url": link, "source": src, "feed": name,
            "published": when, "snippet": _clean(e.get("summary") or e.get("description")),
            "image": None if name.startswith("Google News") else _feed_image(e),
            "region": region,
        })
    log.info("%-32s %3d fresh items", name, len(items))
    return name, items


def collect():
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(fetch_feed, config.FEEDS))
    failed = [n for n, items in results if items is None]
    articles = [a for _, items in results if items for a in items]
    return articles, failed


def tag_and_rank(articles):
    for a in articles:
        text = (a["title"] + " " + a["snippet"]).lower()
        if a["region"] == "africa" or any(k in text for k in config.AFRICA_KEYWORDS):
            a["region"] = "africa"
        a["score"] = sum(k in text for k in config.ENERGY_KEYWORDS)
        age_h = (datetime.now(timezone.utc) - a["published"]).total_seconds() / 3600
        a["score"] += max(0, 24 - age_h) / 24
        a["score"] += 0.5 if a["image"] else 0
    return articles


def dedupe(articles):
    kept, seen_urls = [], set()
    for a in sorted(articles, key=lambda x: -x["score"] if "score" in x else 0):
        nu = _norm_url(a["url"])
        nt = _norm_title(a["title"])
        if nu in seen_urls:
            continue
        if any(SequenceMatcher(None, nt, _norm_title(k["title"])).ratio() > 0.82 for k in kept):
            continue
        seen_urls.add(nu)
        kept.append(a)
    return kept


def select_for_ai(articles):
    articles = [a for a in articles if a["score"] >= 1.5]
    africa = sorted([a for a in articles if a["region"] == "africa"], key=lambda x: -x["score"])
    rest = sorted([a for a in articles if a["region"] != "africa"], key=lambda x: -x["score"])
    picked = africa[: config.MIN_AFRICA_SHARE]
    picked += rest[: config.MAX_ARTICLES_TO_AI - len(picked)]
    picked += africa[config.MIN_AFRICA_SHARE:][: max(0, config.MAX_ARTICLES_TO_AI - len(picked))]
    for i, a in enumerate(picked, 1):
        a["id"] = i
    return picked


def _og_image(url):
    try:
        r = requests.get(url, headers=UA, timeout=8)
        head = r.text[:60000]
        for pat in (r'property=["\']og:image["\'][^>]*content=["\']([^"\']+)',
                    r'content=["\']([^"\']+)["\'][^>]*property=["\']og:image["\']',
                    r'name=["\']twitter:image["\'][^>]*content=["\']([^"\']+)'):
            m = re.search(pat, head, re.I)
            if m:
                return unescape(m.group(1))
    except Exception:
        pass
    return None


def fill_images(articles):
    """Only for articles that actually appear in the report."""
    need = [a for a in articles if not a.get("image") and not a["feed"].startswith("Google News")]
    with ThreadPoolExecutor(max_workers=8) as pool:
        for a, img in zip(need, pool.map(lambda x: _og_image(x["url"]), need)):
            a["image"] = img
    for a in articles:
        img = a.get("image") or config.FALLBACK_IMAGE or None
        if img and img.startswith("http://"):
            img = "https://" + img[len("http://"):]
        a["image"] = img
    return articles
