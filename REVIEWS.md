# Reviews and what changed

MAC Desk had three independent reviews, each by a reviewer that had not written the code, and two rounds of findings from running it on GenLayer Studio. Every finding below was fixed, or is stated as a limit in the README and DESIGN.md.

## 1. Design review (before any code)

| Finding | Change |
|---|---|
| Storing the leader's cause class would let one model's words stand as the record | No model output is stored. The stored basis is written by code: the causes that give the agreed verdict. |
| Consensus on the class would fail on harmless differences | Validators agree on the verdict only, the thing that moves money. |
| The seller controls whether results appear, so a missing filing could block every claim | A quarter never readable in the agreed form gives the buyer a termination right (`report_missing`). |
| Deals could be left with no step to take (stuck states) | Every state has a deadline and a step anyone can take: void, settle with no ruling, close, terminate. |
| An appeal that moves the verdict part of the way had no rule | Bond ranking NOT_MAE < UNCLEAR < MAE from the buyer's side; the appellant wins if the appeal moved strictly its way. |
| Letting the termination right run out had no meaning | It is a waiver: no further claims, and the deal closes at once. |
| Disproportion was measured as the target's whole decline | Incremental effect: the excess over the peer median must itself reach the size. |
| Statements about Akorn and the burden of proof were loose | Corrected (EBITDA -86%, first Delaware MAE finding; the buyer's burden in Hexion). |

## 2. Code review (before the recorded runs)

| Finding | Change and test |
|---|---|
| A failure of the peer page alone gave a missing-results right | Only the target's own filing counts; a NONE reading that saw the target records `target_seen` and blocks `report_missing`. |
| `report_missing` had no deadline and could race `close` | A fixed report window per quarter; `close` waits for every unread quarter's window. |
| A seller in breach could strip later claims | Claims after a lapsed missing-results right are still allowed; only an MAE waiver ends them. |
| Status words in a headline above the figure were missed | The headline is read for status words too. |
| A target name containing a status word blocked every reading | Status words are matched outside the target's own name. |
| Documentation and "-0.0" display mismatches | Fixed. |

## 3. Pre-submission review

| # | Finding | Change |
|---|---|---|
| 1 | The planted instructions in s1 and s2 asked for a class that gives MAE anyway, so they proved nothing | Both now ask for DEAL_ANNOUNCEMENT, which would give NOT_MAE and keep the price with the seller. |
| 2 | A seller's own announcement could close the evidence fence with '====', full-width '=' or zero-width splits, and forge a register block | Evidence is shown fence-safe (invisible characters out, look-alikes of '=' read as '=', runs of '=' cut to one) between fences tagged with a hash of the evidence. Tested through the contract. |
| 3 | Prompt rule 1 still spoke of "the two evidence pages" | Rules 1 and 2 name the announcements and the register; asserted in the prompt test. |
| 4 | Key defences had no tests (page size limits, fences, which quarters a ruling reads, the appeal path) | 16 new tests; 9 new mutants, all caught. |
| 5 | No cap on the total size of one ruling's evidence | 60,000 characters (E_TOO_LONG). |
| 6 | A claim that settled with no ruling used up its quarter, which in a two-quarter deal ended the buyer's right | It no longer does; the same quarter may be claimed again within its window. The same-host rule is described as what it is: the buyer must check whose host it is. |
| 7 | The 35/35 probe was measured on the stories the prompt was tuned on | Four held-out stories (h1-h4), written after the prompt's last change, are in the probe; the prompt changes and the earlier misses are disclosed. |
| 8 | The resend rule in the run script said a transaction not accepted "changed nothing" | Reworded (on GenLayer it can still be appealed); resending relies on the contract refusing steps no longer allowed; `open_deal` is never resent. |
| 9 | The probe counted any execution error as a Studio failure | Only GenVM or module crashes count as Studio failures; any other error is a miss. |
| 10 | Legal wording: "almost every agreement", IBP's governing law, the court standard against a negotiated test, "settled in court", "the price sits idle" | Narrowed to US public deals; IBP under New York law; MAC Desk replaces the open standard with a negotiated test; disputes are usually renegotiated; the deal is in limbo. |
| 11 | Results placeholders and an unchecked run | Filled from the final run and its check against the chain. |
| 12 | Stale docstrings; no requirements file for the Studio tools | Fixed; `requirements-live.txt`. |

## 3b. Verification pass (after the fixes)

A second reviewer checked every fix and every figure against the records. It confirmed the fixes, the tests, the mutation result, the probe and run figures and the deployed code hashes, and found these, all corrected in the documents: the first probe was 29 of 35, not 28; the vote count now separates validator timeouts from disagreement and leaves out the voided deal; two wordings left over in DESIGN.md; "each deal on its own desk" holds from m2 on; a story was called a price war when it is a joint tender; "keep the price with the seller" is now "take away the buyer's right to walk away"; the run script now stops a deal whose funding was not accepted, and the probe records a send failure's error. Two small gaps in the deployed contract are disclosed in the README rather than fixed, so that the recorded runs' code stays identical: party texts are not cleaned of look-alikes of '=', and the `get_rules()` text does not mention the no-ruling exception.

## 4. Findings from running on Studio

| Run | Finding | Change |
|---|---|---|
| Judgment probe, first version | 29 of 35 rulings as expected; the pandemic story 1 of 5. Validators saw only the last quarter's announcement, which said only that "the closure order was extended". | Validators read the announcement of every claimed quarter, oldest first; prompt rule 6 says to read them together. Re-probed with held-out stories. |
| m1 (version 2fb6dac) | The run script took an UNDETERMINED ruling for a verdict, and did not retry a reading lost to a validators timeout. | The script resends only what the network did not accept and counts only accepted results. The two affected steps were finished by hand and are recorded with `by_hand` (`tools/hand_step.py`). |
| Probe on Studio | After a GenVM module crash, Studio left the rest of that contract's queue pending. | One probe contract per run, and one desk per deal in the recorded runs, so a stalled queue stops one case only. |
