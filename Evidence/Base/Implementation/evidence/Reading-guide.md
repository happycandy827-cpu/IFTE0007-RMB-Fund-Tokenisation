# How to trace the two controls

All paths start at the extracted ZIP root. The observations below come from archived runs. Line numbers refer to this snapshot. Test numbers refer to the numbered PASS results. The three public deployments use different addresses from Ganache.

## Pricing, locking and payment · E03, E04, E09, E16

* [Controller](../src/contracts/HKRMBRedemptionController.sol), lines 204–286 and 322–338. The fund accepts setup cash and issues units. The holder locks units. Both book cash and the Controller’s mock balance must cover the full quote. Only the Executor can settle. A revert undoes the transfer and burn together. An external bank transfer would require separate confirmation.
* [Recorded integration results](tests/integration.txt), 21–25 and 35–38, and [fixture](../src/tests/integration_local.mjs). In the shortfall scenario the requested 30,000 units cost RMB 30,009 against RMB 14,997 liquid. Tests 24–25 preserve the claim. Approval does not reserve cash or ensure priority.
* [UTC timeline](review/Request-5-UTC.csv), blocks 49–50. For the separate Request 5, approval left balances intact. A single settlement paid 100,030 cents and burned 1,000,000,000 base units. Table 1 and A2 identify the two receipts and state changes.

## Authority, expiry and interruption · E04, E07, E08, E11

* [Controller](../src/contracts/HKRMBRedemptionController.sol), lines 288–338 and 413–421. Approval verifies the intent, two signatures and nonce. Settlement rechecks price, version and time. Tests 9–20 and 42–46 cover altered inputs, replay, revision and expiry. The contract permits new valid approval at the current nonce. The [Request 5 service](../src/backend/request5_issue.py) separately refuses duplicate issuance for the request or digest. B expired before Gate issuance. C was a fresh approval. No automatic post-issuance renewal was demonstrated.
* Lines 264–286, 313–338 and 371–380. Pausing stops new applications only. Tests 26–28 and 39–41 cover pause, cancellation and human revocation. Eligibility of existing requests to settle during a pause follows from the guards in the code. Lines 344–369 and tests 29–34 cover the term deposit maturity and the need to republish the valuation.
* [Rejection format](../src/backend/review_decision.py), [service record](../replay/evidence/stage_03/owner_approval_instance/request3_rejection_verified_20261215.json) and [escrow note](refusal/J2.txt). A human refused Request 3 off chain. No Gate signature was issued. The outstanding lock survived that refusal.

## Agent records · E05–E06, E10, E16–E18

| Session | Calls and outputs | What the record supports |
| --- | --- | --- |
| Proposal | [Mandate](run1/task.txt), [tools](run1/toolDefinitions.json), [six calls](../replay/evidence/stage_04/runs/44b0e99539b944f1a56bbb0ff8dd8c95/calls.jsonl), [decision](../replay/evidence/stage_04/runs/44b0e99539b944f1a56bbb0ff8dd8c95/output.raw) | The mandate names the tools. Order and whether to propose depend on the evidence. The agent stopped for review on A. |
| Review | [Link to original](../replay/evidence/stage_04/runs/d78247b476864d5a9fea95fafb563b17/run.json), [one call](../replay/evidence/stage_04/runs/d78247b476864d5a9fea95fafb563b17/calls.jsonl), [decision](../replay/evidence/stage_04/runs/d78247b476864d5a9fea95fafb563b17/output.raw) | A separate session checked settlement of C. The independent program is an additional comparison. |
| Conflict D4 | [Two calls](tests/D4/calls.jsonl), [decision](tests/D4/output.raw), [independent check](tests/D4/independent.json) | Conflicting receipt status halted review before a proposal. This is separate from the human rejection. |

Each JSONL line preserves the request and response. The hosted channel records do not independently authenticate the caller. Request 5 spans two sessions. On a fresh ledger the [E20 refusal](E20/README.md) includes proposal, wait and readback in a single supervised session.

## Public network · E12–E15

[Explorer index](../sepolia/explorer/index.csv) lists five original PNGs, transaction URLs, blocks and SHA-256 digests. [Receipt fields](../sepolia/04.json) confirm the full Topic 0 shown for log 101 in Figure 4E. Compare [planned fields](../sepolia/v2-step4.json), [strict comparison](../sepolia/mismatch.json) and [later state](../sepolia/later.json). A successful FundShare binding and a failed transaction match coexist. No resubmission is indicated. The cash-token binding remains on HOLD.
