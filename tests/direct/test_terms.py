"""Deal terms: every field is checked when the deal is opened; the definition is written from them."""

import json

import pytest

from tests.direct.common import accounts, env, mod, call, terms, OPEN, LEI, fmt, qtime, Q0, WIN, PERIODS  # noqa: F401


def opens(e, t):
    return call(e, "open_deal", json.dumps(t), who="seller", when=OPEN)


def refused(e, t, msg):
    with e.vm.expect_revert(msg):
        opens(e, t)


def test_good_terms_open(env):
    out = opens(env, terms(env.hex["buyer"]))
    assert out["deal"] == 0 and out["funding_until"] == fmt(OPEN + WIN["funding"] * 60)


def test_lei_check_digits(env, mod):
    assert mod._lei_ok(LEI)
    assert not mod._lei_ok(LEI[:-1] + "5")
    assert not mod._lei_ok(LEI.lower())
    assert mod._lei_ok("5493001KJTIIGC8Y1R12")  # a published LEI format example (Bloomberg's)
    refused(env, terms(env.hex["buyer"], target_lei=LEI[:-2] + "00"), "Legal Entity Identifier")


@pytest.mark.parametrize("field,value,msg", [
    ("buyer", "0x12", "buyer must be an address"),
    ("price_wei", "0", "price_wei"),
    ("shares", 0, "shares"),
    ("metric", "revenue", "metric must be one of"),
    ("currency_label", "EUR (m)", "currency_label"),
    ("size_bps", 500, "size_bps"),
    ("quarters_required", 1, "quarters_required"),
    ("quarters_required", 4, "quarters_required"),
    ("unexplained_cause", "NOT_MAE", "unexplained_cause"),
    ("peer_index_code", "gm", "peer_index_code"),
    ("regulator_url", "https://other.example.org/register.html", "filings on the regulator's host"),
    ("results_url_template", "http://filings.mac-desk.brilliantnodes.com/{k}-{date}", "https://"),
    ("results_url_template", "https://filings.mac-desk.brilliantnodes.com/{k}", "{k} and {date}"),
    ("peer_url_template", "https://localhost/{k}/{date}", "public host"),
    ("claim_bond_wei", str(11 * 10**18), "claim_bond_wei"),
    ("target_name", "Northgate Pharma AG", "must differ"),
    ("deal_name", "Heron: phase 2", "colons"),
])
def test_field_checks(env, field, value, msg):
    t = terms(env.hex["buyer"])
    t[field] = value
    refused(env, t, msg)


def test_buyer_is_not_seller(env):
    refused(env, terms(env.hex["seller"]), "must not be the seller")


def test_unknown_and_missing_fields(env):
    t = terms(env.hex["buyer"])
    t["extra"] = 1
    refused(env, t, "unknown field: extra")
    t = terms(env.hex["buyer"])
    del t["windows"]
    refused(env, t, "missing field: windows")


def test_carve_outs_complete(env):
    t = terms(env.hex["buyer"])
    del t["carve_outs"]["CALAMITY"]
    refused(env, t, "carve_outs must give each")
    t = terms(env.hex["buyer"])
    t["carve_outs"]["CALAMITY"] = "COUNTS"
    refused(env, t, "carve_outs must give each")


def test_quarters_order_and_lead(env):
    t = terms(env.hex["buyer"])
    t["quarters"][1]["period_end"] = t["quarters"][0]["period_end"]
    refused(env, t, "strictly increase")
    t = terms(env.hex["buyer"])
    t["quarters"][0]["publish_at"] = fmt(OPEN + 60)
    refused(env, t, "at least 3 minutes after")
    t = terms(env.hex["buyer"], windows=dict(WIN, funding=30))
    refused(env, t, "funding window must end")


def test_gap_check_protects_the_next_claim_window(env):
    t = terms(env.hex["buyer"])
    t["quarters"][2]["publish_at"] = fmt(qtime(1) + 40 * 60)
    refused(env, t, "quarters 1 and 2 must be published at least 46 minutes apart")
    # quarter 0 cannot be claimed (two quarters required), so quarters 0 and 1 may be close
    t = terms(env.hex["buyer"])
    t["quarters"][1]["publish_at"] = fmt(Q0 + 60)
    t["quarters"][2]["publish_at"] = fmt(Q0 + 60 + 46 * 60)
    assert opens(env, t)["ok"] is True


def test_windows_bounds(env):
    refused(env, terms(env.hex["buyer"], windows=dict(WIN, appeal=2)), "windows must give each")


def test_definition_written_from_terms(env):
    opens(env, terms(env.hex["buyer"]))
    d = env.c.get_definition(0)["definition"]
    assert "at least 40.00% below the same quarter of the prior year in 2 consecutive quarters" in d
    assert "excluded: the announcement or pendency of the acquisition" in d
    assert "Only the incremental disproportionate effect counts" in d
    assert "Northgate Pharma AG bears that risk" in d


def test_terms_are_canonical_and_frozen(env):
    t = terms(env.hex["buyer"], deal_name="  Project   Heron ")
    opens(env, t)
    assert env.c.get_terms(0)["deal_name"] == "Project Heron"
