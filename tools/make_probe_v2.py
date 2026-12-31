#!/usr/bin/env python3
"""Build contracts/probe_v2.py from contracts/mac_desk_v2.py: every helper of the contract, unchanged (the same
terms check, evidence rules, prompts, verdict mapping and consensus function), and a small Probe contract that rules
on given terms without a deal. Used by tools/backtest.py for the real-case back-test. Throwaway; test only."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
src = (ROOT / "contracts" / "mac_desk_v2.py").read_text()
head = src[: src.index("class MacDesk(gl.Contract):")]
head = head.replace('"""\n', '"""\nPROBE built by tools/make_probe_v2.py from contracts/mac_desk_v2.py (helpers unchanged).\n', 1)
probe = '''def _named(urls_json: str) -> list:
    """Filings as [(party, url)]: a pair [party, url], or a bare url named by the buyer."""
    out = []
    for x in json.loads(urls_json):
        party, u = (x[0], x[1]) if isinstance(x, list) else ("buyer", x)
        if party not in ("buyer", "seller") or not isinstance(u, str):
            raise gl.vm.UserError("filings")
        out.append((party, u))
    return out


class Probe(gl.Contract):
    results: TreeMap[str, str]
    count: u256
    clock: u256

    def __init__(self):
        self.count = u256(0)
        self.clock = u256(0)

    def _terms(self, terms_json: str) -> dict:
        now = _to_micros(gl.message_raw["datetime"]) // 10**6
        problem, t = _terms_problem(terms_json, now, gl.message.sender_address.as_hex.lower())
        if problem:
            raise gl.vm.UserError(problem)
        return t

    def _keep(self, r: dict) -> dict:
        i = int(self.count)
        self.results[str(i)] = _canonical(r)
        self.count = u256(i + 1)
        return r

    @gl.public.write
    def judge_condition(self, terms_json: str, kind: str, info_json: str, urls_json: str, texts_json: str, consents_json: str,
                        excess: bool) -> dict:
        """A REPRESENTATION or COVENANT ruling with MAC Desk v2's own consensus function, on terms checked as open_deal checks them."""
        t = self._terms(terms_json)
        if kind not in CONDITION_KINDS:
            raise gl.vm.UserError("kind")
        info = json.loads(info_json)
        urls = _named(urls_json)
        texts = [tuple(x) for x in json.loads(texts_json)]
        consents = json.loads(consents_json)
        return self._keep(_consensus_of(lambda: _rule_condition(t, kind, info, urls, texts, consents, excess), kind))

    @gl.public.write
    def judge_expected(self, terms_json: str, ks_json: str, readings_json: str, texts_json: str, urls_json: str, expected: bool,
                       consents_json: str = "[]") -> dict:
        """An expected-harm (or MAE-with-filings) ruling: facts and the excess flag computed by the contract's own helpers from the figures."""
        t = self._terms(terms_json)
        ks = json.loads(ks_json)
        rd = json.loads(readings_json)
        facts = _facts(t, ks, rd)
        ex = all(_excess(t, rd[str(k)]["n1"], rd[str(k)]["n0"], rd[str(k)]["pm"]) for k in ks)
        texts = [tuple(x) for x in json.loads(texts_json)]
        urls = _named(urls_json)
        return self._keep(_consensus_of(lambda: _rule_mae_v2(t, ks, facts, ex, texts, urls, expected, json.loads(consents_json)), "EXPECTED" if expected else "MAE"))

    @gl.public.view
    def get_result(self, i: int) -> dict:
        return json.loads(self.results[str(i)])
'''
(ROOT / "contracts" / "probe_v2.py").write_text(head + probe)
print("contracts/probe_v2.py")
