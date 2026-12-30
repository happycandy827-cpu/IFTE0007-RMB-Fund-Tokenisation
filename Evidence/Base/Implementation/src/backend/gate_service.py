"""Isolated Gate decision boundary; issuance deliberately disabled this stage."""

from dataclasses import dataclass
import time

from . import config
from .approvals_offline import ApprovalResult, ApprovalStatus
from .chain_state import ChainSnapshot
from .crypto_authorization import CryptoUnavailable, formal_digest, formal_verify, settle_action
from .eip712_offline import SettlementIntent
from .evidence import VerifiedEvidence
from .finance import FinancialError, quote_cash_cents


@dataclass(frozen=True)
class GatePreflight:
    code: str
    may_sign: bool = False
    signature_issued: bool = False


class IndependentGateService:
    """No signer/key, no Agent/API write path. A future service must supply its own key boundary."""

    def __init__(self, *, expected_controller: str = config.CONTROLLER, isolated_test_mode: bool = False,
                 owner_local_mode: bool = False):
        self.expected_controller = expected_controller.lower()
        self.isolated_test_mode = isolated_test_mode
        self.owner_local_mode = owner_local_mode

    def preflight(self, *, snapshot: ChainSnapshot | None, evidence: VerifiedEvidence | None,
                  intent: SettlementIntent, approval: ApprovalResult | None,
                  human_signature: bytes | None) -> GatePreflight:
        if snapshot is None or not snapshot.trusted:
            return GatePreflight('TRUSTED_CHAIN_STATE_UNAVAILABLE')
        if snapshot.chain_id != intent.chainId or snapshot.controller.lower() != intent.target.lower():
            return GatePreflight('WRONG_CHAIN_OR_CONTRACT')
        if snapshot.lifecycle != 2 or not snapshot.bindings_ready:
            return GatePreflight('FUND_NOT_OPEN_OR_UNBOUND')
        try:
            action = settle_action()
        except CryptoUnavailable:
            return GatePreflight('CRYPTO_DEPENDENCY_UNAVAILABLE')
        if (intent.target.lower() != self.expected_controller or
            intent.shareToken.lower() != snapshot.share or intent.cashToken.lower() != snapshot.cash or
            intent.action.lower() != action or intent.configVersion != 1):
            return GatePreflight('AUTHORIZATION_SCOPE_MISMATCH')
        if evidence is None or snapshot.valuation['evidenceHash'] != evidence.sha256 or intent.evidenceHash != evidence.sha256:
            return GatePreflight('EVIDENCE_MISMATCH_OR_MISSING')
        v = snapshot.valuation
        if evidence.intended_version != intent.valuationVersion:
            return GatePreflight('EVIDENCE_VERSION_MISMATCH')
        if not v['active'] or v['version'] != intent.valuationVersion or v['navE8'] != evidence.ledger.nav_e8():
            return GatePreflight('NAV_UNPUBLISHED_OR_REVISED')
        if (v['pricingDateUTC'] != evidence.pricing_date or v['validUntil'] != evidence.valid_until or
            snapshot.block_time < evidence.pricing_date or snapshot.block_time >= evidence.valid_until or
            intent.expiry <= snapshot.block_time or intent.expiry > evidence.valid_until):
            return GatePreflight('VALUATION_OR_APPROVAL_EXPIRED')
        # The owner v3 test chain can stay at its last transaction for hours.
        owner_v3 = self.owner_local_mode and intent.valuationVersion == 3
        if owner_v3 and not snapshot.block_time <= time.time() < intent.expiry:
            return GatePreflight('HOST_OUTSIDE_APPROVAL_WINDOW')
        r = snapshot.request
        if (r['status'] != 1 or r['holder'].lower() != intent.holder.lower() or
            r['recipient'].lower() != intent.recipient.lower() or r['shares'] != intent.shares or
            r['nextNonce'] != intent.nonce):
            return GatePreflight('REQUEST_OR_NONCE_MISMATCH')
        if int(r['approvedDigest'],16) != 0:
            return GatePreflight('APPROVAL_ALREADY_RECORDED_ON_CHAIN')
        try:
            quote = quote_cash_cents(intent.shares, v['navE8'])
        except FinancialError:
            return GatePreflight('INVALID_PAYMENT')
        if quote != intent.cashCents:
            return GatePreflight('AMOUNT_MISMATCH')
        if intent.cashCents > min(snapshot.balances['cashBookCents'], snapshot.balances['cashTokenCents']):
            return GatePreflight('INSUFFICIENT_LIQUIDITY')
        if approval is None or approval.status != ApprovalStatus.APPROVED:
            return GatePreflight('HUMAN_APPROVAL_MISSING_OR_SCOPE_CHANGED')
        if approval.source == 'OFFLINE_TEST_ONLY' or not approval.execution_authorized:
            return GatePreflight('REAL_HUMAN_APPROVAL_UNVERIFIED')
        if approval.source == 'LOCAL_TEST_SIGNATURE' and not self.isolated_test_mode:
            return GatePreflight('REAL_HUMAN_APPROVAL_UNVERIFIED')
        if not human_signature:
            return GatePreflight('HUMAN_SIGNATURE_MISSING')
        try:
            if approval.digest != '0x'+formal_digest(intent).hex():
                return GatePreflight('HUMAN_APPROVAL_MISSING_OR_SCOPE_CHANGED')
            if not formal_verify(intent,human_signature,snapshot.roles['humanApprover']):
                return GatePreflight('HUMAN_SIGNATURE_WRONG')
        except CryptoUnavailable:
            return GatePreflight('CRYPTO_DEPENDENCY_UNAVAILABLE')
        if self.isolated_test_mode and approval.source == 'LOCAL_TEST_SIGNATURE':
            return GatePreflight('READY_FOR_ISOLATED_TEST_SIGNER', True)
        if self.owner_local_mode and approval.source == 'OWNER_WALLET_SIGNATURE_LOCAL':
            if owner_v3 and approval.signer != snapshot.roles['humanApprover']:
                return GatePreflight('HUMAN_SIGNATURE_WRONG')
            if owner_v3 and not snapshot.block_time <= time.time() < intent.expiry:
                return GatePreflight('HOST_OUTSIDE_APPROVAL_WINDOW')
            return GatePreflight('READY_FOR_OWNER_LOCAL_GATE_SIGNER', True)
        return GatePreflight('SIGNING_DISABLED_STAGE3')

    def issue(self, **kwargs):
        """No key loading, arbitrary-digest signing, or transaction method exists."""
        raise PermissionError('SIGNING_DISABLED_STAGE3')
