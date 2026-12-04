# MAC Desk

**Acquisition escrows with material adverse change claims, ruled by GenLayer validators.**

When a target's results collapse between signing and closing, may the buyer walk away? MAC Desk holds the deal in escrow: the purchase price on one side, the target's shares on the other. If the buyer claims a material adverse effect (MAE):

- **code** reads the target's filed quarterly figures and an industry peer index, and tests size, duration and the excess over peers with exact integers;
- **GenLayer validators** each read the filed results announcement and the regulator's public register, and classify the cause of the decline;
- the deal's **carve-out table**, frozen at signing, turns that cause into a verdict: MAE, NOT_MAE or UNCLEAR.

Then money follows the verdict. On MAE, the buyer may terminate and gets its price back. Otherwise the deal closes by code, so a buyer with cold feet cannot simply walk away.

**Try it:** https://brilliantnodes.github.io/mac-desk (GenLayer Studio, temporary accounts, no wallet) · **Design note:** [DESIGN.md](DESIGN.md) · **Contract:** [`contracts/mac_desk.py`](contracts/mac_desk.py)

Fictional companies, regulator and index. Test GEN only. Not legal or investment advice.

## The problem

Global M&A deal value was about $4.5 trillion in 2025 (LSEG data, as reported by the Financial Times). Most of those deals have weeks or months between signing and closing, and almost all carry an MAE condition. Delaware courts read it narrowly:

- **Size and duration.** The decline must be material to a reasonable acquirer over a commercially reasonable period, "measured in years rather than months" (Hexion v. Huntsman, 2008). A short-term hiccup in earnings does not count (IBP v. Tyson, 2001).
- **Carve-outs.** The usual carve-outs exclude general risks: the economy, the industry, changes in law, pandemics, the deal's own announcement. Most come back to the extent the target is hit disproportionately compared with its peers.
- **The first win.** Akorn v. Fresenius (2018) was the first time a Delaware court found an MAE that let the buyer walk away. Akorn's EBITDA fell 86% in a year, for company-specific reasons.

Until a court decides, the price sits idle and the threat of a claim is a bargaining chip.

## How it works

1. **Escrow.** The seller opens a deal (`open_deal`); its shares go into the desk's share record. The buyer funds the exact price (`fund`).
2. **Readings, by code.** After each results date anyone calls `read(deal, k)`.
   - Every validator renders the target's results announcement (a filing on the regulator's host) and the peer index page.
   - Plain Python parses one fixed line from each: `<target> (LEI …): EBITDA for the quarter ended <date>: EUR m <N1> (same quarter of <year − 1>: EUR m <N0>)`.
   - Validators accept only an exactly equal reading.
   - Size: (N0 − N1) × 10,000 ≥ size_bps × N0.
   - Excess over the peers: (N1 − N0) × 10,000 ≤ (peer median − size_bps) × N0.
3. **A claim, admitted by code.** The buyer posts a bond (`claim`). Code admits the claim only if the decline reached the size in the required consecutive quarters (duration). Otherwise the claim is refused at once and the bond goes back.
4. **The cause, judged by validators.**
   - The seller may answer. Then `rule(deal)`: each validator renders the results announcement of every claimed quarter and the regulator's register, and its own model picks one of seven causes. The causes are company-specific, general economy, industry-wide, law or accounting, calamity, the deal's announcement, and not shown.
   - Code turns the cause into a verdict with the deal's carve-out table and the stored excess flags. Validators must agree exactly on the verdict, the only thing that moves money. The model's class never leaves the validator and is never stored.
   - One bonded appeal by the side that lost.
5. **Money follows the verdict** (`settle_claim`, after the deciding transaction is finalized).
   - MAE: the claim bond back and a termination window (`terminate`: price back to the buyer, shares back to the seller).
   - NOT_MAE: the claim bond to the seller.
   - UNCLEAR or no ruling: the bond back.
   - After the last claim window, `close` swaps price and shares.
   - A termination right left to run out is a waiver: the deal closes at once.
   - A quarter's filing never readable in the agreed form gives the buyer a termination right (`report_missing`). A failure of the peer index alone does not.

The design had an independent review before any code was written, and the code had one before the recorded runs; every finding is fixed and tested.

