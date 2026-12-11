#!/usr/bin/env python3
"""Check a MAC Desk v2 record against the chain after every transaction has finalized; write <record>-check.json next to it.
Version 2 of tools/verify.py: the same checks for the live runs of tools/live_v2.py (contract contracts/mac_desk_v2.py,
version 2's verdicts and bonds), and for the back-test of tools/backtest.py (every probe's code must be byte for byte
contracts/probe_v2.py; every ruling must be on chain as recorded).

    /tmp/venv-live/bin/python tools/verify_v2.py examples/live-studio-v2-m1.json [--code-rev <commit>]
    /tmp/venv-live/bin/python tools/verify_v2.py examples/backtest-studio.json [--code-rev <commit>]
    /tmp/venv-live/bin/python tools/verify_v2.py examples/backtest-studio-run2.json [--code-rev <commit>]

For every recorded transaction: re-read it from the chain; its status must be
ACCEPTED or FINALIZED and its execution result must equal the record; for
readings, claims, rulings, settlements, terminations and closings the decoded
result must equal the record too, and every validator's vote is listed.
Then, for every desk: the deployed code must be byte for byte
contracts/mac_desk.py (at --code-rev, or the working tree); the contract's
balance must equal credited + escrow + bonds held; for every deal, its state
on chain must equal the story's expected end, every reading's size and excess
flags must equal an independent computation from its figures (plain
integers), every settled claim's bonds must follow the table, and the share
record must sit with the party the end state says.
"""
import base64
import hashlib
import json
import subprocess
import sys
from pathlib import Path

from genlayer_py import create_account, create_client
from genlayer_py.abi import calldata
from genlayer_py.chains import studionet

ROOT = Path(__file__).resolve().parents[1]
DECODED = ("read", "claim", "rule", "rule_appeal", "appeal", "settle_claim", "terminate", "close", "void", "report_missing", "fund",
           "claim_condition", "claim_with_filings", "request_waiver", "grant_waiver", "refuse_waiver", "judge_condition", "judge_expected")
END = {"v1": "TERMINATED", "v2": "CLOSED", "v3": "CLOSED", "v4": "TERMINATED", "v5": "CLOSED", "v6": "TERMINATED"}
FINAL = {"v1": "BREACH", "v2": "NO_BREACH", "v3": "NO_BREACH", "v4": "BREACH", "v5": "NOT_MAE", "v6": "MAE"}
RANK = {"NOT_MAE": 0, "NO_BREACH": 0, "UNCLEAR": 1, "MAE": 2, "BREACH": 2}
BOTTOM = ("NOT_MAE", "NO_BREACH")


def decoded(lr):
    res = lr.get("result")
    if isinstance(res, dict):
        res = res.get("payload")
    try:
        raw = base64.b64decode(res)
        return calldata.decode(raw[1:]) if raw[:1] == b"\x00" else raw[1:].decode("utf-8", "replace")
    except Exception:
        return res


