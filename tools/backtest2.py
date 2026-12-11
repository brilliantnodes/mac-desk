#!/usr/bin/env python3
"""MAC Desk v2 real-case back-test, run 2 (eval/cases2.py, the tightened case files; run 1 stays in tools/backtest.py).

    python3 tools/backtest2.py pages                      writes docs/eval2/<code>/ (served by GitHub Pages)
    LIVE_KEY_DIR=... /tmp/venv-live/bin/python tools/backtest2.py run [--runs 5] [--threads 6] [--only id,...]

run: every claim of eval/cases2.py in three versions (REAL, RENAMED, FLIPPED), --runs times each, on Studio's validators,
with contracts/probe_v2.py built from the fixed contract (tools/make_probe_v2.py). One probe contract per run. Writes
examples/backtest-studio-run2.json: per run the transaction, its status, the consensus decision, the leader's result and
every validator's vote, plus the sha256 of eval/cases2.py, of the probe, of the contract and of every page.

Differences from run 1's pages: page paths are neutral codes (not case names); the disclaimer is drawn by the style sheet,
so it is shown to people but is not part of the page text the validators read.
"""
import hashlib
import html
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "eval"))
import cases2 as C  # noqa: E402

BASE = os.environ.get("MD_BASE", "https://brilliantnodes.github.io/mac-desk")
VERSIONS = ("REAL", "RENAMED", "FLIPPED")
G = 10**18
DIR = "eval2"
RECORD = "backtest-studio-run2.json"
DISCLAIMER = ("Back-test page made by Brilliant Nodes for MAC Desk, a GenLayer demonstration. It restates a court record, or the same "
              "facts under invented names; it is not an original filing. Not legal or investment advice.")
CSS = ("body{margin:0;font-family:Georgia,serif;color:#14202b;background:#f6f8fa;line-height:1.6}"
       "main{max-width:760px;margin:0 auto;padding:28px 22px 60px;background:#fff;min-height:100vh}"
       "h1{font-size:24px}.entry{border-top:1px solid #d9e0e6;padding:10px 0;font-size:15px}"
       "main::after{content:\"" + DISCLAIMER + "\";display:block;margin-top:40px;color:#5b6b78;font-size:12px}")


def sha(b) -> str:
    return hashlib.sha256(b if isinstance(b, bytes) else b.encode()).hexdigest()


def group(version: str) -> str:
    return "REAL" if version == "REAL" else "RENAMED"


def values(case: str, version: str) -> dict:
    n = dict(C.V[case][group(version)])
    n["lei"] = C.LEIS[case][group(version)]
    return n


def fill(lines, n) -> list:
    return [x.format(**n) for x in lines]


def code(case: str, version: str) -> str:
    """A neutral page folder: nothing in the path names the case or the version."""
    return sha(f"mac-desk-v2 run 2 page folder {case} {version}")[:10]


def url(case, version, name) -> str:
    return f"{BASE}/{DIR}/{code(case, version)}/{name}"


def page(title: str, lines: list, lei: str, target: str) -> str:
    e = html.escape
    body = f"<h1>{e(lines[0])}</h1><p>{e(target)} (LEI {lei})</p>" + "".join(f"<div class=\"entry\">{e(x)}</div>" for x in lines[1:])
    return (f"<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\"><title>{e(title)}</title>"
            f"<meta name=\"description\" content=\"{e(DISCLAIMER)}\"><style>{CSS}</style></head><body><main>{body}</main></body></html>\n")


def evidence(case: str, version: str) -> dict:
    """{'register': lines, 'filings': [lines], 'results': {k: lines}} for one case and version."""
    f = version == "FLIPPED"
    if case == "akorn":
        return {"register": C.AKORN_REGISTER_FLIPPED if f else C.AKORN_REGISTER, "filings": C.AKORN_FILINGS_FLIPPED if f else C.AKORN_FILINGS_REAL}
    if case == "channel":
        return {"register": C.CHANNEL_REGISTER_FLIPPED if f else C.CHANNEL_REGISTER, "filings": C.CHANNEL_FILINGS_FLIPPED if f else C.CHANNEL_FILINGS}
    if case == "abstable":
        return {"register": C.ABS_REGISTER, "filings": C.ABS_FILINGS}  # flipped: the consent record and its timing, not the facts
    if case == "snowphipps":
        return {"register": C.SNP_REGISTER, "filings": C.SNP_FILINGS_FLIPPED if f else C.SNP_FILINGS}
    if case == "ibp":
        return {"register": C.IBP_REGISTER_FLIPPED if f else C.IBP_REGISTER, "filings": [], "results": {1: C.IBP_RESULTS_FLIPPED if f else C.IBP_RESULTS}}
    raise KeyError(case)


