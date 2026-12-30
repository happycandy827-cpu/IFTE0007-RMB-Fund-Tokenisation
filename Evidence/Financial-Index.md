# Financial results and evidence index

Use the identifiers below across report versions. Historical figure numbers and page references inside the original modules are local to those documents. [Original evidence register](Base/Implementation/README.md) · [Direct links to receipts and calls](Base/Evidence/Claims.md) · [Assertions and limits](Base/Evidence/Assertions.md)

## Crosswalk to the report

|Question|Status and network|Look first|What remains outside the evidence|
|---|---|---|---|
|What does interest change?|Accounting illustration, Table 1|RMB 25,000 cash plus 75,000 of deposits and 30 accrued over 100,000 units gives 1.0003. Collection alone replaces a receivable.|The hypothetical last row differs from the [local principal conversion](Base/Implementation/evidence/tests/integration.txt), tests 29–34.|
|Can a valid quote fail?|Separate local test signers, E04|Tests 23–28. RMB 30,009 less 14,997 leaves 15,012 unfunded. Cancellation restores 30,000 units.|No active Gate approval of this deficit and no bank payment.|
|Who decides?|Recorded local workflows|[Actual E20 tool trace](Base/Implementation/evidence/E20/trace.json), [contract paths](Supplement/Review/Gate-Matrix.csv), A1–A3|A batch confirmation is not a signature on every action.|
|What went public?|Sepolia 11155111|[Fourth transaction](Base/Implementation/sepolia/04.json) and [subsequent state](Base/Implementation/sepolia/later.json), A4–A6|The wrapper changed, yet binding succeeded. The cash contract remained unbound.|
|What did the extension test?|Offline scripted checks, GB01–05|[Index](Extension/Prototype/Evidence/index.csv), including R03–06 and R13|Simulated outcomes cannot establish bank finality or V2 enforcement.|
|What would an institution need?|Proposed design, sections 2, 3 and 7|Figure 1 assumes an RMB 100 million fund. A 40% corporate share with 25% redemption implies RMB 10 million demand against 8 million cash.|No measured demand, legal entitlement, deposit confirmation or cost saving.|

## E03–E10 | Why a valid price does not guarantee settlement

Original Ganache 1337, Request 5. [Timeline](Base/Implementation/evidence/review/Request-5-UTC.csv) · [Recorded states](Supplement/Evidence/R5-states.csv). Convert fen to RMB by dividing by 100, units by 10⁶ and NAV by 10⁸.

|Measure|48 · request outstanding|49 · approved|50 · settled|Expected 49→50|Observed 49→50|
|---|---:|---:|---:|---:|---:|
|Fund book cash, RMB|14,997.00|14,997.00|13,996.70|−1,000.30|−1,000.30|
|Fund cash tokens, RMB|14,997.00|14,997.00|13,996.70|−1,000.30|−1,000.30|
|Payee cash, RMB|10,003.00|10,003.00|11,003.30|+1,000.30|+1,000.30|
|Net assets, RMB|90,027.00|90,027.00|89,026.70|−1,000.30|−1,000.30|
|Units outstanding|90,000|90,000|89,000|−1,000|−1,000|
|Aggregate locked units|3,000|3,000|2,000|−1,000|−1,000|
|NAV, RMB per unit|1.0003|1.0003|1.0003|0|0|

Compute the expected payment from 1,000 × 1.0003 before comparing balances. Book and token cash represent the same funds. The approval digest was absent, present and then cleared. The next nonce moved 0 → 1 → 1. The burn and mock transfer shared the settlement transaction. Cash as a share of net assets fell from 16.66% to 15.72%. A second identical deduction would preserve 88,026.40 / 88,000 = 1.0003. That is a counterfactual, distinct from H04. Check payment count, payee credit, supply and escrow together.

|Locator|What to check|
|---|---|
|E01–E04 · [allocation](Base/Implementation/figures/Commercial-allocation.csv), [opening](Base/Implementation/evidence/open/receipts.json)|Commercial allocation is proposed. The local issue split was 60,000 and 40,000.|
|E04 / E16 · [integration log](Base/Implementation/evidence/tests/integration.txt), tests 23–34|RMB 30,009 required against 14,997 available. The gap was 15,012. The holder cancelled. Later maturity was a separate change of asset composition.|
|E05–E10 · [initial task](Base/Implementation/evidence/run1/task.txt), [claims](Base/Evidence/Claims.md)|Six calls before review. Instruction A expired unsigned, B after human signature, C received Gate issuance. A second session read back after settlement. A later comparison covered two receipts and 26 historical reads from the same archive. Four timeline entries lack separate timestamp corroboration.|
|E11 · [requests 1–4](Base/Evidence/Cases.md)|R1 timing is inconsistent and the proposal retrospective. R2 holder cancellation restored availability. R3 refusal and R4 revocation each left 1,000 locked.|
|E16 · [D4](Base/Implementation/evidence/tests/D4/independent.json)|Conflicting evidence on RMB 30. A separate comparison also found it. No realised overpayment.|
|E17–E18 · [verifier](Base/Implementation/verify.py)|Offline replay and source checks. Omitted evidence is outside the replay.|
|E20 · [mandate](Base/Implementation/src/supervised/v1.3.0/adapter/mandate.md), [trace](Base/Implementation/evidence/E20/trace.json)|Fresh instance, Request 1, ten calls. Refusal with issuance disabled. Distinguish original R3 where an active service denied issuance.|

