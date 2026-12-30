"""SQLite approval lifecycle for isolated OFFLINE TEST records, never execution authority."""

import json
import sqlite3
from dataclasses import asdict, dataclass
from enum import StrEnum
from pathlib import Path

from .eip712_offline import SettlementIntent, digest, verify_signer


class ApprovalStatus(StrEnum):
    PENDING = 'Pending'
    APPROVED = 'Approved'
    REJECTED = 'Rejected'
    EXPIRED = 'Expired'
    STALE = 'Stale'
    USED = 'Used'
    REVOKED = 'Revoked'


@dataclass(frozen=True)
class ApprovalResult:
    status: ApprovalStatus
    code: str
    digest: str
    signer: str | None = None
    source: str = 'OFFLINE_TEST_ONLY'
    execution_authorized: bool = False


class OfflineApprovals:
    """The only approval method requires an isolated signature; no Agent/API writer.

    Caller inputs do not establish trusted chain state. `Approved` is an offline
    cryptographic fixture status and cannot be promoted to executable authority.
    """

    def __init__(self, db_path: str | Path = ':memory:'):
        self.db = sqlite3.connect(str(db_path))
        self.db.execute('''CREATE TABLE IF NOT EXISTS approvals (
            digest TEXT PRIMARY KEY, chain_id TEXT NOT NULL, target TEXT NOT NULL,
            request_id TEXT NOT NULL, nonce TEXT NOT NULL, intent TEXT NOT NULL,
            status TEXT NOT NULL, signer TEXT, origin TEXT NOT NULL CHECK(origin='OFFLINE_TEST_ONLY'),
            UNIQUE(chain_id,target,request_id,nonce))''')
        self.db.commit()

    def close(self):
        self.db.close()

    def create_pending(self, intent: SettlementIntent) -> ApprovalResult:
        h = '0x' + digest(intent).hex()
        with self.db:
            self.db.execute('INSERT INTO approvals VALUES (?,?,?,?,?,?,?,?,?)',
                            (h, str(intent.chainId), intent.target.lower(), str(intent.requestId),
                             str(intent.nonce), json.dumps(asdict(intent), sort_keys=True),
                             ApprovalStatus.PENDING.value, None, 'OFFLINE_TEST_ONLY'))
        return ApprovalResult(ApprovalStatus.PENDING, 'PENDING_TEST_FIXTURE', h)

    def _read(self, h):
        row = self.db.execute('SELECT intent,status,signer FROM approvals WHERE digest=?', (h,)).fetchone()
        if not row:
            raise ValueError('UNKNOWN_APPROVAL')
        return SettlementIntent(**json.loads(row[0])), ApprovalStatus(row[1]), row[2]

    def _change(self, h, expected, new, signer=None):
        with self.db:
            result = self.db.execute('UPDATE approvals SET status=?,signer=COALESCE(?,signer) WHERE digest=? AND status=?',
                                     (new.value, signer, h, expected.value))
            if result.rowcount != 1:
                raise ValueError('INVALID_APPROVAL_TRANSITION')

    def reject_test_only(self, h: str) -> ApprovalResult:
        self._change(h, ApprovalStatus.PENDING, ApprovalStatus.REJECTED)
        return ApprovalResult(ApprovalStatus.REJECTED, 'HUMAN_REJECTED_TEST_FIXTURE', h)

    def approve_test_only(self, h: str, signature: bytes, expected_human: str, now_utc: int) -> ApprovalResult:
        intent, status, _ = self._read(h)
        if status != ApprovalStatus.PENDING:
            return ApprovalResult(status, 'APPROVAL_NOT_PENDING', h)
        if now_utc >= intent.expiry:
            self._change(h, status, ApprovalStatus.EXPIRED)
            return ApprovalResult(ApprovalStatus.EXPIRED, 'APPROVAL_EXPIRED', h)
        if not verify_signer(intent, signature, expected_human):
            return ApprovalResult(status, 'WRONG_OR_MISSING_SIGNER', h)
        self._change(h, status, ApprovalStatus.APPROVED, expected_human.lower())
        return ApprovalResult(ApprovalStatus.APPROVED, 'SIGNED_TEST_FIXTURE_ONLY', h, expected_human.lower())

    def evaluate(self, h: str, intent: SettlementIntent, now_utc: int,
                 *, trusted_chain_snapshot: bool = False) -> ApprovalResult:
        recorded, status, signer = self._read(h)
        if status == ApprovalStatus.REJECTED:
            return ApprovalResult(status, 'APPROVAL_REJECTED', h, signer)
        if status == ApprovalStatus.USED:
            return ApprovalResult(status, 'AUTHORIZATION_ALREADY_USED_OFFLINE', h, signer)
        if now_utc >= recorded.expiry:
            if status in (ApprovalStatus.PENDING, ApprovalStatus.APPROVED):
                self._change(h, status, ApprovalStatus.EXPIRED)
            return ApprovalResult(ApprovalStatus.EXPIRED, 'APPROVAL_EXPIRED', h, signer)
        if status == ApprovalStatus.STALE:
            return ApprovalResult(status, 'STALE_APPROVAL', h, signer)
        if recorded != intent or '0x' + digest(intent).hex() != h:
            return ApprovalResult(status, 'AUTHORIZATION_SCOPE_CHANGED', h, signer)
        if status != ApprovalStatus.APPROVED:
            return ApprovalResult(status, 'HUMAN_APPROVAL_MISSING', h, signer)
        # A caller's trusted_chain_snapshot=True flag cannot create provenance.
        return ApprovalResult(status, 'CHAIN_STATE_UNVERIFIED', h, signer)

    def mark_stale_test_only(self, h: str) -> ApprovalResult:
        _, status, _ = self._read(h)
        self._change(h, status, ApprovalStatus.STALE)
        return ApprovalResult(ApprovalStatus.STALE, 'STALE_APPROVAL', h)

    def consume_test_only(self, h: str) -> ApprovalResult:
        self._change(h, ApprovalStatus.APPROVED, ApprovalStatus.USED)
        return ApprovalResult(ApprovalStatus.USED, 'OFFLINE_REUSE_CHECK_ONLY', h)
