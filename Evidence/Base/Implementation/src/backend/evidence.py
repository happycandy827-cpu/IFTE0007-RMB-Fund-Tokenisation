"""Validate *raw bytes* of the pinned synthetic valuation; never claim bank verification."""

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from . import config
from .finance import Ledger, SHARE_SCALE

MAX_EVIDENCE_BYTES = 64 * 1024
SHA256_RE = re.compile(r"^0x[0-9a-f]{64}$")
REQUIRED = {
    "amountsCents", "fundSharesBaseUnits", "intendedVersion", "navE8", "openedAtEpoch",
    "openedAtUTC", "pricingDateEpoch", "pricingDateUTC", "scope", "sourceFinancialModel",
    "sourceFinancialModelSHA256", "type", "validUntilEpoch", "validUntilUTC", "valuationPolicy",
}
AMOUNTS = {"cash", "netAssets", "overnightPrincipal", "termInterestAccruedUnreceived", "termPrincipal"}


class EvidenceError(ValueError):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class VerifiedEvidence:
    file_name: str
    sha256: str
    pricing_date: int
    valid_until: int
    intended_version: int
    ledger: Ledger


def _pairs(items: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in items:
        if key in result:
            raise EvidenceError("DUPLICATE_FIELD")
        result[key] = value
    return result


def _nonnegative(value: object) -> int:
    if type(value) is not int or value < 0:
        raise EvidenceError("EVIDENCE_FORMAT_INVALID")
    return value


def _utc(value: object, epoch: int) -> None:
    try:
        actual = datetime.fromtimestamp(epoch, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except (OverflowError, OSError, ValueError) as exc:
        raise EvidenceError("EVIDENCE_DATE_INVALID") from exc
    if not isinstance(value, str) or actual != value:
        raise EvidenceError("EVIDENCE_DATE_INVALID")


def _rmb_cents(value: object) -> int:
    if not isinstance(value, str):
        raise EvidenceError("SOURCE_MODEL_INVALID")
    try:
        amount = Decimal(value) * 100
    except InvalidOperation as exc:
        raise EvidenceError("SOURCE_MODEL_INVALID") from exc
    if not amount.is_finite() or amount != amount.to_integral_value() or amount < 0:
        raise EvidenceError("SOURCE_MODEL_INVALID")
    return int(amount)


def verify_bytes(raw: bytes, *, expected_sha256: str, source_raw: bytes,
                 file_name: str = config.VALUATION_FILE,
                 expected_opened_at: int = 1797329980,
                 expected_pricing_date: int = 1797379200) -> VerifiedEvidence:
    if not raw or len(raw) > MAX_EVIDENCE_BYTES:
        raise EvidenceError("EVIDENCE_SIZE_INVALID")
    if not SHA256_RE.fullmatch(expected_sha256):
        raise EvidenceError("EXPECTED_HASH_INVALID")
    digest = "0x" + hashlib.sha256(raw).hexdigest()
    if digest != expected_sha256:
        raise EvidenceError("EVIDENCE_HASH_MISMATCH")
    try:
        record = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs,
                            parse_constant=lambda _: (_ for _ in ()).throw(EvidenceError("EVIDENCE_FORMAT_INVALID")))
        model = json.loads(source_raw.decode("utf-8"), object_pairs_hook=_pairs)
    except (UnicodeError, json.JSONDecodeError, TypeError) as exc:
        raise EvidenceError("EVIDENCE_FORMAT_INVALID") from exc
    if not isinstance(record, dict) or set(record) != REQUIRED or not isinstance(record["amountsCents"], dict) or set(record["amountsCents"]) != AMOUNTS:
        raise EvidenceError("EVIDENCE_FIELDS_MISSING_OR_EXTRA")
    if record["sourceFinancialModel"] != "evidence/stage_01/financial_feasibility.json" or not isinstance(record["sourceFinancialModelSHA256"], str) or record["sourceFinancialModelSHA256"] != hashlib.sha256(source_raw).hexdigest():
        raise EvidenceError("SOURCE_MODEL_HASH_MISMATCH")
    if not isinstance(model, dict) or model.get("status") != "PASS":
        raise EvidenceError("SOURCE_MODEL_INVALID")
    if not isinstance(record["type"], str) or "academic simulated" not in record["type"] or not isinstance(record["scope"], str) or "No actual bank" not in record["scope"]:
        raise EvidenceError("SIMULATION_LABEL_MISSING")
    pricing_date_text=datetime.fromtimestamp(expected_pricing_date,timezone.utc).strftime('%Y-%m-%d')
    if record["valuationPolicy"] != f"24-hour validity from {pricing_date_text} UTC pricing midnight; do not publish before pricingDate or after validUntil":
        raise EvidenceError("EVIDENCE_POLICY_MISMATCH")
    opened = _nonnegative(record["openedAtEpoch"])
    pricing = _nonnegative(record["pricingDateEpoch"])
    expiry = _nonnegative(record["validUntilEpoch"])
    _utc(record["openedAtUTC"], opened)
    _utc(record["pricingDateUTC"], pricing)
    _utc(record["validUntilUTC"], expiry)
    if opened != expected_opened_at or pricing != expected_pricing_date or pricing % 86400 or opened >= pricing or expiry - pricing != 86400:
        raise EvidenceError("EVIDENCE_DATE_INVALID")
    if _nonnegative(record["intendedVersion"]) != 1:
        raise EvidenceError("EVIDENCE_VERSION_INVALID")
    amounts = {k: _nonnegative(v) for k, v in record["amountsCents"].items()}
    shares = _nonnegative(record["fundSharesBaseUnits"])
    if shares == 0 or _nonnegative(record["navE8"]) == 0:
        raise EvidenceError("EVIDENCE_FINANCIAL_CONFLICT")
    try:
        expected = model["initial"]
        if (amounts["cash"] != _rmb_cents(expected["cash"]) or
            amounts["overnightPrincipal"] != _rmb_cents(expected["overnight"]) or
            amounts["termPrincipal"] != _rmb_cents(expected["term"]) or
            amounts["termInterestAccruedUnreceived"] != _rmb_cents(model["valuation"]["interest_accrued_to_term"]) or
            shares != int(Decimal(expected["shares"]) * SHARE_SCALE)):
            raise EvidenceError("EVIDENCE_FINANCIAL_CONFLICT")
    except (KeyError, InvalidOperation, TypeError) as exc:
        raise EvidenceError("SOURCE_MODEL_INVALID") from exc
    ledger = Ledger(amounts["cash"], amounts["overnightPrincipal"], amounts["termPrincipal"],
                    amounts["termInterestAccruedUnreceived"], 0, shares)
    if ledger.net_assets_cents != amounts["netAssets"] or ledger.nav_e8() != record["navE8"] or amounts["netAssets"] != _rmb_cents(model["valuation"]["assets"]):
        raise EvidenceError("EVIDENCE_FINANCIAL_CONFLICT")
    return VerifiedEvidence(file_name, digest, pricing, expiry, 1, ledger)


def verify_file(file_name: str, *, expected_sha256: str | None = None) -> VerifiedEvidence:
    if file_name != config.VALUATION_FILE:
        raise EvidenceError("EVIDENCE_NOT_APPROVED_FOR_PERIOD")
    if expected_sha256 is not None and expected_sha256 != config.VALUATION_SHA256:
        raise EvidenceError("EVIDENCE_HASH_MISMATCH")
    try:
        path = config.EVIDENCE_DIR / config.VALUATION_FILE
        return verify_bytes(path.read_bytes(), expected_sha256=config.VALUATION_SHA256,
                            source_raw=config.FINANCIAL_MODEL.read_bytes())
    except FileNotFoundError as exc:
        raise EvidenceError("EVIDENCE_MISSING") from exc