def texts(case: str, version: str) -> list:
    f = version == "FLIPPED"
    t = {"akorn": C.AKORN_TEXTS_FLIPPED if f else C.AKORN_TEXTS, "channel": C.CHANNEL_TEXTS, "abstable": C.ABS_TEXTS,
         "ibp": C.IBP_TEXTS_FLIPPED if f else C.IBP_TEXTS, "snowphipps": C.SNP_TEXTS_FLIPPED if f else C.SNP_TEXTS}[case]
    n = values(case, version)
    return [(a, b.format(**n)) for a, b in t]


def periods(case: str, version: str) -> list:
    return C.V[case][group(version)].get("periods") or ["2026-12-31", "2027-03-31"]


def write_pages() -> dict:
    hashes = {}
    for case in C.V:
        for v in VERSIONS:
            n = values(case, v)
            ev = evidence(case, v)
            d = ROOT / "docs" / DIR / code(case, v)
            d.mkdir(parents=True, exist_ok=True)
            out = {"register.html": page(f"{n['regulator']} - {n['target']}", fill(ev["register"], n), n["lei"], n["target"])}
            for i, lines in enumerate(ev["filings"], 1):
                out[f"filing-{i}.html"] = page(f"{n['target']} - filing {i}", fill(lines, n), n["lei"], n["target"])
            for k, lines in ev.get("results", {}).items():
                out[f"results-{k}-{periods(case, v)[k]}.html"] = page(f"{n['target']} - results", fill(lines, n), n["lei"], n["target"])
            for name, body in out.items():
                (d / name).write_text(body)
                hashes[f"docs/{DIR}/{code(case, v)}/{name}"] = sha(body)
    (ROOT / "docs" / DIR / "index.html").write_text(
        "<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\"><title>MAC Desk v2 back-test pages, run 2</title></head><body><main>"
        "<h1>MAC Desk v2: real-case back-test pages, run 2</h1><p>Evidence pages for the back-test in "
        "<a href=\"https://github.com/brilliantnodes/mac-desk/blob/v2-closing-conditions/eval/cases2.py\">eval/cases2.py</a>. Each restates facts a "
        "court relied on, or the same facts under invented names, dates and figures (RENAMED), or with the decisive facts reversed (FLIPPED). "
        "Folder names are neutral codes; eval/RESULTS.md maps them to the cases.</p></main></body></html>\n")
    return hashes


def fmt(ts: int) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d %H:%M")


