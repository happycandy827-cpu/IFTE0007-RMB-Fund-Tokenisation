# Contract permissions and evidence limits

[Share F](../Implementation/src/contracts/HKRMBFundShare.sol) · [Cash M](../Implementation/src/contracts/MockRMBCash.sol) · [Controller C](../Implementation/src/contracts/HKRMBRedemptionController.sol) · [Opening receipts](../Implementation/evidence/open/receipts.json) · [Test keys](Assertions.md)

A role check establishes which address can call a function. It does not establish separate human review. The recorded agent tools can request a candidate, read records, calculate, wait, report or stop. None exposes a token transaction. Unless stated below, there is no additional human and Gate signature requirement. Block numbers refer to the original Ganache instance. T and F# denote historical fixture results. Limits and untested consequences follow from code inspection.

|Operation and source lines|Caller and enforced conditions|Observed evidence and limit|
|---|---|---|
|Construct F30–35, M40–52, C174–202|Deployer supplies roles and tokens. Selected roles must differ, including human, Gate and Executor.|20–22. Fixed roles, no key rotation. Distinct addresses do not prove separate operators.|
|bindController F37–48, M54–67|Each binding Executor once. Candidate must expose the matching getter. C200–202 checks both bindings.|23–24, F#1–6. Sepolia only bound F. Getter checks alone cannot attest code quality.|
|mintSetup M69–76|Funder once after both bindings. 2,500,000 fen to the Funder.|25. No independent approval service shown.|
|M14 inherited ERC-20 approve, transfer and transferFrom|Holder or authorised spender subject to balance and allowance. Cash remains transferable.|26–27 and 50 cover funding and payment only. Unsolicited transfers can separate token and book cash.|
|fundSetup C204–216|Funder with allowance, Unfunded, both bound, fixed supply and zero starting Controller cash. Records principals and pulls cash.|27. Simulated deposits, no custody check.|
|open C218–227 → issue F50–55,87–93|Executor opens once from Funded. Only the ready Controller issues 60,000 and 40,000 units.|28, T1–4, F#7–8. No continuing subscription engine.|
|F75–85 transfer, transferFrom, approve|All callers blocked. The Controller moves units internally.|F#9–11. No proof of beneficial ownership.|
|publishValuation C239–258|Publisher alone. Open, UTC pricing date, maximum two-day window, restricted interest and nonzero hash. Every version increments.|T5–6,18–20,34. R5 used one day. The hash does not authenticate a bank statement.|
|request C264–276 → lock F57–61|Holder, open and unpaused, valid valuation and positive quote. Holder is payee. Escrow preserves supply.|48, T7–8,27,53. Holder acts before agent review.|
|cancel C278–286 → release F63–67|Original holder while Pending, including during a request pause. Clears digest and releases escrow.|R2 block 40, T26,46. No automatic cancellation on refusal.|
|approve C288–311,418–421|Any relayer presents human and Gate signatures on the same EIP-712 intent. Checks chain, target, action, tokens, config, request, holder, recipient, units, amount, version, evidence hash, expiry and nonce.|R5 Executor at 49, T9–20,42–44. Pending, nonce advances. No cash reservation.|
|revoke C313–320|Human approver alone, only while Pending with a stored digest. Clears digest and advances nonce.|R4 block 43, T39–41. Cannot withdraw an unrelayed signature this way.|
|settle C322–338 → M.transfer and F69–73 burnEscrow|Executor only. Stored approval, current valuation, same version and quote, both deadlines and both cash measures. Payment and burn revert together.|R5 block 50, T17–25,35–40,45,54–55. No second live Gate call. Bank payments would need reconciliation.|
|recordMaturity C340–369 → mintForMaturity M78–88|Executor plus human and Gate signatures on the maturity intent. Claim ID, principal, interest, evidence hash, nonce, expiry and 1/7-day wait. Cash cap RMB 100,030. Deactivates valuation.|T29–34 and T55 preparation use test signatures. No operational arrival-verification service demonstrated.|
|pauseRequests / resumeRequests C371–381|Executor switches intake only.|T26–28. Existing eligible settlements remain callable by inspection. No success during pause claimed.|
|schedulePrelaunchAbort C383–388 and prelaunchAbort C390–411|Funder schedules while Funded before issue. After one day the Funder submits the Guardian's signed refund to the original Funder only.|T4,47–51,56. Separate Guardian, no Gate. Scheduling alone does not prevent opening.|

C44–45 defines Unfunded, Funded, Open and Aborted. A request moves from Pending to Cancelled or Settled. Approval and revocation change authority while Pending. C161–172, F24–28 and M36–38 list events.

## What the operational Gate adds

[Preflight](../Implementation/src/backend/gate_service.py) lines 31–105 checks the trusted snapshot, scope, evidence, time, request, liquidity and human signature. Its issue method is disabled. The [R5 issuer](../Implementation/src/backend/request5_issue.py) lines 25–54 checks duplicate request or digest, anchors and role, then records issuance. [Execution](../Implementation/src/backend/request5_execution.py) lines 39–48, 132–160 and 336–406 ties this path to ID 5, version 3, nonce 0 and 100,030 fen. This is a scoped service. Automatic replacement after issuance was not demonstrated. [R3](../Implementation/src/backend/independent_gate.py) lines 46–56 used a separate approved-record check. Human and Gate roles shared a host.
