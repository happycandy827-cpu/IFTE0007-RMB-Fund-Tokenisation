"""Separate, test-only Gate signer. No HTTP endpoint or arbitrary digest signing."""
import json
from contextlib import closing
from datetime import datetime, timezone
from hashlib import sha256
import sys
import time
import sqlite3
from pathlib import Path

from eth_account import Account
from eth_account.messages import encode_typed_data

from .crypto_authorization import formal_digest, formal_verify
from .eip712_offline import SettlementIntent, typed_data
from .gate_service import IndependentGateService
from .local_workflow import LocalApprovalBook, LocalWorkflow, WorkflowError


def _gate_account(root, expected):
    path = root / '.local-chain-stage03/owner_gate_test.key'
    if path.is_symlink() or path.stat().st_mode & 0o077:
        raise WorkflowError('GATE_TEST_KEY_PERMISSIONS')
    account = Account.from_key(bytes.fromhex(path.read_text().strip()))
    if account.address.lower() != expected.lower():
        raise WorkflowError('GATE_SIGNER_ROLE_MISMATCH')
    return account


class IndependentLocalGate:
    """For this approved local owner instance only; same Mac user is not HSM isolation."""
    def __init__(self, root: Path):
        self.root=root.resolve()
        self.workflow=LocalWorkflow(self.root/'evidence/stage_03/owner_approval_instance/deployment.json')
        if self.workflow.manifest['environment']!='INDEPENDENT_GANACHE_STAGE03_OWNER_INSTANCE':
            raise WorkflowError('WRONG_GATE_ENVIRONMENT')
        self.book=LocalApprovalBook(self.root/'.local-chain-stage03/owner_approvals.sqlite')
        self.account = _gate_account(self.root,self.workflow.manifest['roles']['gateSigner'])
        audit=self.root/'.local-chain-stage03/owner_gate_issuance.sqlite'
        self.db=sqlite3.connect(audit)
        self.db.execute('''CREATE TABLE IF NOT EXISTS issued (
            digest TEXT PRIMARY KEY, request_id INTEGER NOT NULL, signature TEXT NOT NULL,
            block_number INTEGER NOT NULL, block_hash TEXT NOT NULL)''')
        self.db.commit()

    def issue_for_approved_record(self, digest: str) -> dict:
        if self.db.execute('SELECT 1 FROM issued WHERE digest=?',(digest,)).fetchone():
            raise WorkflowError('GATE_ALREADY_ISSUED')
        # Legacy refresh can write status changes. Keep the v3 record read-only.
        stored = json.loads(self.book._row(digest)[0])
        if stored['requestId'] == 5 and stored['valuationVersion'] == 3:
            raise WorkflowError('REQUEST5_PREFLIGHT_ONLY')
        approval=self.book.refresh(digest,self.workflow)
        raw,status,_,_=self.book._row(digest)
        if status!='Approved' or approval.source!='OWNER_WALLET_SIGNATURE_LOCAL':
            raise WorkflowError('OWNER_HUMAN_APPROVAL_REQUIRED')
        intent=SettlementIntent(**json.loads(raw))
        signature=self.book.signature(digest)
        snapshot=self.workflow.snapshot(intent.requestId)
        evidence=self.workflow.evidence()
        gate=IndependentGateService(expected_controller=self.workflow.manifest['addresses']['controller'],
                                    owner_local_mode=True)
        decision=gate.preflight(snapshot=snapshot,evidence=evidence,intent=intent,
                                approval=approval,human_signature=signature)
        if not decision.may_sign or decision.code!='READY_FOR_OWNER_LOCAL_GATE_SIGNER':
            raise WorkflowError(decision.code)
        if '0x'+formal_digest(intent).hex()!=digest:
            raise WorkflowError('DIGEST_MISMATCH')
        signed=Account.sign_message(encode_typed_data(full_message=typed_data(intent)),private_key=self.account.key)
        sig='0x'+bytes(signed.signature).hex()
        if not formal_verify(intent,bytes(signed.signature),snapshot.roles['gateSigner']):
            raise WorkflowError('GATE_SIGNATURE_SELF_CHECK_FAILED')
        latest=self.workflow.snapshot(intent.requestId)
        if (latest.block_hash!=snapshot.block_hash or latest.request!=snapshot.request or
            latest.valuation!=snapshot.valuation):
            raise WorkflowError('CHAIN_CHANGED_BEFORE_GATE_ISSUE')
        with self.db:
            self.db.execute('INSERT INTO issued VALUES (?,?,?,?,?)',
                            (digest,intent.requestId,sig,snapshot.block_number,snapshot.block_hash))
        return {'digest':digest,'gateSignature':sig,'requestId':intent.requestId,
                'signedAtBlock':snapshot.block_number,'chainId':snapshot.chain_id,
                'environment':'OWNER_APPROVAL_LOCAL_TEST_ONLY','productionKey':False}

    def close(self):
        self.book.close()
        self.db.close()


