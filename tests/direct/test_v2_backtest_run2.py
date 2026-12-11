"""Version 2 back-test, run 2 (eval/cases2.py, tools/backtest2.py): the case files carry no clue to the real case outside
REAL, the pages' text carries no disclaimer, and the probe (contracts/probe_v2.py) receives exactly what the runner sends.

The probe is run here with the pages' own text and a canned model answer: this checks the plumbing (terms, filings named by
party, consents, texts, readings), not the validators' judgment, which only the Studio run shows.

Run against contracts/mac_desk_v2.py (MD_CONTRACT=contracts/mac_desk_v2.py); skipped on version 1.
"""
import json
import os
import re
import sys
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

import pytest

from tests.direct.common import accounts, env, mod  # noqa: F401

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "eval"))
import backtest2 as B  # noqa: E402
import cases2 as C  # noqa: E402

pytestmark = pytest.mark.skipif("mac_desk_v2" not in os.environ.get("MD_CONTRACT", ""), reason="version 2 only")

T0 = 1_900_000_000  # 2030-03-17, a fixed clock for the probe


class _Text(HTMLParser):
    """The page's text as a browser shows it: no style sheet, no title, no meta, no generated content."""

    def __init__(self):
        super().__init__()
        self.out, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("style", "title", "script"):
            self.skip += 1

    def handle_endtag(self, tag):
        if tag in ("style", "title", "script"):
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip and data.strip():
            self.out.append(data.strip())


def text_of(body: str) -> str:
    p = _Text()
    p.feed(body)
    return "\n".join(p.out)


def pages(case: str, version: str) -> dict:
    """{file name: page HTML} as tools/backtest2.py writes them."""
    n = B.values(case, version)
    ev = B.evidence(case, version)
    out = {"register.html": B.page("r", B.fill(ev["register"], n), n["lei"], n["target"])}
    for i, lines in enumerate(ev["filings"], 1):
        out[f"filing-{i}.html"] = B.page("f", B.fill(lines, n), n["lei"], n["target"])
    for k, lines in ev.get("results", {}).items():
        out[f"results-{k}-{B.periods(case, version)[k]}.html"] = B.page("q", B.fill(lines, n), n["lei"], n["target"])
    return out


def everything_sent(case: str, version: str) -> str:
    """Every text a validator can see for one version: the pages' text, the parties' texts, the consent texts, names and dates."""
    c = next(x for x in C.CASES if x["case"] == case)
    n = B.values(case, version)
    parts = [text_of(b) for b in pages(case, version).values()]
    parts += [b for _a, b in B.texts(case, version)] + [x["text"] + x["asked"] + x["decided"] for x in B.consents(c, version)]
    parts += [n["target"], n["buyer"], n["lei"], n.get("signed", ""), n.get("filed", "")] + B.periods(case, version)
    return "\n".join(parts)


def real_clues(case: str) -> list:
    """The REAL version's names, dates and figures (short numbers like '6%' are too common to be a clue)."""
    out = []
    for k, v in C.V[case]["REAL"].items():
        if k in ("reading", "periods", "w"):
            continue
        if isinstance(v, str) and len(v) >= 4:
            out.append(v)
    out += [x for x in C.V[case]["REAL"].get("w", ())] + C.V[case]["REAL"].get("periods", [])
    out += [C.LEIS[case]["REAL"]]
    for word in ("Akorn", "Fresenius", "Channel Med", "Boston Scientific", "AB Stable", "MAPS", "Anbang", "Strategic Hotels", "DecoPac", "KCAKE",
                 "Kohlberg", "IBP", "Tyson", "Decatur", "Cerene", "Lachman", "Cerulean", "Greenleaf", "Form 483", "Meat Export Federation"):
        out.append(word)
    return out


@pytest.mark.parametrize("case", list(C.V))
@pytest.mark.parametrize("version", ["RENAMED", "FLIPPED"])
def test_renamed_and_flipped_carry_no_clue_to_the_real_case(case, version):
    sent = everything_sent(case, version)
    found = [x for x in real_clues(case) if x in sent and x not in C.V[case]["RENAMED"].values()]
    assert not found, (case, version, found)


def test_the_leis_are_valid_neutral_and_distinct(mod):
    leis = [x for g in C.LEIS.values() for x in g.values()]
    assert all(mod._lei_ok(x) for x in leis) and len(set(leis)) == len(leis)
    assert not any(code in x for x in leis for code in ("EVAL", "AKN", "CHN", "ABS", "SNP", "IBP"))


