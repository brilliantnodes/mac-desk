#!/usr/bin/env python3
"""Write eval/RESULTS.md from examples/backtest-studio.json (and its -check.json if present).

Only a ruling the network accepted counts: the chain's latest consensus decision is ACCEPTED (result MAJORITY_AGREE).
FINALIZED alone is not enough, since a validator timeout ends there too. A run that timed out or never reached a decision
is listed as such, never as a verdict, even when its leader had one.

    python3 tools/backtest_report.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "eval"))
import cases as C  # noqa: E402

EXPLORER = "https://explorer-studio.genlayer.com/tx/"
TAKEN = ("ACCEPTED", "FINALIZED")  # recorded statuses that claimed acceptance
TITLE = {"akorn": "Akorn v. Fresenius (2018)", "channel": "Channel Medsystems v. Boston Scientific (2019)", "abstable": "AB Stable v. MAPS Hotels (2020)",
         "snowphipps": "Snow Phipps v. KCAKE (2021)", "ibp": "IBP v. Tyson (2001)"}
WHAT = {"REPRESENTATION": "bring-down of representations", "COVENANT": "business as usual (ordinary course)", "EXPECTED": "expected harm (forward-looking MAE)"}


def main():
    rec = json.loads((ROOT / "examples" / "backtest-studio.json").read_text())
    chk_path = ROOT / "examples" / "backtest-studio-check.json"
    chk = json.loads(chk_path.read_text()) if chk_path.exists() else None
    out = ["# MAC Desk v2: real-case back-test results", "",
           f"Studio run {rec['started']} to {rec.get('finished', '?')} UTC. Probe code sha256 `{rec['code_sha256'][:16]}`, "
           f"cases file sha256 `{rec['cases_sha256'][:16]}`, contract sha256 `{rec['contract_sha256'][:16]}`. "
           "Method, sources and limits: [eval/cases.py](cases.py) and DESIGN-v2.md section 6.", ""]
    if chk:
        out += [f"Chain check: {chk['transactions']} transactions re-read from Studio; every probe's code byte for byte contracts/probe_v2.py: "
                f"{'yes' if chk['probes_code_match'] else 'NO'}; every ruling on chain as recorded: {'yes' if chk['all_match'] else 'NO (see the check file)'}.", ""]
    out += ["| Case | Condition | Court | Version | Expected | Accepted rulings | As expected | Not decided |", "|---|---|---|---|---|---|---|---|"]
    tot = {"acc": 0, "ok": 0, "nd": 0}
    for c in C.CASES:
        for v in ("REAL", "RENAMED", "FLIPPED"):
            rows = [r for r in rec["runs"] if r["id"] == c["id"] and r["version"] == v]
            final = {}
            for r in rows:  # the last attempt of each run counts, with its status and result as re-read from the chain
                if chk:
                    ch = next((x for x in chk["rows"] if x.get("tx") and x["tx"] == r.get("tx")), None)
                    if ch is not None:
                        r = {**r, "status": ch.get("decision") or ch["status"], "accepted": bool(ch.get("accepted")),
                             "result": ch["result"] if isinstance(ch["result"], dict) else {}}
                final[r["run"]] = r
            acc = [r for r in final.values() if r.get("accepted", r["status"] == "ACCEPTED") and r["result"].get("kind") == "RULING"]
            nd = [r for r in final.values() if r not in acc]
            want = c["flipped_expected"] if v == "FLIPPED" else c["expected"]
            ok = [r for r in acc if r["result"]["verdict"] == want]
            tot["acc"] += len(acc)
            tot["ok"] += len(ok)
            tot["nd"] += len(nd)
            links = " ".join(f"[{i + 1}]({EXPLORER}{r['tx']})" for i, r in enumerate(sorted(acc, key=lambda x: x["run"])))
            ndt = ", ".join(f"{r['status']}" + (f" (leader: {r['result'].get('verdict')})" if r["result"].get("verdict") else "")
                            for r in sorted(nd, key=lambda x: x["run"])) if nd else ""
            out.append(f"| {TITLE[c['case']]} | {WHAT[c['kind']]} | {c['court'] if v == 'REAL' else ''} | {v} | {want} | {len(acc)} {links} | "
                       f"{len(ok)} of {len(acc)} | {len(nd)} {ndt} |")
    late = sum(1 for r in rec["runs"] if chk and r["status"] not in TAKEN
               and any(x.get("tx") == r.get("tx") and x.get("accepted") for x in chk["rows"]))
    votes = {}
    for x in (chk["rows"] if chk else []):
        if not x.get("accepted"):
            continue
        for v in (x.get("votes") or {}).values():
            votes[v] = votes.get(v, 0) + 1
    nd_kinds = {}
    for x in (chk["rows"] if chk else []):
        if not x.get("accepted"):
            k = x.get("decision") or x.get("status")
            nd_kinds[k] = nd_kinds.get(k, 0) + 1
    out += ["", f"**Total: {tot['ok']} of {tot['acc']} accepted rulings as expected. {tot['nd']} of {tot['acc'] + tot['nd']} runs were not decided by the "
                f"network and are not counted (" + ", ".join(f"{v} {k}" for k, v in sorted(nd_kinds.items())) + "); a leader's answer in a run the "
                f"validators did not accept is not a ruling.**" + (f" {late} rulings timed out while the run waited and were accepted by the network "
                f"later; they are counted with the outcome the chain shows." if late else ""), "",
            "Validator votes on the accepted rulings, as the chain records them: " + ", ".join(f"{k} {v}" for k, v in sorted(votes.items()))
            + " (idle: stopped once a majority was reached).", "",
            "Code only (no validators): in Hexion v. Huntsman, Huntsman's EBITDA was about 3% below the prior year. The contract refuses a claim "
            "that small for size, even with the forward-looking test, before any validator is asked; the court likewise found no MAE "
            "(tests/direct/test_v2_backtest_code.py).", "",
            "Not run: " + " ".join(C.NOT_RUN.values()) + " The expected-harm claims of AB Stable and Snow Phipps were in the first plan "
            "(DESIGN-v2.md at 5d40080) and were dropped in eval/cases.py for the same reason, before any run; no run of them exists.", "",
            "## What a match shows, and what it does not", "",
            "- Given the facts a court relied on, v2's code and Studio's validators reached the court's answer on the condition tested, and the reversed "
            "answer when the decisive facts were reversed under invented names.",
            "- It is a check that v2 reproduces these decisions, not an independent prediction. v2's rules were written with these cases in mind "
            "(DESIGN-v2.md lists them), and some pages restate the court's findings on the question itself, for example that a cost cut matched the "
            "company's past practice. The pages never use the words MAE or breach.",
            "- The renamed version changes names only. Dates, figures and other details were kept, and the placeholder LEIs carry a case code, so a "
            "model that knows a case could still recognise it. It checks only that the names do not drive the answer; the flipped version is the "
            "test of reading.",
            "- Most pages stop at the buyer's termination notice. Akorn's March 2018 quarter and IBP's first-quarter 2001 results were published after "
            "it; they are kept because the court weighed them.",
            "- Some inputs were set by hand rather than taken from the record: a peer change of zero for IBP, and the disproportionate-effect flag "
            "for Akorn and Channel (eval/cases.py).",
            "- It does not show what a buyer could have proved on chain at the time, and it does not show the contract could replace a court.", "",
            "## Pre-registration", "",
            "eval/cases.py and the probe were pushed to GitHub at 19:17:36 UTC on 10 December 2026 (commit e7a0471) and the evidence pages to main at "
            "19:17:16 UTC (3c095dd). The first Studio transaction of the run was at 19:21:05 UTC. The branch was rebased at 19:26 UTC, so the same "
            "files appear in commit ebaaf6b with a later commit date; their SHA-256 values, recorded above, are unchanged."]
    (ROOT / "eval" / "RESULTS.md").write_text("\n".join(out) + "\n")
    print("\n".join(out[-12:]))
    print(tot)


if __name__ == "__main__":
    main()
