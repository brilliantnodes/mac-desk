#!/usr/bin/env python3
"""Run MAC Desk v2's six stories (tools/stories_v2.py) live on GenLayer Studio with contracts/mac_desk_v2.py: every
transaction and every validator's vote recorded, one desk (contract) and one thread per deal.

    LIVE_KEY_DIR=... /tmp/venv-live/bin/python tools/live_v2.py <name> [--stories v1,v2,...]

Writes examples/live-studio-<name>.json. Fictional companies; test GEN only. Built on tools/live.py's Deal (the same
send-and-record step, waits and settlement); the scripts below are version 2's.
"""
import json
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
NAME = sys.argv[1]
_argv = sys.argv
sys.argv = [_argv[0], NAME]
import live as L  # noqa: E402
sys.argv = _argv
import studio as S  # noqa: E402
import make_pages as mp  # noqa: E402
from stories import PERIODS, PEER, CODE, BUYER_NAME  # noqa: E402
from stories_v2 import STORIES, filing_url  # noqa: E402
from studio import log, until, utc  # noqa: E402

args = sys.argv[2:]
ORDER = (args[args.index("--stories") + 1] if "--stories" in args else "v1,v2,v3,v4,v5,v6").split(",")
L.WIN.update(bring_down=60, waiver=6)
L.REC_PATH = ROOT / "examples" / f"live-studio-{NAME}.json"
L.REC.update(name=NAME, windows=L.WIN, code="contracts/mac_desk_v2.py", version=2)
L.EXPECT.update({k: v["expect"] for k, v in STORIES.items()})
L.STORIES.update(STORIES)  # live.Deal reads titles from it
CODE_PATH = ROOT / "contracts" / "mac_desk_v2.py"
WIN = L.WIN


def terms(slug, buyer, q0, gap):
    s = STORIES[slug]
    t = {
        "deal_name": s["deal"], "target_name": s["target"], "buyer_name": BUYER_NAME, "target_lei": s["lei"], "buyer": buyer,
        "price_wei": str(L.PRICE), "shares": 1_000_000, "quarters": [{"period_end": PERIODS[k], "publish_at": L.fmt(q0 + k * gap * 60)} for k in range(2)],
        **mp.urls(slug), "peer_index_name": PEER, "peer_index_code": CODE, "metric": "EBITDA", "currency_label": "EUR m",
        "number_format": {"decimal_separator": ".", "thousands_separator": ",", "decimals": 1}, "size_bps": 4000, "quarters_required": 2,
        "unexplained_cause": s["unexplained"], "carve_outs": dict(L.CARVE), "claim_bond_wei": str(L.BOND), "appeal_bond_wei": str(L.ABOND),
        "windows": {k: v for k, v in WIN.items() if k not in ("bring_down", "waiver")},
    }
    if s["kind"] == "REPRESENTATION":
        t.update(representations=s["representations"], rep_standard=s["rep_standard"], disclosure_schedule=s["disclosure_schedule"])
        t["windows"]["bring_down"] = WIN["bring_down"]
    if s["kind"] == "COVENANT":
        t.update(covenants=s["covenants"])
        t["windows"]["waiver"] = WIN["waiver"]
    if s["kind"] == "EXPECTED":
        t.update(forward_looking=True, min_quarters_expected=1)
    return t


