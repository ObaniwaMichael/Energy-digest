import glob
import os
from datetime import datetime, timezone

from jinja2 import Environment, FileSystemLoader, select_autoescape

env = Environment(loader=FileSystemLoader("templates"), autoescape=select_autoescape(["html", "j2"]))


def render_site(report, markets, out_dir="docs"):
    os.makedirs(out_dir, exist_ok=True)
    now = datetime.now(timezone.utc)
    day = now.strftime("%Y-%m-%d")
    existing = sorted((os.path.basename(p)[:-5] for p in glob.glob(f"{out_dir}/20*.html")), reverse=True)
    archive = sorted(set(existing + [day]), reverse=True)[:60]
    sources = sorted({i["source"] for i in report["top_stories"]} |
                     {i["source"] for items in report["sections"].values() for i in items})
    html = env.get_template("report.html.j2").render(
        report=report, markets=markets, archive=archive, sources=sources,
        date_long=now.strftime("%A, %d %B %Y"), generated=now.strftime("%Y-%m-%d %H:%M"))
    for name in (f"{day}.html", "index.html"):
        with open(os.path.join(out_dir, name), "w", encoding="utf-8") as f:
            f.write(html)
    open(os.path.join(out_dir, ".nojekyll"), "w").close()
    return day
