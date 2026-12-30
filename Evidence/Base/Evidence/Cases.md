# Four requests on the original Ganache ledger

Use the [source register](Provenance.csv) for original filenames, fields omitted, translations and separate original and extract hashes. Extracts permit internal comparisons. Only holders of the originals can compare them byte for byte. The human approval records contain reported results, without signature bytes. No record establishes what a person understood.

## R1 • Why transaction order matters

|Clock or sequence|Observation|
|---|---|
|Chain order|[Block 35](../Implementation/src/agent_batch1/fixtures/snapshot.json) pending → [36](../Implementation/replay/evidence/stage_03/owner_approval_instance/request1_after_approval_before_settlement_20261215.json) approved → [37](../Implementation/replay/evidence/stage_03/owner_approval_instance/request1_after_settlement_20261215.json) settled → [38](../Implementation/replay/evidence/stage_03/owner_approval_instance/request1_duplicate_settlement_receipt_20261215.json) repeat failed. A received RMB 10,003 for 10,000 units. Fund cash fell to RMB 14,997.|
|Simulated UTC|Block 35 displayed 16 Dec 01:14:46. Blocks 36 and 37 displayed 15 Dec 23:24:52 and 23:24:53, before the recorded pricing midnight and publication. The [clock log](Extracts/Clock.json) attributes this reversal to a restart. Block 39 restored time to 16 Dec 01:20:00. The correction did not alter the earlier blocks.|
|Host records|The [operator note](Extracts/History.json) dates payment activity to 15 Dec 2026. On 16 Dec at 21:36:58–21:37:18 UTC the [six calls](Extracts/R1log.json) used the frozen block 35 state. The [recommendation](Extracts/R1out.json) had no execution authority. The [old offline comparison](Extracts/Legacy.json) links the original log and output hashes. No original run ID was available.|

The later candidate reproduces the digest recorded at block 36. Digest equality identifies the terms, not the time or cause of authorisation. Use R5 for the timing example.

## R2 • A valid approval can express the wrong decision

1. **Stated intention.** The [operator note](Extracts/History.json) reports an intention to reject and a service submission at 23:34:04 UTC. This is a human account. Neither the click sequence nor the user's reasoning can be reconstructed.
2. **System observation.** The [pre-cancellation record](Extracts/R2Before.json) shows an Approved settlement intent, the recorded human signer and no Gate issuance. At block 39 the Controller still showed Pending, nonce zero and a zero approval digest. The signed terms specify 1,000 units and 100,030 fen. An off-chain approval alone cannot pay.
3. **Containment.** At block 40 Investor B called cancel. The [receipt](Extracts/R2Receipt.json) records Transfer to B, FundUnitsReleased and RedemptionCancelled(2). The [state comparison](Extracts/R2After.json) shows a drop from 2,000 to 1,000 locked units, no change in fund cash or supply, and a Stale backend approval. There was no on-chain approval to revoke.
4. **Later check.** The [post-cancellation record](Extracts/R2Check.json) reports OWNER_HUMAN_APPROVAL_REQUIRED and zero issuances. This check followed cancellation. It gives no evidence that the Gate detected the operator's original intention.

The holder action contained the error. The [review interface](../Implementation/src/backend/owner_review.js) lines 177–206 and 224–225 restrict approval and rejection modes and identify different message types. The evidence cannot establish how often that separation prevents mistakes. The separate integration fixture also has an ID 2. Its 30,000-unit liquidity test concerns a different ledger.

## R3 • Human rejection and active Gate denial

The [block 34 proposal](Extracts/R3Early.json) ties 1,000 units to Investor A. Its digest starts 0xa3adac5b. The [rejection record observed at block 40](../Implementation/replay/evidence/stage_03/owner_approval_instance/request3_rejection_verified_20261215.json) refers to a different underlying settlement intent starting 0xc74c39f9. The reason for the difference is unverified. The latter value labels the intent referenced by ReviewDecision, not the hash of that rejection message. The wallet image in A3 precedes confirmation.

The [service note](../Implementation/evidence/refusal/J1.txt) reports a signed refusal and a separate Gate denial. The request remained Pending without an approved digest. [Escrow evidence](../Implementation/evidence/refusal/J2.txt) identifies the retained lock. E20 involved another instance and no active Gate.

## R4 • Revocation leaves escrow intact

[Proposal at 41](Extracts/R4Plan.json) → [approval state at 42](Extracts/R4Before.json) → [revocation receipt](Extracts/R4Receipt.json) and [verified state at 43](Extracts/R4After.json). The human approver revoked before expiry. ApprovalRevoked(4) cleared the digest and advanced the nonce from 1 to 2. The request stayed Pending. Aggregate escrow stayed at 2,000 units, attributable to R3 and R4. This attribution uses requests and movements, not a separate per-request balance query.
