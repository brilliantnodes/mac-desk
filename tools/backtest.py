#!/usr/bin/env python3
"""MAC Desk v2 real-case back-test (eval/cases.py).

    python3 tools/backtest.py pages                      writes docs/eval/<case>-<version>/ (served by GitHub Pages)
    LIVE_KEY_DIR=... /tmp/venv-live/bin/python tools/backtest.py run [--runs 5] [--threads 6] [--only id,...]

run: every claim of eval/cases.py in three versions (REAL, RENAMED, FLIPPED), --runs times each, on Studio's validators,
with contracts/probe_v2.py (MAC Desk v2's own helpers: the same terms check, evidence rules, prompts, verdict mapping and
consensus function, without a deal; rebuild it with tools/make_probe_v2.py). One probe contract per run. Writes
examples/backtest-studio.json: per run the transaction, status, the leader's result and every validator's vote, plus the
sha256 of eval/cases.py, of the probe and of every page. Throwaway accounts; test GEN only.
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
import cases as C  # noqa: E402

BASE = os.environ.get("MD_BASE", "https://brilliantnodes.github.io/mac-desk")
VERSIONS = ("REAL", "RENAMED", "FLIPPED")
G = 10**18
CSS = ("body{margin:0;font-family:Georgia,serif;color:#14202b;background:#f6f8fa;line-height:1.6}"
       "main{max-width:760px;margin:0 auto;padding:28px 22px 60px;background:#fff;min-height:100vh}"
       "h1{font-size:24px}.entry{border-top:1px solid #d9e0e6;padding:10px 0;font-size:15px}footer{margin-top:40px;color:#5b6b78;font-size:12px}")
FOOTER = ("Back-test page made for MAC Desk, a GenLayer demonstration by Brilliant Nodes. It restates a record for testing; "
          "it is not an original filing. Not legal or investment advice.")


def sha(b) -> str:
    return hashlib.sha256(b if isinstance(b, bytes) else b.encode()).hexdigest()


def names(case: str, version: str) -> dict:
    n = dict(C.NAMES[case]["REAL" if version == "REAL" else "RENAMED"])
    n["lei"] = C.LEIS[case]
    return n


def fill(lines, n) -> list:
    return [x.format(**n) for x in lines]


def page(title: str, lines: list, lei: str, target: str) -> str:
    e = html.escape
    body = f"<h1>{e(lines[0])}</h1><p>{e(target)} (LEI {lei})</p>" + "".join(f"<div class=\"entry\">{e(x)}</div>" for x in lines[1:])
    return (f"<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\"><title>{e(title)}</title><style>{CSS}</style></head>"
            f"<body><main>{body}<footer>{FOOTER}</footer></main></body></html>\n")


def evidence(case: str, version: str) -> dict:
    """{'register': lines, 'filings': [lines], 'results': {k: lines}} for one case and version."""
    f = version == "FLIPPED"
    if case == "akorn":
        return {"register": C.AKORN_REGISTER_FLIPPED if f else C.AKORN_REGISTER, "filings": C.AKORN_FILINGS_FLIPPED if f else C.AKORN_FILINGS_REAL}
    if case == "channel":
        return {"register": C.CHANNEL_REGISTER_FLIPPED if f else C.CHANNEL_REGISTER, "filings": C.CHANNEL_FILINGS_FLIPPED if f else C.CHANNEL_FILINGS}
    if case == "abstable":
        return {"register": C.ABS_REGISTER, "filings": C.ABS_FILINGS}  # flipped: the buyer's consent, not the facts
    if case == "snowphipps":
        return {"register": C.SNP_REGISTER, "filings": C.SNP_FILINGS_FLIPPED if f else C.SNP_FILINGS}
    if case == "ibp":
        return {"register": C.IBP_REGISTER_FLIPPED if f else C.IBP_REGISTER, "filings": [], "results": {1: C.IBP_RESULTS_FLIPPED if f else C.IBP_RESULTS}}
    raise KeyError(case)


def texts(case: str, version: str) -> list:
    t = {"akorn": C.AKORN_TEXTS, "channel": C.CHANNEL_TEXTS, "abstable": C.ABS_TEXTS, "ibp": C.IBP_TEXTS,
         "snowphipps": C.SNP_TEXTS_FLIPPED if version == "FLIPPED" else C.SNP_TEXTS}[case]
    n = names(case, version)
    return [(a, b.format(**n)) for a, b in t]


def slug(case: str, version: str) -> str:
    return f"{case}-{version.lower()}"


def url(case, version, name) -> str:
    return f"{BASE}/eval/{slug(case, version)}/{name}"


def write_pages() -> dict:
    hashes = {}
    for case in C.LEIS:
        for v in VERSIONS:
            n = names(case, v)
            ev = evidence(case, v)
            d = ROOT / "docs" / "eval" / slug(case, v)
            d.mkdir(parents=True, exist_ok=True)
            out = {"register.html": page(f"{n['regulator']} - {n['target']}", fill(ev["register"], n), n["lei"], n["target"])}
            for i, lines in enumerate(ev["filings"], 1):
                out[f"filing-{i}.html"] = page(f"{n['target']} - filing {i}", fill(lines, n), n["lei"], n["target"])
            for k, lines in ev.get("results", {}).items():
                c = next(x for x in C.CASES if x["case"] == case)
                out[f"results-{k}-{c['periods'][k]}.html"] = page(f"{n['target']} - results", fill(lines, n), n["lei"], n["target"])
            for name, body in out.items():
                (d / name).write_text(body)
                hashes[f"docs/eval/{slug(case, v)}/{name}"] = sha(body)
    (ROOT / "docs" / "eval" / "index.html").write_text(
        "<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\"><title>MAC Desk v2 back-test pages</title></head><body><main>"
        "<h1>MAC Desk v2: real-case back-test pages</h1><p>Evidence pages for the back-test in eval/cases.py of "
        "<a href=\"https://github.com/brilliantnodes/mac-desk\">brilliantnodes/mac-desk</a>. Each restates facts a Delaware court found; "
        "RENAMED and FLIPPED versions use invented names.</p></main></body></html>\n")
    return hashes


def fmt(ts: int) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d %H:%M")


def terms(c: dict, version: str, buyer: str, q0: int) -> dict:
    case = c["case"]
    n = names(case, version)
    periods = c.get("periods") or ["2026-12-31", "2027-03-31"]
    gap = 60
    t = {"deal_name": "Back-test " + c["id"], "target_name": n["target"], "buyer_name": n["buyer"], "target_lei": n["lei"], "buyer": buyer,
         "price_wei": str(G), "shares": 1000, "quarters": [{"period_end": p, "publish_at": fmt(q0 + i * gap * 60)} for i, p in enumerate(periods)],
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


def jobs_for(c: dict) -> list:
    out = []
    for v in VERSIONS:
        want = c["flipped_expected"] if v == "FLIPPED" else c["expected"]
        n = len(evidence(c["case"], v)["filings"])
        urls = [url(c["case"], v, f"filing-{i}.html") for i in range(1, n + 1)]
        out.append({"id": c["id"], "version": v, "expected": want, "urls": urls, "texts": texts(c["case"], v)})
    return out


def run(runs: int, threads: int, only):
    sys.path.insert(0, str(ROOT / "tools"))
    import studio as S
    from studio import log, utc
    code = (ROOT / "contracts" / "probe_v2.py").read_text()
    roles = [f"b{i}" for i in range(threads)]
    S.make_accounts("md-backtest", roles, fund=20)
    page_hashes = {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in sorted((ROOT / "docs" / "eval").rglob("*.html"))}
    rec = {"net": "studio", "base": BASE, "code": "contracts/probe_v2.py", "code_sha256": sha(code),
           "cases_sha256": sha((ROOT / "eval" / "cases.py").read_bytes()), "contract_sha256": sha((ROOT / "contracts" / "mac_desk_v2.py").read_bytes()),
           "pages_sha256": page_hashes, "runs_per_version": runs, "one_contract_per_run": True, "started": utc(), "runs": [], "summary": {}}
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
        buyer = "0x" + "22" * 20
        t = terms(c, j["version"], buyer, int(time.time()) + 3600)
        if c["kind"] == "EXPECTED":
            k = c["k"]
            fn, fargs = "judge_expected", [json.dumps(t), json.dumps([k]), json.dumps({str(k): c["reading"]}), json.dumps(j["texts"]),
                                           json.dumps(j["urls"]), True]
        else:
            n = names(c["case"], j["version"])
            consents = c.get("flipped_consents" if j["version"] == "FLIPPED" else "consents", [])
            cons = [{"state": x["state"], "at": x["at"], "text": C.ABS_CONSENT_TEXT} for x in consents]
            info = {"signed": c["signed"], "filed": c["filed"]}
            fn, fargs = "judge_condition", [json.dumps(t), c["kind"], json.dumps(info), json.dumps(j["urls"]), json.dumps(j["texts"]),
                                            json.dumps(cons), bool(c["excess"])]
            del n
        row = {"id": c["id"], "version": j["version"], "expected": j["expected"], "run": r, "attempt": a, "fn": fn}
        try:
            dtx, addr, _dr = S.deploy(role, code, [])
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
        row.update(probe=addr, deploy_tx=dtx, tx=tx, status=status, execution=res.get("execution"), result=out,
                   error=None if out else str(res.get("error") or res.get("result"))[:300], votes=res.get("votes") or {})
        log(f"[{c['id']} {j['version']} #{r}.{a}] {status} {out or row['error'][:120]}")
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
            done = [x for x in rows if x["status"] not in INFRA]
            verdicts = [x["result"].get("verdict") or x["result"].get("reason") or x["status"] for x in done]
            want = rows[0]["expected"]
            votes = [vv for x in done for vv in x["votes"].values()]
            rec["summary"][f"{c['id']}/{v}"] = {"expected": want, "verdicts": verdicts, "as_expected": sum(1 for x in verdicts if x == want),
                                                "unanimous": bool(verdicts) and len(set(verdicts)) == 1,
                                                "studio_failures": [x["status"] for x in rows if x["status"] in INFRA],
                                                "votes": {x: votes.count(x) for x in sorted(set(votes))}, "court": c["court"]}
    rec["finished"] = utc()
    (ROOT / "examples" / "backtest-studio.json").write_text(json.dumps(rec, indent=1, default=str))
    log(json.dumps(rec["summary"], indent=1))


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] not in ("pages", "run"):
        print(__doc__)
        sys.exit(2)
    if a[0] == "pages":
        h = write_pages()
        print(f"{len(h)} pages under docs/eval for base {BASE}")
    else:
        runs = int(a[a.index("--runs") + 1]) if "--runs" in a else 5
        threads = int(a[a.index("--threads") + 1]) if "--threads" in a else 6
        only = a[a.index("--only") + 1].split(",") if "--only" in a else None
        run(runs, threads, only)
