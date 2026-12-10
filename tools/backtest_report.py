#!/usr/bin/env python3
"""Write eval/RESULTS.md from examples/backtest-studio.json (and its -check.json if present).

Only a ruling the network accepted counts. A run that timed out or never reached a decision is listed as such, never
as a verdict, even when its leader had one.

    python3 tools/backtest_report.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "eval"))
import cases as C  # noqa: E402

EXPLORER = "https://explorer-studio.genlayer.com/tx/"
TAKEN = ("ACCEPTED", "FINALIZED")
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
        out += [f"Chain check: {chk['transactions']} rulings re-read from Studio; every probe's code byte for byte contracts/probe_v2.py: "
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
                        r = {**r, "status": ch["status"], "result": ch["result"] if isinstance(ch["result"], dict) else {}, "late": ch["status"] != r["status"]}
                final[r["run"]] = r
            acc = [r for r in final.values() if r["status"] in TAKEN and r["result"].get("kind") == "RULING"]
            nd = [r for r in final.values() if r not in acc]
            want = c["flipped_expected"] if v == "FLIPPED" else c["expected"]
            ok = [r for r in acc if r["result"]["verdict"] == want]
            tot["acc"] += len(acc)
            tot["ok"] += len(ok)
            tot["nd"] += len(nd)
            links = " ".join(f"[{i + 1}]({EXPLORER}{r['tx']})" for i, r in enumerate(sorted(acc, key=lambda x: x["run"])))
            ndt = ", ".join(sorted({r["status"] for r in nd})) if nd else ""
            out.append(f"| {TITLE[c['case']]} | {WHAT[c['kind']]} | {c['court'] if v == 'REAL' else ''} | {v} | {want} | {len(acc)} {links} | "
                       f"{len(ok)} of {len(acc)} | {len(nd)} {ndt} |")
    late = sum(1 for r in rec["runs"] if chk and r["status"] not in TAKEN
               and any(x.get("tx") == r.get("tx") and x["status"] in TAKEN for x in chk["rows"]))
    votes = {}
    for x in (chk["rows"] if chk else []):
        for v in (x.get("votes") or {}).values():
            votes[v] = votes.get(v, 0) + 1
    out += ["", f"**Total: {tot['ok']} of {tot['acc']} accepted rulings as expected; {tot['nd']} runs not decided by the network "
                f"(cancelled or no majority), not counted.**" + (f" {late} rulings timed out while the run waited and were accepted by the network later; "
                f"they are counted with the outcome the chain shows." if late else ""), "",
            "Validator votes on these rulings, as the chain records them: " + ", ".join(f"{k} {v}" for k, v in sorted(votes.items())) + ".", "",
            "Code only (no validators): Hexion v. Huntsman, EBITDA about 3% below the prior year, is refused for SIZE even with the forward-looking "
            "test (tests/direct/test_v2_backtest_code.py).", "",
            "Not run: " + " ".join(C.NOT_RUN.values()), "",
            "What a match shows, and what it does not: given the facts the court relied on, v2's code and Studio's validators reach the court's answer "
            "on the condition tested. It does not show what a buyer could have proved on chain at the time, and it does not show the contract could "
            "replace a court."]
    (ROOT / "eval" / "RESULTS.md").write_text("\n".join(out) + "\n")
    print("\n".join(out[-12:]))
    print(tot)


if __name__ == "__main__":
    main()
