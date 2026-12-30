# Gate B | Phase 3 application policy prototype

Only synthetic events. No ABI encoding, endpoints, production state, real approvals, signatures, wallet, private data, keys or external interactions. The actors and preloaded authorisation records are fixtures. Nothing in this archive authorises a real movement.

## Reproduction

Extract into an empty directory. With Python 3.12 and its standard library, from the extracted root use the following commands. Use a new output directory for every run.

    python3 -IBS verify.py
    python3 -IBS acceptance.py NewObservations

The first checks the file set and digests. The second creates fresh synthetic observations only. Compare NewObservations/index.csv and observations.jsonl with Evidence/. Keep the original directory pristine for strict verification. Each CSV line after the header points to a one-based JSONL row containing setup, calls, expected and observed results. Acceptance reports status equality, including expected denials. A matching failure is a successful control check.

## Design

gate_b.py implements a single trusted Python process. The caller, reviewer and simulation harness are independent inputs, not authenticated connections. Only Gate.execute controls dispatch. A ticket is tied to the canonical call, policy version, current non-clock state, epoch and a short time window. The two synthetic clocks are ordered and the wall clock is checked at use. The policy transition is computed on a copy and checked before dispatch. Successful dispatch consumes the ticket under the same lock. Unknown outcomes gate further action until the simulated risk reviewer matches the full final snapshot. The hidden truth is supplied by the loss fixture. This tests branching under explicit assumptions, not external finality. A definitively absent action still consumes its attempt. A new confirmation is necessary.

Amount fields use fen, units use millionths and NAV uses 10^-8 RMB per unit. Quote in fen is floor(units × NAV / 10^12). The example has no liabilities. A/B are synthetic investors. F1 funds, V1 publishes, X1 executes, R1 reviews, H1 approves or revokes and K1 handles risk incidents. Holder self-confirmation is deliberate. The example restricts relay to X1 and requires cash equality, restrictions additional to the contract. Request pausing affects intake. Incident status is an independent simulator input. Neither represents an on-chain emergency stop.

This policy covers a subset of the system. Bindings are assumed. The two source records and authorisation fixtures used in a scenario are trusted inputs. The identifiers Cash and Controller are logical targets, not verified network addresses. No real double-signature verification, service issuance, durable database, cross-process lock, chain finality, recovery after restart, API or enforcement outside this path is provided. The general-purpose test harness must never be exposed to business users. Existing contracts and historical evidence are unchanged.
