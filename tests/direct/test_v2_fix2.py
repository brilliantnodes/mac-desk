"""Fix round 2: nothing the seller writes can make every ruling fail."""
import json

import pytest

from tests.direct.common import *  # noqa: F401,F403
from tests.direct.common import JUDGE_RE, REG_RE, call, cause_json, claim, fund, open_deal, read, register_page, results_line, results_page, terms
from tests.direct.test_claims import padded, q_re

Q = (("50.1", "96.0"), ("44.0", "101.5"), ("40.0", "102.6"))


def test_three_full_announcements_and_a_full_register_still_get_a_ruling(env):
    e = env
    open_deal(e, terms(e.hex["buyer"], quarters_required=3))
    fund(e)
    for k, (n1, n0) in enumerate(Q):
        read(e, k, n1, n0, "-5.0")
    assert claim(e, 2)["state"] == "OPEN"
    call(e, "answer", 0, "x", who="seller")
    e.vm.clear_mocks()
    for k, (n1, n0) in enumerate(Q):
        e.vm.mock_web(q_re(k), {"status": 200, "body": padded(results_page(results_line(n1, n0, k=k), k=k), 20000)})
    e.vm.mock_web(REG_RE, {"status": 200, "body": padded(register_page("No findings."), 20000)})
    e.vm.mock_llm(JUDGE_RE, cause_json("COMPANY_SPECIFIC"))
    assert call(e, "rule", 0).get("verdict") == "MAE"


@pytest.mark.parametrize("n,long", [(6666, False), (6667, True)])
def test_the_page_limit_counts_bytes(mod, n, long):
    assert mod._clean_page("\u9f98" * n)[1] is long


@pytest.mark.parametrize("bad", ["\ud83d", "\udc00"])
def test_half_a_pair_never_reaches_a_question(mod, bad):
    assert mod._fence_safe("a" + bad + "b") == "ab"
    assert mod._clean_text("a" + bad + "b", 100, True)[0] == "ab"


@pytest.mark.parametrize("field", ["deal_name", "target_name", "buyer_name", "peer_index_name", "currency_label"])
def test_terms_with_half_a_pair_are_refused(env, field):
    e = env
    t = terms(e.hex["buyer"])
    raw = json.dumps(dict(t, **{field: "Nor\ud83dth"}))
    assert "\\ud83d" in raw
    with pytest.raises(Exception, match="not valid text"):
        call(e, "open_deal", raw, who="seller")


def test_a_key_with_half_a_pair_is_refused_in_words_that_can_be_sent(env):
    e = env
    with pytest.raises(Exception, match="not valid text"):
        call(e, "open_deal", json.dumps(dict(terms(e.hex["buyer"]), **{"\ud83d": 1})), who="seller")
