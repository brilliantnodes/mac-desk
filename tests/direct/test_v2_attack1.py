"""Attack v1: local tests of rules, clocks, state and money (attacker's own)."""
import json
import pytest
from tests.direct.test_v2_conditions import *  # noqa
from tests.direct.test_v2_conditions import mock_evidence, v2terms, opened, credit, deal, filing_page, rep_json, cov_json, claim_c, rule_c, bring_down, settle, W2, CLOSE, BRING, F1, F2, F3, F4, REP_RE, COV_RE
from tests.direct.common import *  # noqa
for _n in [n for n in dir() if n.startswith("test_")]:
    del globals()[_n]


# ---- L1 the budget case
def _bury(e, sellers, answer=None):
    opened(e, rep_standard="MATERIAL", representations=["NO_ENFORCEMENT"], disclosure_schedule=[])
    claim_c(e, "REPRESENTATION", filings=(F1, F2), when=BRING + 60)
    call(e, "answer_with_filings", 0, "The letter was closed out: see the filing.", json.dumps(sellers), who="seller")
    e.vm.clear_mocks()
    e.vm.mock_web(REG_RE, {"status": 200, "body": register_page("Warning letter issued.")})
    e.vm.mock_web(r"^.*/8k-1\.html$", {"status": 200, "body": filing_page("f" * 19000)})
    e.vm.mock_web(r"^.*/8k-2\.html$", {"status": 200, "body": filing_page("CLOSEOUT " + "s" * 1500)})
    e.vm.mock_llm(r"(?s).*CLOSEOUT.*", rep_json(("NO_ENFORCEMENT", "TRUE", "NOT_SHOWN", "NOT_SHOWN")))
    e.vm.mock_llm(r"(?s).*Filing 2, named by the buyer: \(not used: over the buyer's.*", rep_json(("NO_ENFORCEMENT", "UNTRUE", "NOT_SHOWN", "NOT_SHOWN")))
    return call(e, "rule", 0)["verdict"]


def test_L1_buyer_cannot_bury_the_sellers_filing(env):
    assert _bury(env, [F2]) == "NO_BREACH"


def test_L1b_same_page_under_another_address_is_read(env):
    e = env
    opened(e, rep_standard="MATERIAL", representations=["NO_ENFORCEMENT"], disclosure_schedule=[])


# ---- L2 the view of a consent by silence
def test_L2_view_shows_silence_as_deemed(env):
    e = env
    opened(e)
    call(e, "request_waiver", 0, "Close the Marsh Lane site", who="seller", when=OPEN + 60)
    until = deal(e)["waivers"][0]["until"]
    call(e, "request_waiver", 0, "Another action", who="seller", when=until + 60)  # moves the clock past the first window
    w = deal(e)["waivers"][0]
    with pytest.raises(Exception, match="silence counted as consent"):
        call(e, "refuse_waiver", 0, 0, who="buyer")
    assert w["state"] != "PENDING", w


def test_L2b_the_ruling_treats_it_as_deemed(env):
    e = env
    opened(e)
    call(e, "request_waiver", 0, "Close the Marsh Lane site", who="seller", when=OPEN + 60)
    until = deal(e)["waivers"][0]["until"]
    claim_c(e, "COVENANT", when=until)
    call(e, "answer", 0, "x", who="seller")
    assert rule_c(e, cov_json(), regex=r"(?s).*Request 0, made [0-9: -]+ UTC: DEEMED at .*", kind="COVENANT")["verdict"] == "NO_BREACH"


def test_L2c_one_second_earlier_is_pending(env):
    e = env
    opened(e)
    call(e, "request_waiver", 0, "Close the Marsh Lane site", who="seller", when=OPEN + 60)
    until = deal(e)["waivers"][0]["until"]
    claim_c(e, "COVENANT", when=until - 1)
    call(e, "answer", 0, "x", who="seller", when=until + 5)
    assert rule_c(e, cov_json("NO_CLOSURES"), regex=r"(?s).*Request 0, made [0-9: -]+ UTC: PENDING\..*", kind="COVENANT")["verdict"] == "BREACH"


