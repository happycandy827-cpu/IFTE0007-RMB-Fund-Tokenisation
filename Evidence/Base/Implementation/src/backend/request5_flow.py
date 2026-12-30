"""Explicit Request 5 workflow. No signer, no issuance, no default approval store."""
import json
import time
import sqlite3
from dataclasses import asdict

from .approvals_offline import ApprovalStatus
from .crypto_authorization import formal_verify
from .gate_service import IndependentGateService
from .local_workflow import LocalApprovalBook, WorkflowError
from . import request5_review as original
from .request5_review import require


def current(i, block_time, valid_until):
    now = time.time()
    original.check_scope(i, now)
    require(block_time < i.expiry <= valid_until, 'BLOCK_OR_VALUATION_EXPIRED')
    require(block_time <= now, 'HOST_BEHIND_BLOCK')


def _clock(profile, i, block_time, valid_until):
    if profile is original:
        return current(i, block_time, valid_until)
    now = time.time()
    profile.check_scope(i, now)
    require(block_time < i.expiry <= valid_until, 'BLOCK_OR_VALUATION_EXPIRED')
    require(block_time <= now, 'HOST_BEHIND_BLOCK')


def checked_page(*, profile=original):
    reader = profile.Request5Review()
    p = reader.proposal(5)
    require(reader.contract_digest() == p['digest'] == profile.DIGEST, 'CONTRACT_DIGEST')
    reader.head()
    p['validUntil'] = reader.evidence().valid_until
    _clock(profile, profile.pinned(), p['blockTime'], p['validUntil'])
    return p


def check_row(book, *, profile=original):
    raw, status, signer, signature = book._row(profile.DIGEST)
    require(json.dumps(json.loads(raw), sort_keys=True) == json.dumps(asdict(profile.pinned()), sort_keys=True),
            'STORED_INTENT_CHANGED')
    meta = book.db.execute('SELECT request_id,nonce,created_at_block FROM approvals WHERE digest=?',
                           (profile.DIGEST,)).fetchone()
    require(meta == (5, 0, 48), 'STORED_SCOPE_CHANGED')
    if status == 'Pending':
        require(signer is None and signature is None, 'PENDING_WITH_SIGNATURE')
    return status


def prepare(book, *, profile=original):
    page = checked_page(profile=profile)
    with book.db:
        book.db.execute('BEGIN IMMEDIATE')
        # Do not refresh or replace another approval. Reopening an identical
        # Pending record after cancellation does not create another approval.
        row = book.db.execute('SELECT digest FROM approvals WHERE digest=?', (profile.DIGEST,)).fetchone()
        if row:
            require(check_row(book, profile=profile) == 'Pending', 'APPROVAL_NOT_PENDING')
        else:
            _clock(profile, profile.pinned(), page['blockTime'], page['validUntil'])
            i = profile.pinned()
            try:
                book.db.execute("""INSERT INTO approvals
                    (digest,request_id,nonce,intent_json,status,created_at_block) VALUES (?,?,?,?,?,?)""",
                    (profile.DIGEST, i.requestId, i.nonce, json.dumps(asdict(i),sort_keys=True), 'Pending', page['blockNumber']))
            except sqlite3.IntegrityError as exc:
                raise WorkflowError('REQUEST_NONCE_ALREADY_PREPARED') from exc
        _clock(profile, profile.pinned(), page['blockTime'], page['validUntil'])
    return dict(status='Pending', digest=profile.DIGEST, canSignGate=False, executionAuthorized=False)


def accept(book, digest, signature, *, profile=original):
    require(digest == profile.DIGEST, 'DIGEST_MISMATCH')
    page = checked_page(profile=profile)
    require(check_row(book, profile=profile) == 'Pending', 'APPROVAL_NOT_PENDING')
    require(isinstance(signature, str) and signature.startswith('0x') and len(signature)==132,
            'INVALID_SIGNATURE')
    try:
        raw = bytes.fromhex(signature[2:])
    except ValueError as exc:
        raise WorkflowError('INVALID_SIGNATURE') from exc
    i = profile.pinned()
    require(formal_verify(i, raw, page['humanRole']), 'WRONG_HUMAN_SIGNER')
    # Recheck the head and both clocks after recovery and inside the transaction.
    profile.Request5Review().head()
    with book.db:
        book.db.execute('BEGIN IMMEDIATE')
        require(check_row(book, profile=profile) == 'Pending', 'APPROVAL_NOT_PENDING')
        _clock(profile, i, page['blockTime'], page['validUntil'])
        result = book.db.execute("""UPDATE approvals SET status='Approved',signer=?,signature=?,
            origin='OWNER_WALLET_SIGNATURE_LOCAL' WHERE digest=? AND status='Pending'""",
            (page['humanRole'], signature, profile.DIGEST))
        require(result.rowcount == 1, 'APPROVAL_NOT_PENDING')
        _clock(profile, i, page['blockTime'], page['validUntil'])
    return dict(status='Approved', digest=profile.DIGEST, signer=page['humanRole'],
                canSignGate=False, executionAuthorized=False)


def gate_preflight(book=None, *, profile=original):
    """Independently reread the chain and evidence. Never call an issuer."""
    reader = profile.Request5Review()
    i = profile.pinned()
    s, proof = reader.snapshot(5), reader.evidence()
    require(reader.contract_digest() == profile.DIGEST, 'CONTRACT_DIGEST')
    _clock(profile, i, s.block_time, proof.valid_until)
    approval = signature = None
    if book is not None and book.db.execute('SELECT 1 FROM approvals WHERE digest=?',(profile.DIGEST,)).fetchone():
        check_row(book, profile=profile)
        approval = book.result(profile.DIGEST)
        if approval.status == ApprovalStatus.APPROVED:
            require(approval.signer == s.roles['humanApprover'] and
                    approval.source == 'OWNER_WALLET_SIGNATURE_LOCAL', 'APPROVAL_SOURCE')
            signature = book.signature(profile.DIGEST)
    result = IndependentGateService(expected_controller=i.target, owner_local_mode=True).preflight(
        snapshot=s, evidence=proof, intent=i, approval=approval, human_signature=signature)
    reader.head()
    _clock(profile, i, s.block_time, proof.valid_until)
    return dict(code=result.code, digest=profile.DIGEST, signatureIssued=False, executionAuthorized=False,
                canSignGate=False, issuance='HOLD', approvalInput='NONE' if approval is None else approval.status.value)


def dispatch(method, path, body, book=None, *, profile=original):
    """No HTTP switch enables writes. Only isolated tests inject an in-memory book."""
    if method == 'GET' and path == '/v1/proposals/redemption/5':
        return 200, dict(checked_page(profile=profile), reviewOnly=book is None, executionAuthorized=False)
    if method == 'GET' and path == '/v1/gate/preflight/5':
        return 200, gate_preflight(book, profile=profile)
    if method == 'POST' and path in ('/v1/approvals/prepare', '/v1/approvals/submit'):
        require(isinstance(book, LocalApprovalBook), 'SIGNING_HOLD')
        require(isinstance(body, dict) and body.get('digest') == profile.DIGEST, 'DIGEST_MISMATCH')
        if path.endswith('/prepare'):
            require(set(body)=={'requestId','digest'} and type(body['requestId']) is int
                    and body['requestId']==5, 'REQUEST_SCOPE')
            return 200, prepare(book, profile=profile)
        require(set(body)=={'digest','humanSignature'}, 'INVALID_REQUEST_FIELDS')
        return 200, accept(book, body['digest'], body['humanSignature'], profile=profile)
    return 403, dict(code='REQUEST5_ONLY', executionAuthorized=False)
