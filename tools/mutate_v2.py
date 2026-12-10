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
    ("filings about another company read", 'if not any(_has_token(ln, low) for ln in _lines(page)):\n            return "F_WRONG_PAGE"',
     'if False:\n            return "F_WRONG_PAGE"'),
    ("dark filings read", 'if not _lines(page):\n            return "F_DARK"', 'if False:\n            return "F_DARK"'),
    ("seller's filings dropped", 'return list(f.get("buyer", [])) + [u for u in f.get("seller", []) if u not in f.get("buyer", [])]',
     'return list(f.get("buyer", []))'),
    ("filings not fenced safely", 'fsafe = [(u, _fence_safe(x)) for u, x in filings]\n    begin, end, tag = _fences([reg]',
     'fsafe = list(filings)\n    begin, end, tag = _fences([reg]'),
    ("consent texts outside the evidence cap", ' + sum(len(x["text"]) for x in consents) > EVIDENCE_CHARS:', " > EVIDENCE_CHARS:"),
    # representation verdicts
    ("material standard ignored", 'if t["rep_standard"] == "MATERIAL":\n        return "BREACH"', 'if False:\n        return "BREACH"'),
    ("remediable breach counts", 'if ef == "LASTING" and ca != "NOT_SHOWN" and _verdict_of(t, ca, excess) == "MAE":',
     'if ca != "NOT_SHOWN" and _verdict_of(t, ca, excess) == "MAE":'),
    ("carve-outs ignored for representations", 'if ef == "LASTING" and ca != "NOT_SHOWN" and _verdict_of(t, ca, excess) == "MAE":',
     'if ef == "LASTING" and ca != "NOT_SHOWN":'),
    ("unknown cause helps the buyer", 'if ef == "LASTING" and ca != "NOT_SHOWN" and _verdict_of(t, ca, excess) == "MAE":',
     'if ef == "LASTING" and (ca == "NOT_SHOWN" or _verdict_of(t, ca, excess) == "MAE"):'),
    # Not a mutant: 'if not ty or ty not in t["representations"]' -> 'if not ty' is equivalent, because the verdict reads only the
    # deal's own representations from what is kept (tested by test_promises_outside_the_deal_do_not_count).
    ("out-of-form status tolerated", 'if not st:\n            return ""', 'if not st:\n            continue'),
    # covenant verdicts
    ("covenants outside the deal counted", 'hit = [x for x in (_token(i, COVENANTS) for i in items) if x and x in t["covenants"]]',
     'hit = [x for x in (_token(i, COVENANTS) for i in items) if x]'),
    ("covenant answer not a list tolerated", 'if not isinstance(items, list):\n        return ""\n    hit', 'if not isinstance(items, list):\n        items = []\n    hit'),
    # consents
    ("pending requests shown as consents", 'if now < w["until"]:\n                    continue', 'if now < w["until"]:\n                    pass'),
    ("unanswered requests not deemed", 'st = "DEEMED"', 'st = "REFUSED"'),
    ("late consent answers accepted", 'if now >= w["until"]:\n            raise gl.vm.UserError(f"the answer was due', 'if False:\n            raise gl.vm.UserError(f"the answer was due'),
    ("anyone may answer a request", 'if self._me() != d["buyer"]:\n            raise gl.vm.UserError("only the buyer can answer a request',
     'if False:\n            raise gl.vm.UserError("only the buyer can answer a request'),
    ("unlimited requests", "if len(d[\"waivers\"]) >= MAX_WAIVERS:", "if False:"),
    # expected harm
    ("expected harm without the forward-looking term", 'if not t.get("forward_looking") or refusal == "SIZE":', 'if refusal == "SIZE":'),
    ("expected harm on a short quarter", 'if not rk["size"]:\n            return "SIZE", f"quarter {k}\'s {t[\'metric\']} changed {_pct(rk[\'change_bps\'])}, short of a {_pct(t[\'size_bps\'])} decline", [k], False, "MAE"',
     'if False:\n            return "SIZE", f"quarter {k}\'s {t[\'metric\']} changed {_pct(rk[\'change_bps\'])}, short of a {_pct(t[\'size_bps\'])} decline", [k], False, "MAE"'),
    ("expected harm on an unfinalized quarter", 'if not rk["marked"]:\n            return "NOT_FINAL"', 'if False:\n            return "NOT_FINAL"'),
    ("no wait for an earlier quarter's mark", "if r is not None and r[\"kind\"] == \"RESULTS\" and not r[\"marked\"]:\n                    return \"NOT_FINAL\"",
     "if False:\n                    return \"NOT_FINAL\""),
    # Not a mutant: "while j >= 0 and m < q - 1" -> "while j >= 0" is equivalent. A run of q marked quarters at size ending with k
    # is admitted by the full-duration test before this loop runs, so the loop never reaches m = q - 1 with quarter k - m + 1 at size.
    ("min_quarters_expected ignored", "if m >= mq:", "if m >= 1:"),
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
