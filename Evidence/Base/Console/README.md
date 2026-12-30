# Operating guide • 1.1

Open index.html. Use the menu button at widths up to 1100 pixels. Tab selects controls, Enter activates links, Space operates buttons and Escape closes the source index or mobile menu. Tool calls, cases and network views are selectable. Reloading preserves the page and linked case. It resets temporary amounts, investor, filters, selected intent and snapshot. No entry is stored.

| Page | Try | What to verify |
|---|---|---|
| Overview | Compare the two snapshots | Original Ganache blocks 49 and 50. The liquidity strip always labels R5 coverage at block 49. The case list shows final outcomes. |
| Fund Portfolio | Inspect the ring and unit ownership | Only cash funds immediate payment. Interest enters NAV once. The opening test split differs from the commercial proposal. |
| Investor View | Select A, then B | Recorded A free units plus attributable locks yield a derived position. B is a residual. See [field extracts](Holder-Notes.json). |
| Redemption Centre | Filter Pending or Human rejected and click a row | A human decision, Gate response and contract status are independent. Select a matching row if filtering removes the current case. |
| AI Review | Select any of four traces and a call | Labels summarise recorded activity. E20 displays the proposal as context and the original conclusion at call 10. No agent call is generated. |
| Approval & Gate | Compare A, B and C | One application, three digests, two accepted human signatures, one Gate issuance. Block 49 retained Pending with a recorded digest. |
| Settlement | Check recorded against recalculated | The cash book and token balance track the same cash. Payment and burn succeeded in the same transaction. |
| Risk & Controls | Inspect D4, shortfall and refusals | The separate test fixture numbered 2 is unrelated to historical holder cancellation 2. A pause blocks new requests only. |
| Audit Trail | Toggle Sepolia and select each transaction | Read the addresses and hashes against the explorer index. Step 4 succeeded with an unplanned outer transaction. |
| Simulator | Choose an amount, test the cash limit, lower the token balance, reset | Inputs use a decimal point, no grouping commas. Coverage uses the lower balance divided by the rounded payment. A shortfall preserves every balance. |

## Reproduce the calculations

Fund units have six decimal places. NAV is in 10⁻⁸ RMB and amounts are in fen. Quote = floor(micro-units × scaled NAV / 10¹²). Post-payment book NAV = floor(remaining fen × 10¹² / remaining micro-units). For positive available fen m, the maximum covered number of micro-units is the smaller of supply and floor(((m + 1) × 10¹² − 1) / scaled NAV). Zero quotes are ineligible. Ratios in the simulator truncate to two decimal places. Portfolio weights round for display.

Block 49 has 90,000 outstanding, 47,000 free for A and 3,000 in escrow. B's residual is 40,000. A's locks are attributed to requests 3, 4 and 5 from the two-holder allocation and archived movements. Only 5 settles here. At 50, A has 47,000 free plus 2,000 attributed locked units. Estimates include locks and convey no immediate claim to cash. B's cash is unavailable. Selected holder extracts identify local sources by hash without shipping the full records. The original R1 payment is included. Its later review has a projected trace only.

## Source and build

The offline source comprises src/view.html, app.js, console.css, icons.js, finance.js and archive.json. Vue compiles at build time. The runtime and DM Sans are embedded with the supplied vendor licences. Node's standard library suffices. Build in a disposable copy with `node build.cjs`, then run `node tests/check.cjs`. Run the outer verifier for independent Python ledger comparison and projection checks. Nothing requires the original project directory.

Traceability runs from [Evidence-Map.csv](Evidence-Map.csv) to [Source-Index.csv](Source-Index.csv). Keys are Console aliases, distinct from the report's register. In particular, S5 means a later archived read, never a fifth transaction. Supplementary holder extracts and the five local references do not prove original file contents through their hashes alone.
