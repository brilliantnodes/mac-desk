#!/usr/bin/env python3
"""Write docs/v2.html, MAC Desk v2's results page, from the records (so no number on it is typed by hand but the test count):
examples/backtest-studio-run3.json (if present), backtest-studio-run2.json and backtest-studio.json (+ -check.json),
eval/cases2.py and cases.py,
examples/live-studio-<name>.json (+ -check.json), examples/mutation-result-v2.txt.

    python3 tools/make_v2_page.py --tests 296 [--live v2-m2]
"""
import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "eval"))
sys.path.insert(0, str(ROOT / "tools"))
import cases as C1  # noqa: E402
import cases2 as C2  # noqa: E402

EXPLORER = "https://explorer-studio.genlayer.com"
REPO = "https://github.com/brilliantnodes/mac-desk"
BRANCH = "v2-closing-conditions"
TAKEN = ("ACCEPTED", "FINALIZED")
e = html.escape
TITLE = {"akorn": ("Akorn v. Fresenius", "Del. Ch. 2018, aff'd"), "channel": ("Channel Medsystems v. Boston Scientific", "Del. Ch. 2019"),
         "abstable": ("AB Stable v. MAPS Hotels", "Del. Ch. 2020, aff'd"), "snowphipps": ("Snow Phipps v. KCAKE", "Del. Ch. 2021"),
         "ibp": ("IBP v. Tyson Foods", "Del. Ch. 2001")}
WHAT = {"REPRESENTATION": "Bring-down", "COVENANT": "Business as usual", "EXPECTED": "Expected harm"}
FLIP = {"akorn-rep": "one mislabelled record, fixed; the regulator closes its inspection",
        "akorn-cov": "the audit cycle and data-integrity programme run as before",
        "channel-rep": "falsification reaches the clinical study; the regulator refuses the application",
        "abstable-cov": "the seller asked before acting, and the buyer consented before the changes",
        "snowphipps-cov": "the company shuts its main plant and lays off 70% of staff",
        "ibp-exp": "the largest plant loses its licence, with no date for its return; key customers leave"}
CSS = """
table{width:100%;border-collapse:collapse;font-size:14px;margin:14px 0}th,td{border-bottom:1px solid #dfe5ea;padding:8px 6px;text-align:left;vertical-align:top}
th{font-size:12px;text-transform:uppercase;letter-spacing:.04em;color:#5b6b78}.ok{color:#17703a;font-weight:600}.bad{color:#a12a2a;font-weight:600}
.tx a{font-family:ui-monospace,monospace;font-size:12px;margin-right:4px}.small{font-size:13px;color:#5b6b78}
.three{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:16px}.three .card h3{margin-top:0}
"""


def runs(name):
    rec = json.loads((ROOT / "examples" / name).read_text())
    chk = json.loads((ROOT / "examples" / name.replace(".json", "-check.json")).read_text())
    by_tx = {x["tx"]: x for x in chk["rows"] if x.get("tx")}
    out = {}
    for r in rec["runs"]:
        ch = by_tx.get(r.get("tx"))
        st, res = ((ch.get("decision") or ch["status"]), ch["result"]) if ch else (r["status"], r["result"])
        acc = bool(ch.get("accepted")) if ch else bool(r.get("accepted"))  # a majority decision on chain, not FINALIZED alone
        out[(r["id"], r["version"], r["run"])] = {"tx": r.get("tx"), "status": st, "accepted": acc, "result": res if isinstance(res, dict) else {}}
    return rec, chk, out


def summary(rs, chk) -> dict:
    nd_kinds, votes = {}, {}
    for x in rs.values():
        if not (x["accepted"] and x["result"].get("kind") == "RULING"):
            nd_kinds[x["status"]] = nd_kinds.get(x["status"], 0) + 1
    for x in chk["rows"]:
        if x.get("accepted"):
            for v in (x.get("votes") or {}).values():
                votes[v] = votes.get(v, 0) + 1
    return {"nd": sum(nd_kinds.values()), "nd_text": ", ".join(f"{v} {k.replace('_', ' ').lower()}" for k, v in sorted(nd_kinds.items())) or "none",
            "votes": ", ".join(f"{k} {v}" for k, v in sorted(votes.items()))}


