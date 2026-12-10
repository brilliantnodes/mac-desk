"""Version 2 back-test, the code-only rows of eval/cases.py: claims that code refuses before any validator is asked.

Run against contracts/mac_desk_v2.py (MD_CONTRACT=contracts/mac_desk_v2.py); skipped on version 1.
"""
import os
import sys
from pathlib import Path

import pytest

from tests.direct.common import accounts, env, mod, BOND, call, open_deal, fund, read, claim, terms  # noqa: F401

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "eval"))
import cases as C  # noqa: E402

pytestmark = pytest.mark.skipif("mac_desk_v2" not in os.environ.get("MD_CONTRACT", ""), reason="version 2 only")


def test_hexion_decline_is_refused_for_size_even_with_the_forward_looking_test(env):
    """Hexion v. Huntsman: EBITDA about 3% below the prior year. With forward_looking on, the claim still never reaches the validators."""
    row = next(r for r in C.CODE_ONLY if r["id"] == "hexion-size")
    e = env
    open_deal(e, terms(e.hex["buyer"], forward_looking=True, min_quarters_expected=1))
    fund(e)
    n1, n0 = row["reading"]["n1"], row["reading"]["n0"]
    read(e, 0, f"{n1 // 10}.{n1 % 10}", f"{n0 // 10}.{n0 % 10}")
    out = claim(e, 0)
    assert out["state"] == "REFUSED" and out["refusal"] == "SIZE" and row["expected"] == "REFUSED: SIZE", out


def test_net_earnings_is_a_version_2_metric(env, mod):
    assert "net earnings" in mod.METRICS and "revenue" not in mod.METRICS


def test_the_back_test_leis_are_valid(mod):
    assert all(mod._lei_ok(x) for x in C.LEIS.values())
