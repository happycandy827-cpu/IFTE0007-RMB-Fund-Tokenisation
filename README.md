# AI-assisted redemption of tokenised RMB fund units

**IFTE0007 · Asset tokenisation · Hong Kong money market fund simulation**

**Start with the 4:17 walkthrough**, then use the Console and Evidence Report to verify Request 5.

<table>
<tr>
<td width="34%" valign="top">
<a href="https://github.com/happycandy827-cpu/IFTE0007-RMB-Fund-Tokenisation/raw/da90578f69fdf0551f65994917ec671c4a98f51b/Video/IFTE0007-Project-Presentation-V6.mp4"><img src="Exhibits/Video-preview.png" width="100%" alt="Download the 4 minute 17 second video walkthrough of Request 5"></a>
<p><strong><a href="https://github.com/happycandy827-cpu/IFTE0007-RMB-Fund-Tokenisation/raw/da90578f69fdf0551f65994917ec671c4a98f51b/Video/IFTE0007-Project-Presentation-V6.mp4">Download video walkthrough</a></strong></p>
04:17 · MP4 · 1080p · 54.8 MiB<br>
<a href="#recorded-walkthrough">Chapter guide</a>
</td>
<td width="33%" valign="top">
<a href="https://hkrmb-fund-console.rollingessay257.chatgpt.site/#overview"><img src="Exhibits/Console-preview.png" width="100%" alt="Open the Fund Console to inspect the simulated portfolio and redemption workflow"></a>
<p><strong><a href="https://hkrmb-fund-console.rollingessay257.chatgpt.site/#overview">Open Fund Console</a></strong></p>
Follow the agent’s proposal, human approval and settlement of RMB 1,000.30.
</td>
<td width="33%" valign="top">
<a href="https://hkrmb-evidence.rollingessay257.chatgpt.site/"><img src="Exhibits/Evidence-preview.png" width="100%" alt="Open the Evidence Report to examine the archived transactions, refusal and research results"></a>
<p><strong><a href="https://hkrmb-evidence.rollingessay257.chatgpt.site/">Explore Evidence Report</a></strong></p>
Check seven figures, inspect a refusal and compare AI notes with templates.
</td>
</tr>
</table>

