"""Shared fixtures and builders for MAC Desk's direct-mode tests.

Everything here is fictional: the target Calder Generics plc, the buyer
Northgate Pharma AG, the Medicines Inspectorate's filing system and register,
the Generic Medicines Peer Index. Only test GEN moves.

Every helper that changes state checks the invariant right after its step
(balanced()): paid_in - withdrawn = credited + escrow + bonds held, and the
credited total equals the sum of every account's credit.
"""

import json
import os
import sys
from datetime import datetime, timezone

import pytest

from tests.direct.conftest import to_hex

CONTRACT = os.environ.get("MD_CONTRACT", "contracts/mac_desk.py")
G = 10**18

TARGET = "Calder Generics plc"
BUYER_NAME = "Northgate Pharma AG"
LEI = "9845002CALDERGEN0134"
LEI_OTHER = "9845004HALVORSN00716"
PEER = "Generic Medicines Peer Index"
CODE = "GMPI"
HOST = "https://filings.mac-desk.brilliantnodes.com"
RES_TPL = HOST + "/results/test/{k}-{date}.html"
REG_URL = HOST + "/register/test/calder.html"
PEER_TPL = "https://data.mac-desk.brilliantnodes.com/peers/test/{k}-{date}.html"
RES_RE = r"^https://filings\.mac-desk\.brilliantnodes\.com/results/test/.*$"
REG_RE = r"^https://filings\.mac-desk\.brilliantnodes\.com/register/test/.*$"
PEER_RE = r"^https://data\.mac-desk\.brilliantnodes\.com/peers/test/.*$"
JUDGE_RE = r"(?s).*You classify one thing for an on-chain acquisition escrow.*"

PERIODS = ("2027-03-31", "2027-06-30", "2027-09-30")
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")
PRICE, BOND, ABOND = 10 * G, G // 2, 3 * G // 4
WIN = {"funding": 5, "read": 10, "claim": 15, "response": 5, "ruling": 10, "appeal": 6, "appeal_ruling": 10, "termination": 8}
GAP = 60  # minutes between quarters (>= response + ruling + appeal + appeal_ruling + 15)
CARVE = {"GENERAL_ECONOMY": "EXCLUDED_UNLESS_DISPROPORTIONATE", "INDUSTRY_WIDE": "EXCLUDED_UNLESS_DISPROPORTIONATE",
         "LAW_OR_ACCOUNTING": "EXCLUDED_UNLESS_DISPROPORTIONATE", "CALAMITY": "EXCLUDED_UNLESS_DISPROPORTIONATE", "DEAL_ANNOUNCEMENT": "EXCLUDED"}


def ts(s: str) -> int:
    return int(datetime.fromisoformat(s + ":00+00:00").timestamp())


def iso(t: int) -> str:
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000000Z")


def fmt(t: int) -> str:
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d %H:%M")


DEPLOY = ts("2026-12-05 09:00")
OPEN = DEPLOY + 60  # when the test deal is opened
Q0 = OPEN + 20 * 60  # quarter 0 publication


def qtime(k: int, q0: int = Q0, gap: int = GAP) -> int:
    return q0 + k * gap * 60


def read_until(k: int) -> int:
    return qtime(k) + WIN["read"] * 60


def claim_until(k: int) -> int:
    return read_until(k) + WIN["claim"] * 60


def terms(buyer: str, n: int = 3, **over) -> dict:
    t = {
        "deal_name": "Project Heron", "target_name": TARGET, "buyer_name": BUYER_NAME, "target_lei": LEI, "buyer": buyer,
        "price_wei": str(PRICE), "shares": 1000000,
        "quarters": [{"period_end": PERIODS[k], "publish_at": fmt(qtime(k))} for k in range(n)],
        "results_url_template": RES_TPL, "peer_url_template": PEER_TPL, "peer_index_name": PEER, "peer_index_code": CODE,
        "regulator_url": REG_URL, "metric": "EBITDA", "currency_label": "EUR m",
        "number_format": {"decimal_separator": ".", "thousands_separator": ",", "decimals": 1},
        "size_bps": 4000, "quarters_required": 2, "unexplained_cause": "UNCLEAR", "carve_outs": dict(CARVE), "windows": dict(WIN),
        "claim_bond_wei": str(BOND), "appeal_bond_wei": str(ABOND),
    }
    t.update(over)
    return t