def backtest_rows(rs, chk, C):
    by_tx_votes = {x["tx"]: x.get("votes") for x in chk["rows"] if x.get("tx")}
    rows, tot_ok, tot_acc = [], 0, 0
    for c in C.CASES:
        cells = []
        for v in ("REAL", "RENAMED", "FLIPPED"):
            want = c["flipped_expected"] if v == "FLIPPED" else c["expected"]
            mine = [x for (i, vv, _n), x in sorted(rs.items()) if i == c["id"] and vv == v]
            acc = [x for x in mine if x["accepted"] and x["result"].get("kind") == "RULING"]
            nd = [x for x in mine if not (x["accepted"] and x["result"].get("kind") == "RULING")]
            dis = sum(1 for x in acc if {"disagree", "timeout"} & set((by_tx_votes.get(x["tx"]) or {}).values()))
            ok = [x for x in acc if x["result"]["verdict"] == want]
            tot_ok += len(ok)
            tot_acc += len(acc)
            links = "".join(f"<a href=\"{EXPLORER}/tx/{x['tx']}\" title=\"{e(x['result']['verdict'])}\">{i + 1}</a>" for i, x in enumerate(acc))
            cls = "ok" if acc and len(ok) == len(acc) else "bad"
            extra = ""
            if nd:
                extra += f"<div class=\"small\">{len(nd)} not decided: " + ", ".join(sorted(e(x["status"].replace("_", " ").lower()) for x in nd)) + "</div>"
            if dis:
                extra += f"<div class=\"small\">{dis} with a validator disagreeing or timing out</div>"
            cells.append(f"<td><span class=\"{cls}\">{len(ok)}/{len(acc)}</span> {e(want)}<div class=\"tx\">{links}</div>{extra}</td>")
        name, court = TITLE[c["case"]]
        rows.append(f"<tr><td><b>{e(name)}</b><div class=\"small\">{e(court)}</div></td><td>{WHAT[c['kind']]}</td><td>{e(c['court'])}</td>"
                    + "".join(cells) + f"<td class=\"small\">{e(FLIP[c['id']])}</td></tr>")
    return rows, tot_ok, tot_acc


def live_rows(name):
    p = ROOT / "examples" / f"live-studio-{name}.json"
    if not p.exists():
        return [], None
    rec = json.loads(p.read_text())
    chk_p = p.with_name(p.stem + "-check.json")
    chk = json.loads(chk_p.read_text()) if chk_p.exists() else None
    from stories_v2 import STORIES
    rows = []
    for slug, s in STORIES.items():
        d = rec["deals"].get(slug)
        if not d:
            continue
        steps = [x for x in rec["steps"] if x["story"] == slug and x.get("tx") and x.get("accepted", x.get("status") in TAKEN)]
        key = [x for x in steps if x["fn"] in ("claim", "claim_condition", "rule", "settle_claim", "terminate", "close", "grant_waiver", "refuse_waiver")]
        links = "".join(f"<a href=\"{EXPLORER}/tx/{x['tx']}\">{e(x['fn'])}</a>" for x in key)
        fd = d.get("final_deal") or {}
        final = next((c.get("final") for c in reversed(fd.get("claims", [])) if c.get("final")), "")
        ok = (chk or {}).get("deals", {}).get(slug, {}).get("all_ok")
        mark = "" if ok is None else (" <span class=\"ok\">checked</span>" if ok else " <span class=\"bad\">check failed</span>")
        rows.append(f"<tr><td><b>{e(s['title'])}</b><div class=\"small\">{e(s['target'])} (fictional)</div></td><td>{e(s['expect'])}</td>"
                    f"<td>{e(final)} · {e(fd.get('state', ''))}{mark}</td><td class=\"tx\">{links}</td></tr>")
    return rows, chk


