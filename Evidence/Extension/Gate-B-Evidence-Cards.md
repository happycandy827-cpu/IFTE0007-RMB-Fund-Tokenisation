# Gate B | Evidence cards GB01–GB05

**Scope.** These cards describe the archived Phase 3 application prototype. All actors, decisions, clocks and balances are synthetic. One Python process and an in-memory state machine stood in for services and a ledger. No new business runs were made in Phase 4. The 216 observations are checks, many sharing fixtures. They do not represent 216 independent experiments.

**Locator.** Under Prototype/Evidence/, index.csv maps each ID to a one-based line of observations.jsonl. Each row contains inputs, expected and actual values and a match flag. Cash uses fen, fund units use millionths and the NAV scale is 100,000,000. Amounts below are expressed in RMB. Actor labels indicate responsibilities in the fixture.

## GB01 | Permission coverage

**Question.** Can the application prevent a call from reaching its simulated executor when the caller or the review record fails the policy?

**Environment and inputs.** Phase 3 offline, B01-01 to B13-13, lines 1–169. The actions are initial minting, allowance, funding, opening, valuation publication, request, cancellation, approval relay, revocation, settlement, pausing and resuming intake, and deposit maturity. Each has 13 checks. F01–F32 (170–201) add specific business boundaries. See Permission-Matrix.csv.

**Expected.** A valid operation or fresh confirmation after refusal can proceed once. The other eleven checks per action should produce no additional dispatch or change of financial state.

**Observed.** Across the 169 measured steps, 26 allowed one dispatch and 143 allowed none. Setup calls, such as the first use of a replayed ticket, are excluded from those counts. All 32 further boundary observations matched their specifications. In F11, an approval proposing RMB 1,000.31 in place of RMB 1,000.30 stopped before dispatch.

**Responsibility and boundary.** The application checks a scoped decision against the caller, target, action, parameters, current state and time. Holders confirm their own requests and cancellations. The approver controls revocation. Other decisions use designated review roles. V2 already restricts roles and lifecycle transitions and verifies two signatures for settlement approval and maturity. The prototype additionally restricts the approval relay to X1. It cannot impose that choice or its additional confirmations on a direct contract call.

## GB02 | Expired authorisation and cancellation

**Question.** Can the holder recover units when an instruction expires and the service is unavailable?

**Inputs and expected behaviour.** Phase 3 offline, R01 and R02 (202–203), R14 (215). Order 1 locks 1,000 of A’s 60,000 units. One fixture starts with an external issue record before approval, the other with approval recorded. Both clocks reach the exclusive deadline. Neither old action should proceed. Once a Pending order and absence of an uncertain payment are established, its holder should be able to cancel without further Gate availability.

**Observed.** R01 returned AUTH_TIME and R02 returned AUTHORITY before the service was switched off. A then cancelled. Available units rose from 59,000 to 60,000 and escrow fell to zero. Cancellation made no payment. R14 separately allowed holder cancellation with intake paused, the incident flag set, the valuation inactive and the service offline. Later payment in R01 and R02 belongs to new order 2. Revocation alone left the exit step to the holder in R12 (213).

**Responsibility and boundary.** Operations must establish the order and payment status. Only the holder elects to cancel or reapply. Prior issuance was supplied as a fixture. This does not test a live signer, persistence or reissuance under the old identifier. A holder may lose the original price or queue position.

## GB03 | Repricing after recovery

**Question.** Should a replacement order inherit the expired quote?

**Environment and inputs.** R13 (214), Phase 3 offline. The fixture reverses a simulated RMB 30 receivable across 100,000 units. The publisher supplies valuation version 2 after cancellation. The fund has no liabilities in this scenario.

| Measure | Original request | New request |
|---|---:|---:|
| Request ID | 1 | 2 |
| Units | 1,000 | 1,000 |
| NAV (RMB per unit) | 1.0003 | 1.0000 |
| Redemption amount (RMB) | 1,000.30 | 1,000.00 |

**Expected and observed.** The expired settlement stopped. The holder cancelled and reapplied under a new identifier. The old amount proposed for order 2 returned PARAMETERS. The fresh authorisation fixture supported a single RMB 1,000.00 payment. Final assets were RMB 99,000 across 99,000 units. The first column is an unexecuted quote. The second shows the amount settled.

**Interpretation.** The RMB 0.30 difference equals 1,000 × (1.0003 − 1.0000). It is a simulated difference in redemption amounts. There was no second payment, realised fee or observed investor loss. Fresh pricing prevents a stale claim on the remaining pool. The manager would need to disclose the risk of repricing to the holder.

## GB04 | Lost response and reconciliation

**Question.** How can operations avoid both duplicate payment and premature release of escrow after a timeout?

**Environment and expectation.** Phase 3 offline. R03–R06 (204–207) deliberately suppress the response after a simulated attempt. With an unknown outcome, both resubmission and cancellation should stop until risk reviewer K1 supplies a matching final snapshot.

| ID | Simulated ground truth | Observed after reconciliation |
|---|---|---|
| R03 | Settlement applied | RMB 1,000.30 paid once. Cancellation rejected as NOT_PENDING. |
| R04 | Settlement absent | No payment. A cancelled the confirmed Pending request. |
| R05 | Approval applied | No payment. Approval left the order Pending and cancellable. |
| R06 | Approval absent | No payment. A cancelled after the outcome was confirmed. |
| R15 (216) | Settlement definitively absent | Old ticket consumed. Fresh confirmation allowed a second attempt, with one payment overall. |

**Observed control.** In R03–R06, the dispatch counter remained at one during uncertainty. An absent or inconsistent snapshot and an unauthorised reviewer did not clear the hold. Only the matching snapshot supplied by K1 resolved it. R07 (208) separately exercised two threads using one ticket. R08 (209) exercised cancellation before payment.

**Interpretation.** Operations must establish finality before restoring either route. Real payment references, settlement finality, restart recovery and cross-system reconciliation remain untested. The fixture knows the true outcome by construction.

## GB05 | Limitations and adoption decision

**Evidence.** R09 (210) begins with an approved request. The expected and observed behaviour was that pausing intake still permitted a payment of RMB 1,000.30. R11 (212) links eight simulated steps in one process. It ends with RMB 23,999.70 of fund cash, RMB 1,000.30 received and 99,000 units outstanding. Neither observation establishes an emergency freeze or production readiness.

**Boundary.** Gate B is a separate offline prototype with no V2 integration, bank payment, fresh human signature, real Gate issuance, deployment or new on-chain transaction. The process trusts identities, approval fixtures and its simulated reconciliation oracle. The additional controls apply only inside the application. No signature custody, multi-host independence, durable lock, crash recovery or bypass prevention was demonstrated.

**Decision.** Retain the existing contract baseline. Before considering integration, the service owner should demonstrate persistent attempt records, independently authenticated reviewers, authoritative finality and equivalent controls on every supported entry point. Risk management should test an emergency payment stop separately from intake suspension and preserve safe holder exits.
