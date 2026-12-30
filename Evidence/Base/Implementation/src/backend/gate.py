"""Deterministic *offline* checks. No signing or live-chain approval path exists here."""

from dataclasses import dataclass

from . import config
from .evidence import VerifiedEvidence
from .finance import FinancialError, quote_cash_cents


@dataclass(frozen=True)
class ApprovalClaim:
    """Unsigned scope fixture only, never evidence of a human wallet signature."""
    request_id: int
    holder: str
    recipient: str
    shares: int
    cash_cents: int
    valuation_version: int
    evidence_hash: str
    nonce: int
    expiry: int
    chain_id: int = 0
    target: str = ""
    share_token: str = ""
    cash_token: str = ""
    action: str = ""


@dataclass(frozen=True)
class GateContext:
    evidence: VerifiedEvidence | None
    now_utc: int
    valuation_active: bool
    valuation_version: int
    valuation_hash: str
    nav_e8: int
    request_id: int
    request_pending: bool
    holder: str
    recipient: str
    shares: int
    cash_cents: int
    nonce: int
    cash_book_cents: int
    token_balance_cents: int
    approval: ApprovalClaim | None = None
    chain_id: int = 0  # caller-supplied fixture, never verified provider chainId
    target: str = ""
    share_token: str = ""
    cash_token: str = ""
    action: str = ""


@dataclass(frozen=True)
class GateDecision:
    code: str
    offline_checks_passed: bool = False
    can_sign: bool = False
    chain_verified: bool = False
    human_signature_verified: bool = False


def _deny(code: str) -> GateDecision:
    return GateDecision(code)


def evaluate(context: GateContext) -> GateDecision:
    """Return a deterministic refusal. Future trusted chain/signature adapters are separate work."""
    e = context.evidence
    if e is None:
        return _deny("EVIDENCE_MISSING")
    if context.now_utc < e.pricing_date:
        return _deny("EVIDENCE_NOT_YET_EFFECTIVE")
    if context.now_utc >= e.valid_until:
        return _deny("EXPIRED_VALUATION")
    if not context.valuation_active or context.valuation_version == 0:
        return _deny("NAV_NOT_PUBLISHED")
    if context.valuation_version != e.intended_version:
        return _deny("STALE_OR_REVISED_NAV")
    if context.valuation_hash != e.sha256 or context.nav_e8 != e.ledger.nav_e8():
        return _deny("EVIDENCE_HASH_OR_NAV_CONFLICT")
    if not context.request_pending or context.request_id <= 0:
        return _deny("REQUEST_NOT_PENDING")
    if not context.holder or context.holder != context.recipient:
        return _deny("HOLDER_OR_RECIPIENT_MISMATCH")
    try:
        expected = quote_cash_cents(context.shares, context.nav_e8)
    except FinancialError:
        return _deny("INVALID_SHARES_OR_ZERO_PAYMENT")
    if context.cash_cents != expected:
        return _deny("AMOUNT_MISMATCH")
    if context.cash_cents > context.cash_book_cents or context.cash_cents > context.token_balance_cents:
        return _deny("INSUFFICIENT_LIQUIDITY")
    if (context.chain_id <= 0 or context.target.lower() != config.CONTROLLER.lower() or
        context.share_token.lower() != config.SHARE.lower() or
        context.cash_token.lower() != config.CASH.lower() or context.action != "SETTLE_REDEMPTION_V2"):
        return _deny("WRONG_CHAIN_OR_CONTRACT_SCOPE")
    a = context.approval
    if a is None:
        return _deny("HUMAN_APPROVAL_MISSING")
    if (a.request_id != context.request_id or a.holder != context.holder or
        a.recipient != context.recipient or a.shares != context.shares or
        a.cash_cents != context.cash_cents or a.valuation_version != context.valuation_version or
        a.evidence_hash != context.valuation_hash or a.nonce != context.nonce or
        a.chain_id != context.chain_id or a.target.lower() != context.target.lower() or
        a.share_token.lower() != context.share_token.lower() or a.cash_token.lower() != context.cash_token.lower() or
        a.action != context.action):
        return _deny("AUTHORIZATION_SCOPE_MISMATCH")
    if a.expiry <= context.now_utc or a.expiry > e.valid_until:
        return _deny("AUTHORIZATION_EXPIRED_OR_OUT_OF_SCOPE")
    # An ApprovalClaim contains no cryptographic signature. No caller-supplied
    # boolean may turn a fixture into a chain snapshot or a signed approval.
    return GateDecision("CHAIN_AND_HUMAN_SIGNATURE_UNVERIFIED", offline_checks_passed=True)
