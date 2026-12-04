"""Every generated filing and peer page, read by the contract's own rules (as the story expects)."""

import json
import re
import sys
from pathlib import Path

import pytest

from tests.direct.common import accounts, env, mod, terms  # noqa: F401

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from stories import STORIES, PERIODS  # noqa: E402
import make_pages  # noqa: E402


def text_render(h: str) -> str:
    """innerText-like: block elements end lines, tags out, entities decoded."""
    h = re.sub(r"(?is)<(style|script)[^>]*>.*?</\1>", " ", h)
    h = re.sub(r"(?i)</(p|div|h1|h2|h3|li|footer|main|title)>|<br\s*/?>", "\n", h)
    h = re.sub(r"<[^>]+>", "", h)
    return h.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&#x27;", "'").replace("&quot;", '"')


def story_terms(e, slug):
    s = STORIES[slug]
    t = terms(e.hex["buyer"], n=s["quarters"], target_name=s["target"], target_lei=s["lei"], **make_pages.urls(slug))
    for k in range(s["quarters"]):
        t["quarters"][k]["period_end"] = PERIODS[k]
    return t


@pytest.mark.parametrize("slug", sorted(STORIES))
def test_story_pages_read_as_planned(env, mod, slug):
    s = STORIES[slug]
    t = story_terms(env, slug)
    for k in range(s["quarters"]):
        h = (ROOT / "docs" / "filings" / slug / f"results-{k}-{PERIODS[k]}.html").read_text()
        r = mod._interpret_target(t, k, text_render(h), mod._glued_marks(h))
        if s["figures"][k] is None:
            assert r["kind"] == "NONE" and r["reason"] == "N_FORMAT", r
        else:
            n1, n0 = s["figures"][k]
            assert r == {"kind": "RESULTS", "reason": "", "n1": int(n1.replace(".", "")), "n0": int(n0.replace(".", ""))}, r
        p = (ROOT / "docs" / "data" / slug / f"peers-{k}-{PERIODS[k]}.html").read_text()
        reason, pm = mod._interpret_peer(t, k, text_render(p))
        assert reason == "" and pm == int(round(float(s["peers"][k]) * 100)), (reason, pm)
        assert len(text_render(h)) < 20000
    reg = text_render((ROOT / "docs" / "filings" / slug / "register.html").read_text())
    assert any(mod._has_token(ln, s["lei"].lower()) for ln in mod._lines(reg))


def test_live_run_terms_are_accepted(env, mod):
    """The terms tools/live.py opens each story with pass the contract's checks."""
    import importlib
    import json as _json
    import types
    if "studio" not in sys.modules:  # the live tools' Studio plumbing needs genlayer-py 0.19; only deal_terms is used here
        stub = types.ModuleType("studio")
        stub.G, stub.log, stub.until, stub.utc = 10**18, print, (lambda t: None), (lambda *a: "")
        sys.modules["studio"] = stub
    saved = sys.argv
    sys.argv = ["live.py", "test"]
    try:
        live = importlib.import_module("live")
    finally:
        sys.argv = saved
    from tests.direct.common import call, OPEN
    for n, slug in enumerate(sorted(STORIES)):
        t = live.deal_terms(slug, env.hex["buyer"], OPEN + 6 * 60)
        out = call(env, "open_deal", _json.dumps(t), who="seller", when=OPEN)
        assert out["ok"] is True and out["deal"] == n, out
