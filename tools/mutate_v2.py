#!/usr/bin/env python3
"""Mutation check for version 2: break contracts/mac_desk_v2.py on purpose, one change at a time, and confirm that
the direct tests catch every break. Version 1's mutants that still apply to version 2 are run too.

    PYTHONPATH=. python tools/mutate_v2.py [numbers ...] [--jobs 4]

The result is written to examples/mutation-result-v2.txt.
"""
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mutate as v1  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SRC = "contracts/mac_desk_v2.py"
TESTS = ["tests/direct/"]

V2_MUTANTS = [
    # terms
    ("repeated representations allowed", 'p, reps = _type_list(t.get("representations", []), REPRESENTATIONS, MAX_REPS, "representations")',
     'p, reps = "", list(t.get("representations", []))'),
    ("any rep standard", "if reps and std not in REP_STANDARDS:", "if False:"),
    ("disclosure lines may carry fences", 'if not isinstance(x, str) or any(c in x for c in "{}<>`=") or any(ord(c) < 32 for c in x):',
     "if not isinstance(x, str):"),
    ("debt cap unchecked", 'if not isinstance(v, str) or _number_value(v, out["number_format"]) is None:', "if False:"),
    ("min_quarters_expected may equal quarters_required", '_int_in(mq, 1, out["quarters_required"] - 1)', '_int_in(mq, 1, out["quarters_required"])'),
    ("bring-down window may be short", 'if out["representations"] and w["bring_down"] < run:', "if False:"),
    ("bring-down window may open during funding", 'if out["representations"] and _closing_from(out) - w["bring_down"] * 60 < now + w["funding"] * 60:',
     "if False:"),
    ("gap check skips expected-harm quarters", "for k in range(_first_claimable(out), len(oq) - 1):",
     'for k in range(out["quarters_required"] - 1, len(oq) - 1):'),
    # condition claims
    ("representation claims before the bring-down window", 'if kind == "REPRESENTATION" and now < close_at - t["windows"]["bring_down"] * 60:',
     "if False:"),
    ("condition claims after the closing date", "if now >= close_at:\n            return self._refund(me, v, deal, f\"condition claims",
     "if False:\n            return self._refund(me, v, deal, f\"condition claims"),
    ("a decided condition may be claimed again", 'if any(c["state"] == "SETTLED" and c["final"] != "NO_RULING" for c in same):', "if False:"),
    ("unlimited condition refilings", "if len(same) >= MAX_KIND_FILINGS:", "if False:"),
    ("condition claims after a waiver", 'if self._waived(d, now):\n            return self._refund(me, v, deal, "the buyer let a termination right pass',
     'if False:\n            return self._refund(me, v, deal, "the buyer let a termination right pass'),
    ("a condition claim does not need its terms", 'if not (t.get("representations") if kind == "REPRESENTATION" else t.get("covenants")):', "if False:"),
    # filings
    ("filings off the regulator's host", 'if _host_of(u) != host:\n            return f"filing {i} must be on', 'if False:\n            return f"filing {i} must be on'),
    ("repeated filings allowed", 'if u == t["regulator_url"] or u in out:', "if False:"),
    ("more than three filings", "if not isinstance(v, list) or len(v) > MAX_FILINGS:", "if not isinstance(v, list):"),
    ("filings about another company read", 'elif not any(_has_token(ln, low) for ln in _lines(page)):\n            out.append((label, None, "not used: the page does not carry',
     'elif False:\n            out.append((label, None, "not used: the page does not carry'),
    ("dark filings read", 'elif not _lines(page):\n            out.append((label, None, "not used: the page could not be read"))',
     'elif False:\n            out.append((label, None, "not used: the page could not be read"))'),
    ("too-long filings read", 'if too_long:\n            out.append((label, None, f"not used: longer', 'if False:\n            out.append((label, None, f"not used: longer'),
    ("no budget for named filings", "elif used[party] + len(page) > FILINGS_CHARS:", "elif False:"),
    ("one shared budget for both parties' filings", "elif used[party] + len(page) > FILINGS_CHARS:", "elif sum(used.values()) + len(page) > FILINGS_CHARS:"),
    ("filings not labelled with the party that named them", 'label = f"Filing {i + 1}, named by the {party}"', 'label = f"Filing {i + 1}"'),
    ("seller's filings dropped", 'return [("buyer", u) for u in b] + [("seller", u) for u in f.get("seller", []) if u not in b]',
     'return [("buyer", u) for u in b]'),
    ("filings not fenced safely (MAE claims)", 'fsafe = [(lb, _fence_safe(x) if x is not None else None, n) for lb, x, n in filings]\n    begin, end, tag = _fences([x for _k',
     'fsafe = list(filings)\n    begin, end, tag = _fences([x for _k'),
    ("filings not fenced safely (condition claims)", 'fsafe = [(lb, _fence_safe(x) if x is not None else None, n) for lb, x, n in filings]\n    begin, end, tag = _fences([reg]',
     'fsafe = list(filings)\n    begin, end, tag = _fences([reg]'),
    ("filings on a deal with version 1 terms (claim)", 'if filings not in (None, "", "[]") and not _v2_deal(t):', "if False:"),
    ("filings on a deal with version 1 terms (answer)", 'if filings not in (None, "", "[]") and not _v2_deal(_t):', "if False:"),
    ("net earnings is not a version 2 term", ' or t["metric"] not in METRICS[:2])', ")"),
    ("a loss a year ago reads as a missing filing on version 2 deals", ' or (r["reason"] == "N_BASE" and _v2_deal(t))', ""),
    ("seller may answer twice", 'if c["answered_at"]:\n            raise gl.vm.UserError("the seller has already answered")',
     'if False:\n            raise gl.vm.UserError("the seller has already answered")'),
    # representation verdicts
    ("material standard ignored", 'if t["rep_standard"] == "MATERIAL":\n        return "BREACH"', 'if False:\n        return "BREACH"'),
    ("remediable breach counts", 'if ef == "LASTING" and ca != "NOT_SHOWN" and _verdict_of(t, ca, excess) == "MAE":',
     'if ca != "NOT_SHOWN" and _verdict_of(t, ca, excess) == "MAE":'),
    ("carve-outs ignored for representations", 'if ef == "LASTING" and ca != "NOT_SHOWN" and _verdict_of(t, ca, excess) == "MAE":',
     'if ef == "LASTING" and ca != "NOT_SHOWN":'),
    ("unknown cause helps the buyer", 'if ef == "LASTING" and ca != "NOT_SHOWN" and _verdict_of(t, ca, excess) == "MAE":',
     'if ef == "LASTING" and (ca == "NOT_SHOWN" or _verdict_of(t, ca, excess) == "MAE"):'),
    ("promises outside the deal tolerated", 'if not ty or ty not in t["representations"] or ty in seen:', "if not ty or ty in seen:"),
    ("a promise answered twice tolerated", 'if not ty or ty not in t["representations"] or ty in seen:', 'if not ty or ty not in t["representations"]:'),
    ("out-of-form status tolerated", 'if not st:\n            return ""', 'if not st:\n            continue'),
    ("missing effect read as LASTING", 'ef, ca = _given_token(it.get("effect"), EFFECTS), _given_token(it.get("cause"), CAUSES)',
     'ef, ca = _given_token(it.get("effect"), EFFECTS).replace("NOT_SHOWN", "LASTING"), _given_token(it.get("cause"), CAUSES)'),
    ("missing cause read as COMPANY_SPECIFIC", 'ef, ca = _given_token(it.get("effect"), EFFECTS), _given_token(it.get("cause"), CAUSES)',
     'ef, ca = _given_token(it.get("effect"), EFFECTS), _given_token(it.get("cause"), CAUSES).replace("NOT_SHOWN", "COMPANY_SPECIFIC")'),
    ("garbled effect or cause read as NOT_SHOWN", 'if not ef or not ca:\n                return ""', 'if False:\n                return ""'),
    ("garbled effect on a true promise out of form", 'if st == "UNTRUE":  # left out or empty', 'if True:  # left out or empty'),
    ("covenant answer 'none' out of form", 'items = [i for i in items if not _token(i, ("NONE",))]', 'items = list(items)'),
    ("the bring-down asks about signing", "brought down at closing (they must be true now, as the claim is ruled)", "as given at signing"),
    # covenant verdicts
    ("covenants outside the deal counted", 'if any(not x or x not in t["covenants"] for x in hit):', "if any(not x for x in hit):"),
    ("unknown covenant names tolerated", 'if any(not x or x not in t["covenants"] for x in hit):', "if False:"),
    ("covenant answer not a list tolerated", 'if not isinstance(items, list):\n        return ""\n    items = [i for i', 'if not isinstance(items, list):\n        items = []\n    items = [i for i'),
    ("a verdict of another claim kind accepted", 'if r["kind"] == "RULING" and r["verdict"] not in KIND_VERDICTS[kind]:', "if False:"),
    ("covenant exception dropped from the prompt", "unless the buyer consented on the escrow, and {COVENANT_EXCEPTION},", "unless the buyer consented on the escrow,"),
    ("signing date dropped from the prompt", 'SIGNING (the buyer funded the escrow): {info["signed"]} UTC', "SIGNING (the buyer funded the escrow): (not given)"),
    ("distribution cap not written out", "\"{distribution_cap}\", f\"{t['currency_label']} {t['distribution_cap']}\")", '"{distribution_cap}", "")'),
    # consents
    ("consent texts not fenced", "+ f\". The seller's description of the action:\\n{rbegin}\\n{_fence_safe(x['text'])}\\n{rend}\"",
     "+ f\". The seller's description of the action: {x['text']}\""),
    ("record words allowed in a request", 'if words & {"GRANTED", "DEEMED", "REFUSED", "PENDING"}:', "if False:"),
    ("party texts keep look-alikes of '='", "    for e in EQUALS_LOOKALIKES:\n        v = v.replace(e, \"=\")\n", ""),
    ("requests made after the claim counted", 'if w["at"] >= filed:\n                continue', 'if False:\n                continue'),
    ("pending requests shown as consents", 'st, when = ("DEEMED", w["until"]) if w["until"] <= filed else ("PENDING", 0)', 'st, when = ("DEEMED", w["until"])'),
    ("unanswered requests not deemed", 'st, when = ("DEEMED", w["until"]) if w["until"] <= filed else ("PENDING", 0)',
     'st, when = ("REFUSED", w["until"]) if w["until"] <= filed else ("PENDING", 0)'),
    ("answers given after the claim counted", 'if st not in ("GRANTED", "REFUSED") or not when or when >= filed:',
     'if st not in ("GRANTED", "REFUSED") or not when:'),
    ("request texts fenced as evidence", 'rbegin, rend = begin.replace("PAGE", "REQUEST", 1), end.replace("PAGE", "REQUEST", 1)', 'rbegin, rend = begin, end'),
    ("requests in the claim's second counted", 'if w["at"] >= filed:', 'if w["at"] > filed:'),
    ("PENDING allowed in a request", 'if words & {"GRANTED", "DEEMED", "REFUSED", "PENDING"}:', 'if words & {"GRANTED", "DEEMED", "REFUSED"}:'),
    ("look-alike letters allowed in a request", 'if any(ord(ch) > 126 for ch in txt):', 'if False:'),
    ("narrow-consent rule dropped from the prompt",
     "7. A consent covers only the action its request describes, read narrowly: a general request (for example to run the business as the "
     "seller sees fit) consents to no particular action. A DEEMED consent does not cover an action the evidence shows was taken before the "
     "request was made.\n", ""),
    # filings
    ("covenant-only deals are not version 2 deals", 'return bool(t.get("representations") or t.get("covenants") or t.get("forward_looking")',
     'return bool(t.get("representations") or t.get("forward_looking")'),
    ("a filing named by both parties shown twice", '[("seller", u) for u in f.get("seller", []) if u not in b]', '[("seller", u) for u in f.get("seller", [])]'),
    ("refusals shown as consents", 'st, when = w["state"], w.get("decided_at", 0)', 'st, when = w["state"].replace("REFUSED", "GRANTED"), w.get("decided_at", 0)'),
    ("refused requests hidden from the ruling", 'out.append({"state": st, "asked": _fmt(w["at"]), "decided": _fmt(when) if when else "", "text": w["text"]})',
     'out.append({"state": st, "asked": _fmt(w["at"]), "decided": _fmt(when) if when else "", "text": w["text"]}) if st != "REFUSED" else None'),
    ("late consent answers accepted", 'if now >= w["until"]:\n            raise gl.vm.UserError(f"the answer was due', 'if False:\n            raise gl.vm.UserError(f"the answer was due'),
    ("anyone may answer a request", 'if self._me() != d["buyer"]:\n            raise gl.vm.UserError("only the buyer can answer a request',
     'if False:\n            raise gl.vm.UserError("only the buyer can answer a request'),
    ("consent requests after the deal ended", 'raise gl.vm.UserError(f"the deal is {d[\'state\']}")\n        if self._me() != d["seller"]:\n            raise gl.vm.UserError("only the seller can ask',
     'pass\n        if self._me() != d["seller"]:\n            raise gl.vm.UserError("only the seller can ask'),
    ("unlimited requests", "if len(d[\"waivers\"]) >= MAX_WAIVERS:", "if False:"),
    ("terms cap back to 5000", "MAX_TERMS_CHARS = 9000", "MAX_TERMS_CHARS = 5000"),
    # expected harm
    ("expected harm without the forward-looking term", 'if not t.get("forward_looking") or refusal == "SIZE":', 'if refusal == "SIZE":'),
    ("expected harm on a short quarter", 'if not rk["size"]:\n            return "SIZE", f"quarter {k}\'s {t[\'metric\']} changed {_pct(rk[\'change_bps\'])}, short of a {_pct(t[\'size_bps\'])} decline", [k], False, "MAE"',
     'if False:\n            return "SIZE", f"quarter {k}\'s {t[\'metric\']} changed {_pct(rk[\'change_bps\'])}, short of a {_pct(t[\'size_bps\'])} decline", [k], False, "MAE"'),
    ("expected harm on an unfinalized quarter", 'if not rk["marked"]:\n            return "NOT_FINAL"', 'if False:\n            return "NOT_FINAL"'),
    ("no wait for an earlier quarter's mark", "for j in range(max(0, k - q + 1), k):\n                r = d[\"readings\"].get(str(j))\n                if r is not None and r[\"kind\"] == \"RESULTS\" and not r[\"marked\"]:",
     "for j in range(max(0, k - q + 1), k):\n                r = d[\"readings\"].get(str(j))\n                if False:"),
    ("expected harm files short instead of waiting (quarters_required 3 or more)", "else:  # likewise for the earlier quarters an expected-harm claim could use",
     "elif False:  # likewise for the earlier quarters an expected-harm claim could use"),
    # Not a mutant here: dropping the "break" at a quarter short of size only makes the claim wait longer, and only with
    # quarters_required of 4 or more (with 3 the loop looks at one quarter); the test terms have three quarters.
    # Not a mutant: "while j >= 0 and m < q - 1" -> "while j >= 0" is equivalent. A run of q marked quarters at size ending with k
    # is admitted by the full-duration test before this loop runs, so the loop never reaches m = q - 1 with quarter k - m + 1 at size.
    ("min_quarters_expected ignored", "if m >= mq:", "if m >= 1:"),
    ("expected harm on an early quarter", 'if k < mq - 1:\n            return "EARLY_QUARTER"', 'if False:\n            return "EARLY_QUARTER"'),
    ("outlook ignored", 'if outlook != "LASTING":\n        return "NOT_MAE"', 'if False:\n        return "NOT_MAE"'),
    ("missing outlook tolerated", "if not c or not o:", "if not c:"),
    ("expected claims do not use up their quarter", 'if c.get("kind", "MAE") in ("MAE", "EXPECTED") and c["state"] != "REFUSED"',
     'if c.get("kind", "MAE") in ("MAE",) and c["state"] != "REFUSED"'),
    ("MAE claims with filings judged without them", 'if kind == "MAE" and not urls:', 'if kind == "MAE":'),
    # settlement
    ("a breach does not open the termination right", 'if final in TOP:\n            d["term_until"], d["term_reason"]',
     'if final == "MAE":\n            d["term_until"], d["term_reason"]'),
    ("a lapsed breach right is not a waiver", 'return d["term_reason"] in ("MAE", "REPRESENTATION", "COVENANT") and now >= d["term_until"]',
     'return d["term_reason"] == "MAE" and now >= d["term_until"]'),
    ("bond to the seller on NO_BREACH lost", 'to = d["seller"] if final in BOTTOM else d["buyer"]', 'to = d["seller"] if final == "NOT_MAE" else d["buyer"]'),
    # version 1's mutants whose code version 2 rewrote
    ("v1 equivalent: a lapsed missing-results right waives claims", 'return d["term_reason"] in ("MAE", "REPRESENTATION", "COVENANT") and now >= d["term_until"]',
     'return d["term_until"] > 0 and now >= d["term_until"]'),
    ("v1 equivalent: the ruling reads only the last quarter", 'return _consensus_ruling(t, c["quarters"], facts, c["excess_all"], texts)',
     'return _consensus_ruling(t, [c["k"]], facts, c["excess_all"], texts)'),
    ("expected-harm ruling reads only the last quarter", 'ks, ex = c["quarters"], c["excess_all"]', 'ks, ex = [c["k"]], c["excess_all"]'),
    ("v1 equivalent: winner may appeal", 'loser = d["seller"] if c["ruling"]["verdict"] in TOP else d["buyer"]',
     'loser = d["buyer"] if c["ruling"]["verdict"] in TOP else d["seller"]'),
    ("v1 equivalent: claim bond to the seller on UNCLEAR", 'to = d["seller"] if final in BOTTOM else d["buyer"]', 'to = d["buyer"] if final in TOP else d["seller"]'),
    ("v1 equivalent: a decided claim opens no termination window",
     'd["term_until"], d["term_reason"] = now + t["windows"]["termination"] * 60, TERM_REASON[c.get("kind", "MAE")]', "pass"),
    ("appeal loser wrong on BREACH", 'loser = d["seller"] if c["ruling"]["verdict"] in TOP else d["buyer"]',
     'loser = d["seller"] if c["ruling"]["verdict"] == "MAE" else d["buyer"]'),
]


