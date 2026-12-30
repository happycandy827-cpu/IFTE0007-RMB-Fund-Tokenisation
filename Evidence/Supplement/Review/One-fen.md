# What one extra fen tells us

For 1,000 units at RMB 1.0003 the permitted amount is 100,030 fen. The historical records let a reader ask the same economic question at four control points. These are separate checks drawn from different fixtures. An upstream rejection did not propagate through all four.

| Control point | Deliberate change | Expected and recorded outcome | Strength and scope |
|---|---|---|---|
| P24 · preparation | A copy of the candidate for isolated request 1 adds one fen after the required reads and checks. | Test assertion expects WRONG_PROPOSAL. Results.txt line 39 records a grouped PASS 24. | prepare.mjs 130–134,158–167 and session.mjs 112–123 place the guard before review. No live model or human. |
| G19 · general preflight | The Request 5 fixture substitutes 100,031 fen in the intent. | AMOUNT_MISMATCH in both fields of rows[18]. | check_isolated.py 79–86,108–117 and gate_service.py 70–77. The quote is recomputed before the human approval check. No issue. |
| X09 · scoped issuer | The memory fixture adds one fen to the order. | REQUEST5_SCOPE in stops[8]. | request5_memory_evm.py 370–371, request5_execution.py 132–142. A fixed order check, no evidence of a generic price calculation in this branch. |
| X15 · contract approval | The same memory fixture supplies the altered message with the original fixture signatures. | InvalidIntent with recorded selector 0x7db5cbbe in stops[14]. | request5_memory_evm.py 134–139,289–291,389–393. Controller 296–304 checks amount within a compound scope guard before signature validation. |

X09 and X15 reuse the same modified input. The memory fixture contains the hashes of all three compiled artifacts. These matched the Candidate 1.2 versions during export. Additional integration test T11 also changes cashCents by one, but the generic helper at integration_local.mjs 27 establishes only a failed attempt. Its 10,000-unit scenario differs from the 1,000-unit examples.

The four controls establish specific limits on structured amounts. None evaluates whether a fluent explanation wrongly treats an accrued receivable as spendable cash. A correct quote does not resolve that question. This provides a reason to compare investigation advice with a fixed template separately.

See [historical outcomes](../Evidence/Historical-results.csv) and [numbered excerpts](../Evidence/Source-excerpts.txt). The supplement includes no raw signatures.
