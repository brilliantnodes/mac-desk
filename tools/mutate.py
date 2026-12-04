#!/usr/bin/env python3
"""Mutation check (the pattern of NAV Desk's tools/mutate.py): break contracts/mac_desk.py on
purpose, one change at a time, and confirm that the direct tests catch every break.

    PYTHONPATH=. /home/claude/lcc-venv02/bin/python tools/mutate.py [numbers ...] [--jobs 4]

Each mutant is written to a temporary file and the tests are pointed at it with
MD_CONTRACT; the contract itself is never modified. The result is written to
examples/mutation-result.txt.
"""
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = "contracts/mac_desk.py"
TESTS = ["tests/direct/"]

MUTANTS = [
    # terms
    ("LEI check digits not checked", "return int(num) % 97 == 1", "return True"),
    ("buyer may be the seller", "if buyer == seller:", "if False:"),
    ("results may be off the regulator's host", 'if _host_of(out["results_url_template"]) != _host_of(out["regulator_url"]):', "if False:"),
    ("one quarter enough", 'qr = _int_in(t["quarters_required"], 2, 4)', 'qr = _int_in(t["quarters_required"], 1, 4)'),
    ("funding may run past the first results", 'if now + out["windows"]["funding"] * 60 > first:', "if False:"),
    ("no gap check", "if _q_time(out, k + 1) - _q_time(out, k) < run * 60:", "if False:"),
    ("unexplained cause unchecked", 'if t["unexplained_cause"] not in UNEXPLAINED:', "if False:"),
    ("bond above the price allowed", "if v is None or not lo <= v <= price:", "if v is None or not lo <= v:"),
    # reading
    ("no publisher anchor", 'if not _anchored(lines, t["target_name"]):\n        return {"kind": "NONE", "reason": "N_WRONG_PAGE"',
     'if False:\n        return {"kind": "NONE", "reason": "N_WRONG_PAGE"'),
    ("period end not checked", 'if i <= 0 or _parse_date(s[:i]) != t["quarters"][k]["period_end"]:', "if i <= 0:"),
    ("prior year read as the same year", 'year = int(t["quarters"][k]["period_end"][:4]) - 1', 'year = int(t["quarters"][k]["period_end"][:4])'),
    ("duplicate results lines allowed", 'if len(found) > 1:\n        return {"kind": "NONE", "reason": "N_DUPLICATE"', 'if False:\n        return {"kind": "NONE", "reason": "N_DUPLICATE"'),
    ("status words on other LEI lines ignored", 'if any(_status_word(x, t["target_name"]) for x, h in hits if h is None) or', "if False or"),
    ("headline status words ignored", 'or any(_status_word(x, t["target_name"]) for x in head):', ":"),
    ("the target's own name not taken out", "if nw:\n        i, out = 0, []", "if False:\n        i, out = 0, []"),
    ("peer status words ignored", 'if any(_status_word(ln, t["peer_index_name"]) for ln in lines):', "if False:"),
    ("footnote marks ignored", 'if marks and any(tok.strip("():,;") in marks or tok in marks for tok in ln.split(" ")):', "if False:"),
    ("zero base allowed", "if n0 <= 0:", "if n0 < 0:"),
    ("peer page not anchored", 'if not _anchored(lines, t["peer_index_name"]):', "if False:"),
    ("peer duplicates allowed", 'if len(vals) > 1:\n        return "P_DUPLICATE", 0', 'if False:\n        return "P_DUPLICATE", 0'),
    ("percent decimals not checked", "if not dot or len(frac) != 1 or", "if not dot or"),
    ("size off by one", "return (n0 - n1) * 10000 >= t[\"size_bps\"] * n0", "return (n0 - n1) * 10000 > t[\"size_bps\"] * n0"),
    ("excess compares with the margin only", 'return (n1 - n0) * 10000 <= (pm - t["size_bps"]) * n0', "return (n1 - n0) * 10000 <= pm * n0"),
    ("excess off by one", 'return (n1 - n0) * 10000 <= (pm - t["size_bps"]) * n0', 'return (n1 - n0) * 10000 < (pm - t["size_bps"]) * n0'),
    ("validator accepts any reading", "return leader == _check_reading(_read_quarter(t, k))", "return True"),
    ("reading posts no finality mark", '        self._post(deal, "reading", k, _reading_hash(deal, k, rec))\n', ""),
    # claims
    ("anyone may claim", 'if me != d["buyer"]:\n            return self._refund(me, v, deal, "only the buyer can claim', 'if False:\n            return self._refund(me, v, deal, "only the buyer can claim'),
    ("any bond accepted", 'if v != int(t["claim_bond_wei"]):', "if False:"),
    ("unfinalized readings admitted", 'if not d["readings"][str(j)]["marked"]:', "if False:"),
    ("duration not checked", 'for j in ks:\n            rj = d["readings"][str(j)]\n            if not rj["size"]:', 'for j in []:\n            rj = d["readings"][str(j)]\n            if not rj["size"]:'),
    ("claimed quarter size not checked", 'if not rk["size"]:', "if False:"),
    ("earlier quarters may be claimed again", "if k <= last:", "if k < last:"),
    ("claims during a termination right", 'if now < d["term_until"]:\n            return self._refund(me, v, deal, "a termination window is running', 'if False:\n            return self._refund(me, v, deal, "a termination window is running'),
    ("claims after an MAE waiver", 'if self._waived(d, now):\n            return self._refund(', 'if False:\n            return self._refund('),
    ("a lapsed missing-results right waives claims", 'return d["term_reason"] == "MAE" and now >= d["term_until"]', 'return d["term_until"] > 0 and now >= d["term_until"]'),
    ("peer failure counts as missing results", 'if r is not None and r.get("target_seen"):', "if False:"),
    ("missing results reportable at any time", 'if now >= _report_until(t, k):\n            raise', 'if False:\n            raise'),
    ("close ignores an unread quarter's report window", 'and k not in d["missing"] and now < _report_until(t, k):', 'and False:'),
    ("excess of one quarter enough", 'c["excess_all"] = all(d["readings"][str(x)]["excess"] for x in ks)', 'c["excess_all"] = any(d["readings"][str(x)]["excess"] for x in ks)'),
    # ruling
    ("company-specific is not MAE", 'if cause == "COMPANY_SPECIFIC":\n        return "MAE"', 'if cause == "COMPANY_SPECIFIC":\n        return "UNCLEAR"'),
    ("unexplained cause ignores the term", 'return t["unexplained_cause"]', 'return "UNCLEAR"'),
    ("excluded outright treated as disproportionate", 'if t["carve_outs"][cause] == "EXCLUDED":\n        return "NOT_MAE"', 'if False:\n        return "NOT_MAE"'),
    ("disproportion ignored", 'return "MAE" if excess_all else "NOT_MAE"', 'return "NOT_MAE"'),
    ("validator accepts any verdict", "return leader == _check_ruling(_rule_read(t, ks, facts, excess_all, texts))", "return True"),
    ("register page not required to hold the LEI", 'if not any(_has_token(ln, low) for ln in _lines(reg)):', "if False:"),
    ("page text reaches the prompt unfenced", "    safe = [(k, _fence_safe(page)) for k, page in pages]\n    reg = _fence_safe(reg)", "    safe = list(pages)"),
    ("fences carry no tag", 'begin, end = PAGE_BEGIN.replace("PAGE", f"PAGE {tag}"), PAGE_END.replace("PAGE", f"PAGE {tag}")', "begin, end = PAGE_BEGIN, PAGE_END"),
    ("look-alike '=' kept", "    for e in EQUALS_LOOKALIKES:\n        s = s.replace(e, \"=\")", "    pass"),
    ("evidence of a ruling uncapped", "if sum(len(x) for _k, x in pages) + len(reg) > EVIDENCE_CHARS:", "if False:"),
    ("pages of any size", "    if len(text) > PAGE_CHARS:\n        return \"\", True", "    if False:\n        return \"\", True"),
    ("a ruling reads from quarter 0", "    for k in ks:\n        page, _m, too_long = _fetch(", "    for k in range(0, ks[-1] + 1):\n        page, _m, too_long = _fetch("),
    ("the appeal reads only the last quarter", '_consensus_ruling(t, c["quarters"], _facts(t, c["quarters"], d["readings"]), c["excess_all"], self._texts(c, True))',
     '_consensus_ruling(t, [c["k"]], _facts(t, c["quarters"], d["readings"]), c["excess_all"], self._texts(c, True))'),
    ("rule 6 loses 'read together'", "6. Read the announcements together, oldest first: a later one may continue an event that an earlier one describes. ", "6. "),
    ("a claim with no ruling uses up its quarter", ' and c.get("final") != "NO_RULING"], default=-1)', "], default=-1)"),
    ("only the last quarter's announcement judged", "    for k in ks:\n        page, _m, too_long = _fetch(", "    for k in ks[-1:]:\n        page, _m, too_long = _fetch("),
    ("announcements not required to hold the LEI", "        if not any(_has_token(ln, low) for ln in _lines(page)):\n            return \"E_WRONG_PAGE\"", "        if False:\n            return \"E_WRONG_PAGE\""),
    ("rule before the answer window", 'if now < c["response_until"] and not c["answered_at"]:', "if False:"),
    ("ruling posts no mark", '        self._post(deal, "ruling", c["j"], _ruling_hash(deal, c["j"], "ruling", c["ruling"]))\n        return {"ok": True, "deal": deal, "claim": c["j"], "verdict"',
     '        return {"ok": True, "deal": deal, "claim": c["j"], "verdict"'),
    # appeal and settlement
    ("winner may appeal", 'loser = d["seller"] if c["ruling"]["verdict"] == "MAE" else d["buyer"]', 'loser = d["buyer"] if c["ruling"]["verdict"] == "MAE" else d["seller"]'),
    ("settle before the appeal window ends", 'if now < c["appeal_until"]:\n                raise', 'if False:\n                raise'),
    ("settle without the ruling's mark", 'if not c["ruling"]["marked"]:\n                raise gl.vm.UserError("the ruling is not finalized yet', 'if False:\n                raise gl.vm.UserError("the ruling is not finalized yet'),
    ("claim bond to the seller on UNCLEAR", 'to = d["seller"] if final == "NOT_MAE" else d["buyer"]', 'to = d["buyer"] if final == "MAE" else d["seller"]'),
    ("appeal win measured the wrong way", 'won = second > first if a["by_role"] == "buyer" else second < first', 'won = second < first if a["by_role"] == "buyer" else second > first'),
    ("lapsed appeal bond to the other side", 'ato, a["outcome"] = a["by"], "LAPSED"', 'ato, a["outcome"] = (d["seller"] if a["by"] == d["buyer"] else d["buyer"]), "LAPSED"'),
    ("MAE opens no termination window", 'd["term_until"], d["term_reason"] = now + t["windows"]["termination"] * 60, "MAE"', "pass"),
    # termination and closing
    ("anyone terminates", 'if self._me() != d["buyer"]:\n            raise gl.vm.UserError("only the buyer can terminate")', 'if False:\n            raise gl.vm.UserError("only the buyer can terminate")'),
    ("terminate after the window", 'if now >= d["term_until"]:\n            raise gl.vm.UserError("no termination right is open', 'if not d["term_until"]:\n            raise gl.vm.UserError("no termination right is open'),
    ("close beside an open claim", 'if self._open_claim(d) is not None:\n            raise gl.vm.UserError("a claim is open: settle it first")\n        if now < d["term_until"]:',
     'if False:\n            raise gl.vm.UserError("a claim is open: settle it first")\n        if now < d["term_until"]:'),
    ("close before the closing date", "            if now < _closing_from(t):\n                raise", "            if False:\n                raise"),
    ("close during a termination right", 'if now < d["term_until"]:\n            raise gl.vm.UserError(f"the buyer may terminate until', 'if False:\n            raise gl.vm.UserError(f"the buyer may terminate until'),
    ("closing pays the buyer", 'self._credit(d["seller"], price)\n        how =', 'self._credit(d["buyer"], price)\n        how ='),
    ("report missing for a read quarter", 'if r is not None and r["kind"] == "RESULTS":\n            raise gl.vm.UserError(f"quarter {k} was read")', 'if False:\n            raise gl.vm.UserError(f"quarter {k} was read")'),
    ("void a funded deal", 'if d["state"] != "FUNDING":\n            raise gl.vm.UserError(f"the deal is {d[\'state\']}: only an unfunded deal can be voided")',
     'if False:\n            raise gl.vm.UserError(f"the deal is {d[\'state\']}: only an unfunded deal can be voided")'),
    ("fund with any amount", 'if v != int(t["price_wei"]):', "if False:"),
    ("withdraw more than credited", "if not 0 < amount <= have:", "if not 0 < amount:"),
    ("anyone posts a finality mark", 'if gl.message.sender_address != gl.message.contract_address:\n            raise gl.vm.UserError("only this contract can mark finality',
     'if False:\n            raise gl.vm.UserError("only this contract can mark finality'),
]


