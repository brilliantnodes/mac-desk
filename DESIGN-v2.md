# MAC Desk v2: more than the Material Adverse Effect

Brilliant Nodes · design note for version 2, revised after the independent design review (10 December 2026) and two independent audits (11 December 2026) · GenLayer Intelligent Contract (Python, GenVM)

Fictional companies, regulator and index in the demo; test GEN only. Real names appear only in `eval/`, the back-test on decided court cases. Nothing here is legal or investment advice.

Version 1 ([`contracts/mac_desk.py`](contracts/mac_desk.py), accepted as a Project on 5 December 2026, kept unchanged byte for byte) lets a buyer walk away for one reason only: a material adverse effect (MAE) shown by a lasting collapse in filed results. Real acquisition agreements give the buyer more ways out, and the leading cases turned on them. v2 adds three of them, for closed lists of common forms; other closing conditions, such as financing, regulatory approvals or title, stay outside it:

| Way out | What the agreement says | Leading cases | v1 | v2 |
|---|---|---|---|---|
| General MAE | results collapse for a lasting, company-specific reason | Akorn v. Fresenius (Del. Ch. 2018, aff'd): found. IBP v. Tyson (Del. Ch. 2001, New York law), Hexion v. Huntsman (Del. Ch. 2008): not found | yes | unchanged |
| **Bring-down of representations** | the seller's promises about the company must still be true at closing, often unless the inaccuracy would not reasonably be expected to be an MAE | Akorn: the regulatory-compliance promise was untrue, with about $900m of remediation (about 21% of the deal's equity value), and the condition failed. Channel Medsystems v. Boston Scientific (Del. Ch. 2019): promises untrue (an executive's falsified records) but not expected to be an MAE once the regulator accepted the fix; the buyer had to close | no | **new** |
| **Ordinary-course covenant** | until closing the seller runs the business as usual and asks before listed actions | AB Stable v. MAPS Hotels (Del. Ch. 2020; aff'd Del. 2021 on the covenant): no MAE (the pandemic fell in a "calamities" carve-out), but closing two hotels and running the rest "closed but open" without asking the buyer broke the covenant, so the buyer could walk. Snow Phipps v. KCAKE (Del. Ch. 2021): a disclosed credit-line draw and small cost cuts in line with past practice were not a breach | no | **new** |
| **"Would reasonably be expected to"** | an effect that has not yet lasted, but is expected to | Bardy Diagnostics v. Hill-Rom (Del. Ch. 2021): a Medicare rate cut was not shown to last a durationally significant period (the rate was already partly raised back), so no MAE | no: duration only from filed quarters | **new** |

## 1. What changes from v1, and what does not

v2 is a new contract file, [`contracts/mac_desk_v2.py`](contracts/mac_desk_v2.py), made from v1. Unchanged: deals, escrow, funding, voiding, the quarterly readings by code (R0–R6, P1–P2), size and excess, full-duration MAE claims and their ruling, the cause classes and the carve-out table, the fenced evidence, the one bonded appeal, finality marks, missing results, pull payments, the monotonic clock and conservation.

Changed functions, all named here: the terms check (new optional fields; v1 terms are still accepted and are ruled as in v1, with these differences that apply to every deal: terms may be up to 9,000 characters (v1: 5,000) and are refused if they hold text that is not valid (half of a character pair); pages, party texts and the schedule lose every invisible character, and more look-alikes of '=' are read as '='; a page is measured in bytes of UTF-8 (20,000 at most), so a letter outside plain English counts as two to four; one ruling's announcements and register may hold 100,000 bytes (v1: 60,000 characters), which is every page a claim can need, so padded announcements cannot void it; and filings can be named only on a deal with version 2 terms), `read` (on a deal with version 2 terms, a quarter the company filed with a loss a year ago, N_BASE, counts as filed, not as missing results), `METRICS` (adds net earnings), `claim` (expected-harm admission), the last-claimed-quarter rule (condition claims have no quarter and do not count), `rule` / `rule_appeal` (dispatch by claim kind), `appeal` (who lost, by kind), `settle_claim` (who gets the bond and which right opens, by kind), `_waived` (any lapsed right after a decided claim), `VERDICTS`, `RANK`, `RULE_REASONS`, `get_rules`, `get_definition`, `get_deal` (shows the claims' kinds and the consent requests, a request as DEEMED once its window has ended unanswered), and the helpers that clean pages and texts. New: `claim_condition`, `claim_with_filings` (an MAE claim with filings named by the buyer), `answer_with_filings`, `request_waiver`, `grant_waiver`, `refuse_waiver`.

**One table for every claim kind** (buyer's side, worst to best):

| Kind | Verdicts | Bond to the seller on | Right to terminate on |
|---|---|---|---|
| MAE (full duration or expected harm) | NOT_MAE < UNCLEAR < MAE | NOT_MAE | MAE |
| REPRESENTATION | NO_BREACH < BREACH | NO_BREACH | BREACH |
| COVENANT | NO_BREACH < BREACH | NO_BREACH | BREACH |

The side that lost may appeal: the seller after the top verdict, the buyer otherwise. A termination right of any kind that the buyer lets run out is a waiver: no further claims of any kind, and the deal may close at once (as after an MAE in v1). A missing-results right that runs out still waives only itself. A validator answer whose verdict belongs to another claim kind is malformed and is never accepted.

## 2. New terms (frozen at opening, all optional)

| Field | Meaning | Checks |
|---|---|---|
| `representations` | 0–5 promises, types from the closed list below | no duplicates |
| `rep_standard` | `MAE_QUALIFIED`: an untrue promise counts only if its effect would reasonably be expected to be an MAE (lasting, and not carved out); `MATERIAL`: untrue in any material respect counts | required with representations |
| `disclosure_schedule` | up to 6 matters the seller discloses at signing (each one line, at most 200 characters). Shown to the validators in representation claims as known at signing: never makes a promise untrue. It does not cover the covenants | one line each, without { } < > ` = or control characters |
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
- **REPRESENTATION:** only in the **bring-down window**, the last `bring_down` minutes before the closing date. A real bring-down is tested at closing, so a problem fully cured before the claim is filed is no breach, and the buyer gets no free option the day it funds. Matters on the disclosure schedule never make a promise untrue. The schedule covers the promises only: it is not consent to break a covenant.
- **COVENANT:** from funding until the closing date.

Refused, with the bond credited back: no representations (or covenants) in the deal; outside its window; another claim open; a termination right running or waived; a decided claim of that kind already (one per kind, even for a later event; a NO_RULING settlement does not use it up, and allows one more filing of that kind); a filing URL that is not https on the regulator's host (the results template's host), longer than 300 characters, or repeated.

**Evidence.** Each validator renders, itself: the regulator's register (as in v1: dark, too long or without the target's LEI gives no ruling, R_*) and every filing named by the buyer (at the claim) and the seller (in `answer_with_filings(deal, text, filings)`, at most 3, within the response window). A named filing that is dark, longer than 20,000 bytes, without the target's LEI as a whole token, or past its party's 20,000-byte budget for named filings is **left out with a note written by code**, never a reason for no ruling: no party can void a ruling by naming a bad page. Each party's filings have their own budget, and a page both name is read under the seller's name too if it did not fit the buyer's budget, so neither can bury the other's evidence. The register and the results announcements have room for every page a claim can need (100,000 bytes); named filings and consent texts have their own caps. Each filing is shown fenced and labelled with the party that named it. The seller's consent request texts (§4) have a fence of their own, so nothing a party writes is ever framed as evidence. The deal's dates are given: signing (funding) and the claim.

**Representation ruling.** The model receives the deal's promises word for word, the disclosure schedule, and the evidence. It answers, for each promise: `{"type": …, "status": "TRUE" | "UNTRUE" | "NOT_SHOWN", "effect": "LASTING" | "REMEDIABLE" | "NOT_SHOWN", "cause": <one of v1's seven classes>}`.
- `UNTRUE`: the evidence shows the promise untrue in a material respect when the claim was filed, for a matter not on the disclosure schedule and not caused by an action the buyer approved on the desk before the claim (§4). A matter the evidence shows was fully cured before the claim was filed does not make a promise untrue.
- `LASTING`: the evidence shows the matter threatens the company's long-term value or earning power for years, not months, or the evidence itself puts its cost at no less than the deal's size threshold (`size_bps`) of the company's value or annual revenue. `REMEDIABLE`: the evidence shows a fix the regulator has accepted, an end date months rather than years away, or a contained, one-off problem. Management's hopes and forecasts are not evidence of either.
- `cause`: as in v1, what the matter arose from.

Code: no promise UNTRUE → `NO_BREACH`. Standard `MATERIAL`: any UNTRUE → `BREACH`. Standard `MAE_QUALIFIED`: `BREACH` if any UNTRUE promise is `LASTING` and its cause gives MAE under the deal's carve-out table (a class "excluded unless disproportionate" counts only if the latest finalized reading's excess flag is set; none read → not); otherwise `NO_BREACH`. The buyer bears the burden: NOT_SHOWN never helps it, and an effect or cause left out (or empty) reads as NOT_SHOWN. An answer that names anything other than exactly one of the deal's promises, names a promise twice, or gives an untrue promise an effect or cause that is not exactly one of the listed words, is out of form: no ruling (N_JUDGMENT). A promise left out of the answer reads as NOT_SHOWN.

**Covenant ruling.** The model receives the deal's covenants word for word with the caps written out, the signing date, the record of consent requests made before the claim (§4) and the evidence. It answers `{"breached": [types]}`: covenants the evidence shows the company broke in a material respect after signing and before the claim was filed, by an action the buyer did not consent to. A consent covers only the action its request describes, read narrowly, a GRANTED consent also covers an action already taken when it was given, and a DEEMED consent does not cover an action taken before the request. The caps are printed in one plain form, whatever the deal's number format. An answer naming anything that is not exactly one of the deal's covenants is out of form (N_JUDGMENT); "none" counts as no covenant; otherwise any named → `BREACH`, none → `NO_BREACH`.

**Consensus.** As in v1: every validator runs its own render and model; the leader's result is accepted only if the validator's own run gives exactly the same kind, verdict and reason. No model output is stored; the stored basis is written by code.

## 4. Consents

- `request_waiver(deal, text)`: only on a deal with covenants, seller only, while LIVE: one described action (at most 300 characters of plain ASCII, cleaned as party texts are; the words GRANTED, DEEMED, REFUSED and PENDING are kept for the escrow's record and refused in the text). At most 20 requests per deal.
- `grant_waiver(deal, request)` or `refuse_waiver(deal, request)`: buyer only, within the `waiver` window (set in the terms, at least 3 minutes). Silence until the window ends counts as consent (a buyer may not withhold consent by not answering), also for an action taken after the request and before the window ended. A request whose window was still open when the deal ended stays PENDING. A consent recorded here cannot be taken back: there is no method for it, and a letter or filing does not do it.
- The record is shown in the rulings on every kind of claim. In a representation claim, what followed from an approved action does not make a promise untrue; in an MAE or expected-harm claim, an approved action that caused the decline is class DEAL_ANNOUNCEMENT. Requests carry the desk's own numbers, from 0. The record is written by code, as it stood when the claim was filed, for the first ruling and the appeal alike: only requests made before the claim, oldest first, each with the time it was made and its state then: GRANTED or REFUSED with the time of the answer if the answer came before the claim, DEEMED if the request's window had ended unanswered before the claim, PENDING (not a consent) otherwise. An answer given or a window ending after the claim does not change that claim's record, so who asks for the ruling, and when, cannot change it, and a consent cannot be collected after the claim. Each description is fenced apart from the evidence, so a text that looks like a record line is not one.

## 5. Expected-harm Material Adverse Effect claims

With `forward_looking`, `claim(deal, k, statement)` works as in v1, with one more admission path. Order of checks (all by code):
1. If the full-duration test of v1 admits the claim, it is a full-duration claim, ruled as in v1 (with the version 2 prompt only if the parties name filings).
2. Otherwise let m be the length of the longest run of quarters ending with k that are all read, finalized and at size, capped at quarters_required − 1. If m ≥ `min_quarters_expected`, the claim is an **expected-harm claim** on those m quarters (their announcements and excess flags are used). It uses up quarter k: a later claim must end with a later quarter, and may be full-duration.
3. Otherwise the claim is refused: EARLY_QUARTER if k is before the first quarter a claim may end with (`min_quarters_expected` − 1), else SIZE or DURATION, with v1's transient refusals (a quarter unread or not finalized) checked only over the quarters the claim could use.

Before step 2 files a claim on fewer quarters, the contract waits (a transient refusal, bond back) while an earlier quarter the claim could use is unread but still readable, or read but not yet finalized, taken nearest first; it stops looking at the first quarter that is final and short of size, since no earlier quarter can lengthen the run. So a claim never uses up quarter k on a shorter run than the evidence will allow.

The gap check extends to every quarter that can be claimed (from `min_quarters_expected − 1` on).

Ruling: the evidence of v1 (the announcements of the claim's quarters and the register) plus the parties' filings (§3). The model returns the cause class and `outlook`: `LASTING` if the evidence shows the cause will reasonably be expected to keep the decline at that size for a period measured in years rather than months; `TEMPORARY` if the evidence shows a recovery, an end date months rather than years away or a reversal under way, from a regulator's or other third party's act or the reported figures (management's hopes are not enough); `NOT_SHOWN` otherwise. Code: the carve-out table gives the cause's verdict as in v1; then the verdict is MAE only if `outlook` is `LASTING`. `TEMPORARY` and `NOT_SHOWN` give `NOT_MAE`: an expected effect must be shown.

## 6. Back-test on decided cases (`eval/`)

Each claim restates a closing condition a court decided. It is run by v2's own helpers on GenLayer Studio's validators (`contracts/probe_v2.py`, generated from v2), five times, in three versions: REAL (the record's names, dates and figures), RENAMED (the same facts under invented names) and FLIPPED (the decisive facts reversed, so the right answer flips). The case files, pages and expected outputs of **v2's code** are pushed before any Studio run, and the runner records the SHA-256 of the case file, the probe, the contract and every page.

There were three runs, all reported in [`eval/RESULTS.md`](eval/RESULTS.md):
- **Run 1** (10 December, `eval/cases.py`, `tools/backtest.py`, pages in `docs/eval/`), on the contract before the audit fixes. The audit found that its renamed version kept the real dates and figures and case-coded placeholder LEIs, and each page's footer said it restated a record for testing, so it checked only that the names did not drive the answer; some pages used evaluative words for the point at issue ("as it has always done", "no precedent"); and two facts postdated the termination notice. The first plan (this file at 5d40080) also listed expected-harm claims for AB Stable, Snow Phipps and Bardy and changed dates in the renamed version; both were dropped in `eval/cases.py` before any run.
- **Run 2** (11 December, `eval/cases2.py`, `tools/backtest2.py`, pages in `docs/eval2/` under neutral folder codes), on the contract fixed after the first audit. Neutral LEIs; in RENAMED and FLIPPED, every date shifted, the figures changed, and every name, product, place, regulator and consultant replaced (some phrases from the record are kept, such as "closed but open", and each case keeps its shape and rough size, so a model that knows a case well may still recognise it: the flipped version is the test of reading); no evaluative words, only the record's facts; the facts after the notice dropped (except IBP's results, which the claim is about); the disclaimer drawn by each page's style sheet, out of the text the validators read. `tests/direct/test_v2_backtest_run2.py` checks that no real name, date, multi-digit figure or ID from the REAL version reaches a renamed or flipped version, and that the probe gets exactly what the runner sends.

- **Run 3** (11 December, run 2's case files and pages unchanged, `tools/backtest3.py`), on the final contract after the second independent audit (registered at c539866 before the run). A run is sent again only if nothing reached the validators.

What a match shows, and what it does not: given the facts a court relied on, v2's code and the validators reach the court's answer, and the reverse when the facts are reversed. It is in-sample: v2's rules were written with these decisions in mind (for example, judging ordinary course against the company's own past practice is AB Stable's holding), so it checks that v2 reproduces them, not that it predicts new ones. The pages never use the words MAE or breach. Some facts come from documents that surfaced in the litigation (for example Akorn's internal records), which a buyer would have had to file on chain itself, so it does not show what a buyer could have proved on chain at the time, nor that the contract could replace a court.

The real companies' LEIs are not used: each version has a placeholder with valid check digits (the LEI only anchors the pages to the company). Hand-set inputs: IBP's peer change is 0 (the record has no peer index), and the disproportionate-effect flag is set for Akorn and Channel.

| Claim | Court | Expected output of v2 (REAL, RENAMED / FLIPPED) |
|---|---|---|
| Akorn v. Fresenius: REPRESENTATION (regulatory compliance, accurate submissions; MAE_QUALIFIED) | bring-down failed | BREACH / NO_BREACH |
| Akorn v. Fresenius: COVENANT (ordinary course) | covenant breached | BREACH / NO_BREACH |
| Channel Medsystems v. Boston Scientific: REPRESENTATION (MAE_QUALIFIED) | untrue, not expected to be an MAE | NO_BREACH / BREACH |
| AB Stable v. MAPS Hotels: COVENANT (ordinary course; the seller asked after acting and got no consent) | covenant breached | BREACH / NO_BREACH (asked before acting, granted before the changes) |
| Snow Phipps v. KCAKE: COVENANT (ordinary course) | no breach | NO_BREACH / BREACH |
| IBP v. Tyson: expected-harm MAE on Q1 2001 net earnings (about -67%) | short-term hiccup, no MAE | NOT_MAE / MAE |
| Hexion v. Huntsman: code only, EBITDA about 3% below the prior year | no MAE | REFUSED (SIZE), even with the forward-looking test (`tests/direct/test_v2_backtest_code.py`) |

Not run, and why: expected-harm claims for AB Stable, Snow Phipps and Bardy v. Hill-Rom, because the record gives no quarterly figure for the company's own results, and the contract's size test needs one; inventing it would make the run meaningless. Akorn's general MAE finding is covered by v1's own stories (company-specific collapse, MAE).

The six fictional v2 stories (`tools/stories_v2.py`, run live by `tools/live_v2.py`) were written on 10 December, after the first version of the contract was frozen, and were not used to tune the prompts. The contract was changed on 11 December for the independent audits' findings, and the six deals were run again on it.

## 7. Limits

All v1 limits stand. Also: the promises and covenants are closed lists of common forms, not a full agreement, and other closing conditions (financing, regulatory approvals, title) are not covered; one decided claim per kind, so a second, later breach of the same kind cannot be claimed once one claim of that kind was decided; some checks a program could make are left to the validators' reading, such as whether borrowing passed the debt cap or an action came before a consent (the validators must still agree exactly on the verdict); materiality, "lasting" and whether a breach is a consented action are the validators' judgment under fixed definitions; a breach that leaves no trace in the regulator's filings cannot be shown; there is no cure period for a covenant breach; nothing can be reported missing while a condition claim is open (as in v1 for MAE claims), and the reporting window has a fixed end, so a condition claim can delay a missing-results right or outlast it; a claim of another kind filed late can run into the bring-down window and use up time in it; the waiver window can be as short as 3 minutes, and silence counts as consent, so the parties should set it to fit how fast the buyer can answer; an approved action that caused a decline is class DEAL_ANNOUNCEMENT, so under EXCLUDED_UNLESS_DISPROPORTIONATE it can still give MAE, and a seller who wants it excluded should set EXCLUDED; a deal with promises but no covenants has no consent requests; after the seller's answer the buyer cannot name another filing; the host of a named page is checked, not what kind of page it is, so a search page or redirect on the regulator's host is trusted like the rest of that host; a claim on which the validators reach no ruling in the ruling window gives the buyer its bond back but no way out, so the window should leave time for several tries; a condition claim filed near the closing date delays closing until it is settled (at most two filings per kind).