class Deal(L.Deal):
    def __init__(self, slug, desk):
        super().__init__(slug, desk)
        self.roles["reader"] = f"{slug}-reader"
        self.rec["title"] = STORIES[slug]["title"]

    def open(self):
        kind = STORIES[self.slug]["kind"]
        lead, gap = {"REPRESENTATION": (42, 3), "COVENANT": (30, 3), "EXPECTED": (8, 60)}[kind]
        q0 = (int(time.time()) // 60 + lead) * 60
        t = terms(self.slug, L.REC["accounts"][self.roles["buyer"]], q0, gap)
        out, r = self.step("seller", "open_deal", [json.dumps(t)])
        if not out.get("ok"):
            raise RuntimeError(f"{self.slug}: open_deal failed: {r}")
        self.i = out["deal"]
        self.rec.update({"deal": self.i, "terms": t, "opened": out})
        with L.LOCK:
            L.REC["deals"][self.slug] = self.rec
        L.save()
        return t

    def read_as(self, t, k):
        """Read quarter k until a reading is accepted or its window ends; never once the deal has ended (audit 11 Dec, L8:
        run 1 sent 31 reads that the contract refused because the deal was already terminated)."""
        until(L.parse(t["quarters"][k]["publish_at"]) + 5)
        end = L.parse(t["quarters"][k]["publish_at"]) + WIN["read"] * 60
        while time.time() < end - 30 and not getattr(self, "ended", False):
            out, r = self.step("reader", "read", [self.i, k])
            if out.get("kind") == "RESULTS":
                return out
            if "the deal is" in json.dumps(r.get("result"), default=str):
                self.ended = True
                return None
            time.sleep(20)
        return None

    def reader(self, t):
        for k in range(2):
            self.read_as(t, k)

    def ruled(self, kind_fn, fargs, value):
        c = self.step("buyer", kind_fn, fargs, value=value)[0]
        if c.get("state") != "OPEN":
            self.note(f"claim not open: {c}")
            return None
        s = STORIES[self.slug]
        self.step("seller", "answer", [self.i, s["answer"]])
        self.rule_until_done("rule", "ruling")
        d = self.get()
        cl = d["claims"][-1]
        until((cl.get("appeal_until") or cl["ruling_until"]) + 5)
        return (self.settle() or {}).get("final")

    def finish(self, final):
        if final in ("BREACH", "MAE"):
            self.step("buyer", "terminate", [self.i], expect="TERMINATED")
            self.ended = True
        else:
            d = self.get()
            until(L.parse(d["closing_from"]) + 5)
            for _ in range(20):
                out, r = self.step("keeper", "close", [self.i], expect="CLOSED")
                if out.get("state") == "CLOSED":
                    self.ended = True
                    break
                time.sleep(30)
        self.withdraw_all()

    def _run(self):
        slug, s = self.slug, STORIES[self.slug]
        t = self.open()
        out, r = self.step("buyer", "fund", [self.i], value=L.PRICE, expect="LIVE")
        if out.get("state") != "LIVE":
            self.note(f"funding not accepted ({r.get('status')})")
            return
        rd = threading.Thread(target=self.reader, args=(t,), daemon=True)
        rd.start()
        files = json.dumps([filing_url(slug, i) for i in range(1, len(s["filings"]) + 1)])
        if s["kind"] == "COVENANT":
            text, decision = s["waiver"]
            w = self.step("seller", "request_waiver", [self.i, text])[0]
            fn = "grant_waiver" if decision == "GRANTED" else "refuse_waiver"
            self.step("buyer", fn, [self.i, w.get("request", 0)], expect=decision)
            final = self.ruled("claim_condition", [self.i, "COVENANT", s["claim"], files], L.BOND)
        elif s["kind"] == "REPRESENTATION":
            closing = L.parse(self.get()["closing_from"])
            until(closing - WIN["bring_down"] * 60 + 10)
            final = self.ruled("claim_condition", [self.i, "REPRESENTATION", s["claim"], files], L.BOND)
        else:
            self.wait_for(lambda d: d["readings"].get("0", {}).get("marked") is True, "quarter 0's finality mark", seconds=1500)
            final = None
            for _ in range(6):
                out = self.step("buyer", "claim", [self.i, 0, s["claim"]], value=L.BOND)[0]
                if out.get("ok") or "NOT_FINAL" not in str(out.get("error")):
                    break
                time.sleep(30)
            if out.get("state") == "OPEN":
                self.step("seller", "answer", [self.i, s["answer"]])
                self.rule_until_done("rule", "ruling")
                cl = self.get()["claims"][-1]
                until((cl.get("appeal_until") or cl["ruling_until"]) + 5)
                final = (self.settle() or {}).get("final")
            else:
                self.note(f"expected-harm claim not open: {out}")
        self.note(f"final: {final}")
        if final in ("BREACH", "MAE"):
            self.finish(final)
            return
        rd.join(timeout=7200)
        self.finish(final)


def main():
    code = CODE_PATH.read_text()
    roles = [f"{s}-{r}" for s in ORDER for r in ("seller", "buyer", "keeper", "reader")] + ["deployer"]
    L.REC["accounts"] = S.make_accounts(f"md-{NAME}", roles, fund=40)
    L.save()
    deals = []
    for n, slug in enumerate(ORDER):
        name = f"desk{n + 1}"
        tx, addr, r = S.deploy("deployer", code, [])
        log(f"{name} deployed at {addr} ({r.get('status')})")
        L.REC["desks"][name] = {"address": addr, "tx": tx, "deals": [slug], "deploy": {k: v for k, v in r.items() if k != "votes"}}
        L.save()
        deals.append(Deal(slug, name))
    threads = []
    for d in deals:
        th = threading.Thread(target=d.run, daemon=True)
        th.start()
        threads.append(th)
        time.sleep(20)
    for th in threads:
        th.join()
    for name, desk in L.REC["desks"].items():
        desk["totals"] = S.view(desk["address"], "totals", [])
        desk["balance"] = str(S.balance(desk["address"]))
    L.REC["finished"] = utc()
    L.save()
    log(f"done: {L.REC_PATH}")


if __name__ == "__main__":
    main()
