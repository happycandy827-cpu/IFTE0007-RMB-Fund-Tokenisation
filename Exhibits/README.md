# Request 5 | From valuation to settlement

Which price governed the payment of RMB 1,000.30? The original Ganache instance (chain 1337) recorded the valuation one block before the investor applied. This guide connects the local records for blocks 46–50. The earlier Remix VM screenshots below come from a different instance. The Sepolia evidence covers deployments and a single binding.

## Follow the records

| Block | Evidence | What to check |
|---|---|---|
| 46 | [Valuation input](../Evidence/Base/Implementation/replay/evidence/stage_04/S04-GANACHE-V3-REANCHOR-20261218T001032Z/valuation-A.json) and [deposit record](../Evidence/Base/Implementation/replay/evidence/stage_04/S04-GANACHE-V3-REANCHOR-20261218T001032Z/deposit-B.json) | The valuation refers to block 46. RMB 30 accrued before collection. |
| 47 | [Valuation receipt](Valuation-47.json) and [role addresses](../Evidence/Base/Implementation/evidence/open/instance.json) | The publisher sent the transaction to the Controller. Its event records version 3 and RMB 1.0003 per unit. |
| 48 | [Block header and transaction list](../Evidence/Base/Implementation/replay/evidence/stage_04/S04-POST-V3-20261218T185405Z/post/block.json) and [request receipt](../Evidence/Base/Implementation/replay/evidence/stage_04/S04-POST-V3-20261218T185405Z/post/receipt-rpc.json) | The parent hash matches block 47. The holder locked 1,000 units. |
| 49 | [Approval receipt](../Evidence/Base/Implementation/replay/evidence/stage_04/S04-R5-APPROVE-20261218T214448Z/receipt.json) and [instruction history](../Evidence/Base/Implementation/evidence/review/Request-5-UTC.csv) | Only instruction C had both signatures. Approval transferred no cash. |
| 50 | [Settlement receipt](../Evidence/Base/Implementation/replay/evidence/stage_04/S04-R5-SETTLE-20261218T214937Z/receipt.json) and [seven balances and measures](../Evidence/Supplement/Evidence/R5-states.csv) | The Controller paid 1,000 × RMB 1.0003 in mock cash and burned 1,000 units. Compare the investor’s balance and the outstanding supply as well as NAV. |

## Check the valuation independently

The block 47 transaction hash is `0xa88486ed91cac983245ffa6b05559a2b2fd33f68c81b58176dd6de3c833d365d`. Its receipt is a byte-for-byte copy of the historical local record.

1. Compare the receipt’s `from` and `to` with the valuation publisher and Controller in the role file. Check the [ValuationPublished event definition](../Evidence/Base/Implementation/src/contracts/HKRMBRedemptionController.sol#L165).
2. In the first log, `topics[1]` gives version 3. Read the first 64 hexadecimal characters of `data` after the prefix as an integer. Dividing 100,030,000 by 100,000,000 gives RMB 1.0003 per unit.
3. The next 64 characters should equal the SHA-256 of the unchanged valuation file. The expected value is `3153f33edf7b80fe06ce38b167b61ab66be6760b16df14f3afd759ab328f1821`. Compare the receipt’s `blockHash` with the next block’s `parentHash` and check that its transaction list contains the request hash.

The [repository checker](../verify_release.py) verifies the files against the release manifest. The steps above explain the additional cross-checks. Agreement among these records cannot establish a real bank balance, independently authenticate a human decision or demonstrate public settlement.

## Earlier development views

|Original exhibit|What to inspect|Limit|
|---|---|---|
|[FundShare compilation](S02B-USER-COMPILE-02.png)|Solidity 0.8.26, Paris target and optimiser setting of 200 runs|Compiler view alone cannot authenticate deployed code.|
|[Controller readback](S02B-USER-BIND-VERIFY-SHARE-01.png)|Read the return value below controller() rather than relying on the input box. The address starts with 0x70c0.|This is Remix VM. Ganache and Sepolia have different Controllers.|
|[Outstanding units](S02B-USER-OPEN-POST-02.png)|100,000,000,000 base units divided by 1,000,000 give 100,000 units.|This is a Remix VM supply view. It cannot establish the distribution on Ganache.|

## Report cross-reference

Use the appendix identifiers to match the 15-page report to the records below. The [original explorer index](../Evidence/Base/Implementation/sepolia/explorer/index.csv) keeps its Revision 3 page numbers. In the report, Table 1 illustrates interest accrual and hypothetical collection. Table 2 reconciles Request 5, called Table 1 in the [archived guide](../Evidence/Base/Implementation/evidence/Reading-guide.md).

| Report | Environment | Evidence to inspect |
|---|---|---|
| **A1 · p. 10** | Original Ganache · E03, E06 | [Deployment and opening receipts](../Evidence/Base/Implementation/evidence/open/receipts.json) and [six calls leading to the proposal](../Evidence/Base/Implementation/replay/evidence/stage_04/runs/44b0e99539b944f1a56bbb0ff8dd8c95/calls.jsonl) |
| **A2 · p. 11** | Original Ganache · E07–E10 | [Instructions A, B and C](../Evidence/Base/Implementation/evidence/review/Request-5-UTC.csv), [seven recorded measures](../Evidence/Supplement/Evidence/R5-states.csv) and [post-settlement readback](../Evidence/Base/Implementation/replay/evidence/stage_04/runs/d78247b476864d5a9fea95fafb563b17/calls.jsonl) |
| **A3 · p. 12** | Two local instances | [Requests 2–4](../Evidence/Base/Evidence/Cases.md) belong to the original ledger. [E20](../Evidence/Base/Implementation/evidence/E20/trace.json) records a refusal on a fresh instance with Gate issuance disabled. |
| **A4 · p. 13** | Sepolia · token deployments | [4A FundShare](../Evidence/Base/Implementation/sepolia/explorer/SEP-01-SHARE.png) and [4B MockRMBCash](../Evidence/Base/Implementation/sepolia/explorer/SEP-02-CASH.png) |
| **A5 · p. 14** | Sepolia · Controller and binding plan | [4C Controller](../Evidence/Base/Implementation/sepolia/explorer/SEP-03-CTRL.png). Compare the [Type 2 plan](../Evidence/Base/Implementation/sepolia/v2-step4.json) with the [Type 4 execution](../Evidence/Base/Implementation/sepolia/04.json) |
| **A6 · p. 15** | Sepolia · FundShare binding | [4D transaction receipt](../Evidence/Base/Implementation/sepolia/explorer/SEP-04-BIND-TX.png) and [4E ControllerBound event](../Evidence/Base/Implementation/sepolia/explorer/SEP-04-BIND-LOG-20261224.png) show the same fourth transaction. Check log 101. |

At [block 12,383,144](../Evidence/Base/Implementation/sepolia/later.json), FundShare pointed to the Controller and MockRMBCash remained unbound. The public record covers three deployments and one binding. The redemption in A2 took place on Ganache.

[Return to the evidence guide](../README.md#start-here) · [Video chapters](../README.md#recorded-walkthrough)