## E12–E15 | Sepolia 11155111

[Share](Base/Implementation/sepolia/01.json) 0x845a9aab52868212a8da22d4546baea7ae8bd96f  
[Cash](Base/Implementation/sepolia/02.json) 0x2f4cf8f413b4c96045cb0e0b980c1b7f9450f079  
[Controller](Base/Implementation/sepolia/03.json) 0x45670a73b26c1d3cb4d9d03e823c88fa1125afd4

[Transaction 04](Base/Implementation/sepolia/04.json) succeeded in binding the share contract. The Type 4 path via DelegationManager differed from the planned Type 2 transaction. The fee exceeded budget by about 6.55%. [Strict mismatch](Base/Implementation/sepolia/mismatch.json) and [later state](Base/Implementation/sepolia/later.json) address different questions. Cash remained unbound. No public redemption is evidenced. Step 5 remains on HOLD. Do not retry.

## H01–H07 | Historical evidence

[150-row register](Supplement/Evidence/Historical-results.csv) · [Version links](Supplement/Evidence/Version-links.csv) · [Permission audit](Supplement/Review/Gate-Audit.md)

|ID|Rows or file|Interpretation|
|---|---|---|
|H01|[P24, G19, X09, X15](Supplement/Review/One-fen.md)|One extra fen met four checks across separate fixtures. X09 enforces specific scope. X15 uses a compound guard. No continuous four-stage run.|
|H02|G02–10, G42 and the R5 timeline|Host and chain time checks constrain stale authority. An existing issue record can prevent a repeat. No guarantee of reissue.|
|H03|X25–26|Lost response followed by a reconciliation requirement before retry. Memory fixture only.|
|H04|L07, L11|Original Request 1 offline ledger mutation and repeated receipt. An unchanged ratio can conceal duplicate deduction. No actual duplicate payment.|
|H05|M13–18|Mock supply limit and maturity identifier reuse after rejection. Test fixture only.|
|H06|P19–21, P24, P28, P31|Tool, state and output restrictions tested with synthetic inputs. A valid amount cannot certify explanatory reasoning.|
|H07|[R3 evidence](Base/Evidence/Cases.md)|The early proposal and later refusal refer to different digests. Do not join them as one continuous instruction.|

## GB01–GB05 | Separate offline extension

[Cards](Extension/Gate-B-Evidence-Cards.md) · [Coverage](Extension/Permission-Matrix.csv) · [Observation index](Extension/Prototype/Evidence/index.csv) · [Full snapshots](Extension/Prototype/Evidence/observations.jsonl). In the original matrix, Comparison refers to the identical [Base contracts](Base/Implementation/src/contracts/). Controller denotes HKRMBRedemptionController.

* GB01 covers 13 actions. Of 169 B checks, 143 final steps blocked dispatch. A further 32 F checks did so. These 175 before/after business snapshots agree. Audit events may still change. The remaining 15 R checks cover recovery. The 216 observations share fixtures.
* GB02 R01–02 and R14 show holder exit after expiry or service loss once status is known. The issue in R01 is supplied history. GB03 R13 reprices 1,000 units on a new request from RMB 1,000.30 to 1,000.00. The simulated RMB 0.30 difference is neither a fee nor a realised loss.
* GB04 R03–06 distinguish applied and absent actions before release or retry. R15 concerns an application ticket. GB05 limits all conclusions to the offline model. Approval relay is restricted to X1 and approved cash must reconcile and suffice in the prototype. V2 permits relay of valid paired signatures and checks sufficiency at settlement without enforcing equality there. Direct V2 calls fall outside Gate B.

## P6 | Separate explanation comparison

[Results, case texts and deviations](Research/P6/index.html) · [Protocol](Research/P6/Method/Design.md) · [Ratings](Research/P6/Data/Ratings.csv). A, B and C here label methods. They do not refer to R5 instructions or Gate B. P6 neither authorised nor settled a request.


[AI-assisted assessment disclosure](Scoring-Disclosure.md). P6 B and C passed content in 4 and 12 cases respectively. Raw timings met the 120-second deadline in 12 and 11 documented cases. One C time is unknown. The combined counts are 4 and 11. The timed usability columns include the content gate.