def run(i, label, src, old, new, tmp, env):
    path = tmp / f"mutant_{i:03d}.py"
    path.write_text(src.replace(old, new))
    r = subprocess.run([sys.executable, "-m", "pytest", *TESTS, "-q", "-x", "-p", "no:cacheprovider"],
                       cwd=ROOT, env={**env, "MD_CONTRACT": str(path)}, capture_output=True, text=True)
    return i, label, r.returncode != 0


def main() -> int:
    args = sys.argv[1:]
    jobs = int(args[args.index("--jobs") + 1]) if "--jobs" in args else 4
    only = [a for a in args if a.isdigit() and (args.index(a) == 0 or args[args.index(a) - 1] != "--jobs")]
    src = (ROOT / SRC).read_text()
    env = {**os.environ, "PYTHONPATH": str(ROOT)}
    tmp = Path(tempfile.mkdtemp(prefix="md-mutants-"))
    todo = []
    for i, (label, old, new) in enumerate(MUTANTS, 1):
        if only and str(i) not in only:
            continue
        n = src.count(old)
        if n != 1:
            print(f"SETUP ERROR  {i} {label}: pattern found {n} times")
            return 2
        todo.append((i, label, old, new))
    lines = []
    with ThreadPoolExecutor(max_workers=jobs) as ex:
        futs = [ex.submit(run, i, label, src, old, new, tmp, env) for i, label, old, new in todo]
        for f in futs:
            i, label, ok = f.result()
            line = f"{'caught ' if ok else 'MISSED '} {i:3d} {label}"
            print(line, flush=True)
            lines.append((ok, line))
    caught = sum(1 for ok, _l in lines if ok)
    missed = [l for ok, l in lines if not ok]
    summary = f"{caught} of {len(lines)} mutants caught" + (": missed " + "; ".join(m.split(None, 2)[2] for m in missed) if missed else "")
    print(summary)
    if not only:
        (ROOT / "examples" / "mutation-result.txt").write_text("\n".join(l for _o, l in lines) + "\n" + summary + "\n")
    return 0 if caught == len(lines) else 1


if __name__ == "__main__":
    sys.exit(main())