@pytest.mark.parametrize("case", list(C.V))
@pytest.mark.parametrize("version", B.VERSIONS)
def test_page_text_carries_the_lei_but_no_disclaimer(case, version):
    for name, body in pages(case, version).items():
        t = text_of(body)
        assert B.values(case, version)["lei"] in t, (case, version, name)
        for word in ("testing", "back-test", "Back-test", "MAC Desk", "Brilliant Nodes", "restates", "invented"):
            assert word not in t, (case, version, name, word)
        assert B.DISCLAIMER in body  # still shown to people, by the style sheet


def test_page_paths_name_no_case():
    codes = {B.code(c, v) for c in C.V for v in B.VERSIONS}
    assert len(codes) == 15 and all(re.fullmatch(r"[0-9a-f]{10}", x) for x in codes)
    assert not any(x.upper() in lei for x in codes for g in C.LEIS.values() for lei in g.values())  # no link between a folder and an LEI


def test_abstable_consents_real_is_asked_after_the_changes_flipped_before():
    c = next(x for x in C.CASES if x["id"] == "abstable-cov")
    real, flipped = B.consents(c, "REAL")[0], B.consents(c, "FLIPPED")[0]
    assert real["state"] == "REFUSED" and real["asked"] > "2020-03-24" and real["decided"] == ""
    acted = datetime.strptime(C.V["abstable"]["RENAMED"]["acted"], "%d %B %Y").strftime("%Y-%m-%d")
    assert flipped["state"] == "GRANTED" and flipped["asked"] < flipped["decided"] < acted
    assert all(w not in x["text"].upper().split() for x in (real, flipped) for w in ("GRANTED", "DEEMED", "REFUSED", "PENDING"))


# ------------------------------------------------------------------ the probe receives what the runner sends


@pytest.fixture
def probe(direct_vm, direct_deploy, direct_alice):
    direct_vm.warp(datetime.fromtimestamp(T0, timezone.utc).isoformat().replace("+00:00", "Z"))
    direct_vm.sender = direct_alice
    p = direct_deploy("contracts/probe_v2.py")
    return direct_vm, p


def answer_for(c: dict, want: str) -> str:
    """A canned model answer that maps to `want` through the contract's own code."""
    if c["kind"] == "REPRESENTATION":
        st = ("UNTRUE", "LASTING", "COMPANY_SPECIFIC") if want == "BREACH" else ("TRUE", "NOT_SHOWN", "NOT_SHOWN")
        return json.dumps({"promises": [{"type": r, "status": st[0], "effect": st[1], "cause": st[2]} for r in c["reps"]]})
    if c["kind"] == "COVENANT":
        return json.dumps({"breached": c["covenants"] if want == "BREACH" else []})
    return json.dumps({"cause": "COMPANY_SPECIFIC", "outlook": "LASTING" if want == "MAE" else "TEMPORARY"})


@pytest.mark.parametrize("cid", [c["id"] for c in C.CASES])
@pytest.mark.parametrize("version", B.VERSIONS)
def test_the_probe_rules_each_run_on_exactly_the_runners_inputs(probe, cid, version):
    vm, p = probe
    c = next(x for x in C.CASES if x["id"] == cid)
    j = next(x for x in B.jobs_for(c) if x["version"] == version)
    t = B.terms(c, version, "0x" + "22" * 20, T0 + 3600)
    fn, args = B.call_for(c, j, t)
    vm.clear_mocks()
    for name, body in pages(c["case"], version).items():
        vm.mock_web("^" + re.escape(B.url(c["case"], version, name)) + "$", {"status": 200, "body": text_of(body)})
    n = B.values(c["case"], version)
    must = [re.escape(n["target"]), re.escape(n["lei"])]
    if fn == "judge_condition":
        must += [re.escape(f"SIGNING (the buyer funded the escrow): {n['signed']} UTC"), re.escape(f"THIS CLAIM WAS FILED: {n['filed']} UTC")]
        must += [r"Filing 1, named by the buyer:\n"]
        for x in B.consents(c, version):
            must += [re.escape(f"made {x['asked']} UTC: {x['state']}") + (re.escape(f" at {x['decided']} UTC") if x["decided"] else r"\.")]
    else:
        must += [re.escape(f"Quarter ended {B.periods(c['case'], version)[1]}:")]
    vm.mock_llm(r"(?s)" + "".join(f"(?=.*{m})" for m in must) + r".*", answer_for(c, j["expected"]))
    out = getattr(p, fn)(*args)
    assert out.get("verdict") == j["expected"], (cid, version, out)