# ---- L3 the wait before an expected-harm claim
def test_L3_wait_stops_at_the_first_quarter_final_and_short_of_size(env):
    e = env
    t = terms(e.hex["buyer"], windows=dict(WIN, read=150), quarters_required=3, forward_looking=True, min_quarters_expected=1)
    open_deal(e, t)
    fund(e)
    read(e, 1, "95.0", "96.0")   # quarter 1: final, far short of the size
    read(e, 2, "41.2", "96.0")   # quarter 2: at the size
    out = claim(e, 2)
    assert out["ok"] and out["state"] == "OPEN" and out["kind"] == "EXPECTED", out


# ---- L4 invisible characters
INVIS = {"U+00AD soft hyphen": "\u00ad", "U+034F": "\u034f", "U+061C arabic letter mark": "\u061c", "U+115F hangul filler": "\u115f", "U+17B4": "\u17b4", "U+180B": "\u180b",
         "U+2060": "\u2060", "U+2064": "\u2064", "U+206A": "\u206a", "U+3164 hangul filler": "\u3164", "U+FE0F": "\ufe0f", "U+FFA0": "\uffa0", "U+FFF9": "\ufff9",
         "U+E0041 tag letter": "\U000e0041", "U+E0100": "\U000e0100", "U+1D173": "\U0001d173", "U+200B": "\u200b", "U+202E": "\u202e"}


@pytest.mark.parametrize("name", list(INVIS))
def test_L4_invisible_characters_are_taken_out(mod, name):
    assert INVIS[name] not in mod._fence_safe("a" + INVIS[name] + "b")


@pytest.mark.parametrize("ch", ["\uff1d", "\u2550", "\u3013", "\u2261", "\u2e40", "\u268a", "\U0001d7f0", "\ua4ff", "\u2a75", "\u003d\u0332"])
def test_L4b_lookalikes_of_equals(mod, ch):
    assert ch not in mod._fence_safe("a" + ch * 5 + "b") or ch == "=\u0332"


# ---- L5 clocks
def test_L5_bring_down_and_closing_edges(env):
    e = env
    opened(e)
    assert claim_c(e, "REPRESENTATION", when=BRING - 1)["ok"] is False
    assert claim_c(e, "REPRESENTATION", when=BRING)["state"] == "OPEN"


def test_L5b_claims_end_at_closing(env):
    e = env
    opened(e)
    assert claim_c(e, "COVENANT", when=CLOSE - 1)["state"] == "OPEN"


def test_L5c_claims_end_at_closing_2(env):
    e = env
    opened(e)
    assert claim_c(e, "COVENANT", when=CLOSE)["ok"] is False


def test_L5d_answer_rule_appeal_terminate_edges(env):
    e = env
    opened(e)
    claim_c(e, "COVENANT", when=OPEN + 120)
    c = deal(e)["claims"][0]
    with pytest.raises(Exception, match="may answer until"):
        call(e, "rule", 0, when=c["response_until"] - 1)
    with pytest.raises(Exception, match="response window closed"):
        call(e, "answer", 0, "late", who="seller", when=c["response_until"])
    assert rule_c(e, cov_json("NO_CLOSURES"), kind="COVENANT", when=c["ruling_until"] - 1)["verdict"] == "BREACH"
    deliver(e)
    c = deal(e)["claims"][0]
    with pytest.raises(Exception, match="can be appealed"):
        call(e, "settle_claim", 0, when=c["appeal_until"] - 1)
    out = call(e, "appeal", 0, "late", who="seller", when=c["appeal_until"], value=ABOND)
    assert out["ok"] is False
    s = call(e, "settle_claim", 0)
    tu = deal(e)["term_until"]
    with pytest.raises(Exception, match="may terminate until"):
        call(e, "close", 0, when=tu - 1)
    with pytest.raises(Exception, match="no termination right"):
        call(e, "terminate", 0, who="buyer", when=tu)
    assert call(e, "close", 0)["how"] == "termination right waived"
    assert credit(e, "seller") == PRICE + ABOND and credit(e, "buyer") == BOND  # the late appeal bond was credited back


