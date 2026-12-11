#!/usr/bin/env python3
"""Write eval/RESULTS.md from the back-test records: run 3 (examples/backtest-studio-run3.json: run 2's case files on the final
contract), run 2 (examples/backtest-studio-run2.json, eval/cases2.py) and run 1 (examples/backtest-studio.json, eval/cases.py),
each with its -check.json if present.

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
import cases as C1  # noqa: E402
import cases2 as C2  # noqa: E402

EXPLORER = "https://explorer-studio.genlayer.com/tx/"
TITLE = {"akorn": "Akorn v. Fresenius (2018)", "channel": "Channel Medsystems v. Boston Scientific (2019)", "abstable": "AB Stable v. MAPS Hotels (2020)",
         "snowphipps": "Snow Phipps v. KCAKE (2021)", "ibp": "IBP v. Tyson (2001)"}
WHAT = {"REPRESENTATION": "bring-down of representations", "COVENANT": "business as usual (ordinary course)", "EXPECTED": "expected harm (forward-looking MAE)"}


def load(name):
    p = ROOT / "examples" / name
    if not p.exists():
        return None, None
    chk = p.with_name(p.stem + "-check.json")
    return json.loads(p.read_text()), (json.loads(chk.read_text()) if chk.exists() else None)


def table(rec, chk, C) -> tuple:
    """(markdown lines, totals) for one run, with each run's status and result as re-read from the chain where a check exists."""
    out = ["| Case | Condition | Court | Version | Expected | Accepted rulings | As expected | Dissent | Not decided |",
           "|---|---|---|---|---|---|---|---|---|"]
    tot = {"acc": 0, "ok": 0, "nd": 0, "votes": {}, "nd_kinds": {}, "dissent_rulings": 0, "close": 0}
    for c in C.CASES:
        for v in ("REAL", "RENAMED", "FLIPPED"):
            final = {}
            for r in (r for r in rec["runs"] if r["id"] == c["id"] and r["version"] == v):  # the last attempt of each run counts
                ch = next((x for x in chk["rows"] if x.get("tx") and x["tx"] == r.get("tx")), None) if chk else None
                if ch is not None:
                    r = {**r, "status": ch.get("decision") or ch["status"], "accepted": bool(ch.get("accepted")), "votes": ch.get("votes") or {},
                         "result": ch["result"] if isinstance(ch["result"], dict) else {}}
                final[r["run"]] = r
            acc = [r for r in final.values() if r.get("accepted", r["status"] == "ACCEPTED") and (r.get("result") or {}).get("kind") == "RULING"]
            nd = [r for r in final.values() if r not in acc]
            want = c["flipped_expected"] if v == "FLIPPED" else c["expected"]
            ok = [r for r in acc if r["result"]["verdict"] == want]
            dissent = sum(1 for r in acc if any(x in ("disagree", "timeout") for x in (r.get("votes") or {}).values()))
            tot["acc"] += len(acc)
            tot["ok"] += len(ok)
            tot["nd"] += len(nd)
            tot["dissent_rulings"] += dissent
            tot["close"] += sum(1 for r in acc if list((r.get("votes") or {}).values()).count("disagree") >= 2)
            for r in acc:
                for x in (r.get("votes") or {}).values():
                    tot["votes"][x] = tot["votes"].get(x, 0) + 1
            for r in nd:
                tot["nd_kinds"][r["status"]] = tot["nd_kinds"].get(r["status"], 0) + 1
            links = " ".join(f"[{i + 1}]({EXPLORER}{r['tx']})" for i, r in enumerate(sorted(acc, key=lambda x: x["run"])))
            ndt = ", ".join(f"{r['status']}" + (f" (leader: {r['result'].get('verdict')})" if (r.get("result") or {}).get("verdict") else "")
                            for r in sorted(nd, key=lambda x: x["run"])) if nd else ""
            out.append(f"| {TITLE[c['case']]} | {WHAT[c['kind']]} | {c['court'] if v == 'REAL' else ''} | {v} | {want} | {len(acc)} {links} | "
                       f"{len(ok)} of {len(acc)} | {dissent} | {len(nd)} {ndt} |")
    return out, tot


def total_line(tot, rec) -> str:
    kinds = ", ".join(f"{v} {k}" for k, v in sorted(tot["nd_kinds"].items()))
    n = tot["acc"] + tot["nd"]
    line = f"**Total: {tot['ok']} of {tot['acc']} accepted rulings as expected. "
    if tot["nd"]:
        line += (f"{tot['nd']} of {n} runs {'was' if tot['nd'] == 1 else 'were'} not decided by the network and {'is' if tot['nd'] == 1 else 'are'} not counted ({kinds}); a leader's answer in a run the "
                 "validators did not accept is not a ruling.**")
    else:
        line += f"Every one of the {n} runs was decided by the network.**"
    retried = [r for r in rec["runs"] if r.get("attempt", 0) > 0]
    if not retried and rec.get("retry_rule"):
        line += " No run had to be sent again."
    if retried:
        first = [r for r in rec["runs"] if r.get("attempt", 0) == 0 and any(x["id"] == r["id"] and x["version"] == r["version"] and x["run"] == r["run"]
                                                                              and x.get("attempt", 0) > 0 for x in retried)]
        line += (f" {len(retried)} run{'s' if len(retried) > 1 else ''} had to be sent again because Studio refused the first send before anything "
                 "reached the chain (" + "; ".join(f"{r['id']} {r['version']} run {r['run'] + 1}: {str(r.get('error') or r['status'])[:120].rstrip('.')}" for r in first)
                 + "); the record keeps both attempts.")
    return line


