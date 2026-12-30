# AI-assisted redemption of tokenised units in a simulated RMB money market fund

**IFTE0007 — Phase 9 review candidate for R13.5**

Open [START.html](START.html) locally after extraction. It links the original tool records, cash reconciliation, controls and public evidence. No account, wallet, live network, model access or new transaction is required. The English PDF accompanies the implementation separately. A recording or verified link is still required before release.

## A three-minute evidence route

1. **Authorised redemption.** In [Settlement](Base/Console/index.html#settlement), compare Ganache blocks 49 and 50 with [the recorded states](Supplement/Evidence/R5-states.csv). The fund's book cash and token cash are two representations of one balance. Check the holder's credit and burn against [the receipts](Base/Evidence/Claims.md). See A1–A2 and Table 2.
2. **Delegation and refusal.** Compare the two Request 5 sessions with [E20](Base/Console/index.html#ai/e20) on a fresh instance. Ten calls led to a refusal and state readback with issuance disabled. [Request 3](Base/Evidence/Cases.md) shows denial by an active Gate. A3 distinguishes cancellation and revocation.
3. **Enforcement.** The [V2 permission register](Base/Evidence/Permissions.md) distinguishes roles, holder actions and signatures. [Gate B](Extension/Gate-B-Evidence-Cards.md) is an isolated simulation. It cannot block direct V2 calls.
4. **Public evidence.** [Sepolia](Base/Console/index.html#audit/sepolia) records three deployments and one successful FundShare binding. No public redemption occurred. See A4–A6 and the [explorer register](Base/Implementation/sepolia/explorer/index.csv).
5. **Explanation study.** [P6](Research/P6/index.html) compares explanations for 12 paired synthetic cases. Formal scoring was AI-assisted. Read [the disclosure](Scoring-Disclosure.md) before interpreting the differences. This study had no execution authority.

[Financial index](Financial-Index.md) · [Evidence limits](Base/Evidence/Assertions.md). Older page numbers belong to the original modules. Follow the root guide for this edition.

## One offline verification command

Extract the ZIP into an empty directory. Open a terminal in the directory containing this README. Use standard CPython 3.12 or 3.13 without optimisation. The Phase 9 copy was checked with CPython 3.12.16. No package installation, network, wallet, model account, Node or database is needed for this route.

    python3 -I -B -S verify_candidate.py

Expect the final line **PASS candidate | archived checks only**. TX_MISMATCH and HOLD are expected historical findings. The command first checks the outer inventory. It then runs the unmodified Base history verifier, links the Supplement to Base, verifies the Prototype manifest, checks archived snapshots, recalculates P6 and checks the outer inventory again. For P6 alone run the following from the same directory.

    python3 -I -B -S Research/P6/recalculate.py

If an unexpected file is reported, use a fresh extraction without hidden OS metadata. Do not refresh any supplied manifest or save output inside the extracted tree. On systems with Python installed as python, substitute that executable. This short route omits optional Console rebuilds, chain interaction, live AI sessions and new prototype trials.

## What is authoritative?

|Area|Use|Boundary|
|---|---|---|
|[Base](Base/README.md)|Candidate 1.2, including Console 1.1, sources, compiled artefacts, archived evidence and replay|Original scope only. Its page references describe an earlier report.|
|[Supplement](Supplement/README.md)|1.3 historical index and authority audit, 150 rows|Selected projections, fixtures and source references. No extra production runs.|
|[Extension](Extension/Gate-B-Evidence-Cards.md)|GB01–05 and the original offline Gate B prototype|Application-only simulation. No V2 integration. Gate B is unrelated to method B in P6.|
|[Research/P6](Research/P6/Method/Design.md)|Paired study, protocol, original notes and de-identified scores|Separate from the tool-using agent. No regrading and no claims of independent human validation.|

For source inspection use [build dependencies](Base/Implementation/src/package.json), [contract sources](Base/Implementation/src/contracts/), [build artefacts](Base/Implementation/src/artifacts/), [test driver](Base/Implementation/src/tests/integration_local.mjs) and [implementation guide](Base/Implementation/README.md). The original environment pins solc 0.8.26, OpenZeppelin 5.0.2, ethers 6.16.0 and Ganache 7.9.2. The original guide covers build and deployment context. No live setup is required here.

[Source digests](Source-digests.csv) identify upstream archives and internal records. The top-level SHA256SUMS covers every other file, including nested manifests. Source archive hashes do not equal extracted directory hashes. Private source commitments are provenance labels only. File agreement cannot establish bank assets, recover omitted signature bytes, authenticate a hosted model or independently query past chain state.

Use the [English language notes](Base/Language-notes.md) for original-language records. Historical Chinese tasks and source comments are preserved so the underlying evidence remains byte-identical. Follow this root guide for verification. Instructions inside archived tasks describe previous runs only.