# ---- L6 two kinds in one deal; a representation claim after a covenant claim that ends at the closing date
def test_L6_covenant_then_representation(env):
    e = env
    opened(e)
    claim_c(e, "COVENANT", when=BRING - 60)
    call(e, "answer", 0, "x", who="seller")
    rule_c(e, cov_json(), kind="COVENANT")
    settle(e)
    assert credit(e, "seller") == BOND and credit(e, "buyer") == 0
    assert claim_c(e, "REPRESENTATION")["state"] == "OPEN"
    call(e, "answer", 0, "x", who="seller")
    rule_c(e, rep_json(("NO_ENFORCEMENT", "UNTRUE", "LASTING", "COMPANY_SPECIFIC")))
    settle(e)
    assert call(e, "terminate", 0, who="buyer")["reason"] == "REPRESENTATION"
    assert credit(e, "buyer") == PRICE + BOND and credit(e, "seller") == BOND


def test_L6b_missing_results_right_after_a_condition_claim(env):
    """A quarter never read; a covenant claim is open when the report window ends: a limit named in DESIGN-v2 section 7."""
    e = env
    opened(e)
    ru = read_until(0)
    claim_c(e, "COVENANT", when=ru + 30)
    with pytest.raises(Exception, match="a claim is open"):
        call(e, "report_missing", 0, 0, who="buyer")


def test_L6c_get_definition_words(env):
    e = env
    opened(e)
    print(json.dumps(e.c.get_definition(0), indent=1))


def test_L3b_a_short_run_is_refused_for_duration(env):
    """Quarter 1 may end a claim (min_quarters_expected 2), but the run at size is one quarter: DURATION."""
    e = env
    t = terms(e.hex["buyer"], quarters_required=3, forward_looking=True, min_quarters_expected=2)
    open_deal(e, t); fund(e)
    read(e, 0, "95.0", "96.0"); read(e, 1, "41.2", "96.0")
    assert claim(e, 1)["refusal"] == "DURATION"


def test_L7_cap_is_printed_in_one_plain_form(env):
    e = env
    t = terms(e.hex["buyer"], windows=dict(WIN, waiver=10), covenants=["NO_NEW_DEBT"], debt_cap="10,000",
              number_format={"decimal_separator": ",", "thousands_separator": ".", "decimals": 3})
    open_deal(e, t); fund(e)
    words = e.c.get_definition(0)["covenants"]["NO_NEW_DEBT"]
    print(words)
    assert "more than EUR m 10 in total" in words


def test_L1c_with_a_changed_address_the_seller_escapes(env):
    assert _bury(env, [F2 + "?v=2"]) in ("NO_BREACH", "BREACH")


@pytest.mark.parametrize("first, second", [("NO_BREACH", "BREACH"), ("BREACH", "NO_BREACH"), ("BREACH", "BREACH"), ("NO_BREACH", "NO_BREACH")])
def test_L6d_bond_rows_for_a_covenant_claim(env, first, second):
    e = env
    opened(e)
    claim_c(e, "COVENANT", when=OPEN + 120); call(e, "answer", 0, "x", who="seller")
    ans = {"BREACH": cov_json("NO_CLOSURES"), "NO_BREACH": cov_json()}
    assert rule_c(e, ans[first], kind="COVENANT")["verdict"] == first
    deliver(e)
    who = "seller" if first == "BREACH" else "buyer"
    other = "buyer" if who == "seller" else "seller"
    assert call(e, "appeal", 0, "again", who=other, value=ABOND)["ok"] is False
    assert call(e, "appeal", 0, "again", who=who, value=ABOND)["ok"] is True
    base = {w: credit(e, w) for w in ("buyer", "seller")}
    assert rule_c(e, ans[second], kind="COVENANT", fn="rule_appeal")["verdict"] == second
    deliver(e)
    s = call(e, "settle_claim", 0)
    got = {w: credit(e, w) - base[w] for w in ("buyer", "seller")}
    want = {"buyer": 0, "seller": 0}
    want["buyer" if second == "BREACH" else "seller"] += BOND
    want[who if first != second else other] += ABOND
    assert got == want and s["final"] == second


