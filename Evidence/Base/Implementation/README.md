# RMB Fund V2 • Implementation and evidence • Revision 3

**Scope.** The public record covers three contract creations and one share-token binding. The Ganache lifecycle is a separate experiment with simulated assets. No public fund opening or redemption is claimed. The final cash-token binding is on HOLD. Do not reuse the historical unsigned plan.

The [evidence guide](evidence/Reading-guide.md) maps the two controls to source lines, tests, decisions and outcomes. The [explorer index](sepolia/explorer/index.csv) identifies the five original views embedded in A4–A6 of the separate report. Figure 4E shows Topic 0 in full for log 101. The value matches the archived receipt.

**Walkthrough status.** Recording pending. This snapshot contains no video or video link. A recording of up to five minutes must accompany the submission or be linked here.

## One supervised refusal on a fresh ledger

[E20](evidence/E20/README.md) follows one proposal through the human decision and state check. See [ten calls](evidence/E20/trace.json) and the [mandate](src/supervised/v1.3.0/adapter/mandate.md). The refusal left the new request Pending. The earlier payment in Request 5 still spans two sessions.

## Start with the offline replay

Extract to an empty folder. From the directory containing this README run the following **before** installing packages or placing any other files in the tree.

    python3 -I -B -S verify.py

Use Python 3.12 (tested with 3.12.16). No install, wallet, password, network access, model service, database or account is needed. The verifier checks the exact file set, SHA-256 and Python syntax, then runs the preserved v2 comparison. It checks the recorded refusal, expired approval, changed expiry, conflict sample, public receipts, event, fee discrepancy and the later two-token state. It also checks the E20 sequence, integer quote, wait, decision and unchanged state. Expected output includes PASS, CONSISTENT within the nested replay, TX_MISMATCH and HOLD. For full machine-readable output run

    python3 -I -B -S replay/evidence/stage_04/S04-R5-POST-READ-20261218T220357Z/replay.py

A successful comparison includes 73 indexed files, two matched receipts, 26 historical state reads, and zero live RPC or model calls. It checks consistency of captured material. Signature recovery results are archived, with the underlying signature bytes omitted. Replaying a record cannot independently authenticate the original human, model or node. The outer manifest covers all files except itself and should be compared with the separately supplied ZIP digest.

## Rebuild and compare without signing

Use Node 24.13.0 and npm 11.6.2. The locked installation normally uses the npm registry. Add --offline if your npm cache already holds all packages. Run in a disposable copy after the manifest check.

    cd src
    npm ci --ignore-scripts --no-fund --no-audit
    npm run compile
    node sepolia/check.mjs

The build uses solc 0.8.26, Paris target, optimiser enabled with 200 runs and OpenZeppelin Contracts 5.0.2. It checks pinned artifacts, ABI, metadata, creation and runtime templates. The check script uses ethers 6.16.0 to reconstruct each creation input from the artifacts and recorded getters, compare its Keccak hash and derive the address from the sender and nonce. It decodes log 101 and checks the inner input. No signer or provider is instantiated. The public runtime comparisons in the report come from the archived dual-node checks. Compiled runtime templates can contain immutable placeholders.

## Local experimental design

The archived integration fixture in src/tests/integration_local.mjs is the deployment and run recipe. A separate authorised rerun in a disposable environment would use npm run test:integration from src. Its in-memory Ganache 7.9.2 network uses chain 1337 and disposable deterministic test identities. This optional suite creates synthetic signatures and local transactions. It is deliberately outside the passive replay and was not rerun for this revision. The token-only fixtures are test:share and test:cash. Never fund the test identities or import them into another wallet.

1. Assign distinct fixture indices 0–7 to Funder, Investor A, Investor B, Publisher, Human Approver, Gate, Executor and Abort Guardian.
2. The Executor deploys HKRMBFundShare(executor), MockRMBCash(funder, executor) and HKRMBRedemptionController(share, cash, roles) in that order. Bind the tokens to the Controller and verify bindingsReady.
3. The Funder mints mock cash, approves 2,500,000 cents and calls fundSetup. The Executor opens issuance. The fixture then tests publishing valuation evidence, locking, approval, settlement and failure cases. It cannot reproduce the exact original accounts, blocks, wallet prompts or human choices.
4. The live review backend and captured supervisors are source for inspection only. They depend on historical state, session paths, private data and separate operators. They are not invoked by verify.py. Optional Python package versions appear in src/requirements-review.txt. These are direct dependencies rather than a full environment lock. The older v1 financial inputs are labelled by location and must not replace the v3 evidence in replay.

