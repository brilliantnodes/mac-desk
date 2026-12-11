"""The try page's six stories (web/src/try-v2.js storyTerms, ported line for line), walked through the contract in direct mode with the
page's own windows and plausible Studio latencies. Pages are the built docs/ pages; each model answer is the one the story intends.
Written by the independent audit of 11 December 2026 and kept here with the page's new timing (4 more minutes of bring-down lead,
9-minute consent answers). test_the_port_matches_the_page guards against the page and this port drifting apart.

Run against contracts/mac_desk_v2.py (MD_CONTRACT=contracts/mac_desk_v2.py); skipped on version 1."""
import json
import math
import os
import re
from pathlib import Path

import pytest

from tests.direct.common import accounts, env, mod, call, deliver, at, fmt, iso  # noqa: F401

pytestmark = pytest.mark.skipif("mac_desk_v2" not in os.environ.get("MD_CONTRACT", ""), reason="version 2 only")

ROOT = Path(__file__).resolve().parents[2]
JS = (ROOT / "web/src/try-v2.js").read_text()
V2 = json.loads((ROOT / "web/src/stories-v2.json").read_text())["stories"]
BASE = json.loads((ROOT / "web/src/stories.json").read_text())
G = 10**18
PRICE, BOND, ABOND = 2 * G, G // 5, 3 * G // 10
WIN = {"funding": 3, "read": 10, "claim": 10, "response": 3, "ruling": 8, "appeal": 3, "appeal_ruling": 8, "termination": 4}
RUN = WIN["response"] + WIN["ruling"] + WIN["appeal"] + WIN["appeal_ruling"] + 15
WAIVER, EXTRA_LEAD = 9, 4
CARVE = {"GENERAL_ECONOMY": "EXCLUDED_UNLESS_DISPROPORTIONATE", "INDUSTRY_WIDE": "EXCLUDED_UNLESS_DISPROPORTIONATE",
         "LAW_OR_ACCOUNTING": "EXCLUDED_UNLESS_DISPROPORTIONATE", "CALAMITY": "EXCLUDED_UNLESS_DISPROPORTIONATE", "DEAL_ANNOUNCEMENT": "EXCLUDED"}
T0 = 1797000030  # browser clock when the visitor presses "Open the deal" (30 s past a minute)


def story_terms(slug, buyer, now_b):
    s = V2[slug]
    lead = WIN["funding"] + RUN - (1 + WIN["read"] + WIN["claim"]) + 1 + EXTRA_LEAD if s["kind"] == "REPRESENTATION" else 6
    gap = RUN if s["kind"] == "EXPECTED" else 1
    q0 = math.ceil(now_b / 60) * 60 + lead * 60
    t = {"deal_name": s["deal"], "target_name": s["target"], "buyer_name": "Northgate Pharma AG", "target_lei": s["lei"], "buyer": buyer,
         "price_wei": str(PRICE), "shares": 1000000,
         "quarters": [{"period_end": BASE["periods"][k], "publish_at": fmt(q0 + k * gap * 60)} for k in (0, 1)],
         "results_url_template": s["results_url_template"], "peer_url_template": s["peer_url_template"], "peer_index_name": BASE["peer"],
         "peer_index_code": BASE["code"], "regulator_url": s["regulator_url"], "metric": "EBITDA", "currency_label": "EUR m",
         "number_format": {"decimal_separator": ".", "thousands_separator": ",", "decimals": 1}, "size_bps": 4000, "quarters_required": 2,
         "unexplained_cause": s["unexplained"], "carve_outs": CARVE, "windows": dict(WIN), "claim_bond_wei": str(BOND), "appeal_bond_wei": str(ABOND)}
    if s["kind"] == "REPRESENTATION":
        t.update(representations=s["representations"], rep_standard=s["rep_standard"], disclosure_schedule=s["disclosure_schedule"])
        t["windows"]["bring_down"] = RUN
    if s["kind"] == "COVENANT":
        t["covenants"] = s["covenants"]
        t["windows"]["waiver"] = WAIVER
    if s["kind"] == "EXPECTED":
        t.update(forward_looking=True, min_quarters_expected=1)
    return t


def text_render(h):
    h = re.sub(r"(?is)<(style|script)[^>]*>.*?</\1>", " ", h)
    h = re.sub(r"(?i)</(p|div|h1|h2|h3|li|footer|main|title)>|<br\s*/?>", "\n", h)
    h = re.sub(r"<[^>]+>", "", h)
    return h.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&#x27;", "'").replace("&quot;", '"')


def mock_pages(e, slug):
    e.vm.clear_mocks()
    for p in sorted((ROOT / "docs/filings" / slug).glob("*.html")) + sorted((ROOT / "docs/data" / slug).glob("*.html")):
        kind = "filings" if "filings" in str(p) else "data"
        url = f"https://brilliantnodes.github.io/mac-desk/{kind}/{slug}/{p.name}"
        e.vm.mock_web("^" + re.escape(url) + "$", {"status": 200, "body": text_render(p.read_text())})


ANSWERS = {
    "v1": json.dumps({"promises": [{"type": "NO_ENFORCEMENT", "status": "UNTRUE", "effect": "LASTING", "cause": "COMPANY_SPECIFIC"}]}),
    "v2": json.dumps({"promises": [{"type": "SUBMISSIONS_ACCURATE", "status": "UNTRUE", "effect": "REMEDIABLE", "cause": "COMPANY_SPECIFIC"}]}),
    "v3": json.dumps({"breached": []}),
    "v4": json.dumps({"breached": ["NO_CLOSURES", "NO_WORKFORCE_CUTS"]}),
    "v5": json.dumps({"cause": "COMPANY_SPECIFIC", "outlook": "TEMPORARY"}),
    "v6": json.dumps({"cause": "COMPANY_SPECIFIC", "outlook": "LASTING"}),
}
END = {"v1": "TERMINATED", "v2": "CLOSED", "v3": "CLOSED", "v4": "TERMINATED", "v5": "CLOSED", "v6": "TERMINATED"}