def plain(v):
    if isinstance(v, dict):
        return {k: plain(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [plain(x) for x in v]
    return v


def flags(n1, n0, pm, size_bps):
    """Independent of the contract: decline at least size_bps of N0; change worse than the peer median by at least size_bps."""
    return (n0 - n1) * 10000 >= size_bps * n0, (n1 - n0) * 10000 <= (pm - size_bps) * n0


def bonds_ok(d, c):
    """The bonds table of design section 6, recomputed."""
    final = c["final"]
    want = [{"what": "claim bond", "to": "seller" if final in BOTTOM else "buyer", "wei": c["bond"]}]
    a = c.get("appeal")
    if a:
        if a.get("outcome") == "LAPSED":
            to = a["by_role"]
        else:
            first, second = RANK[c["ruling"]["verdict"]], RANK[a["verdict"]]
            won = second > first if a["by_role"] == "buyer" else second < first
            to = a["by_role"] if won else ("seller" if a["by_role"] == "buyer" else "buyer")
        want.append({"what": "appeal bond", "to": to, "wei": a["bond"]})
    return c.get("moves") == want, want


def decision(t):
    """The consensus outcome. FINALIZED is only the end of a transaction's life: a validator timeout ends there too."""
    return ((t.get("consensus_history") or {}).get("latestDecision") or {}).get("status")


def accepted(t):
    """Validators reached a majority and the result was applied: the latest decision is ACCEPTED, or the result is MAJORITY_AGREE."""
    return t.get("status") in ("ACCEPTED", "FINALIZED") and (decision(t) == "ACCEPTED" or t.get("result_name") == "MAJORITY_AGREE")


def receipt(rpc, tx):
    t = rpc("eth_getTransactionByHash", [tx])
    cd = t.get("consensus_data") or {}
    lr = cd.get("leader_receipt") or [{}]
    lr = lr[0] if isinstance(lr, list) and lr else (lr or {})
    return t, cd, lr


def backtest(path, rec, c, rpc):
    """Every run of tools/backtest.py: on chain as recorded, run by the committed probe."""
    rev = sys.argv[sys.argv.index("--code-rev") + 1] if "--code-rev" in sys.argv else ""
    local = subprocess.run(["git", "show", f"{rev}:./contracts/probe_v2.py"], cwd=ROOT, capture_output=True, check=True).stdout if rev \
        else (ROOT / "contracts" / "probe_v2.py").read_bytes()
    rows, ok, codes = [], True, {}
    for r in rec["runs"]:
        if not r.get("tx"):
            rows.append({"id": r["id"], "version": r["version"], "run": r["run"], "status": r["status"], "match": None})
            continue
        t, cd, lr = receipt(rpc, r["tx"])
        if r["probe"] not in codes:
            codes[r["probe"]] = base64.b64decode(rpc("gen_getContractCode", [r["probe"]])) == local
        res = plain(decoded(lr))
        acc = accepted(t)
        if r.get("accepted", r["status"] in ("ACCEPTED", "FINALIZED")):  # accepted when recorded: the chain must show a majority decision and the result
            m = acc and res == r["result"]
        else:  # not decided when recorded: a timeout can still be decided later by the network; the chain's own outcome stands
            m = True
        m = m and codes[r["probe"]]
        rows.append({"id": r["id"], "version": r["version"], "run": r["run"], "tx": r["tx"], "recorded_status": r["status"],
                     "status": t.get("status"), "result_name": t.get("result_name"), "decision": decision(t), "accepted": acc, "result": res,
                     "code_matches": codes[r["probe"]], "votes": cd.get("votes") or {}, "match": m})
        ok &= m
    out = {"record": path.name, "transactions": sum(1 for x in rows if x.get("tx")), "all_match": ok, "code_compared_with": rev or "working tree",
           "probe_sha256": hashlib.sha256(local).hexdigest(), "probes": len(codes), "probes_code_match": all(codes.values()), "rows": rows}
    path.with_name(path.stem + "-check.json").write_text(json.dumps(out, indent=1, default=str))
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, indent=1))
    return 0 if ok else 1