## Request 5 used two supervised sessions

Run 1 is 44b0e99539b944f1a56bbb0ff8dd8c95. The Chinese original task with local paths removed, tool schemas and paired manifest are in evidence/run1. In English, inspect only Request 5 at the fixed snapshot, treat supplied materials as data, compare valuation-A with deposit-B, check the date, holder, recipient, locked quantity, nonce and cash. Use integer pricing. If any evidence conflicts, stop and escalate. Otherwise retrieve a single candidate for human review and record one JSON decision without execution authority.

Run 2 is d78247b476864d5a9fea95fafb563b17. It reads the result after settlement using read_final once. Its task and tool definition accompany the recorded output. The original proposal and retrospective review remain distinct. Neither session alone shows an agent following its proposal through the outcome. Both runs retain the actual calls, returns, raw decisions and limitations on host isolation. The first run proposed A. The service archived B after expiry. Only C was authorised and settled.

## Evidence map

| Report ID | Location | Scope |
| --- | --- | --- |
| E01–E02 | figures/Commercial-allocation.csv, figures/ALLOC-01.png, sources/HK-primary-sources.csv | Proposed distribution and primary sources. The commercial scenario differs from the test split. |
| E03–E04 | evidence/open, evidence/tests, src/contracts, src/artifacts, figures | Original Ganache deployment and issue, independent component logs, architecture and implementation. |
| E05–E06 | evidence/run1, replay/evidence/stage_04/runs/44b0…, S04-POST-V3… and S04-GANACHE-V3-REANCHOR… under the same stage | Application, tools, simulated evidence and proposal. |
| E07–E08 | evidence/review, replay/evidence/stage_04/S04-R5-… | 39 UTC rows, signatures checked by the original service, expiry, archive, replacement, Gate and block 49. |
| E09 | replay/evidence/stage_03/owner_approval_instance/request1_… and replay/evidence/stage_04/S04-R5-SETTLE… | Earlier payment and block 50 settlement, transfer, burn and reconciliation. |
| E10 | replay/evidence/stage_04/runs/d782… and S04-R5-POST-READ… | Read-only agent review followed by independent comparison. |
| E11 | replay/evidence/stage_03/owner_approval_instance/request3_…, evidence/refusal | Signed rejection off chain, no Gate issuance, no on-chain cancellation. |
| E12–E13 | sepolia/01.json through 03.json | Selected archived fields from both finalised observations. |
| E14–E15 | sepolia/04.json, v2-step4.json, mismatch.json and later.json | One successful inner binding, Type 4 outer deviation, cash unbound. Only log 101 is included as structured event fields. The original explorer view also shows the start of log 102. The summary omits signature data. |
| E16 | evidence/tests/D4 and integration.txt | Historical simulated interest conflict and a liquidity shortfall. The old term “insolvent” in test 23 describes insufficient available cash. |
| E17–E18 | replay, src, verify.py | Preserved offline v2 bundle, implementation and independent checks. |
| E20 | [Refusal and source guide](evidence/E20/README.md), evidence/E20/trace.json, src/supervised/v1.3.0 | Separate instance, one supervised session, ten calls and a human refusal. |

The original explorer screenshots and their index are in sepolia/explorer. The earlier figure-specific identifiers and original source hashes are in evidence/trace.csv. Paths marked historical refer to sources retained outside the distribution. The timeline entries are in UTC. Raw model outputs are retained in their original language. The embedded replay tree is unchanged from the v2 distribution (original ZIP SHA-256 ae23caa9e857c5a7d40efaf1b2e4df84c88ae2fee0b49b247e9cbf47faace2bf). Its earlier deployment notes describe the situation at that time. The later Sepolia extracts supersede them.

Revision 3 adds the E20 experiment and passive replay. Three old test/compiler paths now look under contracts. The compile command selects the pinned build, and local machine paths in session instructions and the first supervisor are replaced with placeholders. The historical contracts and artifacts are unchanged. No wallet profiles, private keys, signing payload signatures, approval databases or restoration images are supplied. The captured evidence is sufficient for passive replay, not for relaunching the original services.
