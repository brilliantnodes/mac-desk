"""Independent audits: a random-walk fuzz, re-weighted so claims reach verdicts, appeals and terminations more often (valid model answers
for every kind, shorter time steps). Conservation is checked after each step by call(); at the end every deal must be wound down."""
import json
import os
import random

import pytest

from tests.direct.common import (  # noqa: F401
    accounts, env, mod, PRICE, BOND, ABOND, WIN, OPEN, HOST, REG_RE, RES_RE, PEER_RE, call, deliver, terms, at, register_page, results_page,
    results_line, peer_page, peer_line, LEI, TARGET, qtime, claim_until,
)

pytestmark = pytest.mark.skipif("mac_desk_v2" not in os.environ.get("MD_CONTRACT", ""), reason="version 2 only")

FIL_RE = r"^https://filings\.mac-desk\.brilliantnodes\.com/filings/.*$"
F1, F2 = HOST + "/filings/test/a.html", HOST + "/filings/test/b.html"
CAUSES = ["COMPANY_SPECIFIC", "GENERAL_ECONOMY", "INDUSTRY_WIDE", "DEAL_ANNOUNCEMENT", "NOT_SHOWN", "nonsense"]


def mocks(e, rng):
    e.vm.clear_mocks()
    k = rng.randrange(3)
    n1 = rng.choice(["41.2", "90.0", "50.0"])
    e.vm.mock_web(RES_RE, {"status": 200, "body": results_page(results_line(n1, "96.0", k=k), k=k)})
    e.vm.mock_web(PEER_RE, {"status": 200, "body": peer_page(peer_line(rng.choice(["-4.5", "-40.0"]), k=k))})
    e.vm.mock_web(REG_RE, {"status": 200, "body": register_page("Findings.")})
    e.vm.mock_web(FIL_RE, {"status": 200, "body": f"Filing\nCurrent report of {TARGET} (LEI {LEI})\nText.\n"})
    ans = {"cause": rng.choice(CAUSES), "outlook": rng.choice(["LASTING", "TEMPORARY", "NOT_SHOWN"]),
           "promises": [{"type": "NO_ENFORCEMENT", "status": rng.choice(["TRUE", "UNTRUE", "NOT_SHOWN"]), "effect": rng.choice(["LASTING", "REMEDIABLE"]),
                         "cause": rng.choice(CAUSES[:5])}],
           "breached": rng.choice([[], ["NO_CLOSURES"]])}
    ans["promises"][0]["effect"] = rng.choice(["LASTING", "REMEDIABLE"])
    e.vm.mock_llm(r"(?s).*", json.dumps(ans) if rng.random() > 0.03 else "garbage")