[Report appendices A1–A6](Exhibits/README.md#report-cross-reference) · [Settlement replay](https://hkrmb-fund-console.rollingessay257.chatgpt.site/#settlement) · [Offline verification](#offline-verification)

**Can a company rely on an approved redemption to meet payroll?** Approval reserves no cash. On Ganache, Request 5 paid RMB 1,000.30 and burned 1,000 units. In a separate test, a valid approval left a cash shortfall of RMB 15,012. The links below trace both outcomes using archived records and simulated cash.

[View the full-size Console screenshot](Evidence/Base/Browser/1440-overview.png)

[Review the settlement](#follow-the-money) · [Inspect a refusal](#what-the-agent-did) · [Interpret P6](#what-the-comparison-supports) · [Find the code](#source-and-evidence-guide)

## Start here

| To inspect | Open |
|---|---|
| The price used for Request 5 | [Valuation evidence and receipts, blocks 46–50](Exhibits/README.md) and [the block 47 receipt](Exhibits/Valuation-47.json) |
| **E06–E09** · Authorised redemption | [Request 5 timeline](Evidence/Base/Implementation/evidence/review/Request-5-UTC.csv) and [blocks 48–50](Evidence/Supplement/Evidence/R5-states.csv) |
| **E04** · Cash shortfall in a separate test | [Tests 23–25](Evidence/Base/Implementation/evidence/tests/integration.txt#L23-L25), [state checks](Evidence/Base/Implementation/src/tests/integration_local.mjs#L120-L132) and [limits of the assertions](Evidence/Base/Evidence/Assertions.md) |
| **E20** · Refusal on a fresh ledger | [E20 guide](Evidence/Base/Implementation/evidence/E20/README.md) and [ten tool calls](Evidence/Base/Implementation/evidence/E20/trace.json) |
| Original ledger · Requests 2, 3 and 4 | [Mistaken approval, refusal and revocation](Evidence/Base/Evidence/Cases.md) and [cancellation receipt](Evidence/Base/Evidence/Extracts/R2Receipt.json) |
| Who can approve, pay or cancel | [Contract permissions](Evidence/Base/Evidence/Permissions.md) and [entry points](Evidence/Supplement/Review/Gate-Matrix.csv) |
| Earlier development | [Remix VM exhibits](Exhibits/README.md#earlier-development-views) from a separate instance |
| What reached the public testnet | [Five explorer views of four Sepolia transactions](Evidence/Base/Implementation/sepolia/explorer/index.csv) and [the appendix page guide](Exhibits/README.md#report-cross-reference) |
| **P6** · Explanation study | [Scoring disclosure](Evidence/Scoring-Disclosure.md) and [paired outcomes](Evidence/Research/P6/Data/Pairs.csv) |

**Interactive review.** Download the repository as a ZIP using GitHub’s **Code** menu or clone the assessed commit. Extract the entire directory. Open [Evidence/START.html](Evidence/START.html) locally for the evidence guide or [Evidence/Base/Console/index.html](Evidence/Base/Console/index.html) for the interactive Console. GitHub’s file viewer displays source. The local pages need no installation, wallet, server or live model.

In the Console, select **Approval & Gate**, compare instructions A, B and C, then open **Settlement** to inspect both sides of the payment. Under **AI Review**, switch from Request 5 to E20. **Evidence index** opens the source references for the current screen. **Simulator** changes hypothetical inputs in memory. It cannot change the archived transactions.

## Follow the money

Thirty yuan of accrued interest increased the value of 100,000 units from RMB 1.0000 to 1.0003 per unit. The receivable contributed to NAV before any cash arrived. MockRMBCash represents simulated spendable cash. Its balance and the cash ledger describe the same resources.

On the original local Ganache chain (1337), the [valuation at block 47](Exhibits/Valuation-47.json) recorded version 3. Investor A requested 1,000 units at block 48. Escrow prevented reuse while the units remained outstanding. The agent recommended review. Instruction A expired unsigned. B expired after human signature. The changed deadline required a fresh signature on C, which alone received the Gate signature. Approval at block 49 reserved no cash. The Executor triggered settlement at block 50.

| Request 5 · E06–E10 | Approved · 49 | Settled · 50 | Expected change | Recorded change |
|---|---:|---:|---:|---:|
| Fund ledger cash (RMB) | 14,997.00 | 13,996.70 | −1,000.30 | −1,000.30 |
| Fund cash tokens (RMB) | 14,997.00 | 13,996.70 | −1,000.30 | −1,000.30 |
| Investor A cash (RMB) | 10,003.00 | 11,003.30 | +1,000.30 | +1,000.30 |
| Net assets (RMB) | 90,027.00 | 89,026.70 | −1,000.30 | −1,000.30 |
| Units outstanding | 90,000 | 89,000 | −1,000 | −1,000 |
| Units locked | 3,000 | 2,000 | −1,000 | −1,000 |
| NAV per unit (RMB) | 1.0003 | 1.0003 | 0 | 0 |

The expected payment was 1,000 × RMB 1.0003 = RMB 1,000.30. Payment and the burn were atomic in this simulated system. NAV stayed constant while cash fell from 16.66% to 15.72% of net assets. A duplicate payment and burn at the same price could also leave NAV unchanged. Checking the payee and the closing supply therefore matters.

**A separate shortfall test** illustrates the risk to the next investor. Local test signers approved RMB 30,009 against RMB 14,997 without the live Gate service. Settlement failed before any partial payment or burn. The holder could cancel even while new requests were paused. [Tests 23–28](Evidence/Base/Implementation/evidence/tests/integration.txt#L23-L28) record the rejection and cancellation. The test checked book cash, supply, request status and escrow after the failed settlement. It did not decode the revert reason. The [financial index](Evidence/Financial-Index.md) explains the remaining calculations and the H01–H07 historical checks.

## What the agent did

The supervised agent could inspect evidence, request a deterministic quote and propose review. Its tools could neither sign nor transfer cash. The adapter checked the inputs, accounting treatment and proposed amount. For Request 5, the [first session](Evidence/Base/Implementation/replay/evidence/stage_04/runs/44b0e99539b944f1a56bbb0ff8dd8c95/calls.jsonl) proposed review. A [separate session](Evidence/Base/Implementation/replay/evidence/stage_04/runs/d78247b476864d5a9fea95fafb563b17/calls.jsonl) read back settlement after reconciliation.

![Archived E20 session in AI Review with the selected tool call, decision and state evidence](Evidence/Base/Browser/1440-ai-e20.png)

**E20** used a fresh local instance. The agent compared dated records, proposed review, waited for a decision and read the resulting state. Human refusal left 1,000 units pending and locked. Issuance was disabled in E20. The separate [Request 3 record](Evidence/Base/Evidence/Cases.md) shows denial by an active Gate. Cancellation returns units to the holder. Refusal and revocation alone do not.

**[D4](Evidence/Base/Implementation/evidence/tests/D4/)** recorded a discrepancy over whether interest had been collected. The agent stopped to seek clarification. A rule also detected the discrepancy. This motivated a separate comparison of explanations.

## What the comparison supports

Across 12 paired simulated cases, fixed templates averaged 8.42/10 and AI notes 9.75/10. The AI notes scored higher in eight pairs and tied in four, including both cash shortfalls. The [paired records](Evidence/Research/P6/Data/Pairs.csv) distinguish content quality from documented timing.

| Criterion | Fixed template | AI note |
|---|---:|---:|
| Met the content criteria | 4/12 | 12/12 |
| Documented within 120 seconds | 12/12 | 11/12 |
| Met both requirements | 4/12 | 11/12 |

Timing methods differed. The first AI note had no recorded time, so its timeliness is unknown.

Codex suggested scores, flags and reasons for [all 36 entries](Evidence/Scoring-Disclosure.md). All 24 template and AI score vectors matched those suggestions. The AI prompt explicitly requested the responsible role and the conditions for resuming work. AI notes were longer in every case (75–88 words versus 27–66). These differences prevent attributing the 1.33-point mean gap to AI alone. The ratings cannot establish independent human preference, better decisions or time savings. [Design and deviations](Evidence/Research/P6/Method/Design.md) · [Sensitivity analysis](Evidence/Research/P6/Data/Sensitivity.csv)

## Source and evidence guide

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

## Offline verification

In a clean checkout, from the directory containing this README, run the following with standard CPython 3.12 or 3.13.

~~~sh
python3 -I -B -S verify_release.py
~~~

The wrapper checks [SHA256SUMS](SHA256SUMS) and runs the unmodified [archive verifier](Evidence/verify_candidate.py). A clean copy reports `PASS release SHA-256 404 files plus manifest` and ends with `PASS release | archived records only`. No dependency installation is needed. The verifier reads saved records. It does not call an RPC, start an agent, request signatures or broadcast transactions.

The [versioned evidence directory](Evidence/README.md) preserves the Phase 9 snapshot, including its earlier packaging labels. This repository README governs access. See the [claim register](Evidence/Base/Evidence/Claims.md), [evidence limits](Evidence/Base/Evidence/Assertions.md) and [implementation guide](Evidence/Base/Implementation/README.md). Work in a disposable copy for any optional build. Retain the original paths and byte content of archived files.

## Limits and institutional decision

Approval of a redemption is checked on chain against both signatures. Funding, opening and valuation use role controls. Holders apply and cancel directly. Gate B ran offline and could not enforce approval on those paths. Archive checks cannot recover omitted signature bytes, independently attest a hosted model or establish actual bank assets. A bank transfer would need separate confirmation and reconciliation before retry or release.

I would retain deterministic pricing and authorisation, use templates routinely and trial supervised AI for conflicting records. A shared ledger would need to improve verification enough to justify its costs and demonstrate safe recovery before replacing a registrar’s database.

## Recorded walkthrough

The [Phase 9 guide](Evidence/README.md) and [Revision 3 guide](Evidence/Base/Implementation/README.md) predate the recording. Their pending notices describe those snapshots. The completed **4:17 walkthrough (V6)** is included in this repository. The download links use a fixed revision of the same MP4.

[Download the presentation](https://github.com/happycandy827-cpu/IFTE0007-RMB-Fund-Tokenisation/raw/da90578f69fdf0551f65994917ec671c4a98f51b/Video/IFTE0007-Project-Presentation-V6.mp4) · [Open the video file on GitHub](Video/IFTE0007-Project-Presentation-V6.mp4)

If the browser does not play the video, download the MP4 and open it locally. The recording combines the presenter’s original Teams narration and camera footage with project visuals and highlights added in editing. It replays historical evidence using simulated assets.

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
