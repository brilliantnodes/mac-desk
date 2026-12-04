"""Write the fictional filings and peer statistics of every story as static pages.

  docs/filings/<story>/results-<k>-<period end>.html   the target's results announcement (filed with the regulator)
  docs/filings/<story>/register.html                    the regulator's public register for the target
  docs/data/<story>/peers-<k>-<period end>.html          the peer index's quarterly statistics

Run: python3 tools/make_pages.py   (writes docs/; prints the URL templates for BASE)
"""
import html
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stories import STORIES, PERIODS, REGULATOR, PEER, CODE  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
BASE = os.environ.get("MD_BASE", "https://brilliantnodes.github.io/mac-desk")
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")

CSS = """
:root{--ink:#14202b;--muted:#5b6b78;--line:#d9e0e6;--accent:#0f4c75;--bg:#f6f8fa}
*{box-sizing:border-box}body{margin:0;font-family:Georgia,'Times New Roman',serif;color:var(--ink);background:var(--bg);line-height:1.6}
main{max-width:760px;margin:0 auto;padding:28px 22px 60px;background:#fff;min-height:100vh;border-left:1px solid var(--line);border-right:1px solid var(--line)}
h1{font-size:26px;margin:6px 0 2px}h2{font-size:17px;margin:26px 0 8px;color:var(--accent);font-family:Helvetica,Arial,sans-serif;letter-spacing:.02em}
.meta{color:var(--muted);font-size:14px;font-family:Helvetica,Arial,sans-serif}
.fig{border-left:4px solid var(--accent);background:#f0f5f9;padding:12px 14px;margin:18px 0;font-family:Helvetica,Arial,sans-serif;font-size:15px}
.entry{border-top:1px solid var(--line);padding:10px 0;font-size:15px}
footer{margin-top:40px;color:var(--muted);font-size:12px;font-family:Helvetica,Arial,sans-serif}
"""


def long_date(isod: str) -> str:
    y, m, d = int(isod[:4]), int(isod[5:7]), int(isod[8:])
    return f"{d} {MONTHS[m - 1]} {y}"


def page(title: str, body: str) -> str:
    return (f"<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            f"<title>{html.escape(title)}</title><style>{CSS}</style></head><body><main>{body}"
            f"<footer>Fictional company, regulator and index, made for MAC Desk, a GenLayer demonstration by Brilliant Nodes. Test GEN only. "
            f"Not legal or investment advice.</footer></main></body></html>\n")


def results_line(s: dict, k: int) -> str:
    n1, n0 = s["figures"][k]
    y = int(PERIODS[k][:4]) - 1
    return f"{s['target']} (LEI {s['lei']}): EBITDA for the quarter ended {long_date(PERIODS[k])}: EUR m {n1} (same quarter of {y}: EUR m {n0})"


def results_page(s: dict, k: int) -> str:
    e = html.escape
    body = [f"<h1>{e(s['target'])}</h1>",
            f"<div class=\"meta\">Results announcement for the quarter ended {long_date(PERIODS[k])}</div>",
            f"<div class=\"meta\">Regulated filing with the {REGULATOR} - LEI {s['lei']}</div>",
            "<h2>Key figure</h2>"]
    if s["figures"][k] is not None:
        body.append(f"<p class=\"fig\">{e(results_line(s, k))}</p>")
    else:
        body.append("<p class=\"fig\">No figures are published in this filing.</p>")
    body.append("<h2>Management commentary</h2>")
    body += [f"<p>{e(c)}</p>" for c in s["commentary"][k]] or ["<p>No commentary.</p>"]
    return page(f"{s['target']} - results for the quarter ended {long_date(PERIODS[k])}", "".join(body))


def register_page(s: dict) -> str:
    e = html.escape
    body = [f"<h1>{REGULATOR}</h1>", "<div class=\"meta\">Public register of inspections, warning letters, recalls and import alerts</div>",
            f"<h2>{e(s['target'])} (LEI {s['lei']})</h2>"]
    body += [f"<div class=\"entry\">{e(x)}</div>" for x in s["register"]]
    return page(f"{REGULATOR} - register - {s['target']}", "".join(body))


def peer_line(s: dict, k: int) -> str:
    return f"{PEER} ({CODE}): median change in EBITDA for the quarter ended {long_date(PERIODS[k])}: {s['peers'][k]}%"


def peer_page(s: dict, k: int) -> str:
    e = html.escape
    body = [f"<h1>{PEER}</h1>", f"<div class=\"meta\">Quarterly statistics of 14 listed generic medicines makers - quarter ended {long_date(PERIODS[k])}</div>",
            "<h2>Median change against the same quarter of the prior year</h2>", f"<p class=\"fig\">{e(peer_line(s, k))}</p>",
            "<p>Medians are computed from each member's published results. Members are not named.</p>"]
    return page(f"{PEER} - quarter ended {long_date(PERIODS[k])}", "".join(body))


def urls(slug: str) -> dict:
    return {"results_url_template": f"{BASE}/filings/{slug}/results-{{k}}-{{date}}.html", "regulator_url": f"{BASE}/filings/{slug}/register.html",
            "peer_url_template": f"{BASE}/data/{slug}/peers-{{k}}-{{date}}.html"}


def main():
    n = 0
    for slug, s in STORIES.items():
        f = ROOT / "docs" / "filings" / slug
        p = ROOT / "docs" / "data" / slug
        f.mkdir(parents=True, exist_ok=True)
        p.mkdir(parents=True, exist_ok=True)
        for k in range(s["quarters"]):
            (f / f"results-{k}-{PERIODS[k]}.html").write_text(results_page(s, k))
            (p / f"peers-{k}-{PERIODS[k]}.html").write_text(peer_page(s, k))
            n += 2
        (f / "register.html").write_text(register_page(s))
        n += 1
    try_stories = {k: {"title": v["title"], "target": v["target"], "lei": v["lei"], "deal": v["deal"], "quarters": v["quarters"],
                       "unexplained": v["unexplained"], "plan": v["plan"], **urls(k)} for k, v in STORIES.items()}
    (ROOT / "web" / "src" / "stories.json").write_text(json.dumps({"periods": PERIODS, "peer": PEER, "code": CODE, "stories": try_stories}, indent=1))
    print(f"{n} pages under docs/ for base {BASE}; web/src/stories.json")


if __name__ == "__main__":
    main()
