# HKRMB Fund Console 1.1 • Evidence edition 1.2
## AI-Assisted Redemption & Settlement

Implementation and evidence • submission candidate • simulated RMB fund

Open **[Console/index.html](Console/index.html)** in a current browser after extraction. The page is self-contained. JavaScript is required. No install, credentials, extension, network connection or server is required to inspect it. Use the browser's Back button to return to the previous case. Full-screen recording works best at 1440 × 900 or 1920 × 1080.

**Walkthrough outstanding.** No recording or published link is included. The author must supply the recording separately or add its checked link here and refresh the outer manifest before submission. The report is a separate PDF.

### Fastest route

Use [Claims and exhibits](Evidence/Claims.md) for report pages, shot numbers and direct links. For the payment follow R5 blocks 49–50. For a single supervised session follow E20 calls 6–10. For an active Gate denial use original R3. For the difference between a mistaken approval, a cancellation and a revocation see [Four original requests](Evidence/Cases.md). The operator's intention in R2 is self-reported. E20 offered refusal or exit only.

- [Contract permissions](Evidence/Permissions.md) separates roles, signatures and relaying. [Test assertions](Evidence/Assertions.md) lists observed state checks and unresolved failure causes.
- [Extract register](Evidence/Provenance.csv) identifies 14 selected extracts under Evidence/Extracts. Five local source references in Console now have companion extracts. The verifier cannot authenticate omitted originals or recover omitted signatures.
- [Figure register](Evidence/Figure-sources.csv) distinguishes original hashes, distributed bytes and records outside the package. Use root-relative paths in this register. Extract paths in Provenance.csv are relative to Evidence/.
- Report Figure 2 is the architecture. The figure numbered 2 inside appendix A2 is a historical exhibit. The original [timeline image](Implementation/figures/02-Request-5.png) compresses the last review. The W3 timeline separates data returned at 22:06:01 UTC from the agent finding at 22:06:08. Use the [UTC table](Implementation/evidence/review/Request-5-UTC.csv) for exact times. The Gate write observation is not an exact signing time.
- Original report E codes use [Implementation's register](Implementation/README.md). Its guides resolve from Implementation/. Console E01 means opening, report E01 means allocation. Console S5 is a later read. Historical figure source codes are local to the figures.

### Three ways to check the work

1. **Inspect the original action.** Choose Overview → Before settlement, then After settlement. Open Settlement to compare seven recalculated entries. [39 observations in UTC](Implementation/evidence/review/Request-5-UTC.csv) distinguish the six proposal calls from the separate post-payment read, the agent's judgement and program verification. See [the control guide](Implementation/evidence/Reading-guide.md) for receipt paths, refusal evidence and Solidity line numbers.
2. **Inspect an entire supervised refusal.** AI Review → E20 → candidate_proposal → wait_for_review → read_decision → read_after → conclude. Compare [filtered events](Implementation/evidence/E20/trace.json) to the [mandate](Implementation/src/supervised/v1.3.0/adapter/mandate.md). Two records shared one simulator. The Gate issuance service was absent. The human refusal was checked at capture. Its omitted signature bytes cannot be verified again. Request 3 separately shows an active Gate denying issuance.
3. **Change a hypothetical amount.** In Simulator select 30,000 or Test token mismatch. Inspect the ledger below. No state is written. The liquidity check does not grant authority. [Operating guide](Console/README.md) covers all ten modules.

### Offline verification

From the root of an untouched extraction, run

    python3 -I -B -S verify.py

Tested with CPython 3.12 and Node 24 on PATH. No pip or npm install. The default path checks both manifests, runs the historical verifier, compares the projection, rebuilds Vue in a temporary directory and runs the investor and finance checks. Use `--manifest-only` for the root file check or `--history-only` to omit the Node steps. Do not add files before checking. An OS-created .DS_Store also fails the strict check. A clean extraction in a terminal avoids this. Checksums detect changes relative to the manifest and do not attest authorship.

### Evidence locations

| Folder or file | Purpose |
|---|---|
| [Console](Console/) | Vue source, compiled offline page, vendor licences, build and finance tests |
| [Page map](Console/Evidence-Map.csv) and [source index](Console/Source-Index.csv) | Page and case to Console alias to member and digest. Fig4E paths resolve under Implementation. Five local provenance pointers cannot be independently reopened here. |
| [Implementation/README.md](Implementation/README.md) | Original E01–E20 register. Interpret historical paths inside that folder. Its recording status, local build advice and original numbering describe that snapshot. Use this root README for this candidate. |
| [Contracts](Implementation/src/contracts/) and [backend](Implementation/src/backend/) | Share, mock cash and Controller, Python ledger and approval services. Historical requirements and contract package lock are supplied. |
| [Supervised adapter](Implementation/src/supervised/v1.3.0/) and [agent sources](Implementation/src/) | Original tool definitions, runtime, test sources and fixtures for inspection. Live backends and blockchain tests are outside this offline route. |
| [Public evidence](Implementation/sepolia/explorer/index.csv) | Contract creation and binding records, four transaction hashes, five PNGs. Full addresses are also in Audit Trail → Sepolia. Offline review uses saved data only. |
| [Language notes](Language-notes.md) and [browser views](Browser/) | English reading aids and genuine offline Chrome captures of this viewer. UI images are secondary illustrations. |

The unchanged Fig4E archive contains 229 files including its own manifest. It documents local issuance and redemption and separate public deployment. On Sepolia, FundShare binding succeeded but strict v2 comparison returned TX_MISMATCH. The cash token remained unbound. Step 5 is on HOLD. No public redemption is claimed. Do not reuse the archived plans.

The Console reads an embedded projection. No model, signer, wallet, RPC or backend runs in it. Tool records demonstrate observed behaviour under supervision. They cannot independently authenticate model identity, external custody or a new live run. English navigation and reading notes accompany multilingual historical evidence.

### Scope of the additional checks

[Evidence/check.py](Evidence/check.py) joins the extracts to the supplied archive, recomputes the R2 intent digest, decodes R2 and R4 logs, checks the R3 denial and separates clock domains. It compares 35 of the 39 R5 times with other records. Data rows 6 and 9 (B service open and close), 13 (archive commit) and 15 (archive integrity) lack independent timestamp comparisons. The verifier checks order for all 39. A match does not authenticate the host or a bank.

The viewer and its source are unchanged. Its original guide describes the older snapshot. The new extracts supplement it. The archived backend and supervised runtime are inspection copies. The original environment, release manifest, operational state and account-dependent services are excluded. Optional contract builds require dependencies as described in Implementation/README.md. The root verification route needs only Python and Node and never calls the live services. Recording materials are separate from this candidate. No recording has been supplied.