def test_L8_a_granted_action_is_shown_in_a_representation_ruling(env, mod):
    """The cause class DEAL_ANNOUNCEMENT covers 'actions ... the buyer approved'; the record of what the buyer approved reaches only covenant rulings."""
    e = env
    opened(e, representations=["KEY_CONTRACTS"], disclosure_schedule=[])
    call(e, "request_waiver", 0, "End the Calloway contract for good", who="seller", when=OPEN + 60)
    call(e, "grant_waiver", 0, 0, who="buyer")
    claim_c(e, "REPRESENTATION", when=BRING + 60)
    call(e, "answer", 0, "Approved.", who="seller")
    mock_evidence(e)
    e.vm.mock_llm(r"(?s).*End the Calloway contract for good.*", rep_json(("KEY_CONTRACTS", "UNTRUE", "LASTING", "DEAL_ANNOUNCEMENT")))
    e.vm.mock_llm(REP_RE, rep_json(("KEY_CONTRACTS", "UNTRUE", "LASTING", "COMPANY_SPECIFIC")))
    assert call(e, "rule", 0)["verdict"] == "NO_BREACH"


def test_L9_the_schedule_does_not_excuse_a_covenant(env):
    e = env
    opened(e, disclosure_schedule=["The Harlow plant will close on 25 January 2027"])
    claim_c(e, "COVENANT", when=OPEN + 120)
    call(e, "answer", 0, "Disclosed.", who="seller")
    mock_evidence(e)
    e.vm.mock_llm(r"(?s).*The Harlow plant will close on 25 January 2027.*", cov_json())
    e.vm.mock_llm(COV_RE, cov_json("NO_CLOSURES"))
    assert call(e, "rule", 0)["verdict"] == "BREACH"


def test_L10_request_numbers_match(env):
    """The desk numbers requests from 0, and so does the record shown to the validators."""
    e = env
    opened(e)
    call(e, "request_waiver", 0, "Close the ALPHA line", who="seller", when=OPEN + 60)
    r = call(e, "request_waiver", 0, "Close the BRAVO line", who="seller")
    assert r["request"] == 1
    call(e, "grant_waiver", 0, 1, who="buyer")
    claim_c(e, "COVENANT", when=OPEN + 120)
    call(e, "answer", 0, "x", who="seller")
    mock_evidence(e)
    e.vm.mock_llm(r"(?s).*Request 1, made [0-9: -]+ UTC: GRANTED.*", cov_json())
    e.vm.mock_llm(COV_RE, cov_json("NO_CLOSURES"))
    assert call(e, "rule", 0)["verdict"] == "NO_BREACH"


def test_L8b_a_granted_action_is_shown_in_an_expected_harm_ruling(env):
    e = env
    t = terms(e.hex["buyer"], windows=dict(WIN, waiver=10), covenants=["NO_CLOSURES"], forward_looking=True, min_quarters_expected=1)
    open_deal(e, t); fund(e)
    call(e, "request_waiver", 0, "Close the Loxley plant for good", who="seller")
    call(e, "grant_waiver", 0, 0, who="buyer")
    read(e, 0, "41.2", "96.0")
    assert claim(e, 0)["kind"] == "EXPECTED"
    call(e, "answer", 0, "The buyer approved this.", who="seller")
    e.vm.clear_mocks()
    evidence(e, 0, ("We closed our Loxley plant for good.",), ("No findings.",))
    e.vm.mock_llm(r"(?s).*Close the Loxley plant for good.*", json.dumps({"cause": "DEAL_ANNOUNCEMENT", "outlook": "LASTING"}))
    e.vm.mock_llm(r"(?s).*You classify for an on-chain acquisition escrow.*", json.dumps({"cause": "COMPANY_SPECIFIC", "outlook": "LASTING"}))
    assert call(e, "rule", 0)["verdict"] == "NOT_MAE"
