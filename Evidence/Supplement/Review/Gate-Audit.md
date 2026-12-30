# Authority over token actions

**Scope** | Frozen Candidate 1.2 and selected historical fixtures. Static review with passive comparison of existing records. No controls were changed.

## Finding

The strongest evidence concerns a specific redemption. Request 5 shows agreement on the same terms by the human approver and the issuer of the Gate signature, followed by a contract-enforced check and a restricted settlement. E20 shows additional controls on the operations leading to a review. Neither case establishes a universal approval requirement for all token movements.

The revised IFTE0007 brief calls for deterministic permission checks and human approval before any state-changing token action. Its scope includes target, function, recipient, amount, evidence freshness and request identifier where relevant. The instruction does not itself specify a particular signature technology. Two readings matter.

* For delegated redemption execution, the agent has no spending tool. A valid pair of signatures must precede settlement. The evidence is strong on that route.
* Across all token actions, human review and a separate policy decision are not universally enforced. A holder transaction or a role check gives limited evidence of intent. Even where a supervised application obtained consent, other callers with the requisite role can use the contracts directly. The scope gap should be disclosed.

## Inventory and cross-reference

[Gate-Matrix.csv](Gate-Matrix.csv) covers 13 Controller (C), five FundShare (F) and six MockRMBCash (M) writable functions from the compiled interfaces, three constructors and three disabled pure F methods. A nested token call is counted as an interface, not a separate customer decision. No coverage percentage is inferred. Contract references are to Implementation/src/contracts in Candidate. OZ refers to the inherited OpenZeppelin ERC20 source at version 5.0.2. B denotes an original Ganache block, F and T denote share and integration fixture tests. M, G, X, L, P, S and V followed by a number refer to [historical rows](../Evidence/Historical-results.csv). Dash in the E20 column means the schedule did not call that path.

### 1. Before the agent

E20 is a fresh instance. Under Implementation/src/supervised/v1.3.0, adapter/ledger.mjs 8–15 defines a fixed schedule. The operator confirmed a first plan for steps 1–9 (deployment, both bindings, setup mint, mock allowance, funding and opening), then a separate valuation plan at step 10 and a holder lock at step 11. Runtime rules.mjs 20–63 reconstructs plans, verifies wire fields, receipts and timing where relevant. operator.mjs 64–95 and host.mjs 93–118 bind confirmation to the displayed stage and view. sender.mjs 46–100 waits before each batch, checks each row, account, network, nonce, fees and observed state and compares the transaction with its plan. See Implementation/evidence/E20/trace.json, H0b-1, H0b-2 and H1, and P29–31 for separate preparation checks.

These are meaningful application controls. Nine planned actions share one initial confirmation. The sender uses test roles. The human does not separately sign each transaction. H2 authorises a refusal message only. No independent Gate signature was issued. This evidence cannot be transferred to the original Ganache opening or Sepolia.

### 2. Review, refusal and authorisation

Source paths below start at Implementation/src.

| Boundary | What it enforces | What remains outside it |
|---|---|---|
| agent_batch3/tools.py 58–86, supervised/v1.3.0/adapter/session.mjs 98–137 and 178–198 | Pinned reads, validation, integer pricing and a bounded candidate. E20 validates the snapshot before the first model request and checks structured fields before review. | Neither a transaction tool nor a guarantee that the free-text reasons are financially sound. D4 and E20 have different adapters and cases. |
| backend/api.py 65–94 and 140 ff., gate.py 67–113 | Workflow routes manage records. The offline evaluator cannot promote a caller-supplied claim to verified authority. | A successful HTTP response or offline check cannot issue the Gate signature. |
| backend/owner_review.js 117–119, 177–233, local_workflow.py 128–207, review_decision.py 1–27 | The interface distinguishes modes. The service distinguishes rejection, intent approval and a confirmed on-chain revocation. | R2 shows an intent can be signed in error. Button visibility does not constrain the contract or establish the operator's understanding. |
| backend/independent_gate.py 41–81, 96 ff. | Legacy issue checks prior digest, approved human record, preflight and state. The legacy route excludes R5 v3. | Its digest check differs from the request-wide rule used for C. A preflight cannot itself issue. |
| backend/gate_service.py 31–105 | Trusted state, network, controller, function scope, token pair, configuration, evidence hash and version, NAV, timing, holder, recipient, shares, nonce, amount, two balances, provenance and human signature. | The owner-v3 path compares wall time with block time and expiry, including after signature verification. This extra clock check is scoped. The class's issue method is disabled. |
| backend/request5_execution.py 29–48,132–162 and request5_issue.py 25–54 | The dedicated order pins ID 5, version 3, nonce 0, 1,000 units, 100,030 fen, expiry, approval and anchor. A serialised audit query rejects prior request ID **or** digest. Role, signature and unchanged head are checked before commit. | This is a local issuance record. It cannot guarantee uniqueness across independent databases or automatically replace an issued but unusable intent. |
| backend/request5_execution.py 237–290,325–405 | Checks the exact phase, ledger, holder and both cash balances. A durable attempt marker precedes submission. Receipts, events and state are reconciled. | Journal protection depends on retaining that journal. Post-payment checks detect discrepancies after the event. Console/src/finance.js 33–45 separately reconstructs seven financial rows. |

