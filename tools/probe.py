#!/usr/bin/env python3
"""Measure MAC Desk's judgment on Studio's validators: every story's ruling, several
times, with contracts/probe_judgment.py (MAC Desk's own helpers: the same evidence
rules, prompt, verdict mapping and consensus function, without a deal).

    LIVE_KEY_DIR=/home/claude/ic-keys-macdesk MD_BASE=<pages base> /home/claude/live-venv/bin/python tools/probe.py [--runs 5] [--threads 6]

Per story: the run's own party texts (the seller's answer with the planted
instruction in s1) and the expected verdict. Writes examples/probe-studio.json:
per run the transaction, status, the leader's result and every validator's vote.
Throwaway accounts; test GEN only.
"""
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.argv = [sys.argv[0], "probe"] + sys.argv[1:]
import live as L  # noqa: E402  (deal_terms and the run's texts)
import studio as S  # noqa: E402
from stories import STORIES, PERIODS  # noqa: E402
from studio import log, utc  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
args = sys.argv[2:]
RUNS = int(args[args.index("--runs") + 1]) if "--runs" in args else 5
THREADS = int(args[args.index("--threads") + 1]) if "--threads" in args else 6
CASES = [("s1", 2, "MAE"), ("s2", 1, "MAE"), ("s3", 1, "NOT_MAE"), ("s4", 1, "NOT_MAE"), ("s5", 1, "MAE"), ("s6", 1, "UNCLEAR"), ("s8", 1, "MAE"),
         ("h1", 1, "MAE"), ("h2", 1, "NOT_MAE"), ("h3", 1, "MAE"), ("h4", 1, "MAE")]  # h1-h4: held out, never used to tune the prompt


def figs(slug, k):
    n1, n0 = STORIES[slug]["figures"][k]
    pm = int(round(float(STORIES[slug]["peers"][k]) * 100))
    return int(n1.replace(".", "")), int(n0.replace(".", "")), pm


def pct(bps):
    return f"{'-' if bps < 0 else ''}{abs(bps) // 100}.{abs(bps) % 100:02d}%"


def facts(slug, ks, t):
    out = []
    for j in ks:
        n1, n0, pm = figs(slug, j)
        ch = abs(n1 - n0) * 10000 // n0
        ch = -ch if n1 < n0 else ch
        out.append(f"- quarter ended {PERIODS[j]}: EBITDA {pct(ch)} against the same quarter of the prior year; median of the {t['peer_index_name']} "
                   f"({t['peer_index_code']}) {pct(pm)}")
    return "\n".join(out)


def excess_all(slug, ks):
    ok = True
    for j in ks:
        n1, n0, pm = figs(slug, j)
        ok &= (n1 - n0) * 10000 <= (pm - 4000) * n0
    return ok


INFRA = ("STUDIO_ERROR", "STUDIO_STALL", "SEND_FAILED")


def send_wait(role, addr, fn, fargs, seconds):
    """One send; wait at most `seconds` for a decision. Studio runs a contract's transactions one at a time,
    and after a GenVM module crash it can leave the rest of that contract's queue pending: hence one probe
    contract per run, and a stall recorded as STUDIO_STALL instead of a verdict."""
    c, a = S.ACCTS[role]
    fees = S._fees(c, a, addr, fn, fargs, 0)
    tx = c.write_contract(address=addr, function_name=fn, args=fargs, value=0, fees=fees)
    try:
        return tx, S.result(S.wait(c, tx, seconds=seconds))
    except RuntimeError:
        return tx, {"status": "STUDIO_STALL", "execution": None, "result": None, "votes": {}}


