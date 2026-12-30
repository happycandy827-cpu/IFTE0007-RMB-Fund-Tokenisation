# HKRMB | Authority and historical checks

**Independent review supplement 1.3** · Candidate 1.2 remains unchanged. This folder is an optional evidence companion. It contains no executable transaction path or new experiment.

Start with [the authority audit](Review/Gate-Audit.md) and [the function matrix](Review/Gate-Matrix.csv). Use [the historical register](Evidence/Historical-results.csv) for individual cases. Identifiers in this folder are local to the supplement. Original coursework identifiers retain their existing meanings.

For the strongest cross-check, read [one extra fen at four control points](Review/One-fen.md).

## Five findings worth tracing

| Question | Trace | Interpretation |
|---|---|---|
| Could one extra fen reach a reviewer? | P24, prepare.mjs 130–134 and 158–167, Results.txt 39, session.mjs 112–127 | A constructed candidate changes 100,030 to 100,031 fen. The assertion expects WRONG_PROPOSAL before the transition to review. A grouped pass survives. There is no separate error transcript and no recorded model mistake. |
| Did the checks distinguish two sources of liquidity? | P12–13, controls.mjs 77–78, G preflight, T23–25 | The preparation fixture lowers each balance separately to 100,029 fen. Contract integration T25 checks book, supply, Pending and lock only. The G register describes preflight scenarios. The service's two-balance check is visible in gate_service.py 76–77. |
| What happens after an uncertain submission? | X25–26, tests/request5_memory_evm.py 421–434 | A simulated approval callback lost its reply. A second attempt stopped for reconciliation. The source asserts one callback and no receipt. This establishes a retry barrier in the fixture, not successful recovery of a bank payment. |
| Could an invalid mint consume the next claim? | M13–18, tests/mock_cash_local.mjs 92–104 | A duplicate ID failed. An excess of one fen failed at the attempted cap crossing. Supply remained RMB 80,030 and the next ID was unused. A subsequent valid mint reached RMB 100,030. The generic failure helper cannot identify a unique revert reason. |
| Is an unchanged unit price sufficient? | L07, tests/check_ganache_v2.py 79–80, X37 | An altered earlier ledger retained NAV at 80,024 / 80,000 = 1.0003. Both the pinned file and the ledger comparison detected the change. Separately, a removed burn event failed the receipt check. Neither record represents an actual duplicate payment. |

## How to check

Extract into a fresh directory and keep the original Candidate ZIP outside it. Run from this folder using Python 3.10 or later. No dependencies, network, credentials or project execution are required.

    python3 -I -B -S verify.py
    python3 -I -B -S verify.py --candidate "/path/to/IFTE0007-Implementation-Evidence-1.2-Candidate.zip"

The optional argument also accepts the extracted Candidate root. The first command checks the exact supplement file set, hashes, row identities, selected assertions and arithmetic. The second additionally checks 68 selected Candidate files, the ABI inventory, archived financial projections, receipt links, B/C terms and selected decisions. It does not verify the entire Candidate, recover any signature, repeat historic tests or authenticate redacted originals. A fresh manifest cannot authenticate its own creator. Keep the externally supplied ZIP digest separately.

## Reading the 150 rows

These are heterogeneous archive entries. They include positive boundaries, grouped checks and overlapping controls. They are not 150 new tests or a success-rate denominator.

| Family | Rows | Evidence grade and limit |
|---|---:|---|
| G01–43 | 43 | 29 service and 14 entry results. Five ready outcomes including a historical control. Readiness did not issue an authorisation. Identical labels can refer to different clock settings. |
| X01–37 | 37 | 25 exception results and 12 memory EVM checks with recorded selectors. The latter copy the expected label after checking the actual selector. No public network execution. |
| L03–16 | 14 | Negative rows from a 16-row offline ledger archive. Positive baselines omitted. Array pairs distinguish file integrity and semantic checks. |
| M01–18 | 18 | Named mock cash log entries. Test code distinguishes exception-only checks from asserted balances and IDs. |
| P05–31 | 27 | Preparation labels including grouped outcomes. P25 summarises earlier port checks. No separate per-channel result is recorded at that label. |
| V01–09 | 9 | Internal Candidate audit notes on altered temporary copies after rebuilding the outer manifest. Summary evidence only. |
| S01–02 | 2 | Candidate schema fixtures. Inputs were deliberately altered without an agent. |

[Source excerpts](Evidence/Source-excerpts.txt) reproduce selected lines for inspection with original line numbers. [Version links](Evidence/Version-links.csv) distinguish 29 byte-identical pairs from a one-line test path adaptation. All three archived memory EVM artifact hashes match the Candidate artifacts. Historical preparation files and the adapter were checked against the local v1.3.0 manifest. Their version number is unrelated to this supplement's review number.

[Source pins](Evidence/Sources.csv) use Candidate for paths in the frozen 1.2 ZIP and Project for paths in the private development tree. Project-pinned indicates the additional v1.3.0 manifest check. Project-only full files are excluded. Hashes identify the selected local versions at export. They do not establish what ran at a past instant. JSON indices start at zero. Printed source and log lines start at one. All CSV amounts use the units shown in the headers or original labels. Backing, personal identity and hosted model provenance remain outside these checks.
