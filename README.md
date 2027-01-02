# AI-assisted redemption of tokenised RMB fund units

**IFTE0007** · Simulated Hong Kong RMB money market fund · Historical replay

**Start with the video.** Then replay the transaction in the Console and check the evidence. You can explore both sites without a wallet or installation.

<table>
<tr>
<td width="33%" valign="top">
<a href="https://github.com/happycandy827-cpu/IFTE0007-RMB-Fund-Tokenisation/raw/da90578f69fdf0551f65994917ec671c4a98f51b/Video/IFTE0007-Project-Presentation-V6.mp4"><img src="Exhibits/Video-preview.png" width="100%" alt="Download the 4 minute 17 second video walkthrough of Request 5"></a>
<p><strong><a href="https://github.com/happycandy827-cpu/IFTE0007-RMB-Fund-Tokenisation/raw/da90578f69fdf0551f65994917ec671c4a98f51b/Video/IFTE0007-Project-Presentation-V6.mp4">Download walkthrough</a></strong></p>
<p>04:17 · 1080p · 54.8 MiB<br>
<a href="#recorded-walkthrough">Chapter guide</a></p>
</td>
<td width="33%" valign="top">
<a href="https://hkrmb-fund-console.rollingessay257.chatgpt.site/#overview"><img src="Exhibits/Console-preview.png" width="100%" alt="Open the Fund Console to inspect the simulated portfolio and redemption workflow"></a>
<p><strong><a href="https://hkrmb-fund-console.rollingessay257.chatgpt.site/#overview">Open Fund Console</a></strong></p>
<p>Replay Request 5 from review to payment.</p>
</td>
<td width="33%" valign="top">
<a href="https://hkrmb-evidence.rollingessay257.chatgpt.site/"><img src="Exhibits/Evidence-preview.png" width="100%" alt="Open the Evidence Report to examine the archived transactions, refusal and research results"></a>
<p><strong><a href="https://hkrmb-evidence.rollingessay257.chatgpt.site/">Explore Evidence Report</a></strong></p>
<p>Inspect receipts, refusals and the AI study.</p>
</td>
</tr>
</table>