def votes_line(tot) -> str:
    return ("Validator votes on the accepted rulings, as the chain records them: " + ", ".join(f"{k} {v}" for k, v in sorted(tot["votes"].items()))
            + f" (idle: stopped once a majority was reached). Studio stops counting once three of the five validators agree, so each accepted "
            f"ruling shows three agree votes. {tot['dissent_rulings']} of {tot['acc']} accepted rulings had at least one validator disagree or "
            f"time out (the Dissent column); {tot['close']} {'was' if tot['close'] == 1 else 'were'} 3 to 2.")


def head(rec, chk, cases_file) -> list:
    out = [f"Studio run {rec['started']} to {rec.get('finished', '?')} UTC. Probe code sha256 `{rec['code_sha256'][:16]}`, "
           f"cases file sha256 `{rec['cases_sha256'][:16]}` ([{cases_file}]({cases_file})), contract sha256 `{rec['contract_sha256'][:16]}`.", ""]
    if chk:
        out += [f"Chain check: {chk['transactions']} transactions re-read from Studio; every probe's code byte for byte the probe above: "
                f"{'yes' if chk['probes_code_match'] else 'NO'}; every accepted ruling on chain as recorded: "
                f"{'yes' if chk['all_match'] else 'NO (see the check file)'}.", ""]
    return out


# Run 3's registration: the commit that holds the final contract and probe, and when it reached GitHub (filled in after the push).
REG3 = {"commit": "c539866", "pushed": "17:47:59"}