def _read_book(path):
    # A main-file image alone cannot represent an outstanding WAL transaction.
    if path.is_symlink() or any(path.parent.glob(path.name + '-*')):
        raise WorkflowError('UNSTABLE_GATE_INPUT')
    return path.read_bytes()


def preflight_request5():
    """Fixed v3 approval only. Never construct the legacy signing service."""
    from . import config, request5_recheck as review
    from .request5_flow import gate_preflight
    from .request5_review import require

    folder = config.PROJECT_ROOT / '.local-chain-stage03'
    approvals = folder / 'owner_approvals.sqlite'
    issuance = folder / 'owner_gate_issuance.sqlite'
    images = {path: _read_book(path) for path in (approvals, issuance)}
    start = time.time()
    intent = review.pinned()
    review.check_scope(intent, start)
    # The fixed approval was accepted after the review observation and block 48.
    accepted = datetime.fromisoformat('2026-12-18T20:49:41.798840+00:00')
    require(start >= accepted.timestamp(), 'HOST_BEFORE_OWNER_APPROVAL')
    with closing(LocalApprovalBook(':memory:')) as book, closing(sqlite3.connect(':memory:')) as audit:
        for db, path in ((book.db, approvals), (audit, issuance)):
            db.deserialize(images[path])
            db.execute('PRAGMA query_only=ON')
            require(db.execute('PRAGMA integrity_check').fetchone() == ('ok',), 'BOOK_INTEGRITY')
        issued = audit.execute('SELECT 1 FROM issued WHERE request_id=? OR digest=?',
                               (intent.requestId, review.DIGEST)).fetchone()
        require(issued is None, 'GATE_ALREADY_ISSUED')
        result = gate_preflight(book, profile=review)

    for path, raw in images.items():
        require(_read_book(path) == raw, 'GATE_INPUT_CHANGED')
    end = time.time()
    require(end >= start, 'HOST_CLOCK_REGRESSION')
    review.check_scope(intent, end)
    return dict(result, acceptedUTC=accepted.isoformat(),
                checkedUTC=datetime.fromtimestamp(end, timezone.utc).isoformat(),
                expiry=intent.expiry, remainingSeconds=int(intent.expiry-end),
                inputSHA256={path.name: sha256(raw).hexdigest() for path, raw in images.items()})


if __name__ == '__main__':
    if sys.argv[1:] != ['--request5-preflight']:
        sys.exit('Expected --request5-preflight')
    try:
        report = preflight_request5()
    except (OSError, ValueError, RuntimeError, sqlite3.Error, KeyError, TypeError) as exc:
        report = dict(code=getattr(exc, 'code', type(exc).__name__), issuance='HOLD',
                      signatureIssued=False, canSignGate=False, executionAuthorized=False,
                      checkedUTC=datetime.now(timezone.utc).isoformat())
    print(json.dumps(report, indent=2))
    sys.exit(0 if report['code'] == 'READY_FOR_OWNER_LOCAL_GATE_SIGNER' else 1)