def replace_nth(src: str, old: str, new: str, nth: int) -> str:
    at = -1
    for _ in range(nth):
        at = src.index(old, at + 1)
    return src[:at] + new + src[at + len(old):]


def run(i, label, src, old, new, nth, tmp, env):
    path = tmp / f"mutant_{i}_mac_desk_v2.py"  # the version 2 tests run only on a file so named
    path.write_text(replace_nth(src, old, new, nth))
    r = subprocess.run([sys.executable, "-m", "pytest", *TESTS, "-q", "-x", "-p", "no:cacheprovider"],
                       cwd=ROOT, env={**env, "MD_CONTRACT": str(path)}, capture_output=True, text=True)
    return i, label, r.returncode != 0


def main() -> int:
    args = sys.argv[1:]
    jobs = int(args[args.index("--jobs") + 1]) if "--jobs" in args else 4
    only = [a for a in args if a[:1].isdigit() and (args.index(a) == 0 or args[args.index(a) - 1] != "--jobs")]
    src = (ROOT / SRC).read_text()
    env = {**os.environ, "PYTHONPATH": str(ROOT)}
    tmp = Path(tempfile.mkdtemp(prefix="md2-mutants-"))
    todo, skipped = [], []
    allm = [(f"v1: {lb}", o, n) for lb, o, n in v1.MUTANTS] + V2_MUTANTS
    for i, (label, old, new) in enumerate(allm, 1):
        n = src.count(old)
        if n == 2 and label.startswith("v1: "):  # code version 2 repeats (for condition or expected-harm claims): break each copy in turn
            for tag, nth in (("a", 1), ("b", 2)):
                if not only or f"{i}{tag}" in only or str(i) in only:
                    todo.append((f"{i}{tag}", f"{label} (copy {nth})", old, new, nth))
            continue
        if only and str(i) not in only:
            continue
        if n != 1:
            if label.startswith("v1: "):
                skipped.append(f"{i} {label} (rewritten in version 2; see its v1 equivalent)")
                continue
            print(f"SETUP ERROR  {i} {label}: pattern found {n} times")
            return 2
        todo.append((str(i), label, old, new, 1))
    lines = []
    with ThreadPoolExecutor(max_workers=jobs) as ex:
        futs = [ex.submit(run, i, label, src, old, new, nth, tmp, env) for i, label, old, new, nth in todo]
        for f in futs:
            i, label, ok = f.result()
            line = f"{'caught ' if ok else 'MISSED '} {i:>4} {label}"
            print(line, flush=True)
            lines.append((ok, line))
    caught = sum(1 for ok, _l in lines if ok)
    missed = [l for ok, l in lines if not ok]
    summary = f"{caught} of {len(lines)} mutants caught" + (": missed " + "; ".join(m.split(None, 2)[2] for m in missed) if missed else "")
    for s in skipped:
        print("skipped", s)
    print(summary)
    if not only:
        (ROOT / "examples" / "mutation-result-v2.txt").write_text(
            "\n".join(l for _o, l in lines) + "\n" + "".join(f"skipped {s}\n" for s in skipped) + summary + "\n")
    return 0 if caught == len(lines) else 1


if __name__ == "__main__":
    sys.exit(main())