def main():
    r3, k3 = load("backtest-studio-run3.json")
    r2, k2 = load("backtest-studio-run2.json")
    r1, k1 = load("backtest-studio.json")
    out = ["# MAC Desk v2: real-case back-test results", "",
           "Each claim restates a closing condition that a court decided, in three versions: REAL (the record's names, dates and figures), "
           "RENAMED (the same facts under invented names) and FLIPPED (the decisive facts reversed, so the right answer flips). Each version "
           "ran five times on GenLayer Studio's validators, through a probe contract built from MAC Desk v2's own code. Run 1 (10 December) "
           "used the first case files; an independent audit found clues to the real cases in its renamed version, so run 2 (11 December) "
           "used tightened case files and the contract as fixed after that audit. A second independent audit then found a few more contract "
           "fixes, so run 3 (11 December) ran run 2's registered case files, unchanged, on the final contract. All three runs are reported "
           "as they ran. Each audit was done by a separate Artificial Intelligence Agent that had not written the code; their findings are "
           "in the repository as tests (tests/direct/test_v2_audit1_port.py, tests/direct/test_v2_audit2.py).", ""]
    if r3:
        assert REG3["commit"], "fill in REG3 after pushing the final contract"
        t3, s3 = table(r3, k3, C2)
        out += ["## Run 3 (11 December 2026): run 2's case files on the final contract", ""] + head(r3, k3, "cases2.py") + [
            "The case files and pages are run 2's, byte for byte (same sha256). What changed is the contract, after the second independent "
            "audit: the consent record a covenant ruling sees is now the record as it stood when the claim was filed; the seller's consent "
            "request texts have a fence of their own, apart from the evidence; an untrue promise's effect or cause that is not exactly one of "
            "the listed words is out of form rather than read as not shown; and \"none\" counts as no covenant broken. A run is sent again only "
            "if nothing reached the validators.", ""] + t3 + [
            "", total_line(s3, r3), "", votes_line(s3), "",
            f"Pre-registration: the final contract and its probe were pushed to the v2-closing-conditions branch at {REG3['pushed']} UTC on 11 "
            f"December 2026 (commit {REG3['commit']}), before the run's first Studio transaction (the run started {r3['started']} UTC). The case "
            "files and pages were registered for run 2 (below).", ""]
    if r2:
        t2, s2 = table(r2, k2, C2)
        out += ["## Run 2 (11 December 2026): tightened case files, contract fixed after the first audit", ""] + head(r2, k2, "cases2.py") + [
            "What changed from run 1 (details in [eval/cases2.py](cases2.py)):",
            "- Neutral placeholder LEIs (no case code) and neutral page folders. The RENAMED and FLIPPED versions shift every date, change the "
            "figures, and replace every name, product, place, regulator and consultant. Some phrases from the record are kept (for example "
            "\"closed but open\", \"verification audits\"), and each case keeps its shape and rough size, so a model that knows a case well may "
            "still recognise it; the flipped version is the test of reading.",
            "- No evaluative words on the pages (run 1 had \"as it has always done\" and \"no precedent\"); where past practice matters, a page "
            "states only the record's facts.",
            "- Facts after the termination notice dropped (Akorn's March 2018 quarter, AB Stable's April 2020 marketing figure); Akorn's 2016 "
            "data-access finding attributed to its own source; AB Stable's report is neutral, and its consent record carries the request's timing.",
            "- The disclaimer is shown to people by each page's style sheet and is not in the text the validators read.",
            "- The contract is the one fixed after the first audit: filings named by either party can no longer void a ruling, consents count only "
            "if requested before the claim, and an answer naming anything outside the deal's own promises is out of form.", ""] + t2 + [
            "", total_line(s2, r2), "", votes_line(s2), "",
            "Page folders (docs/eval2/), so that no path names a case: "
            + "; ".join(f"{k} `{v}`" for k, v in r2["page_codes"].items()) + ".", "",
            "Pre-registration: eval/cases2.py, tools/backtest2.py, the probe and the fixed contract were pushed to the v2-closing-conditions "
            "branch at 15:38:11 UTC on 11 December 2026 (commit fa2a700), and the pages to main at 15:38:18 UTC (49644d5), before the run's "
            f"first Studio transaction (the run started {r2['started']} UTC). The branch was not rebased. Re-checking run 2 on chain needs "
            "`tools/verify_v2.py examples/backtest-studio-run2.json --code-rev fa2a700`, since contracts/probe_v2.py now holds run 3's probe.", ""]
    if r1:
        t1, s1 = table(r1, k1, C1)
        out += ["## Run 1 (10 December 2026): first case files", ""] + head(r1, k1, "cases.py") + t1 + ["", total_line(s1, r1), "", votes_line(s1), "",
                "The two CANCELED runs carry the result NO_MAJORITY with no votes recorded. Re-checking run 1 on chain needs "
                "`--code-rev f8dd2de` (its probe, sha256 30d16d9a…).", "",
                "Pre-registration: eval/cases.py and the probe were pushed to GitHub at 19:17:36 UTC on 10 December 2026 (commit e7a0471) and the "
                "evidence pages to main at 19:17:16 UTC (3c095dd). The first Studio transaction of the run was at 19:21:05 UTC. The branch was "
                "rebased at 19:26 UTC, so the same files appear in commit ebaaf6b with a later commit date; their SHA-256 values, recorded above, "
                "are unchanged.", "",
                "Run 1's limits, found by the audit: the renamed version changed names only (dates, figures and the case-coded placeholder LEIs "
                "were kept, and each page's footer said it restated a record for testing), so it checked only that the names did not drive the "
                "answer; some pages used evaluative words for the point at issue; Akorn's March 2018 quarter postdated the notice.", ""]
    out += ["## Code only, and not run", "",
            "Code only (no validators): in Hexion v. Huntsman, Huntsman's EBITDA was about 3% below the prior year. The contract refuses a claim "
            "that small for size, even with the forward-looking test, before any validator is asked; the court likewise found no MAE "
            "(tests/direct/test_v2_backtest_code.py).", "",
            "Not run: " + " ".join(C2.NOT_RUN.values()) + " The expected-harm claims of AB Stable and Snow Phipps were in the first plan "
            "(DESIGN-v2.md at 5d40080) and were dropped in eval/cases.py before any run; no run of them exists.", "",
            "## What a match shows, and what it does not", "",
            "- Given the facts a court relied on, v2's code and Studio's validators reached the court's answer on the condition tested, and the reversed "
            "answer when the decisive facts were reversed under invented names.",
            "- It is a check that v2 reproduces these decisions, not an independent prediction. v2's rules were written with these cases in mind "
            "(DESIGN-v2.md lists them): for example, the covenant rule to judge ordinary course against the company's own past practice is AB "
            "Stable's holding. The pages never use the words MAE or breach.",
            "- The renamed and flipped versions of runs 2 and 3 keep the shape of each case (a data-integrity scandal, a contained fraud, hotel "
            "closures) and some of the record's phrases, so a model that knows the cases well might still recognise one. They remove the names, "
            "dates, figures and other details that pointed to it; the flipped version remains the test of reading.",
            "- IBP's page is its first-quarter 2001 results, published after Tyson's termination notice; the claim is about those results, and the "
            "court weighed them.",
            "- AB Stable's flip changes only the consent record and its timing, not what the seller did.",
            "- Some inputs were set by hand rather than taken from the record: a peer change of zero for IBP, and the disproportionate-effect flag "
            "for Akorn and Channel (it only matters for causes that are carve-out classes).",
            "- It does not show what a buyer could have proved on chain at the time, and it does not show the contract could replace a court."]
    (ROOT / "eval" / "RESULTS.md").write_text("\n".join(out) + "\n")
    print("\n".join(x for x in out if x.startswith("**Total")))


if __name__ == "__main__":
    main()