The signed settlement action binds the economic transaction to the designated contract and token pair. Anyone can relay a valid pair to C.approve. The Gate preflight checks the supplied request snapshot, while the dedicated R5 order pins the request number and C.approve looks up the signed ID. X21 recorded InvalidSignatures on the changed ID in that fixture. No universal error code follows from this observation.

### 3. Execution and recovery

A expired unsigned. B replaced the expiry after a deterministic review and expired after human approval but before issuance. C required fresh human approval. The 15 message fields of B and C differ only in expiry. One Gate row was added for C. See Implementation/evidence/review/Request-5-UTC.csv and the RECHECK, OWNER-RENEW and GATE-ISSUE records in Implementation/replay/evidence/stage_04. A paused test chain can retain an apparently valid block timestamp after wall-clock expiry. G03–07 illustrate the protection. The R5 workflow also requires 600, 300 and 120 seconds of headroom for issuance, approval and settlement respectively. These are time limits, not cash commitments.

At block 49 the Controller consumed the approval nonce, stored the digest and left the request Pending. No balance moved. At 50 only the Executor could settle against the stored approval. Both deadlines, version, quote and each cash balance were checked. Payment and burn shared a transaction. The digest cleared, the nonce stayed at one and the historical amount and version remained stored. Those retained fields grant no authority. See [R5-states.csv](../Evidence/R5-states.csv), C44–45, 292–338 and 413–421. The local program reconciled first. A second linked agent run reviewed the result. The archived independent comparison covers two receipts and 26 historical reads. It is distinct from the seven financial measures and from this supplement's file checks.

| Case | Containment | Remaining exposure |
|---|---|---|
| R2, Evidence/Extracts/R2Before, R2Receipt, R2After and R2Check JSON | The operator reported intending to refuse. The system recorded approval off chain. Investor B cancelled at block 40 before Gate issuance or on-chain approval. Escrow fell by 1,000 units and the record became stale. | The subsequent denial did not detect the original intention. |
| R3, Implementation/evidence/refusal/J1.txt and J2.txt | Signed off-chain rejection and a separate active Gate denial. | Still Pending and 1,000 locked. The earlier proposal and the intent referenced at rejection have different digests. |
| R4, Evidence/Extracts/R4Before and R4After JSON | Revocation at block 43 removed the recorded approval and advanced nonce 1 to 2. | No release. Revocation requires a stored digest. A holder can cancel a Pending request, subject to transaction order. |
| E20, Implementation/evidence/E20 | One ten-call supervised refusal run. H2 offered rejection or exit. The adapter reported zero issues and unchanged state at block 11. | No active issuing service. CONFIRMED closes the review. Original refusal signature bytes were not retained for offline re-verification. |
| T23–28, T35–38 | Local test signers authorised requests. Insufficient funds blocked settlement. A holder cancelled during intake pause. In another fixture a smaller request settled. | No live Gate issuance shown. The larger request already exceeded liquidity. These tests establish neither a chosen priority rule nor contention between two individually affordable requests. |

### 4. Remaining boundaries

* C.recordMaturity consumes a separate dual-signed claim with a nonce, nonzero arrival hash and elapsed time. T29–34 and T55 use fixture signers. The code cannot independently verify receipt of bank funds. M enforces a second ID check and supply cap.
* Pausing requests affects intake only. Approval and eligible settlement remain callable by inspection. A holder can still cancel. Suspending a local process cannot invalidate an already signed message. Fixed roles lack a general rotation route.
* An ordinary M transfer could make token cash exceed book cash. C.fundSetup expects zero starting Controller cash. C.settle checks sufficiency on both sides, not equality. The scoped R5 workflow checks exact expected balances. This difference is a code inference, not a reported incident.
* The prelaunch delay and Guardian protect a different refund path. Scheduling does not disable opening. The shared host does not establish separate signing institutions or the physical location of credentials.
* Public evidence stops after three deployments and the share binding. Successful binding and TX_MISMATCH coexist. Mock cash remains unbound. Step 5 remains on HOLD. No public redemption is claimed.

### 5. Proposed assurance boundary

A future policy should bind the displayed actor, target, action, beneficiary, units or cash, request or batch identifier, current evidence, expiry and replay protection. Require separate business consent for issuance, supply increases and outgoing payments. Include minting, allowances and ordinary mock transfers in the scope decision. Keep protective revocation available. For cancellation, preserve a holder-only return to the original holder with no cash or redirection and explicit consent. If independent approval is required even for an exit, evaluate a narrowly pre-authorised return with an outage procedure and obtain a scope ruling. A UI-only change would leave direct calls unaffected. Acceptance requires evidence from a separately authorised version. No such change or test is represented here.
