#!/usr/bin/env python3
"""MAC Desk v2 real-case back-test, run 3: run 2's registered case files and pages (eval/cases2.py, docs/eval2/), unchanged,
on the final contract after the second independent audit (contracts/probe_v2.py rebuilt from it by tools/make_probe_v2.py).

    LIVE_KEY_DIR=... /tmp/venv-live/bin/python tools/backtest3.py run [--runs 5] [--threads 6] [--only id,...]

Writes examples/backtest-studio-run3.json, in run 2's format. The one change from tools/backtest2.py (which stays as run 2
used it): a run is tried a second time only if nothing reached the validators (SEND_FAILED: the probe's deployment or the
call could not be sent). A run whose call was sent and then stalled or crashed is recorded as not decided, never re-sent.
"""
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import backtest2 as B  # noqa: E402

C = B.C
RECORD = "backtest-studio-run3.json"


def run(runs: int, threads: int, only):
    import studio as S
    from studio import log, utc
    probe = (ROOT / "contracts" / "probe_v2.py").read_text()
    roles = [f"r3b{i}" for i in range(threads)]
    S.make_accounts("md-backtest-run3", roles, fund=20)
    page_hashes = {str(p.relative_to(ROOT)): B.sha(p.read_bytes()) for p in sorted((ROOT / "docs" / B.DIR).rglob("*.html"))}
    rec = {"net": "studio", "base": B.BASE, "code": "contracts/probe_v2.py", "code_sha256": B.sha(probe),
           "cases": "eval/cases2.py", "cases_sha256": B.sha((ROOT / "eval" / "cases2.py").read_bytes()),
           "contract_sha256": B.sha((ROOT / "contracts" / "mac_desk_v2.py").read_bytes()),
           "pages_sha256": page_hashes, "page_codes": {f"{case}/{v}": B.code(case, v) for case in C.V for v in B.VERSIONS},
           "runs_per_version": runs, "one_contract_per_run": True, "retry_rule": "only SEND_FAILED (nothing reached the validators)",
           "started": utc(), "runs": [], "summary": {}}
    todo = [(c, j, r) for c in C.CASES if not only or c["id"] in only for j in B.jobs_for(c) for r in range(runs)]

    def send_wait(role, addr, fn, fargs, seconds):
        cl, _a = S.ACCTS[role]
        fees = S._fees(cl, _a, addr, fn, fargs, 0)
        tx = cl.write_contract(address=addr, function_name=fn, args=fargs, value=0, fees=fees)
        try:
            return tx, S.result(S.wait(cl, tx, seconds=seconds))
        except RuntimeError:
            return tx, {"status": "STUDIO_STALL", "execution": None, "result": None, "votes": {}}

    def attempt(role, c, j, r, a):
        t = B.terms(c, j["version"], "0x" + "22" * 20, int(time.time()) + 3600)
        fn, fargs = B.call_for(c, j, t)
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
                   accepted=B.accepted({**res, "status": status}), execution=res.get("execution"), result=out,
                   error=None if out else str(res.get("error") or res.get("result"))[:300], votes=res.get("votes") or {})
        log(f"[run3 {c['id']} {j['version']} #{r}.{a}] {status} {row['decision']} {out or row['error'][:120]}")
        return row

    def one(i_item):
        i, (c, j, r) = i_item
        role = roles[i % threads]
        rows = [attempt(role, c, j, r, 0)]
        if rows[-1]["status"] == "SEND_FAILED" and not rows[-1].get("tx"):
            rows.append(attempt(role, c, j, r, 1))
        return rows

    with ThreadPoolExecutor(max_workers=threads) as ex:
        rec["runs"] = [x for rows in ex.map(one, list(enumerate(todo))) for x in rows]
    for c in C.CASES:
        for v in B.VERSIONS:
            rows = [x for x in rec["runs"] if x["id"] == c["id"] and x["version"] == v]
            if not rows:
                continue
            final = {}
            for x in rows:  # in attempt order: the last attempt of each run decides it
                final[x["run"]] = x
            ok = [x for x in final.values() if x.get("accepted")]
            verdicts = [x["result"].get("verdict") or x["result"].get("reason") for x in ok]
            want = rows[0]["expected"]
            votes = [vv for x in ok for vv in x["votes"].values()]
            rec["summary"][f"{c['id']}/{v}"] = {"expected": want, "accepted_verdicts": verdicts, "as_expected": sum(1 for x in verdicts if x == want),
                                                "not_decided": [f"{x['status']}/{x.get('decision')}" for x in final.values() if not x.get("accepted")],
                                                "votes": {x: votes.count(x) for x in sorted(set(votes))}, "court": c["court"]}
    rec["finished"] = utc()
    (ROOT / "examples" / RECORD).write_text(json.dumps(rec, indent=1, default=str))
    log(json.dumps(rec["summary"], indent=1))


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] != "run":
        print(__doc__)
        sys.exit(2)
    runs = int(a[a.index("--runs") + 1]) if "--runs" in a else 5
    threads = int(a[a.index("--threads") + 1]) if "--threads" in a else 6
    only = a[a.index("--only") + 1].split(",") if "--only" in a else None
    run(runs, threads, only)