[Appendices A1–A6](Exhibits/README.md#report-cross-reference) · [Agent review](#what-the-agent-did) · [AI study](#what-the-comparison-supports) · [Source code](#source-and-evidence-guide) · [Verify offline](#offline-verification)

## Start here

**Can a company rely on an approved redemption to meet payroll?** Approval reserves no cash. With RMB 14,997 available, the fund paid RMB 1,000.30 on Ganache. In a separate test, it could not pay RMB 30,009.

![Two separate cases with RMB 14,997 in cash. Request 5 paid RMB 1,000.30 and burned 1,000 units. In E04, settlement of RMB 30,009 failed. The hatched portion shows the shortfall.](Exhibits/Payment-comparison.svg)

[Reconcile Request 5](#follow-the-money) · [Inspect tests 23–25](Evidence/Base/Implementation/evidence/tests/integration.txt#L23-L25) · [Replay settlement](https://hkrmb-fund-console.rollingessay257.chatgpt.site/#settlement)

<details>
<summary><strong>Evidence index · find the records behind each claim</strong></summary>

| To inspect | Open |
|---|---|
| **E06–E09** · Authorised redemption | [Request 5 timeline](Evidence/Base/Implementation/evidence/review/Request-5-UTC.csv) and [blocks 48–50](Evidence/Supplement/Evidence/R5-states.csv) |
| The price used for Request 5 | [Valuation evidence and receipts, blocks 46–50](Exhibits/README.md) and [the block 47 receipt](Exhibits/Valuation-47.json) |
| **E04** · Cash shortfall in a separate test | [Tests 23–25](Evidence/Base/Implementation/evidence/tests/integration.txt#L23-L25), [state checks](Evidence/Base/Implementation/src/tests/integration_local.mjs#L120-L132) and [limits of the assertions](Evidence/Base/Evidence/Assertions.md) |
| **E20** · Refusal on a fresh ledger | [E20 guide](Evidence/Base/Implementation/evidence/E20/README.md) and [ten tool calls](Evidence/Base/Implementation/evidence/E20/trace.json) |
| Original ledger · Requests 2, 3 and 4 | [Compare the three cases](Evidence/Base/Evidence/Cases.md) · [Cancellation receipt](Evidence/Base/Evidence/Extracts/R2Receipt.json) |
| Who can approve, pay or cancel | [Contract permissions](Evidence/Base/Evidence/Permissions.md) and [entry points](Evidence/Supplement/Review/Gate-Matrix.csv) |
| What reached the public testnet | [Five explorer views of four Sepolia transactions](Evidence/Base/Implementation/sepolia/explorer/index.csv) and [the appendix page guide](Exhibits/README.md#report-cross-reference) |
| **P6** · Explanation study | [Scoring disclosure](Evidence/Scoring-Disclosure.md) and [paired outcomes](Evidence/Research/P6/Data/Pairs.csv) |
| Earlier development | [Remix VM exhibits](Exhibits/README.md#earlier-development-views) from a separate instance |

</details>

<details>
<summary><strong>Console guide · approval, settlement and refusal</strong></summary>

In the Console, select **Approval & Gate**, compare instructions A, B and C, then open **Settlement** to inspect both sides of the payment. Under **AI Review**, switch from Request 5 to E20. **Evidence index** opens the source references for the current screen. **Simulator** changes hypothetical inputs in memory. It cannot change the archived transactions.

[Full-size Console view](Evidence/Base/Browser/1440-overview.png)

</details>

## Follow the money

**1,000 units × RMB 1.0003 = RMB 1,000.30.** The fund paid Investor A and burned the units in one transaction. Cash fell from 16.66% to 15.72% of net assets. NAV per unit stayed at RMB 1.0003.

> A duplicate payment and burn at the same price could also leave NAV unchanged. To check that the fund paid only once, compare the investor’s receipt with the change in outstanding units.

[Request 5 timeline](Evidence/Base/Implementation/evidence/review/Request-5-UTC.csv) · [Recorded balances](Evidence/Supplement/Evidence/R5-states.csv) · [Financial index](Evidence/Financial-Index.md)

<details>
<summary><strong>E06–E10 · Compare all seven figures before and after settlement</strong></summary>

| Request 5 · E06–E10 | Approved · 49 | Settled · 50 | Expected change | Recorded change |
|---|---:|---:|---:|---:|
| Fund ledger cash (RMB) | 14,997.00 | 13,996.70 | −1,000.30 | −1,000.30 |
| Fund cash tokens (RMB) | 14,997.00 | 13,996.70 | −1,000.30 | −1,000.30 |
| Investor A cash (RMB) | 10,003.00 | 11,003.30 | +1,000.30 | +1,000.30 |
| Net assets (RMB) | 90,027.00 | 89,026.70 | −1,000.30 | −1,000.30 |
| Units outstanding | 90,000 | 89,000 | −1,000 | −1,000 |
| Units locked | 3,000 | 2,000 | −1,000 | −1,000 |
| NAV per unit (RMB) | 1.0003 | 1.0003 | 0 | 0 |

The cash ledger and MockRMBCash balance represent the same funds. Adding them would double-count cash.

</details>

<details>
<summary><strong>Blocks 47–50 · How the valuation and renewed signature led to payment</strong></summary>

Thirty yuan of accrued interest increased the value of 100,000 units from RMB 1.0000 to 1.0003 per unit. The receivable contributed to NAV before any cash arrived. MockRMBCash represents simulated spendable cash. Its balance and the cash ledger describe the same resources.

On the original local Ganache chain (1337), the [valuation at block 47](Exhibits/Valuation-47.json) recorded version 3. Investor A requested 1,000 units at block 48. Escrow prevented reuse while the units remained outstanding. The agent recommended review. Instruction A expired unsigned. B expired after human signature. The changed deadline required a fresh signature on C, which alone received the Gate signature. Approval at block 49 reserved no cash. The Executor triggered settlement at block 50.

</details>

<details>
<summary><strong>E04 · What the failed settlement test established</strong></summary>

**A separate shortfall test** illustrates the risk to the next investor. Local test signers approved RMB 30,009 against RMB 14,997 without the live Gate service. Settlement failed before any partial payment or burn. The holder could cancel even while new requests were paused. [Tests 23–28](Evidence/Base/Implementation/evidence/tests/integration.txt#L23-L28) record the rejection and cancellation. The test checked book cash, supply, request status and escrow after the failed settlement. It did not decode the revert reason. The [financial index](Evidence/Financial-Index.md) explains the remaining calculations and the H01–H07 historical checks.

</details>

## What the agent did

The supervised agent could inspect records, request a quote and propose human review. It could neither sign nor pay. The adapter checked the inputs, accounting treatment and proposed amount.

| Case | Decision | What happened next |
|---|---|---|
| **Request 5** | The [first session](Evidence/Base/Implementation/replay/evidence/stage_04/runs/44b0e99539b944f1a56bbb0ff8dd8c95/calls.jsonl) proposed review. | A human and the Gate signed instruction C. A [second session](Evidence/Base/Implementation/replay/evidence/stage_04/runs/d78247b476864d5a9fea95fafb563b17/calls.jsonl) checked the result after settlement. |
| **E20** | The agent waited for a [human decision](Evidence/Base/Implementation/evidence/E20/trace.json). | The reviewer refused. The request stayed pending and 1,000 units remained locked. |
| **D4** | The agent found [conflicting interest records](Evidence/Base/Implementation/evidence/tests/D4/). | It stopped and sought clarification. A rule flagged the same conflict. |

<details>
<summary><strong>Human approval in practice · four Ganache screenshots</strong></summary>

[Open the illustrated guide](Exhibits/Human-review/README.md) or select a screenshot below. The wallet prompts show the terms presented for review. The linked records establish what happened next.

| Screenshot | What to check | Outcome |
|---|---|---|
| [R5 · Wallet prompt](Exhibits/Human-review/R5-C-wallet.png) | Instruction C kept the amount at RMB 1,000.30. | The [new deadline](Evidence/Base/Implementation/replay/evidence/stage_04/S04-R5-OWNER-RENEW-20261218T212804Z/candidate.json) required a fresh signature. |
| [R5 · Human approval](Exhibits/Human-review/R5-C-review.jpg) | The service verified the signature. The Gate still had to act. | The [timeline](Evidence/Base/Implementation/evidence/review/Request-5-UTC.csv) separates Gate authorisation, approval at block 49 and payment at block 50. |
| [R3 · Refusal prompt](Exhibits/Human-review/R3-refusal-prompt.png) | The wallet requested a decision on Request 3. | The [Gate denied authorisation](Evidence/Base/Implementation/replay/evidence/stage_03/owner_approval_instance/request3_rejection_verified_20261215.json). The units [remained locked](Evidence/Base/Implementation/evidence/refusal/J2.txt). |
| [R4 · Approval prompt](Exhibits/Human-review/R4-approval-prompt.png) | The wallet displayed the original approval terms. | The [later revocation](Evidence/Base/Evidence/Extracts/R4After.json) cleared the approval. The request remained pending. |

</details>

<details>
<summary><strong>E20 · Inspect the recorded refusal and compare it with Request 3</strong></summary>

![Archived E20 session in AI Review with the selected tool call, decision and state evidence](Evidence/Base/Browser/1440-ai-e20.png)

**E20** used a fresh local instance. The agent compared dated records, proposed review, waited for a decision and read the resulting state. Human refusal left 1,000 units pending and locked. Issuance was disabled in E20. The separate [Request 3 record](Evidence/Base/Evidence/Cases.md) shows denial by an active Gate. Cancellation returns units to the holder. Refusal and revocation alone do not.

</details>

## What the comparison supports

Across 12 simulated cases, AI notes scored higher in **eight pairs** and tied in **four**, including both cash shortfalls. In [Q16](Evidence/Research/P6/Data/Pairs.csv), the template scored higher for investigation despite a lower total.

| AI-assisted assessment | Fixed template | AI note |
|---|---:|---:|
| Mean score out of 10 | 8.42 | 9.75 |
| Investigation in Q16 | 2/2 | 1/2 |
| Met the content criteria | 4/12 | 12/12 |
| Documented within 120 seconds | 12/12 | 11/12 |
| Met both requirements | 4/12 | 11/12 |

**Interpretation.** Codex suggested scores for all 36 entries. All 24 template and AI score vectors matched its suggestions. The prompts differed and the word counts did not overlap. The study cannot isolate the effect of AI on the 1.33-point gap. It does not establish human preference, better decisions or time savings.

<details>
<summary><strong>P6 · Check the scoring method, timing and sensitivity analysis</strong></summary>

Timing methods differed. The first AI note had no recorded time, so its timeliness is unknown.

The AI prompt explicitly requested the responsible role and the conditions for resuming work. Notes ran to 75–88 words against 27–66 for templates. Codex also suggested error flags and reasons.

[Scoring disclosure](Evidence/Scoring-Disclosure.md) · [Design and deviations](Evidence/Research/P6/Method/Design.md) · [Sensitivity analysis](Evidence/Research/P6/Data/Sensitivity.csv)

</details>

## Limits and institutional decision

**Sepolia** records [three deployments and one FundShare binding](Exhibits/README.md#report-cross-reference). MockRMBCash remained unbound. The full redemption ran on Ganache using simulated cash.

Approval of a redemption is checked on chain against both signatures. Funding, opening and valuation use role controls. Holders apply and cancel directly. Gate B ran offline and could not enforce approval on those paths. Archive checks cannot recover omitted signature bytes, independently attest a hosted model or establish actual bank assets. A bank transfer would need separate confirmation and reconciliation before retry or release.

I would retain deterministic pricing and authorisation, use templates routinely and trial supervised AI for conflicting records. A shared ledger would need to improve verification enough to justify its costs and demonstrate safe recovery before replacing a registrar’s database.

## Source and evidence guide

[Contracts](Evidence/Base/Implementation/src/contracts/) · [Permission matrix](Evidence/Base/Evidence/Permissions.md) · [Agent mandate](Evidence/Base/Implementation/src/supervised/v1.3.0/adapter/mandate.md) · [Console source](Evidence/Base/Console/src/) · [P6 recalculation](Evidence/Research/P6/recalculate.py)

<details>
<summary><strong>Implementation files, versions and supporting records</strong></summary>

| Layer | Implementation and scope |
|---|---|
| Contracts | [FundShare](Evidence/Base/Implementation/src/contracts/HKRMBFundShare.sol), [MockRMBCash](Evidence/Base/Implementation/src/contracts/MockRMBCash.sol) and [RedemptionController](Evidence/Base/Implementation/src/contracts/HKRMBRedemptionController.sol) implement issue, locking, versioned approval, cancellation, settlement and burn. |
| Build | [Compiler and dependencies](Evidence/Base/Implementation/src/package.json), [lockfile](Evidence/Base/Implementation/src/package-lock.json), [artefacts](Evidence/Base/Implementation/src/artifacts/) and [build script](Evidence/Base/Implementation/src/sepolia/build.mjs). Solidity 0.8.26 and OpenZeppelin Contracts 5.0.2. |
| Agent | [Original task](Evidence/Base/Implementation/src/agent_batch1/TASK.md), [review tools](Evidence/Base/Implementation/src/agent_batch3/tools.py), [E20 mandate](Evidence/Base/Implementation/src/supervised/v1.3.0/adapter/mandate.md), [tool schemas](Evidence/Base/Implementation/src/supervised/v1.3.0/adapter/tools.json) and [adapter](Evidence/Base/Implementation/src/supervised/v1.3.0/adapter/session.mjs). |
| Human approval and Gate | [Review interface source](Evidence/Base/Implementation/src/backend/owner_review.html), [Gate service](Evidence/Base/Implementation/src/backend/gate_service.py) and [independent checks](Evidence/Base/Implementation/src/backend/independent_gate.py). Treat the historical service files as source for inspection. |
| Console 1.1 | [Operating guide](Evidence/Base/Console/README.md), [Vue source](Evidence/Base/Console/src/), [offline build](Evidence/Base/Console/build.cjs), [vendor licences](Evidence/Base/Console/vendor/) and [archived screens](Evidence/Base/Browser/). |
| Public deployment | [Sepolia 11155111](Evidence/Base/Implementation/sepolia/), [fourth receipt](Evidence/Base/Implementation/sepolia/04.json) and [subsequent state](Evidence/Base/Implementation/sepolia/later.json). Three deployments and a successful FundShare binding. The wallet changed the transaction route. MockRMBCash remained unbound. No public redemption occurred. |
| Supplement 1.3 | [Historical evidence](Evidence/Supplement/README.md) and [one-fen checks](Evidence/Supplement/Review/One-fen.md). Separate tests must not be interpreted as one end-to-end run. |
| Gate B | [Evidence cards](Evidence/Extension/Gate-B-Evidence-Cards.md) and [prototype](Evidence/Extension/Prototype/). A separate offline simulation covered 13 operations in 216 checks. Its scripted decisions and simulated payment outcomes cannot enforce V2 contract behaviour. |
| P6 | [Common cases](Evidence/Research/P6/Cases/), [task](Evidence/Research/P6/Method/C-instruction.txt), [template](Evidence/Research/P6/Method/fixed.py), [ratings](Evidence/Research/P6/Data/Ratings.csv) and [recalculation](Evidence/Research/P6/recalculate.py). No execution authority. |

</details>

## Offline verification

Run this command from a clean copy of the repository with CPython 3.12 or 3.13. It checks archived records without contacting a blockchain, calling a model or requesting signatures.

~~~sh
python3 -I -B -S verify_release.py
~~~

The final line should read `PASS release | archived records only`.

<details>
<summary><strong>Download instructions, offline Console and verification details</strong></summary>

Download the repository as a ZIP using GitHub’s **Code** menu or clone the assessed commit. Extract the entire directory. Open [Evidence/START.html](Evidence/START.html) locally for the evidence guide or [Evidence/Base/Console/index.html](Evidence/Base/Console/index.html) for the interactive Console. GitHub’s file viewer displays source. The local pages need no installation, wallet, server or live model.

The wrapper checks [SHA256SUMS](SHA256SUMS) and runs the unmodified [archive verifier](Evidence/verify_candidate.py). No dependency installation is needed. The verifier reads saved records. It does not call an RPC, start an agent, request signatures or broadcast transactions.

The [versioned evidence directory](Evidence/README.md) preserves the Phase 9 snapshot, including its earlier packaging labels. This repository README governs access. See the [claim register](Evidence/Base/Evidence/Claims.md), [evidence limits](Evidence/Base/Evidence/Assertions.md) and [implementation guide](Evidence/Base/Implementation/README.md). Work in a disposable copy for any optional build. Retain the original paths and byte content of archived files.

</details>

## Recorded walkthrough

[Download the presentation](https://github.com/happycandy827-cpu/IFTE0007-RMB-Fund-Tokenisation/raw/da90578f69fdf0551f65994917ec671c4a98f51b/Video/IFTE0007-Project-Presentation-V6.mp4) · [Open the video file on GitHub](Video/IFTE0007-Project-Presentation-V6.mp4)

If the browser does not play the video, download the MP4 and open it locally. The recording combines the presenter’s original Teams narration and camera footage with project visuals and highlights added in editing. It replays historical evidence using simulated assets.

<details>
<summary><strong>Chapter guide · 12 scenes in 4 minutes 17 seconds</strong></summary>

| Start | What to look for |
| --- | --- |
| 00:00 | The payroll question |
| 00:13 | [Fund overview](Evidence/Base/Browser/1440-overview.png) |
| 00:22 | [Interest accrual and NAV](Evidence/Financial-Index.md) |
| 00:44 | [How the agent checked the quote](Evidence/Base/Implementation/evidence/Reading-guide.md) and where its authority ended |
| 01:19 | [Why a new deadline required a fresh signature](Evidence/Base/Implementation/evidence/review/Request-5-UTC.csv) |
| 01:40 | [Settlement and reconciliation](Evidence/Base/Browser/1440-settlement.png) |
| 02:03 | [Separate cash shortfall test](Evidence/Base/Implementation/evidence/tests/integration.txt#L23-L28) |
| 02:24 | [Refusal and cancellation](Evidence/Base/Implementation/evidence/E20/README.md) and the earlier approval mistake |
| 02:57 | [Sepolia deployments and binding](Exhibits/README.md#report-cross-reference) |
| 03:15 | [Financial Evidence Report](https://hkrmb-evidence.rollingessay257.chatgpt.site/) |
| 03:22 | [AI and template explanations, including Q16](Evidence/Research/P6/Data/Pairs.csv) |
| 03:50 | [Treasury decision and conclusion](#limits-and-institutional-decision) |

</details>

The [Phase 9 guide](Evidence/README.md) and [Revision 3 guide](Evidence/Base/Implementation/README.md) predate the recording. Their pending notices describe those snapshots. The completed **4:17 walkthrough (V6)** is included in this repository. The download links use a fixed revision of the same MP4.
