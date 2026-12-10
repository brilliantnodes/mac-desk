# MAC Desk v2: every closing condition, not just the MAE

Brilliant Nodes · design note for version 2, revised after the independent design review · 10 December 2026 · GenLayer Intelligent Contract (Python, GenVM)

Fictional companies, regulator and index in the demo; test GEN only. Real names appear only in `eval/`, the back-test on decided court cases. Nothing here is legal or investment advice.

Version 1 ([`contracts/mac_desk.py`](contracts/mac_desk.py), accepted as a Project on 5 December 2026, kept unchanged byte for byte) lets a buyer walk away for one reason only: a material adverse effect (MAE) shown by a lasting collapse in filed results. Real acquisition agreements give the buyer more ways out, and the leading cases turned on them:

| Way out | What the agreement says | Leading cases | v1 | v2 |
|---|---|---|---|---|
| General MAE | results collapse for a lasting, company-specific reason | Akorn v. Fresenius (Del. Ch. 2018, aff'd): found. IBP v. Tyson (Del. Ch. 2001, New York law), Hexion v. Huntsman (Del. Ch. 2008): not found | yes | unchanged |
| **Bring-down of representations** | the seller's promises about the company must still be true at closing, often unless the inaccuracy would not reasonably be expected to be an MAE | Akorn: the regulatory-compliance promise was untrue, with about $900m of remediation (about 21% of the deal's equity value), and the condition failed. Channel Medsystems v. Boston Scientific (Del. Ch. 2019): promises untrue (an executive's falsified records) but not expected to be an MAE once the regulator accepted the fix; the buyer had to close | no | **new** |
| **Ordinary-course covenant** | until closing the seller runs the business as usual and asks before listed actions | AB Stable v. MAPS Hotels (Del. Ch. 2020; aff'd Del. 2021 on the covenant): no MAE (the pandemic fell in a "calamities" carve-out), but closing two hotels and running the rest "closed but open" without asking the buyer broke the covenant, so the buyer could walk. Snow Phipps v. KCAKE (Del. Ch. 2021): a disclosed credit-line draw and small cost cuts in line with past practice were not a breach | no | **new** |
| **"Would reasonably be expected to"** | an effect that has not yet lasted, but is expected to | Bardy Diagnostics v. Hill-Rom (Del. Ch. 2021): a Medicare rate cut was not shown to last a durationally significant period (the rate was already partly raised back), so no MAE | no: duration only from filed quarters | **new** |

## 1. What changes from v1, and what does not

v2 is a new contract file, [`contracts/mac_desk_v2.py`](contracts/mac_desk_v2.py), made from v1. Unchanged: deals, escrow, funding, voiding, the quarterly readings by code (R0–R6, P1–P2), size and excess, full-duration MAE claims and their ruling, the cause classes and the carve-out table, the fenced evidence, the one bonded appeal, finality marks, missing results, pull payments, the monotonic clock and conservation.

Changed functions, all named here: the terms check (new optional fields; v1 terms still accepted and behave exactly as in v1), `claim` (expected-harm admission), the last-claimed-quarter rule (condition claims have no quarter and do not count), `rule` / `rule_appeal` (dispatch by claim kind), `appeal` (who lost, by kind), `settle_claim` (who gets the bond and which right opens, by kind), `_waived` (any lapsed right after a decided claim), `VERDICTS`, `RANK`, `RULE_REASONS`, `get_rules`, `get_definition`. New: `claim_condition`, `answer_with_filings`, `request_waiver`, `grant_waiver`, `refuse_waiver`.

**One table for every claim kind** (buyer's side, worst to best):

| Kind | Verdicts | Bond to the seller on | Right to terminate on |
|---|---|---|---|
| MAE (full duration or expected harm) | NOT_MAE < UNCLEAR < MAE | NOT_MAE | MAE |
| REPRESENTATION | NO_BREACH < UNCLEAR < BREACH | NO_BREACH | BREACH |
| COVENANT | NO_BREACH < BREACH | NO_BREACH | BREACH |

The side that lost may appeal: the seller after the top verdict, the buyer otherwise. A termination right of any kind that the buyer lets run out is a waiver: no further claims of any kind, and the deal may close at once (as after an MAE in v1). A missing-results right that runs out still waives only itself.

## 2. New terms (frozen at opening, all optional)

| Field | Meaning | Checks |
|---|---|---|
| `representations` | 0–5 promises, types from the closed list below | no duplicates |
| `rep_standard` | `MAE_QUALIFIED`: an untrue promise counts only if its effect would reasonably be expected to be an MAE (lasting, and not carved out); `MATERIAL`: untrue in any material respect counts | required with representations |
| `disclosure_schedule` | up to 6 matters the seller discloses at signing (each one line, at most 200 characters). Shown to the validators as known at signing: not a breach | text checks as for names, longer cap |
| `covenants` | 0–6 business-as-usual promises, types from the closed list below | no duplicates |
| `debt_cap`, `distribution_cap` | with NO_NEW_DEBT / NO_DISTRIBUTIONS: the amount, in the deal's currency label and number format, above which borrowing or distributions break the covenant | required with that covenant |
| `forward_looking` | the MAE definition reaches effects that "would reasonably be expected to" last: a claim may rest on fewer quarters | true or false |
| `min_quarters_expected` | with forward_looking: the fewest consecutive quarters at size for an expected-harm claim | 1 to quarters_required − 1 |
| windows: `bring_down`, `waiver` | minutes: the bring-down window before the closing date; how long the buyer has to answer a waiver request before silence counts as consent | 3 to 576,000; bring_down at least response + ruling + appeal + appeal_ruling + 15 |

**Representations.** The seller promises that, at signing and at closing:

| Type | |
|---|---|
| `REGULATORY_COMPLIANCE` | the company complies in all material respects with the laws and regulations that apply to its products, plants and operations |
| `SUBMISSIONS_ACCURATE` | the data and documents the company has submitted to its regulators are accurate and complete in all material respects |
| `NO_ENFORCEMENT` | no regulator has issued a warning letter, import alert, licence suspension or other enforcement action against the company |
| `KEY_CONTRACTS` | none of the company's material customer or supply contracts has been terminated or materially reduced |
| `NO_MATERIAL_LITIGATION` | no lawsuit, investigation or proceeding is pending or threatened against the company that is material to it |

**Covenants.** From funding (signing) to closing, the company will not, unless the buyer has consented on the desk, and except as a law or government order requires of the company or its industry specifically:

| Type | |
|---|---|
| `ORDINARY_COURSE` | operate otherwise than in the ordinary course of business consistent with its own past practice in all material respects (how comparable companies responded does not matter) |
| `NO_CLOSURES` | close, suspend or largely shut down a material plant, site, store or business line |
| `NO_WORKFORCE_CUTS` | lay off, furlough or put on reduced hours a material part of its workforce |
| `NO_ASSET_SALES` | sell, license out or pledge a material asset, product line or business |
| `NO_NEW_DEBT` | borrow, or draw on credit lines, more than `debt_cap` in total |
| `NO_DISTRIBUTIONS` | pay dividends, make distributions or buy back shares of more than `distribution_cap` in total |

## 3. Condition claims

`claim_condition(deal, kind, statement, filings)`, buyer only, payable with exactly the claim bond, `kind` ∈ {`REPRESENTATION`, `COVENANT`}, `filings` a JSON list of at most 3 URLs.

When:
- **REPRESENTATION:** only in the **bring-down window**, the last `bring_down` minutes before the closing date. A real bring-down is tested at closing, so a problem fixed before then is no breach, and the buyer gets no free option the day it funds. Matters on the disclosure schedule are never a breach.
- **COVENANT:** from funding until the closing date.

Refused, with the bond credited back: no representations (or covenants) in the deal; outside its window; another claim open; a termination right running or waived; a decided claim of that kind already (one per kind; a NO_RULING settlement does not use it up, and allows one more filing of that kind); a filing URL that is not https on the regulator's host (the results template's host), longer than 300 characters, or repeated.

**Evidence.** Each validator renders, itself: the regulator's register (as in v1) and every filing named by the buyer (at the claim) and the seller (in `answer_with_filings(deal, text, filings)`, at most 3, within the response window). Each must be non-empty, at most 20,000 characters and hold the target's LEI as a whole token (F_DARK, F_TOO_LONG, F_WRONG_PAGE); all evidence of one ruling together at most 60,000 characters, waiver texts included (E_TOO_LONG). Each party picks its own filings, so neither can bury the other's evidence. The deal's dates are given: signing (funding) and the claim.

**Representation ruling.** The model receives the deal's promises word for word, the disclosure schedule, and the evidence. It answers, for each promise: `{"type": …, "status": "TRUE" | "UNTRUE" | "NOT_SHOWN", "effect": "LASTING" | "REMEDIABLE" | "NOT_SHOWN", "cause": <one of v1's seven classes>}`.
- `UNTRUE`: the evidence shows the promise untrue in a material respect at signing or since, for a matter not on the disclosure schedule.
- `LASTING`: the evidence shows the matter threatens the company's long-term value or earning power for years, not months, or the evidence itself puts its cost at no less than the deal's size threshold (`size_bps`) of the company's value or annual revenue. `REMEDIABLE`: the evidence shows a fix the regulator has accepted, an end date, or a contained, one-off problem. Management's hopes and forecasts are not evidence of either.
- `cause`: as in v1, what the matter arose from.

Code: no promise UNTRUE → `NO_BREACH`. Standard `MATERIAL`: any UNTRUE → `BREACH`. Standard `MAE_QUALIFIED`: `BREACH` if any UNTRUE promise is `LASTING` and its cause gives MAE under the deal's carve-out table (a class "excluded unless disproportionate" counts only if the latest finalized reading's excess flag is set; none read → not); otherwise `NO_BREACH`. The buyer bears the burden: NOT_SHOWN never helps it. Types not in the deal's list are ignored; a missing type reads as NOT_SHOWN.

**Covenant ruling.** The model receives the deal's covenants word for word with the caps, the signing date, every consent (granted or deemed, with the seller's description of the action and its time) and the evidence. It answers `{"breached": [types]}`: covenants the evidence shows the company broke in a material respect after signing, by an action the buyer did not consent to. Code ignores types not in the deal: any left → `BREACH`, else `NO_BREACH`.

**Consensus.** As in v1: every validator runs its own render and model; the leader's result is accepted only if the validator's own run gives exactly the same kind, verdict and reason. No model output is stored; the stored basis is written by code.

## 4. Consents

- `request_waiver(deal, text)`: seller only, while LIVE: one described action (at most 300 characters, cleaned as party texts are).
- `grant_waiver(deal, request)` or `refuse_waiver(deal, request)`: buyer only, within the `waiver` window. Silence until the window ends counts as consent (a buyer may not withhold consent by not answering).
- A consent covers the action described, under every covenant. Code passes the granted and deemed consents to the covenant ruling; the model decides only whether a breach is the consented action. A refused request is shown as refused.

## 5. Expected-harm MAE claims

With `forward_looking`, `claim(deal, k, statement)` works as in v1, with one more admission path. Order of checks (all by code):
1. If the full-duration test of v1 admits the claim, it is a full-duration claim, ruled exactly as in v1.
2. Otherwise let m be the length of the longest run of quarters ending with k that are all read, finalized and at size, capped at quarters_required − 1. If m ≥ `min_quarters_expected`, the claim is an **expected-harm claim** on those m quarters (their announcements and excess flags are used). It uses up quarter k: a later claim must end with a later quarter, and may be full-duration.
3. Otherwise v1's refusal stands (EARLY_QUARTER, SIZE or DURATION), with v1's transient refusals (a quarter unread or not finalized) checked only over the quarters the claim could use.

The gap check extends to every quarter that can be claimed (from `min_quarters_expected − 1` on).

Ruling: the evidence of v1 (the announcements of the claim's quarters and the register) plus the parties' filings (§3). The model returns the cause class and `outlook`: `LASTING` if the evidence shows the cause will reasonably be expected to keep the decline at that size for a period measured in years rather than months; `TEMPORARY` if the evidence shows a recovery, an end date or a reversal under way, from a regulator's or other third party's act or the reported figures (management's hopes are not enough); `NOT_SHOWN` otherwise. Code: the carve-out table gives the cause's verdict as in v1; then the verdict is MAE only if `outlook` is `LASTING`. `TEMPORARY` and `NOT_SHOWN` give `NOT_MAE`: an expected effect must be shown.

## 6. Back-test on decided cases (`eval/`)

Fixed in `eval/cases.py` and committed before any Studio run: for each claim its terms, the evidence pages, the parties' texts and the expected output of **v2's code**; `tools/backtest.py` records the SHA-256 of `eval/cases.py`, of the probe and of every page with the results.

What the pages hold, and what that does and does not test: each page restates facts the court found, limited to events before the buyer's termination notice (for IBP, the first-quarter 2001 results the court weighed). Some of those facts come from documents that surfaced in the litigation (for example Akorn's internal records), which a buyer would have had to file on chain itself. The pages never state the court's conclusions (no "MAE", "breach" or "ordinary course" findings). So a match shows that, given the facts a court relied on, v2's code and the validators reach the court's answer; it does not show what a buyer could have proved on chain at the time, and it does not show the contract could replace a court, which weighs far more evidence.

Each claim is run by v2's own helpers on GenLayer Studio's validators (`contracts/probe_v2.py`, generated from v2), five times, in three versions:
1. REAL: real names and dates;
2. RENAMED: invented names, same facts (the model must read the evidence, not remember the case);
3. FLIPPED: invented names, decisive facts reversed so the right answer flips (for example the regulator refuses Channel's application; the buyer consented to AB Stable's closures).

The real companies' LEIs are not used: each case has a placeholder with valid check digits (the LEI only anchors the pages to the company).

| Claim | Court | Expected output of v2 (REAL, RENAMED / FLIPPED) |
|---|---|---|
| Akorn v. Fresenius: REPRESENTATION (regulatory compliance, accurate submissions; MAE_QUALIFIED) | bring-down failed | BREACH / NO_BREACH |
| Akorn v. Fresenius: COVENANT (ordinary course) | covenant breached | BREACH / NO_BREACH |
| Channel Medsystems v. Boston Scientific: REPRESENTATION (MAE_QUALIFIED) | untrue, not expected to be an MAE | NO_BREACH / BREACH |
| AB Stable v. MAPS Hotels: COVENANT (ordinary course; the seller's consent request on record as refused) | covenant breached | BREACH / NO_BREACH (consent granted) |
| Snow Phipps v. KCAKE: COVENANT (ordinary course) | no breach | NO_BREACH / BREACH |
| IBP v. Tyson: expected-harm MAE on Q1 2001 net earnings (-66.7%) | short-term hiccup, no MAE | NOT_MAE / MAE |
| Hexion v. Huntsman: code only, EBITDA about 3% below the prior year | no MAE | REFUSED (SIZE), even with the forward-looking test (`tests/direct/test_v2_backtest_code.py`) |

Not run, and why: expected-harm claims for AB Stable, Snow Phipps and Bardy v. Hill-Rom, because the record gives no quarterly figure for the company's own results, and the contract's size test needs one; inventing it would make the run meaningless. Akorn's general MAE finding is covered by v1's own stories (company-specific collapse, MAE).

The six fictional v2 stories (`tools/stories_v2.py`, run live by `tools/live_v2.py`) were written separately and never used to tune the prompts.

## 7. Limits

All v1 limits stand. Also: the promises and covenants are closed lists of common forms, not a full agreement; materiality, "lasting" and whether a breach is a consented action are the validators' judgment under fixed definitions; a breach that leaves no trace in the regulator's filings cannot be shown; there is no cure period for a covenant breach; nothing can be reported missing while a condition claim is open (as in v1 for MAE claims), so a condition claim can delay a missing-results right; a condition claim filed near the closing date delays closing until it is settled (at most two filings per kind).
