# Human approval in practice

[Back to the project](../../README.md#what-the-agent-did) · [Request 5 ledger](../README.md) · [Compare the decisions](../../Evidence/Base/Evidence/Cases.md)

These four captures come from the original local Ganache instance (chain 1337) with simulated cash. Select an image to inspect it at full size. The English notes explain the Chinese interface. The wallet prompts all precede confirmation.

## Request 5 · Why did the reviewer sign again?

Instruction B expired before the Gate issued authorisation. Only the deadline changed for C. That changed the digest, so the reviewer had to sign again.

<table>
<tr><th width="50%">1 · Terms shown in MetaMask</th><th width="50%">2 · Result shown by the review service</th></tr>
<tr>
<td align="center" valign="top"><a href="R5-C-wallet.png"><img src="R5-C-wallet.png" height="210" alt="Request 5 settlement terms before confirmation"></a></td>
<td align="center" valign="top"><a href="R5-C-review.jpg"><img src="R5-C-review.jpg" height="210" alt="Full review page with the verified approval for instruction C"></a></td>
</tr>
<tr>
<td valign="top">Check <code>RequestId 5</code>, <code>CashCents 100030</code> and valuation version 3. The deadline was 22:31:02 UTC on 18 December 2026.</td>
<td valign="top">The message near the top says the service verified the human signature. The Gate would check independently. Signing alone could not release funds.</td>
</tr>
</table>

Compare the [revised terms](../../Evidence/Base/Implementation/replay/evidence/stage_04/S04-R5-OWNER-RENEW-20261218T212804Z/candidate.json) with the [verified signature record](../../Evidence/Base/Implementation/replay/evidence/stage_04/S04-R5-OWNER-RENEW-20261218T212804Z/verification.json). Both identify instruction C by the digest beginning `0x14cd00df`. The [timeline](../../Evidence/Base/Implementation/evidence/review/Request-5-UTC.csv) records one Gate issuance. Approval at block 49 left balances unchanged. At block 50 the fund paid RMB 1,000.30 and burned 1,000 units.

## Requests 3 and 4 · What happened to the locked units?

<table>
<tr><th width="50%">3 · Request 3 refusal prompt</th><th width="50%">4 · Request 4 approval prompt</th></tr>
<tr>
<td align="center" valign="top"><a href="R3-refusal-prompt.png"><img src="R3-refusal-prompt.png" height="210" alt="ReviewDecision in refusal mode for Request 3 before confirmation"></a></td>
<td align="center" valign="top"><a href="R4-approval-prompt.png"><img src="R4-approval-prompt.png" height="210" alt="Approval terms for Request 4 before the subsequent revocation"></a></td>
</tr>
<tr>
<td valign="top">The reviewer was asked to sign a <code>ReviewDecision</code>. The referenced intent begins <code>0xc74c39f9</code>.</td>
<td valign="top">The approval prompt shows <code>RequestId 4</code> and expiry <code>1797388877</code>. The revocation came later.</td>
</tr>
</table>

**Request 3.** The [verification record](../../Evidence/Base/Implementation/replay/evidence/stage_03/owner_approval_instance/request3_rejection_verified_20261215.json) reports a signed refusal and zero Gate issuances. The archive omits the signature bytes. The referenced intent differs from the [earlier proposal](../../Evidence/Base/Evidence/Extracts/R3Early.json) for an undetermined reason. The [escrow record](../../Evidence/Base/Implementation/evidence/refusal/J2.txt) attributes 1,000 locked units to this request.

**Request 4.** Compare the [approval at block 42](../../Evidence/Base/Evidence/Extracts/R4Before.json), the [revocation receipt](../../Evidence/Base/Evidence/Extracts/R4Receipt.json) and the [state at block 43](../../Evidence/Base/Evidence/Extracts/R4After.json). Revocation cleared the digest and advanced the nonce from 1 to 2. The request stayed pending. Returning the units required a separate cancellation.

---

The published copies retain the original pixels. Embedded EXIF and text metadata were removed where present. The [release manifest](../../SHA256SUMS) lists the checksums of the published files.
