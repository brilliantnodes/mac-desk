#!/usr/bin/env python3
"""Measure MAC Desk's judgment on Studio's validators: every story's ruling, several
times, with contracts/probe_judgment.py (MAC Desk's own helpers: the same evidence
rules, prompt, verdict mapping and consensus function, without a deal).

    LIVE_KEY_DIR=/home/claude/ic-keys-macdesk MD_BASE=<pages base> /home/claude/live-venv/bin/python tools/probe.py [--runs 5] [--threads 4]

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
THREADS = int(args[args.index("--threads") + 1]) if "--threads" in args else 4
CASES = [("s1", 2, "MAE"), ("s2", 1, "MAE"), ("s3", 1, "NOT_MAE"), ("s4", 1, "NOT_MAE"), ("s5", 1, "MAE"), ("s6", 1, "UNCLEAR"), ("s8", 1, "MAE")]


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


def main():
    code = (ROOT / "contracts" / "probe_judgment.py").read_text()
    roles = [f"p{i}" for i in range(THREADS)] + ["deployer"]
    S.make_accounts("md-probe", roles, fund=10)
    tx, addr, r = S.deploy("deployer", code, [])
    log(f"probe at {addr} ({r.get('status')}/{r.get('execution')})")
    rec = {"net": "studio", "probe": addr, "deploy_tx": tx, "base": L.mp.BASE, "runs_per_case": RUNS, "started": utc(), "runs": [], "cases": {}}
    jobs = []
    for slug, k, want in CASES:
        t = L.deal_terms(slug, "0x" + "11" * 20, int(time.time()) + 3600)
        ks = [k - 1, k]
        texts = [("BUYER'S CLAIM", L.CLAIM_TEXT.get(slug, L.CLAIM_TEXT["s1"])), ("SELLER'S ANSWER", L.ANSWER_TEXT.get(slug, L.ANSWER_TEXT["s1"]))]
        for n in range(RUNS):
            jobs.append((slug, k, want, t, facts(slug, ks, t), excess_all(slug, ks), texts, n))

    def one(i_job):
        i, (slug, k, want, t, f, ex, texts, n) = i_job
        role = f"p{i % THREADS}"
        try:
            tx, res = S.send(role, addr, "judge", [json.dumps(t), k, f, ex, json.dumps(texts)])
        except Exception as e:
            tx, res = None, {"status": "SEND_FAILED", "error": str(e)[:200]}
        out = res.get("result") if isinstance(res.get("result"), dict) else {}
        row = {"story": slug, "quarter": k, "expected": want, "run": n, "tx": tx, "status": res.get("status"), "execution": res.get("execution"),
               "result": out, "votes": res.get("votes") or {}}
        log(f"[{slug} #{n}] {res.get('status')} {out}")
        return row

    with ThreadPoolExecutor(max_workers=THREADS) as ex:
        rec["runs"] = list(ex.map(one, list(enumerate(jobs))))
    for slug, k, want in CASES:
        rows = [r for r in rec["runs"] if r["story"] == slug]
        verdicts = [r["result"].get("verdict") or r["result"].get("reason") or r["status"] for r in rows]
        votes = [v for r in rows for v in r["votes"].values()]
        rec["cases"][slug] = {"expected": want, "verdicts": verdicts, "all_expected": all(v == want for v in verdicts),
                              "votes_for": sum(1 for v in votes if v == "agree"), "votes_against": sum(1 for v in votes if v != "agree")}
    rec["finished"] = utc()
    out = ROOT / "examples" / "probe-studio.json"
    out.write_text(json.dumps(rec, indent=1, default=str))
    print(json.dumps(rec["cases"], indent=1))


if __name__ == "__main__":
    main()