def main():
    live = sys.argv[sys.argv.index("--live") + 1] if "--live" in sys.argv else "v2-m1"
    tests = int(sys.argv[sys.argv.index("--tests") + 1])
    rec2, chk2, rs2 = runs("backtest-studio-run2.json")
    rec1, chk1, rs1 = runs("backtest-studio.json")
    three = (ROOT / "examples" / "backtest-studio-run3.json").exists()
    rec3, chk3, rs3 = runs("backtest-studio-run3.json") if three else (rec2, chk2, rs2)
    brows, ok, acc = backtest_rows(rs3, chk3, C2)
    _r2, ok2, acc2 = backtest_rows(rs2, chk2, C2)
    _r1, ok1, acc1 = backtest_rows(rs1, chk1, C1)
    s3, s2, s1 = summary(rs3, chk3), summary(rs2, chk2), summary(rs1, chk1)
    nd, nd_text = s3["nd"], s3["nd_text"]
    head_run = "run 3, final contract" if three else "run 2, tightened case files"
    run_name = "Run 3" if three else "Run 2"
    rec_head = rec3
    older = ""
    if three:
        older += (f"<p class=\"small\"><b>Run 2</b> ({e(rec2['started'][:10])}, new, tightened case files, contract fixed after the first audit): {ok2} of "
                  f"{acc2} accepted rulings as expected; " + (f"{s2['nd']} of {acc2 + s2['nd']} runs not decided ({s2['nd_text']})" if s2["nd"]
                  else f"every one of the {acc2} runs decided") + ". A second independent audit (like the first, by a separate Artificial Intelligence Agent that had not written the code; both audits' findings are in the tests) then found a few more contract fixes (the consent "
                  "record is now frozen when the claim is filed, the seller's request texts are fenced apart from the evidence, and a garbled "
                  "answer field is out of form); run 3 ran the same registered case files on the final contract.</p>")
    nd_hero = f"{nd} of {acc + nd} runs {'was' if nd == 1 else 'were'} not decided ({nd_text})" if nd else f"every one of the {acc} runs was decided by the network"
    nd_small = (f"{nd} of {acc + nd} runs {'was' if nd == 1 else 'were'} not decided ({nd_text}) and {'is' if nd == 1 else 'are'} not counted, even where the leader's answer was the expected one"
                if nd else f"every one of the {acc} runs reached a majority decision")
    lrows, lchk = live_rows(live)
    mut = (ROOT / "examples" / "mutation-result-v2.txt").read_text().strip().splitlines()[-1]
    body = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>MAC Desk v2 · more than the Material Adverse Effect, back-tested on five court cases</title>
