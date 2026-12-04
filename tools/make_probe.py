#!/usr/bin/env python3
"""Build contracts/probe_judgment.py from contracts/mac_desk.py: every helper of the
contract, unchanged (the same judgment prompt, the same evidence rules, the same
verdict mapping and the same consensus function), and a small Probe contract that
rules on given terms, quarter and facts without a deal. Throwaway; test only."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
src = (ROOT / "contracts" / "mac_desk.py").read_text()
head = src[: src.index("class MacDesk(gl.Contract):")]
head = head.replace('"""\nMAC Desk: acquisition escrows', '"""\nPROBE built by tools/make_probe.py from contracts/mac_desk.py (helpers unchanged).\nMAC Desk: acquisition escrows', 1)
probe = '''class Probe(gl.Contract):
    results: TreeMap[str, str]
    count: u256

    def __init__(self):
        self.count = u256(0)

    @gl.public.write
    def judge(self, terms_json: str, quarter: int, facts: str, excess_all: bool, texts_json: str) -> dict:
        """Rule once with MAC Desk's own consensus function on a deal's terms (as opened), without a deal."""
        t = json.loads(terms_json)
        texts = [tuple(x) for x in json.loads(texts_json)]
        ks = list(range(quarter - int(t["quarters_required"]) + 1, quarter + 1))  # the quarters a claim ending here covers
        r = _consensus_ruling(t, ks, facts, excess_all, texts)
        i = int(self.count)
        self.results[str(i)] = _canonical(r)
        self.count = u256(i + 1)
        return r

    @gl.public.view
    def get_result(self, i: int) -> dict:
        return json.loads(self.results[str(i)])
'''
(ROOT / "contracts" / "probe_judgment.py").write_text(head + probe)
print("contracts/probe_judgment.py")