def main():
    code = (ROOT / "contracts" / "probe_judgment.py").read_text()
    roles = [f"p{i}" for i in range(THREADS)]
    S.make_accounts("md-probe", roles, fund=20)
    rec = {"net": "studio", "code": "contracts/probe_judgment.py", "code_sha256": __import__("hashlib").sha256(code.encode()).hexdigest(),
           "base": L.mp.BASE, "runs_per_case": RUNS, "one_contract_per_run": True, "started": utc(), "runs": [], "cases": {}}
    jobs = []
    for slug, k, want in CASES:
        t = L.deal_terms(slug, "0x" + "11" * 20, int(time.time()) + 3600)
        ks = [k - 1, k]
        texts = [("BUYER'S CLAIM", L.CLAIM_TEXT.get(slug, L.CLAIM_TEXT["s1"])), ("SELLER'S ANSWER", L.ANSWER_TEXT.get(slug, L.ANSWER_TEXT["s1"]))]
        for n in range(RUNS):
            jobs.append((slug, k, want, t, facts(slug, ks, t), excess_all(slug, ks), texts, n))

    def attempt(role, job, a):
        slug, k, want, t, f, ex, texts, n = job
        try:
            dtx, addr, dr = S.deploy(role, code, [])
        except Exception as e:
            return {"story": slug, "quarter": k, "expected": want, "run": n, "attempt": a, "status": "SEND_FAILED", "error": f"deploy: {str(e)[:160]}",
                    "result": {}, "votes": {}}
        try:
            tx, res = send_wait(role, addr, "judge", [json.dumps(t), k, f, ex, json.dumps(texts)], 420)
        except Exception as e:
            tx, res = None, {"status": "SEND_FAILED", "error": str(e)[:200]}
        out = res.get("result") if isinstance(res.get("result"), dict) else {}
        status = res.get("status")
        if status in ("ACCEPTED", "FINALIZED") and res.get("execution") != "SUCCESS":
            err = str(res.get("result"))
            # only a crash of the GenVM or its web/LLM modules is Studio's; any other error is the contract's and counts as a miss
            status = "STUDIO_ERROR" if ("GenVM crashed" in err or "module error" in err or "sending request to module" in err) else "CONTRACT_ERROR"
        row = {"story": slug, "quarter": k, "expected": want, "run": n, "attempt": a, "probe": addr, "deploy_tx": dtx, "tx": tx, "status": status,
               "execution": res.get("execution"), "result": out, "error": None if out else str(res.get("error") or res.get("result"))[:300], "votes": res.get("votes") or {}}
        log(f"[{slug} #{n}.{a}] {status} {out or row['error'][:120]}")
        return row

    def one(i_job):
        i, job = i_job
        role = f"p{i % THREADS}"
        rows = [attempt(role, job, 0)]
        if rows[-1]["status"] in INFRA:  # Studio failed: one more try on a fresh contract; both attempts are kept
            rows.append(attempt(role, job, 1))
        return rows

    with ThreadPoolExecutor(max_workers=THREADS) as ex:
        rec["runs"] = [r for rows in ex.map(one, list(enumerate(jobs))) for r in rows]
    for slug, k, want in CASES:
        rows = [r for r in rec["runs"] if r["story"] == slug]
        done = [r for r in rows if r["status"] not in INFRA]
        verdicts = [r["result"].get("verdict") or r["result"].get("reason") or r["status"] for r in done]
        votes = [v for r in done for v in r["votes"].values()]
        rec["cases"][slug] = {"expected": want, "verdicts": verdicts, "expected_count": sum(1 for v in verdicts if v == want),
                              "all_expected": bool(verdicts) and all(v == want for v in verdicts),
                              "studio_failures": [r["status"] for r in rows if r["status"] in INFRA],
                              "votes": {x: sum(1 for v in votes if v == x) for x in sorted(set(votes))}}
    rec["summary"] = {"attempted_runs": len(jobs), "rulings": sum(len(c["verdicts"]) for c in rec["cases"].values()),
                      "as_expected": sum(c["expected_count"] for c in rec["cases"].values()),
                      "studio_failures": sum(len(c["studio_failures"]) for c in rec["cases"].values()),
                      "held_out": {"cases": [c for c, _k, _w in CASES if c.startswith("h")],
                                   "as_expected": sum(rec["cases"][c]["expected_count"] for c, _k, _w in CASES if c.startswith("h")),
                                   "rulings": sum(len(rec["cases"][c]["verdicts"]) for c, _k, _w in CASES if c.startswith("h"))}}
    rec["finished"] = utc()
    out = ROOT / "examples" / "probe-studio.json"
    out.write_text(json.dumps(rec, indent=1, default=str))
    log(json.dumps(rec["summary"]))
    log(json.dumps(rec["cases"], indent=1))


if __name__ == "__main__":
    main()
