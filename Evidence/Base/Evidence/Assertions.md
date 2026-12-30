# What the historical tests actually checked

T refers to [integration results](../Implementation/evidence/tests/integration.txt) and the [integration fixture](../Implementation/src/tests/integration_local.mjs). F# refers to [share results](../Implementation/evidence/tests/fund_share.txt) and the [share fixture](../Implementation/src/tests/fund_share_local.mjs). Each fixture uses disposable test identities. These archived PASS labels document earlier runs. The passive verifier does not execute them. Source line numbers refer to the distributed copy.

**Read a negative result narrowly.** The reject helper near line 27 accepts any exception during submission or waiting. Its success cannot identify a specific custom error. The expected guard comes from [Controller source](../Implementation/src/contracts/HKRMBRedemptionController.sol). A successful adjacent state comparison provides stronger evidence than the failure label alone.

|Test and source lines|Expected behaviour|Observed result or asserted fields|Limit|
|---|---|---|---|
|F#9–11|No holder transfer or allowance|transfer, transferFrom and approve failed.|Different numbering from T9–11. The share restriction does not apply to mock cash.|
|T1–8, 30–85|Open once, book interest and lock|Opening allocations, NAV change, future date and zero-quote failures, escrow with supply unchanged.|Setup combines several actions. No real bank receipt.|
|T9–20, 86–107|Reject mismatched instructions, replay and obsolete valuation|Outsider relayed valid dual approval, nonzero digest. Republished v3 kept NAV at 1.0003. Settlement failed before reapproval.|The failure helper does not isolate each guard. This fixture can reapprove, unlike the scoped R5 issuance service.|
|T21–22, 108–119|Pay and burn once|Investor cash 1,000,300 fen, book and token 1,499,700 each, supply 90,000 units, net assets 9,002,700 fen, NAV 100030000, lock zero. Repeat failed.|Fixture balances differ from original R1 with other pending requests.|
|T23, 120–125|Allow an unfunded request to reach approval|A requests 30,000 units. Quote asserted at 3,000,900 fen. Test signatures relayed successfully.|Historical “insolvent” means illiquid here. Available RMB 14,997 against RMB 30,009 leaves a 15,012 gap. Net assets were 90,027.|
|T24–25, 126–132|Settlement should fail without partial payment or burn|Failure observed. Subsequent checks assert book 1,499,700 fen, supply 90,000, status Pending and 30,000 locked.|No decoded InsufficientLiquidity. T25 does not separately assert both cash-token balances or the digest. Atomic rollback follows from code.|
|T26–28, 133–140|Pause intake and permit exit|A cancels, lock zero and A free 50,000. A new request fails. Resume succeeds.|No settlement during pause demonstrated.|
|T29–34, 141–168|No early or duplicate maturity, no second interest gain|After seven days RMB 55,030 moves into cash. Book and token 70,027 each. Term and accrued zero, overnight 20,000. Supply and assets unchanged. Valuation inactive before republication.|Test 29 checks an unset claim. Test 30 attempts early maturity. Arrival is simulated.|
|T35, 170–180|Two approvals without cash reservation|New fixture. A requests 30,000 then B 10,000. Both approvals complete. Both statuses Pending, cash 25,000.|No assertion of queue priority or two payable orders.|
|T36–38, 181–187|Large claim blocked, small claim affordable|First attempt fails. Second settles with book 14,997 and supply 90,000. First fails again.|No error decoding or independent recipient check in T37. No repeat of the smaller claim here.|
|T39–41, 188–190|Human revokes, settlement and outsider revocation fail|Human call succeeds and digest is zero. Later attempts fail.|Large claim also lacks cash. Outsider acts after revocation. Neither failure isolates its expected cause.|
|T42–46, 191–201|Wrong domain and token blocked, expired approval unusable|Short-lived approval succeeds. After time advances settlement fails and cancellation releases the lock.|Failed settlement also involves an oversized claim.|
|T47–51, 203–220|Delayed prelaunch refund to Funder only|Early and redirected attempts fail. Funder gets 25,000, Controller cash zero, Aborted, no shares. Repeat fails.|Guardian authorisation is distinct from Gate signing.|
|T52–54, 223–239|Floor to fen and disallow zero|10,001 micro-units quote one fen, 9,997 quote zero and fail to lock. After the small settlement A has one fen, supply 99,999,989,999 micro-units, net assets 10,002,999 fen.|At NAV 1.0003 the mathematical first positive quantity is 9,998 micro-units. That exact quantity was not asserted here.|
|T55–56, 241–269|Exhaust the fund without reopening|Both maturities recorded, fresh NAV, 60,000 and 40,000 redeemed. Supply, assets and book zero. Lifecycle still Open, everIssued true. Abort scheduling failed.|One instance only. No general proof of zero rounding residuals.|

## Replay versus simulation

For R5 the [postflight](../Implementation/replay/evidence/stage_04/S04-R5-SETTLE-20261218T214937Z/postflight.json) records 1,499,700 → 1,399,670 fen for each fund cash measure, 1,000,300 → 1,100,330 for A, net assets 9,002,700 → 8,902,670, supply 90,000 → 89,000 units, locks 3,000 → 2,000 and NAV 1.0003 throughout. Book and token measure the same cash. The payment is floor(1,000,000,000 × 100,030,000 / 10¹²) = 100,030 fen.

The [simulator](../Console/src/finance.js) recomputes a book price from the snapshot. The contract uses the published price. The two agree here. The simulator's 14,992.512246-unit cash boundary and the next micro-unit are offline calculations. They convey no authority to redeem. The 321 vectors compare integer implementations on shared assumptions.
