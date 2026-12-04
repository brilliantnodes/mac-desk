#!/usr/bin/env python3
"""Send one step by hand on a recorded run, or record one already sent by hand, and add it to the
run's record marked "by_hand", in the same shape as tools/live.py's steps (so tools/verify.py checks it
against the chain like any other).

    LIVE_KEY_DIR=... python tools/hand_step.py <record.json> <story> <role> <fn> [json args] [--value wei] [--tx 0x...] [--why "..."]

With --tx the transaction is not sent again: it is read from the chain and recorded.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import studio as S  # noqa: E402
from studio import utc  # noqa: E402

args = sys.argv[1:]


def opt(name, default=None):
    if name in args:
        i = args.index(name)
        v = args[i + 1]
        del args[i:i + 2]
        return v
    return default


value = int(opt("--value", "0"))
tx_given = opt("--tx")
why = opt("--why", "")
at = opt("--at")
rec_path, story, role, fn = args[:4]
fargs = json.loads(args[4]) if len(args) > 4 else []
rec = json.loads(Path(rec_path).read_text())
d = rec["deals"][story]
desk = rec["desks"][d["desk"]]["address"]
name = f"{story}-{role}"
stem = f"md-{rec['name']}"
S.load_account(stem, name)
if tx_given:
    c, _a = S.ACCTS[name]
    tx, r = tx_given, S.result(S.wait(c, tx_given))
else:
    tx, r = S.send(name, desk, fn, fargs, value)
entry = {"story": story, "deal": d["deal"], "desk": d["desk"], "at": at or utc(), "from": rec["accounts"][name], "role": role, "fn": fn,
         "args": fargs, "value": str(value), "tx": tx, **{k: v for k, v in r.items() if k != "votes"}, "by_hand": True, "why": why}
if r.get("votes"):
    entry["votes"] = r["votes"]
rec["steps"].append(entry)
rec["deals"][story].setdefault("events", []).append({"at": utc(), "note": f"by hand: {fn} ({why})"})
rec["deals"][story]["final_deal"] = S.view(desk, "get_deal", [d["deal"]])
for nm, dk in rec["desks"].items():
    dk["totals"] = S.view(dk["address"], "totals", [])
    dk["balance"] = str(S.balance(dk["address"]))
Path(rec_path).write_text(json.dumps(rec, indent=1, default=str))
print(tx, r.get("status"), json.dumps(r.get("result"), default=str)[:300])