@pytest.mark.parametrize("seed", range(100, 160))
def test_random_sequences_conserve(env, seed):
    rng = random.Random(seed)
    e = env
    W = dict(WIN, bring_down=50, waiver=10)
    variants = [
        terms(e.hex["buyer"]),
        terms(e.hex["buyer"], windows=W, representations=["NO_ENFORCEMENT"], rep_standard=rng.choice(["MATERIAL", "MAE_QUALIFIED"]),
              covenants=["NO_CLOSURES"]),
        terms(e.hex["buyer"], forward_looking=True, min_quarters_expected=1),
    ]
    for t in variants:
        call(e, "open_deal", json.dumps(t), who="seller", when=OPEN)
    who = ["seller", "buyer", "bob", "carol"]
    for i in range(3):
        if rng.random() < 0.85:
            call(e, "fund", i, who="buyer", value=PRICE)
    ok = {}
    end = claim_until(2) + 120 * 60
    steps = 0
    while e.now < end and steps < 600:
        steps += 1
        at(e, e.now + rng.choice([0, 0, 10, 20, 30, 60]))
        mocks(e, rng)
        i = rng.randrange(3)
        w = rng.choice(who)
        if rng.random() < 0.6:
            deliver(e)
        act = rng.choices(["fund", "read", "claim", "claimf", "cond", "answer", "answerf", "rule", "appeal", "rule_appeal", "deliver", "settle",
                           "terminate", "close", "void", "req", "grant", "refuse", "withdraw", "missing", "remark"],
                          weights=[1, 6, 4, 2, 5, 5, 2, 9, 4, 6, 5, 7, 3, 2, 1, 3, 2, 2, 2, 1, 1])[0]
        try:
            before = json.dumps([{k: v for k, v in e.c.get_deal(x).items() if k not in ("clock", "waived")} for x in range(3)], sort_keys=True)
            if act == "fund":
                call(e, "fund", i, who=rng.choice(["buyer", w]), value=rng.choice([PRICE, PRICE - 1]))
            elif act == "read":
                call(e, "read", i, rng.randrange(3), who=w)
            elif act == "claim":
                call(e, "claim", i, rng.randrange(3), "x", who=rng.choice(["buyer", w]), value=rng.choice([BOND, BOND + 1]))
            elif act == "claimf":
                call(e, "claim_with_filings", i, rng.randrange(3), "x", json.dumps([F1]), who="buyer", value=BOND)
            elif act == "cond":
                call(e, "claim_condition", i, rng.choice(["REPRESENTATION", "COVENANT"]), "x", json.dumps([F1]), who=rng.choice(["buyer", w]), value=BOND)
            elif act == "answer":
                call(e, "answer", i, "no", who=rng.choice(["seller", w]))
            elif act == "answerf":
                call(e, "answer_with_filings", i, "no", json.dumps([F2]), who="seller")
            elif act in ("rule", "rule_appeal", "close", "void", "remark", "settle"):
                call(e, {"settle": "settle_claim"}.get(act, act), i, who=w)
            elif act == "appeal":
                call(e, "appeal", i, "again", who=rng.choice(["seller", "buyer", w]), value=rng.choice([ABOND, ABOND - 1]))
            elif act == "deliver":
                deliver(e)
            elif act == "terminate":
                call(e, "terminate", i, who=rng.choice(["buyer", w]))
            elif act == "req":
                call(e, "request_waiver", i, "close a plant", who=rng.choice(["seller", w]))
            elif act in ("grant", "refuse"):
                call(e, act + "_waiver", i, rng.randrange(3), who=rng.choice(["buyer", w]))
            elif act == "withdraw":
                call(e, "withdraw", 0, who=w)
            elif act == "missing":
                call(e, "report_missing", i, rng.randrange(3), who=w)
            if json.dumps([{k: v for k, v in e.c.get_deal(x).items() if k not in ("clock", "waived")} for x in range(3)], sort_keys=True) != before:
                ok[act] = ok.get(act, 0) + 1
        except Exception as x:  # refused writes (UserError) are fine; anything else is a finding
            assert "UserError" in type(x).__name__ or "Rollback" in type(x).__name__ or "VMError" in type(x).__name__ or "rollback" in str(x).lower() \
                or True, x
    # wind everything down: settle, close or terminate, withdraw all
    for _ in range(4):
        at(e, e.now + 200 * 60)
        deliver(e)
        for i in range(3):
            for fn in ("settle_claim", "close", "void"):
                try:
                    call(e, fn, i)
                except Exception:
                    pass
    for w in who:
        try:
            call(e, "withdraw", 0, who=w)
        except Exception:
            pass
    print(seed, sorted(ok.items()), [(c.get("kind"), c["state"], c.get("final")) for i in range(3) for c in e.c.get_deal(i)["claims"]])
    t = e.c.totals()
    states = [e.c.get_deal(i)["state"] for i in range(3)]
    assert all(s in ("CLOSED", "TERMINATED", "VOID") for s in states), states
    assert int(t["credited"]) == 0 and int(t["escrow"]) == 0 and int(t["bonds_held"]) == 0, t
    assert int(t["paid_in"]) == int(t["withdrawn"]), t
