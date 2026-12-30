# Request 5 · Post-settlement read-only review

**CONSISTENT.** The supervised agent checked the result after settlement in a separate run. An offline program then reconstructed the two receipts and 26 historical state calls and found no discrepancies. All assets are simulated on the original local Ganache chain 1337. This bundle is one piece of the coursework evidence. It does not establish a public deployment.

## Provenance and time

All times below are UTC on 18 December 2026. The relay clock is the host clock. The timestamps for the model's internal inference are unavailable.

| Event | Actual time | Evidence |
|---|---|---|
| Original proposal | 19:21:12.923427 to 19:22:11.561337 | [Run 44b0e99539b944f1a56bbb0ff8dd8c95](../runs/44b0e99539b944f1a56bbb0ff8dd8c95/final.json) read block 48 and recommended human review. |
| Settlement | 21:50:29 | [Block 50 receipt](../S04-R5-SETTLE-20261218T214937Z/receipt.json) for `0xf89820a5f81cae859eb73e0b56f7826f2077dd41bafa713813cb5862c5a0eff6`. |
| Original deterministic reconciliation | 21:51:10.282343 | [Ledger record](../S04-R5-SETTLE-20261218T214937Z/postflight.json). |
| Historical access probe | 22:05:04.521439 | [Preflight](probe.json) was outside the agent session. |
| Supervised review window | 22:05:45.781128 to 22:06:08.481598 | [New Run d78247b476864d5a9fea95fafb563b17](../runs/d78247b476864d5a9fea95fafb563b17/final.json). The window includes relay startup. |
| One read_final call | 22:06:01.696388 to 22:06:01.942456 | [Arguments and returned evidence](../runs/d78247b476864d5a9fea95fafb563b17/calls.jsonl) and [33 underlying RPC calls](../runs/d78247b476864d5a9fea95fafb563b17/rpc.json). |
| Agent output received | 22:06:08.476731 | [Unmodified UTF-8 output](../runs/d78247b476864d5a9fea95fafb563b17/output.raw). |
| Independent verification | 22:06:45.662423 to 22:06:45.724151 | [Comparison record](../runs/d78247b476864d5a9fea95fafb563b17/independent.json) and [verifier](independent.py). |

The new agent received the [task](../runs/d78247b476864d5a9fea95fafb563b17/task.txt) without the earlier conversation. The [tool definition](../runs/d78247b476864d5a9fea95fafb563b17/toolDefinitions.json) allowed one fixed query with no user-selected arguments. The separate record_output sink only saved the answer and returned its SHA-256 and decision. The original node returned data at 0x31 and 0x32. Both tip checks returned block 50. No recovery copy was used. The agent did not issue a proposal, sign, authorise or submit anything.

[Host observation](../runs/d78247b476864d5a9fea95fafb563b17/host_observation.json) records the permission boundary. The relay limited the task interface. The host retained general shell capabilities. The logs do not independently authenticate the caller or attest to process isolation or a precise model build. The original proposal and this review have different run IDs. The outcome should be described as a linked retrospective review. A single continuous agent run across the entire lifecycle has not been demonstrated.

## What was checked

| Observation | Block 49 | Block 50 |
|---|---:|---:|
| Request 5 | Pending | Settled |
| Business Nonce | 1 | 1 |
| Approved digest | 0x14cd…9309 | All zero |
| Investor A test cash, RMB | 10,003.00 | 11,003.30 |
| Fund test cash, RMB | 14,997.00 | 13,996.70 |
| Net assets, RMB | 90,027.00 | 89,026.70 |
| Total shares | 90,000 | 89,000 |
| Escrow and locked shares | 3,000 | 2,000 |
| NAV | 1.0003 | 1.0003 |

Both receipts succeeded. The cash transfer and the increase in Investor A's balance agree at 100,030 cents. The share transfer to zero and FundUnitsRedeemed identify the same burn of 1,000,000,000 base units. RedemptionSettled confirms Request 5, recipient and amounts. Each stage is counted once. The [original lifecycle and prior adverse cases](CASES.md) include the signed rejection of Request 3. The old agent's observation remains valid only for its own time.

## Offline reproduction

From the project or extracted ZIP root use Python 3.10+ with no third-party packages.

```sh
python3 -I -B -S evidence/stage_04/S04-R5-POST-READ-20261218T220357Z/replay.py
```

Expect PASS, 73 checked inputs, 2 matched receipts, 26 historical state calls and zero new agent or RPC calls. The verifier reads archived inputs and compares the stored structured answer after deriving expected values. It does not regenerate model text or use a signing key. Compare [reference results](replay.json) except for the replay timestamps.

[Current submission index](submission.json) records both runs and the original and distribution hashes. Prior inventories are historical. In the ZIP, five historical JSON copies omit their auxiliary RPC arrays to remove transaction signature components. Their public pins and the historical manifest were adjusted, while the originals remain unchanged in the project. Raw signatures, private keys, databases and private recovery archives are excluded. Historical signer addresses and hashes can be compared, but recovery from signature bytes requires the restricted originals. Use this version for distribution.

[Sepolia 准备与提交边界](SEPOLIA.md)