<meta name="description" content="MAC Desk v2 on GenLayer: bring-down of representations, business-as-usual covenants with on-chain consent, and forward-looking MAE claims, back-tested on five cases decided by the Delaware Court of Chancery, on Studio's validators.">
<link rel="icon" href="./logo.svg"><link rel="stylesheet" href="./assets/main-C50k7qNZ.css"><style>{CSS}</style></head>
<body>
<header class="top"><div class="wrap bar"><a class="brand" href="./index.html"><img src="./logo.svg" alt="" width="28" height="28"><span>MAC Desk v2</span></a>
<nav><a href="#new">What is new</a><a href="#cases">Real cases</a><a href="#live">Live deals</a><a href="./try-v2.html">Try it</a><a href="#check">Check it</a><a href="{REPO}/tree/{BRANCH}">Code</a></nav></div></header>
<section class="hero"><div class="wrap">
<p class="kicker">MAC Desk v2 · Intelligent Contract on GenLayer · Brilliant Nodes</p>
<h1>More than the Material Adverse Effect: <em>broken promises, business as usual, expected harm</em></h1>
<p class="lead">Buyers rarely walk away on a material adverse effect alone. In AB Stable the court found no MAE, yet the buyer could walk because the seller had stopped running its hotels as usual. In Akorn the seller's promises about regulatory compliance had become untrue by closing. MAC Desk v2 lets the escrow rule on those conditions too: the bring-down of five listed representations, six listed business-as-usual covenants, and expected harm. We tested it on the facts of five cases decided by the Delaware Court of Chancery.</p>
<div class="cta"><a class="btn" href="./try-v2.html">Try v2 on GenLayer Studio</a><a class="btn ghost" href="#cases">See the real cases</a></div>
<div class="facts-row">
<div><b>{ok} of {acc}</b><span>accepted rulings on Studio matched the court, or the flipped facts ({head_run}); {nd_hero}</span></div>
<div><b>3 versions</b><span>each case run with the record's names and dates, under invented names, dates and figures, and with its decisive facts reversed</span></div>
<div><b>{e(mut.split(' mutants')[0])}</b><span>deliberate breaks of the contract caught by its {tests} tests</span></div>
</div></div></section>
<main class="wrap">
<section id="new"><h2>What is new in v2</h2><div class="three">
<div class="card"><h3>Bring-down of representations</h3><p>The seller's promises about the company (regulatory compliance, accurate submissions, no enforcement, key contracts, no material litigation) must still be true at closing. In the bring-down window the buyer can claim one is not. Validators read the regulator's register and the filings both parties name, and answer per promise: untrue when the claim was filed or not, lasting or remediable, and what caused it. Code applies the standard frozen at signing: under the usual MAE qualifier an untrue promise counts only if its effect is lasting and not carved out. Matters on the disclosure schedule, and what followed from an action the buyer approved on the escrow, never count.</p></div>
<div class="card"><h3>Business as usual, with consent on chain</h3><p>Between signing and closing the seller must run the company as it always has: no closures, no mass lay-offs, no unusual debt, unless the buyer agrees. The seller asks on the escrow; the buyer grants or refuses; silence past the window counts as consent. On every kind of claim, validators see the requests made before the claim, with their timing, next to the evidence, and judge against the company's own past practice.</p></div>
<div class="card"><h3>Expected harm</h3><p>v1 needed the collapse to last two quarters. Contracts usually also cover an effect that "would reasonably be expected" to be material. With this term on, one quarter at size is enough to claim, but the validators must find in the evidence that the harm is lasting: a ban with no end date, a customer lost for good. A recovery, or an end date months rather than years away, gives NOT_MAE, and management's own forecasts are not evidence either way.</p></div>
</div>
<div class="note"><b>Still split between code and judgment.</b> Code checks windows, terms, figures, bonds and every refusal; the validators only classify what the evidence shows, each with its own model, and must agree on the verdict that moves the money. No model output is stored. v1's contract is unchanged, and every v1 test passes on v2. Other closing conditions, such as financing, regulatory approvals or title, stay outside v2.</div>
</section>
<section id="cases"><h2>Tested on real cases</h2>
<p class="sub">Each claim was run five times on GenLayer Studio's validators with v2's own code (a probe built from the contract), in three versions. <b>Real</b>: the record's names, dates and figures. <b>Renamed</b>: the same facts under invented names, with dates shifted and figures changed, and neutral IDs (some phrases from the record are kept). <b>Flipped</b>: renamed, with the decisive facts reversed, so the right answer flips: the real test of reading. Case files, pages and expected answers were pushed to GitHub before the first run. Each number below links to the transactions.</p>
<table><thead><tr><th>Case</th><th>Condition</th><th>The court</th><th>Real</th><th>Renamed</th><th>Flipped</th><th>What the flip changes</th></tr></thead><tbody>
{''.join(brows)}
</tbody></table>
<p class="small">{run_name}, {e(rec_head['started'][:10])}. Re-read from the chain: every probe byte for byte <code>contracts/probe_v2.py</code>; every accepted ruling as recorded. Only rulings the validators accepted by majority count; {nd_small}. Validator votes on the accepted rulings: {s3['votes']} (idle: Studio stops once three of five agree). Hexion v. Huntsman: EBITDA about 3% below the prior year is refused by code for size, before any validator is asked; the court likewise found no MAE. Not run: the expected-harm claims of AB Stable, Snow Phipps and Bardy v. Hill-Rom, because the record has no quarterly figure for the company's own results.</p>
<p class="small"><b>Run 1</b> ({e(rec1['started'][:10])}, first case files, contract before the audit fixes): {ok1} of {acc1} accepted rulings as expected; {s1['nd']} of {acc1 + s1['nd']} runs not decided ({s1['nd_text']}). An independent audit then found that its renamed version kept the real dates and figures and case-coded IDs, and that some pages used evaluative words for the point at issue; run 2 fixed both. Every run, with every transaction: <a href="{REPO}/blob/{BRANCH}/eval/RESULTS.md">eval/RESULTS.md</a>.</p>
{older}
<div class="note"><b>What this shows, and what it does not.</b> Given the facts a court relied on, v2's code and Studio's validators reached the court's answer on the condition tested, and the reversed answer when the decisive facts were reversed. It is a check that v2 reproduces these decisions, not an independent prediction: v2's rules were written with these cases in mind (the covenant rule to judge against the company's own past practice is AB Stable's holding). The renamed and flipped versions keep the shape of each case and some of the record's phrases, so a model that knows the cases well might still recognise one. Some of the facts surfaced only in litigation, so this does not show what a buyer could have proved on chain at the time. And it does not show the contract could replace a court, which weighs far more evidence. Sources and pages: <a href="{REPO}/blob/{BRANCH}/eval/cases2.py">eval/cases2.py</a>, <a href="{REPO}/blob/{BRANCH}/eval/RESULTS.md">eval/RESULTS.md</a>.</div>
</section>
<section id="live"><h2>Six live deals on Studio</h2>
<p class="sub">Separately, six fictional deals ran end to end on the v2 contract on Studio: open, fund, the claim, the seller's answer, the validators' ruling, settlement, then termination or closing, and withdrawals. Four also had quarterly readings, and the two covenant deals had a consent request. The stories were written on 10 December, after the first version of the contract was frozen, and were not used to tune the prompts; the contract was changed on 11 December for the independent audits' findings, and the six deals were run again on it.</p>
<table><thead><tr><th>Story</th><th>Expected</th><th>On chain</th><th>Transactions</th></tr></thead><tbody>
{''.join(lrows) or '<tr><td colspan="4">Running.</td></tr>'}
</tbody></table>
</section>
<section id="check"><h2>Check it yourself</h2>
<pre><code>git clone {REPO} && cd mac-desk && git checkout {BRANCH}
python3 -m venv .venv-dev && .venv-dev/bin/pip install -r requirements-dev.txt
MD_CONTRACT=contracts/mac_desk_v2.py .venv-dev/bin/pytest tests/direct     # {tests} tests: v1's and v2's
PYTHONPATH=. .venv-dev/bin/python tools/mutate_v2.py                        # the mutation check
python3 -m venv .venv-live && .venv-live/bin/pip install -r requirements-live.txt
.venv-live/bin/python tools/verify_v2.py examples/backtest-studio-run3.json  # re-reads every run 3 ruling from Studio
.venv-live/bin/python tools/verify_v2.py examples/backtest-studio-run2.json --code-rev fa2a700  # run 2, with its own probe</code></pre>
<p class="small">Design: <a href="{REPO}/blob/{BRANCH}/DESIGN-v2.md">DESIGN-v2.md</a>. Contract: <a href="{REPO}/blob/{BRANCH}/contracts/mac_desk_v2.py">contracts/mac_desk_v2.py</a>. Test GEN only. Not legal or investment advice.</p>
</section></main></body></html>
"""
    (ROOT / "docs" / "v2.html").write_text(body)
    print(f"docs/v2.html: headline {head_run} {ok}/{acc}, run 2 {ok2}/{acc2}, run 1 {ok1}/{acc1}, {len(lrows)} live rows")


if __name__ == "__main__":
    main()