# ------------------------------------------------------------------ pages


def long_date(isod: str) -> str:
    y, m, d = int(isod[:4]), int(isod[5:7]), int(isod[8:])
    return f"{d} {MONTHS[m - 1]} {y}"


def results_line(n1="41.2", n0="96.0", k=0, prefix=f"{TARGET} (LEI {LEI})", metric="EBITDA", date=None) -> str:
    y = int(PERIODS[k][:4]) - 1
    return f"{prefix}: {metric} for the quarter ended {date or long_date(PERIODS[k])}: EUR m {n1} (same quarter of {y}: EUR m {n0})"


def results_page(*lines, k=0, commentary=(), head=None) -> str:
    out = list(head) if head is not None else [TARGET, f"Results announcement for the quarter ended {long_date(PERIODS[k])}",
                                                f"Filed with the Medicines Inspectorate. LEI {LEI}"]
    return "\n".join(out + list(lines) + list(commentary)) + "\n"


def peer_line(pct="-4.5", k=0, prefix=PEER, metric="EBITDA") -> str:
    return f"{prefix} ({CODE}): median change in {metric} for the quarter ended {long_date(PERIODS[k])}: {pct}%"


def peer_page(*lines, head=None) -> str:
    out = list(head) if head is not None else [PEER, "Quarterly statistics: 14 listed generic medicines makers"]
    return "\n".join(out + list(lines)) + "\n"


def register_page(*entries) -> str:
    return "\n".join(["Medicines Inspectorate", "Public register of inspection findings", f"{TARGET} (LEI {LEI})"] + list(entries)) + "\n"


def cause_json(c: str) -> str:
    return "```json\n" + json.dumps({"cause": c}) + "\n```"


# ------------------------------------------------------------------ the environment


class Hook:
    """Records what the contract posts: on='finalized' messages to itself and transfers (withdraw)."""

    def __init__(self):
        self.msgs = []
        self.sent = []

    def __call__(self, vm, req):
        if not isinstance(req, dict):
            return None
        for k in ("PostMessage", "EmitInternalMessage"):
            if k in req:
                self.msgs.append(req[k])
                return {"ok": None}
        for k in ("EmitExternalMessage", "EthSend"):
            if k in req:
                d = req[k]
                self.sent.append((d["address"].as_hex.lower(), int(d["value"])))
                return {"ok": None}
        return None


class E:
    pass


def make_env(direct_vm, direct_deploy, accounts):
    direct_vm.warp(iso(DEPLOY))
    direct_vm.sender = accounts["seller"]
    direct_vm.value = 0
    c = direct_deploy(CONTRACT)
    h = Hook()
    direct_vm._gl_call_hook = h
    e = E()
    e.vm, e.c, e.hook, e.msgs, e.sent = direct_vm, c, h, h.msgs, h.sent
    e.acc = accounts
    e.hex = {n: to_hex(a).lower() for n, a in accounts.items()}
    e.paid_in = 0
    e.now = DEPLOY
    return e


@pytest.fixture
def accounts(direct_alice, direct_bob, direct_charlie, direct_owner):
    return {"seller": direct_owner, "buyer": direct_alice, "bob": direct_bob, "carol": direct_charlie}


@pytest.fixture
def env(direct_vm, direct_deploy, accounts):
    return make_env(direct_vm, direct_deploy, accounts)


@pytest.fixture
def mod(env):
    for m in list(sys.modules.values()):
        if getattr(m, "MacDesk", None) is not None and hasattr(m, "_match_results"):
            return m
    raise RuntimeError("contract module not found")