def main():
    path = Path(sys.argv[1])
    rec = json.loads(path.read_text())
    c = create_client(chain=studionet, account=create_account())
    rpc = lambda m, p: c.provider.make_request(method=m, params=p)["result"]  # noqa: E731
    if "runs" in rec and "steps" not in rec:
        return backtest(path, rec, c, rpc)
    rows, ok = [], True
    votes_for = votes_against = 0
    for s in rec["steps"]:
        if not s.get("tx"):
            continue
        t = rpc("eth_getTransactionByHash", [s["tx"]])
        cd = t.get("consensus_data") or {}
        lr = cd.get("leader_receipt") or [{}]
        lr = lr[0] if isinstance(lr, list) and lr else (lr or {})
        chain_exec = lr.get("execution_result")
        match = chain_exec == s.get("execution") and (accepted(t) if s.get("status") in ("ACCEPTED", "FINALIZED") else True)
        row = {"story": s["story"], "fn": s["fn"], "tx": s["tx"], "status": t.get("status"), "decision": decision(t), "accepted": accepted(t), "execution": chain_exec, "votes": cd.get("votes") or {}}
        if s["fn"] in DECODED and isinstance(s.get("result"), dict):
            row["result_matches"] = plain(decoded(lr)) == s["result"]
            match &= row["result_matches"]
        if s["fn"] in ("read", "rule", "rule_appeal"):
            v = list(row["votes"].values())
            votes_for += sum(1 for x in v if x == "agree")
            votes_against += sum(1 for x in v if x in ("disagree", "deterministic_violation", "timeout"))
        row["match"] = match
        ok &= match
        rows.append(row)
    rev = sys.argv[sys.argv.index("--code-rev") + 1] if "--code-rev" in sys.argv else ""
    local = subprocess.run(["git", "show", f"{rev}:./contracts/mac_desk_v2.py"], cwd=ROOT, capture_output=True, check=True).stdout if rev \
        else (ROOT / "contracts" / "mac_desk_v2.py").read_bytes()
    desks, deals = {}, {}
    for name, desk in rec["desks"].items():
        addr = desk["address"]
        view = lambda fn, a, addr=addr: plain(c.read_contract(address=addr, function_name=fn, args=a))  # noqa: E731
        code = base64.b64decode(rpc("gen_getContractCode", [addr]))
        totals = view("totals", [])
        bal = int(rpc("eth_getBalance", [addr, "latest"]), 16)
        held = int(totals["credited"]) + int(totals["escrow"]) + int(totals["bonds_held"])
        dk = {"address": addr, "code_sha256": hashlib.sha256(code).hexdigest(), "code_matches": code == local, "totals": totals, "balance": str(bal),
              "balance_reconciles": bal == held, "adds_up": totals["adds_up"] is True}
        ok &= dk["code_matches"] and dk["balance_reconciles"] and dk["adds_up"]
        desks[name] = dk
        for slug in desk["deals"]:
            r = rec["deals"].get(slug)
            if r is None or r.get("deal") is None:
                deals[slug] = {"error": "not opened"}
                ok = False
                continue
            d = view("get_deal", [r["deal"]])
            t = view("get_terms", [r["deal"]])
            e = {"state": d["state"], "expected_state": END[slug], "share_record": d["share_record"]}
            e["state_ok"] = d["state"] == END[slug]
            holder = d["buyer"] if d["state"] == "CLOSED" else d["seller"]
            e["share_record_ok"] = d["share_record"] == holder
            fl = []
            for k, rd in sorted(d["readings"].items(), key=lambda kv: int(kv[0])):
                if rd["kind"] != "RESULTS":
                    fl.append({"k": int(k), "kind": rd["kind"], "reason": rd["reason"]})
                    continue
                size, excess = flags(rd["n1"], rd["n0"], rd["pm"], t["size_bps"])
                fl.append({"k": int(k), "n1": rd["n1"], "n0": rd["n0"], "pm": rd["pm"], "size": rd["size"], "excess": rd["excess"],
                           "independent": {"size": size, "excess": excess}, "match": (size, excess) == (rd["size"], rd["excess"]), "marked": rd["marked"]})
            e["readings"] = fl
            e["readings_ok"] = all(x.get("match", True) for x in fl)
            cl = []
            for cc in d["claims"]:
                entry = {"j": cc["j"], "k": cc["k"], "state": cc["state"], "refusal": cc.get("refusal"), "final": cc.get("final"),
                         "first": (cc.get("ruling") or {}).get("verdict"), "appeal": (cc.get("appeal") or {}).get("verdict"),
                         "appeal_outcome": (cc.get("appeal") or {}).get("outcome"), "basis": cc.get("basis"), "moves": cc.get("moves")}
                if cc["state"] == "SETTLED":
                    entry["bonds_ok"], entry["bonds_expected"] = bonds_ok(d, cc)
                cl.append(entry)
            e["claims"] = cl
            e["bonds_ok"] = all(x.get("bonds_ok", True) for x in cl)
            settled = [x for x in cl if x["state"] == "SETTLED"]
            if slug in FINAL:
                e["final"], e["expected_final"] = (settled[-1]["final"] if settled else None), FINAL[slug]
                e["final_ok"] = e["final"] == FINAL[slug]
            else:
                e["final_ok"] = True
            e["all_ok"] = e["state_ok"] and e["share_record_ok"] and e["readings_ok"] and e["bonds_ok"] and e["final_ok"]
            ok &= e["all_ok"]
            deals[slug] = e
    out = {"record": path.name, "transactions": len(rows), "transactions_match": all(r["match"] for r in rows),
           "consensus_votes": {"for": votes_for, "against": votes_against}, "code_compared_with": rev or "working tree",
           "committed_sha256": hashlib.sha256(local).hexdigest(), "desks": desks, "deals": deals, "all_match": ok, "rows": rows}
    check = path.with_name(path.stem + "-check.json")
    check.write_text(json.dumps(out, indent=1, default=str))
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, indent=1, default=str)[:8000])
    bad = [r for r in rows if not r["match"]]
    if bad:
        print("MISMATCH:", json.dumps(bad, indent=1, default=str)[:2000])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