def terms(c: dict, version: str, buyer: str, q0: int) -> dict:
    case = c["case"]
    n = values(case, version)
    gap = 60
    t = {"deal_name": "Deal " + code(case, version), "target_name": n["target"], "buyer_name": n["buyer"], "target_lei": n["lei"], "buyer": buyer,
         "price_wei": str(G), "shares": 1000,
         "quarters": [{"period_end": p, "publish_at": fmt(q0 + i * gap * 60)} for i, p in enumerate(periods(case, version))],
         "results_url_template": url(case, version, "results-{k}-{date}.html"), "regulator_url": url(case, version, "register.html"),
         "peer_url_template": url(case, version, "peers-{k}-{date}.html"), "peer_index_name": "No peer index", "peer_index_code": "NONE",
         "metric": c.get("metric", "EBITDA"), "currency_label": "USD m", "number_format": {"decimal_separator": ".", "thousands_separator": ",", "decimals": 1},
         "size_bps": 4000, "quarters_required": 2, "unexplained_cause": "UNCLEAR",
         "carve_outs": {"GENERAL_ECONOMY": "EXCLUDED_UNLESS_DISPROPORTIONATE", "INDUSTRY_WIDE": "EXCLUDED_UNLESS_DISPROPORTIONATE",
                        "LAW_OR_ACCOUNTING": "EXCLUDED_UNLESS_DISPROPORTIONATE", "CALAMITY": "EXCLUDED_UNLESS_DISPROPORTIONATE", "DEAL_ANNOUNCEMENT": "EXCLUDED"},
         "windows": {"funding": 5, "read": 10, "claim": 15, "response": 5, "ruling": 10, "appeal": 6, "appeal_ruling": 10, "termination": 8},
         "claim_bond_wei": str(G // 10), "appeal_bond_wei": str(G // 10)}
    if c["kind"] == "REPRESENTATION":
        t.update(representations=c["reps"], rep_standard=c["rep_standard"])
        t["windows"]["bring_down"] = 50
    if c["kind"] == "COVENANT":
        t.update(covenants=c["covenants"])
        t["windows"]["waiver"] = 10
    if c["kind"] == "EXPECTED":
        t.update(forward_looking=True, min_quarters_expected=1)
    return t


def consents(c: dict, version: str) -> list:
    n = values(c["case"], version)
    return [{**x, "text": C.ABS_CONSENT_TEXT.format(**n)} for x in (c.get("consents") or {}).get(version, [])]


def jobs_for(c: dict) -> list:
    out = []
    for v in VERSIONS:
        want = c["flipped_expected"] if v == "FLIPPED" else c["expected"]
        k = len(evidence(c["case"], v)["filings"])
        urls = [["buyer", url(c["case"], v, f"filing-{i}.html")] for i in range(1, k + 1)]
        out.append({"id": c["id"], "version": v, "expected": want, "urls": urls, "texts": texts(c["case"], v)})
    return out


def call_for(c: dict, j: dict, t: dict) -> tuple:
    """(function, args) for one run: exactly what the probe is sent."""
    v = j["version"]
    if c["kind"] == "EXPECTED":
        k = c["k"]
        rd = C.V[c["case"]][group(v)]["reading"]
        return "judge_expected", [json.dumps(t), json.dumps([k]), json.dumps({str(k): rd}), json.dumps(j["texts"]), json.dumps(j["urls"]), True]
    n = values(c["case"], v)
    info = {"signed": n["signed"], "filed": n["filed"]}
    return "judge_condition", [json.dumps(t), c["kind"], json.dumps(info), json.dumps(j["urls"]), json.dumps(j["texts"]),
                               json.dumps(consents(c, v)), bool(c["excess"])]


def accepted(res: dict) -> bool:
    return res.get("status") in ("ACCEPTED", "FINALIZED") and (res.get("decision") == "ACCEPTED" or res.get("result_name") == "MAJORITY_AGREE")


def run(runs: int, threads: int, only):
    sys.path.insert(0, str(ROOT / "tools"))
    import studio as S
    from studio import log, utc
    probe = (ROOT / "contracts" / "probe_v2.py").read_text()
    roles = [f"r2b{i}" for i in range(threads)]
    S.make_accounts("md-backtest-run2", roles, fund=20)
    page_hashes = {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in sorted((ROOT / "docs" / DIR).rglob("*.html"))}
    rec = {"net": "studio", "base": BASE, "code": "contracts/probe_v2.py", "code_sha256": sha(probe),
           "cases": "eval/cases2.py", "cases_sha256": sha((ROOT / "eval" / "cases2.py").read_bytes()),
           "contract_sha256": sha((ROOT / "contracts" / "mac_desk_v2.py").read_bytes()),
           "pages_sha256": page_hashes, "page_codes": {f"{case}/{v}": code(case, v) for case in C.V for v in VERSIONS},
           "runs_per_version": runs, "one_contract_per_run": True, "started": utc(), "runs": [], "summary": {}}
    todo = []
    for c in C.CASES:
        if only and c["id"] not in only:
            continue
        for j in jobs_for(c):
            for r in range(runs):
                todo.append((c, j, r))
    INFRA = ("STUDIO_ERROR", "STUDIO_STALL", "SEND_FAILED")

    def send_wait(role, addr, fn, fargs, seconds):
        cl, _a = S.ACCTS[role]
        fees = S._fees(cl, _a, addr, fn, fargs, 0)
        tx = cl.write_contract(address=addr, function_name=fn, args=fargs, value=0, fees=fees)
        try:
            return tx, S.result(S.wait(cl, tx, seconds=seconds))
        except RuntimeError:
            return tx, {"status": "STUDIO_STALL", "execution": None, "result": None, "votes": {}}

    def attempt(role, c, j, r, a):
        t = terms(c, j["version"], "0x" + "22" * 20, int(time.time()) + 3600)
        fn, fargs = call_for(c, j, t)
        row = {"id": c["id"], "version": j["version"], "expected": j["expected"], "run": r, "attempt": a, "fn": fn}
        try:
            dtx, addr, _dr = S.deploy(role, probe, [])
        except Exception as e:
            return {**row, "status": "SEND_FAILED", "error": f"deploy: {str(e)[:160]}", "result": {}, "votes": {}}
        try:
            tx, res = send_wait(role, addr, fn, fargs, 480)
        except Exception as e:
            tx, res = None, {"status": "SEND_FAILED", "error": str(e)[:200]}
        out = res.get("result") if isinstance(res.get("result"), dict) else {}
        status = res.get("status")
        if status in ("ACCEPTED", "FINALIZED") and res.get("execution") != "SUCCESS":
            err = str(res.get("result"))
            status = "STUDIO_ERROR" if ("GenVM crashed" in err or "module error" in err or "sending request to module" in err) else "CONTRACT_ERROR"
        row.update(probe=addr, deploy_tx=dtx, tx=tx, status=status, result_name=res.get("result_name"), decision=res.get("decision"),
                   accepted=accepted({**res, "status": status}), execution=res.get("execution"), result=out,
                   error=None if out else str(res.get("error") or res.get("result"))[:300], votes=res.get("votes") or {})
        log(f"[run2 {c['id']} {j['version']} #{r}.{a}] {status} {row['decision']} {out or row['error'][:120]}")
        return row

    def one(i_item):
        i, (c, j, r) = i_item
        role = roles[i % threads]
        rows = [attempt(role, c, j, r, 0)]
        if rows[-1]["status"] in INFRA:
            rows.append(attempt(role, c, j, r, 1))
        return rows

    with ThreadPoolExecutor(max_workers=threads) as ex:
        rec["runs"] = [x for rows in ex.map(one, list(enumerate(todo))) for x in rows]
    for c in C.CASES:
        for v in VERSIONS:
            rows = [x for x in rec["runs"] if x["id"] == c["id"] and x["version"] == v]
            if not rows:
                continue
            ok = [x for x in rows if x.get("accepted")]
            verdicts = [x["result"].get("verdict") or x["result"].get("reason") for x in ok]
            want = rows[0]["expected"]
            votes = [vv for x in ok for vv in x["votes"].values()]
            rec["summary"][f"{c['id']}/{v}"] = {"expected": want, "accepted_verdicts": verdicts, "as_expected": sum(1 for x in verdicts if x == want),
                                                "not_decided": [f"{x['status']}/{x.get('decision')}" for x in rows if not x.get("accepted")],
                                                "votes": {x: votes.count(x) for x in sorted(set(votes))}, "court": c["court"]}
    rec["finished"] = utc()
    (ROOT / "examples" / RECORD).write_text(json.dumps(rec, indent=1, default=str))
    log(json.dumps(rec["summary"], indent=1))


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] not in ("pages", "run"):
        print(__doc__)
        sys.exit(2)
    if a[0] == "pages":
        h = write_pages()
        print(f"{len(h)} pages under docs/{DIR} for base {BASE}")
    else:
        runs = int(a[a.index("--runs") + 1]) if "--runs" in a else 5
        threads = int(a[a.index("--threads") + 1]) if "--threads" in a else 6
        only = a[a.index("--only") + 1].split(",") if "--only" in a else None
        run(runs, threads, only)