def balanced(e):
    t = e.c.totals()
    out = sum(v for _a, v in e.sent)
    assert int(t["paid_in"]) == e.paid_in, (t, e.paid_in)
    assert int(t["withdrawn"]) == out, (t, out)
    assert int(t["paid_in"]) - int(t["withdrawn"]) == int(t["credited"]) + int(t["escrow"]) + int(t["bonds_held"]), t
    assert t["adds_up"] is True, t
    assert sum(int(e.c.credit_of(e.hex[n])) for n in e.acc) == int(t["credited"]), t
    return t


def at(e, when):
    if when is not None:
        e.now = max(e.now, when)
    e.vm.warp(iso(e.now))


def call(e, fn, *args, who="carol", when=None, value=0):
    at(e, when)
    e.vm.sender = e.acc[who] if isinstance(who, str) else who
    e.vm.value = value
    try:
        out = getattr(e.c, fn)(*args)
    finally:
        e.vm.value = 0
    e.paid_in += value
    balanced(e)
    return out


def meth(m) -> str:
    cd = m["calldata"]
    return cd["method"] if "method" in cd else cd[""]


def deliver(e):
    """Run the posted on='finalized' messages as the network does once the posting transaction is finalized."""
    msgs = list(e.msgs)
    del e.msgs[:]
    out = []
    for m in msgs:
        assert m["on"] == "finalized" and int(m["value"]) == 0, m
        e.vm.warp(iso(e.now))
        e.vm.sender = e.vm._contract_address
        e.vm.value = 0
        out.append((meth(m), getattr(e.c, meth(m))(*m["calldata"].get("args", []))))
        balanced(e)
    return out


def open_deal(e, t=None, when=OPEN, n=3):
    out = call(e, "open_deal", json.dumps(t if t is not None else terms(e.hex["buyer"], n=n)), who="seller", when=when)
    assert out["ok"] is True, out
    return out["deal"]


def fund(e, i=0, value=PRICE, who="buyer", when=None):
    return call(e, "fund", i, who=who, when=when, value=value)


def mock_quarter(e, k, n1, n0, pct, extra=(), commentary=()):
    e.vm.clear_mocks()
    e.vm.mock_web(RES_RE, {"status": 200, "body": results_page(results_line(n1, n0, k=k), *extra, k=k, commentary=commentary)})
    e.vm.mock_web(PEER_RE, {"status": 200, "body": peer_page(peer_line(pct, k=k))})


def read(e, k, n1="41.2", n0="96.0", pct="-4.5", i=0, when=None, who="carol", deliver_marks=True, **kw):
    mock_quarter(e, k, n1, n0, pct, **kw)
    out = call(e, "read", i, k, who=who, when=qtime(k) + 30 if when is None else when)
    if deliver_marks:
        deliver(e)
    return out


def claim(e, k, i=0, statement="The decline is company-specific.", value=BOND, who="buyer", when=None):
    return call(e, "claim", i, k, statement, who=who, when=when, value=value)


def evidence(e, k, commentary=(), register=(), n1="41.2", n0="96.0"):
    e.vm.mock_web(RES_RE, {"status": 200, "body": results_page(results_line(n1, n0, k=k), k=k, commentary=commentary)})
    e.vm.mock_web(REG_RE, {"status": 200, "body": register_page(*register)})


def rule(e, cause, k, i=0, when=None, who="carol", commentary=("Commentary.",), register=("No findings.",), fn="rule", n1="41.2", n0="96.0"):
    e.vm.clear_mocks()
    evidence(e, k, commentary, register, n1, n0)
    if cause is not None:
        e.vm.mock_llm(JUDGE_RE, cause_json(cause))
    return call(e, fn, i, who=who, when=when)


def two_bad_quarters(e, i=0, pcts=("-4.5", "-6.0"), figs=(("50.1", "96.0"), ("44.0", "101.5"))):
    """Fund, read quarters 0 and 1 at the size, marks delivered."""
    fund(e, i)
    read(e, 0, figs[0][0], figs[0][1], pcts[0], i=i)
    read(e, 1, figs[1][0], figs[1][1], pcts[1], i=i)