The full rules are in [DESIGN.md](DESIGN.md) and returned by the contract's `get_rules()`. The deal's definition, written from its frozen terms, is returned by `get_definition(deal)`.

## Why GenLayer

- The evidence is public web pages, read by every validator itself, so no single oracle decides.
- The cause of a collapse is a judgment no ordinary smart contract can make. Validators make it, and must agree on the verdict that moves money.
- Everything else is computed by code: the decline, the duration, the excess over peers, the carve-out table, every wei.

## What is new

- **Facts by code, the judgment by validators.** Readings are pure code: the model is used only where judgment is needed.
- **Consensus binds the consequential outcome.** Validators agree on the verdict, not on wording or class. Two causes that give the same money under the deal's table are the same result.
- **A table the parties negotiate.** The carve-out table, the size, the duration and who bears an unexplained cause are all deal terms.
- **Escrow that enforces closing.** Delivery against payment, bonded claims and appeal, a termination option the buyer may waive, and a termination right for missing results.

## Tests

`tests/direct/` (GenVM direct mode, mocked web and model): 102 tests.

- **`test_terms.py`:** every field, the LEI check digits, the regulator-host rule, the funding window and the gap check, the definition text.
- **`test_reading.py`:**
  - R0–R6 and P1–P2: date forms, prefixes, wording traps ("adjusted", "preliminary", "restated"), status words, footnote marks, number formats and losses;
  - size and excess at their exact boundaries;
  - consensus: a validator that sees another figure, forged leader results.
- **`test_claims.py`:**
  - every refusal, windows and lapses;
  - a NONE ruling binds nothing;
  - the validator binds the verdict, not the class;
  - no model output is stored; prompt rules and fenced texts;
  - every row of the bonds table;
  - termination, waiver, missing results, closing, voiding, withdrawals, finality marks and remark;
  - conservation after every step.
- **`test_flow.py`:** each story end to end.
- **`test_pages.py`:** every generated filing and peer page read by the contract's own rules, plus the run's terms.

`tools/mutate.py` breaks the contract 67 ways, one at a time; the tests catch all 67 (`examples/mutation-result.txt`).

```
pip install -r requirements-dev.txt
python -m pytest tests/direct -q
PYTHONPATH=. python tools/mutate.py --jobs 8
```

## Recorded runs on GenLayer Studio

`tools/live.py` runs every story as a deal on GenLayer Studio, every transaction and every validator's vote recorded. `tools/verify.py` then checks the record against the chain:

- the deployed code is byte for byte `contracts/mac_desk.py`;
- every transaction matches;
- every deal ends as its story expects;
- every reading's flags equal an independent computation;
- every bond follows the table;
- the share record sits with the right party;
- every desk's balance reconciles.

Results: see below (filled in from `examples/`).

## Limits, stated plainly

- **The pages are trusted.** Whoever controls the regulator's filing system and register, or the peer index, can influence the outcome.
- **Internal share record.** The share record is a ledger inside the desk. In production the shares would be a token contract.
- **Only a general MAE condition.**
  - Not modelled: a bring-down of representations, an ordinary-course covenant, the forward-looking "would reasonably be expected to" test, a ticking fee, a financing condition.
  - The buyer funds at signing.
- **One line item.** One per quarter, against the same quarter of the prior year. Restatements after a reading are not applied.
- **Simplified causes.** The seven causes simplify real definitions, and the model classifies only from the announcements and the register.

## Layout

- `contracts/mac_desk.py`: the contract.
- `DESIGN.md`: the design note (v2, after an independent review).
- `tests/direct/`: direct-mode tests.
- `tools/stories.py`, `tools/make_pages.py`: the fictional stories, and their filings and peer pages under `docs/`.
- `tools/live.py`, `tools/verify.py`, `tools/studio.py`: the recorded runs and their check against the chain.
- `tools/mutate.py`: the mutation check.
- `web/`: the try page (Vite), built into `docs/`.

Reused with credit from Brilliant Nodes' NAV Desk (and, through it, DividendDeclared and CouponCover): the date parser, the number grammar, text normalisation, page cleaning, footnote marks, URL checks, finality marks, pull payments, the monotonic clock and the Studio tooling.

Licence: MIT.