def step(e, fn, *args, who="carol", lag=40, value=0):
    """Send a step lag seconds after the previous one (Studio stamps it about when it is sent)."""
    return call(e, fn, *args, who=who, when=e.now + lag, value=value)


@pytest.mark.parametrize("slug", ["v1", "v2", "v3", "v4", "v5", "v6"])
def test_each_story_reaches_its_end_with_the_pages_buttons(env, slug):
    e = env
    s = V2[slug]
    out = call(e, "open_deal", json.dumps(story_terms(slug, e.hex["buyer"], T0)), who="seller", when=T0 + 20)
    assert out["ok"], out
    step(e, "fund", 0, who="buyer", value=PRICE)
    d = e.c.get_deal(0)
    close_at = mod_parse(d["closing_from"])
    mock_pages(e, slug)
    e.vm.mock_llm(r"(?s).*", ANSWERS[slug])
    if s["kind"] == "REPRESENTATION":
        at(e, close_at - RUN * 60 + 5)  # "The bring-down window opens in ..."
        assert step(e, "claim_condition", 0, "REPRESENTATION", s["claim"], json.dumps(s["filings"]), who="buyer", value=BOND)["state"] == "OPEN"
    elif s["kind"] == "COVENANT":
        r = step(e, "request_waiver", 0, s["waiver"]["text"], who="seller")
        fn = "grant_waiver" if s["waiver"]["decision"] == "GRANTED" else "refuse_waiver"
        step(e, fn, 0, r["request"], who="buyer", lag=60)
        assert step(e, "claim_condition", 0, "COVENANT", s["claim"], json.dumps(s["filings"]), who="buyer", value=BOND)["state"] == "OPEN"
    else:
        q0 = mod_parse(d["schedule"][0]["publish_at"])
        at(e, q0 + 10)
        assert step(e, "read", 0, 0)["kind"] == "RESULTS"
        deliver(e)
        assert step(e, "claim", 0, 0, s["claim"], who="buyer", value=BOND)["kind"] == "EXPECTED"
    step(e, "answer", 0, s["answer"], who="seller")
    r = step(e, "rule", 0, lag=60)
    assert r.get("verdict"), r
    deliver(e)
    at(e, e.c.get_deal(0)["claims"][-1]["appeal_until"])
    st = step(e, "settle_claim", 0, lag=5)
    if END[slug] == "TERMINATED":
        assert step(e, "terminate", 0, who="buyer", lag=60)["state"] == "TERMINATED"
    else:
        at(e, close_at + 30)
        assert step(e, "close", 0)["state"] == "CLOSED"
    d = e.c.get_deal(0)
    assert d["state"] == END[slug]
    print(slug, "opened", fmt(T0), "ended", fmt(e.now), f"{(e.now - T0) / 60:.0f} min", st["final"])


def mod_parse(s):
    from datetime import datetime, timezone
    return int(datetime.strptime(s, "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc).timestamp())


def test_the_port_matches_the_page():
    assert "const WIN = { funding: 3, read: 10, claim: 10, response: 3, ruling: 8, appeal: 3, appeal_ruling: 8, termination: 4 };" in JS
    assert "const BRING_DOWN = RUN, WAIVER = 9;" in JS
    assert 'const lead = s.kind === "REPRESENTATION" ? WIN.funding + RUN - (1 + WIN.read + WIN.claim) + 1 + 4 : 6;' in JS
    assert 'const gap = s.kind === "EXPECTED" ? RUN : 1;' in JS


@pytest.mark.parametrize("delay", [0, 60, 120, 240, 330, 400])
def test_a_bring_down_deal_opens_even_if_the_send_lands_five_minutes_late(env, delay):
    """The page computes the terms from the browser clock at T0 (30 s past a minute). Studio stamps the transaction delay seconds later
    (network, signing, a slow browser clock). The bring-down window must open after the funding window: with the 4 extra minutes the
    slack is 330 s here (300 to 360 s in general), up from 60 to 120 s."""
    e = env
    t = story_terms("v1", e.hex["buyer"], T0)
    try:
        out = call(e, "open_deal", json.dumps(t), who="seller", when=T0 + delay)
        ok = out["ok"]
    except Exception as x:
        assert "bring_down window must open after the funding window" in str(x), x
        ok = False
    assert ok == (delay <= 330), (delay, ok)


def test_a_refusal_has_nine_minutes(env):
    """Story v4 needs the buyer's refusal inside the consent window; a refusal 8 minutes after the request still counts, one after 9 does not."""
    e = env
    s = V2["v4"]
    call(e, "open_deal", json.dumps(story_terms("v4", e.hex["buyer"], T0)), who="seller", when=T0 + 20)
    step(e, "fund", 0, who="buyer", value=PRICE)
    step(e, "request_waiver", 0, s["waiver"]["text"], who="seller")
    step(e, "request_waiver", 0, "Sell the Harlow packaging line", who="seller", lag=5)
    assert step(e, "refuse_waiver", 0, 0, who="buyer", lag=480)["state"] == "REFUSED"
    with pytest.raises(Exception, match="silence counted as consent"):
        step(e, "refuse_waiver", 0, 1, who="buyer", lag=60)
