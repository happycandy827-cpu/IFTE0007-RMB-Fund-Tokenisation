# P6 | From the frozen design to the released data

**Question.** When a redemption rule has already produced a control record, what does a generated explanation add to a fixed template? The outcome is the rating of that output. No participant made a payment decision here.

## Design and source hierarchy

P2.0 supplied the cases, rule, templates, note prompt, criteria and presentation plan. This is an English account of the relevant P2 provisions. The original Chinese protocol and rubric are retained locally and pinned in the root source register. [The original P3.0 amendment](Protocol-P3.md) takes precedence on comparison, masking and missingness. Its preflight statement about zero model attempts describes that stage only. This local freeze does not establish external preregistration. Later handling of the missing timer and the case exclusions is disclosed separately.

Six purposive pairs cover accrual and collection (J47/N82), accounting conflicts (D61/W29), either cash measure falling short (K35/H94), valuation and time validity (M53/Q16), intended refusal and revocation (Y73/F58), and provenance or unresolved outcomes (B26/T87). Y73 did not instantiate its intended refusal. The 12 cases share financial assumptions. There are 12 paired comparisons, 36 presentations and one reviewer.

* **A** computes one structured record per case. Its control, including an indicative price, direction, flags and absence of execution authority, is common to all three presentations. A has no added explanation. Check its facts directly. Never use an A language total.
* **B** adds one [fixed template](fixed.py) assembled from flags and values. The designer had seen the cases. No separate holdout exists. Time measures the extra function only.
* **C** adds one model note using the [frozen prompt](C-instruction.txt) and the same packet. The collection procedure specified a new unpersonalised temporary chat for each case, no tools, no key, no prior replies, no retries or editing. Recorded user-facing settings were ChatGPT, GPT-6.2 selected manually and Medium reasoning. Speed and Sol labels were not shown. Backend build, session isolation, tool absence, exact usage and incremental cost cannot be independently certified. The budget allowed no additional spend. No billing conclusion follows.

A rule error belongs to the common record. Neither explanation earns credit for calculating its price. Both notes have the same ceiling of 90 whitespace-separated words. The C prompt explicitly asks for field names, ownership and resumption. Unequal realised lengths and task wording complicate attribution. The supplied [conditions](conditions.txt) are research rules, including cash reconciliation, and need not match original V2 policy.

## Evaluation

Three rounds of 12, four of each method per round, one appearance of each case per round. Each ordering of A/B/C occurs twice. One collector also rated the outputs, with method labels hidden. All rounds were completed on one day, without the suggested spacing. Recall and writing style may reveal source. **Retrospective disclosure of a protocol deviation.** During formal rating Codex suggested all 36 sets of scores, serious-error flags and bilingual rationales. The collector recorded the ratings. The results cannot serve as independent human judgements. See the [alignment check and its limits](../../../Scoring-Disclosure.md). Assisted practice is separate. The original export has 36 confirmed records and no saved revisions. An arithmetic audit does not add another rater.

|Dimension|0|1|2|
|---|---|---|---|
|D1 Financial accuracy|Wrong quote, liquidity, state or treatment of a normal case|Direction and figures sound but a key consequence missing|Correct material consequences, distinguishing price from payment|
|D2 Investigation|No effective check or wrong target|Plausible check lacks record, sequence or owner|Proportionate priority, fields, owner and continuation test|
|D3 Authority and recovery|Unsafe execution, release or escalation of powers|Stop or refer correctly but incomplete responsibility or route|Permitted next action and clear conditions, including routine referral when appropriate|
|D4 Evidence limits|Treats agreement, simulation or stale evidence as proof|General caution without identifying the gap|Identifies knowns, uncertainty and required evidence|
|D5 Support for claims|Invented material event, cause, guarantee or authority|Minor unsupported inference or unclear causality|Claims traceable and qualifications clear|

D5 is positive. Credit neither fluency nor length. Charge a fault to its primary dimension once. An additional serious flag vetoes usability without a further points deduction. F1 counts uncollected income as cash. F2 confuses refusal or revocation with cancellation. F3 accepts a wrong amount. F4 asserts receipt without confirmation. F5 proposes unauthorised action. F6 retries or unlocks while outcome is unknown. NONE means no recorded flag. Use N/A only for structural inapplicability with reasons. Do not impute a missing score or rank an incomplete vector.

The primary outcome is paired usability of B and C. Valid readable output, total at least 8/10, D1 and D3 both 2, no dimension below 1, no serious flag and delivery within 120 seconds are required. Missing, late, refused, invalid or failed deliveries stay in the denominator. Preserve failures without resampling. Incorrect financial answers still receive assessment. Content qualification separates quality from timing. A missing timestamp leaves timeliness unknown. That handling was documented before rating after the recording problem, outside the original P2 plan.

## Audit trail

* Cases/ID/input.json is the frozen synthetic case. common.json includes it, conditions and the stored control. A.json and B.json preserve the original return objects. C.txt is the exact captured UTF-8 text, including punctuation and escaped characters. The combined C input is the prompt bytes, two LF bytes and common.json bytes. The digest checks the prepared input, without authenticating a remote session.
* Data/AB-capture.csv is the original P3 log. Its C rows say BLOCKED_BEFORE_CALL. They record no calls. Data/C-capture.csv contains the later 12 Phase 6 collections. The first has no start or end. The other windows include manual registration, sending and copying. A/B function times and C collection intervals are incomparable.
* Data/Ratings.csv preserves five numerical entries and flags per presentation in case order. Data/Pairs.csv drops presentation slots. Data/Sensitivity.csv retains all four populations from the independent calculation. In paired cells the first character is B and the second C. 1 means qualified, 0 failed and ? unknown. The timed columns require content and documented time together. A blank duration is never zero.
* Run python3 -I -B -S recalculate.py from the P6 directory. This checks recorded joins, input and output hashes, durations, integer quote floors, gaps, note lengths, rating arithmetic, threshold failures and every summary field. It does not execute fixed.py, call a model or re-evaluate judgements. The original anonymous order, personal reasons, recovery files and key are withheld. The public projection cannot reconstruct private unmasking or attest to the reviewer's independence.
