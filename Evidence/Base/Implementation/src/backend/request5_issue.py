"""Manual independent Gate process. Accepts one new Request 5 review, never an arbitrary payload."""

from contextlib import closing
from hashlib import sha256
import json
import sqlite3

from eth_account.messages import encode_typed_data

from .config import PROJECT_ROOT
from .crypto_authorization import formal_verify
from .eip712_offline import typed_data
from .independent_gate import _gate_account
from .request5_execution import (
    ApprovalReader,
    ISSUANCE,
    check_approval,
    financial,
    load_order,
    verify_phase,
)
from .request5_review import Request5Review, require


def issue(order, workflow, book, audit, account_loader):
    order.check_time('issue', order.anchor.block_time)
    with audit:
        # Serialize duplicate checks and signing. No signature leaves the process before commit.
        audit.execute('BEGIN IMMEDIATE')
        duplicate = audit.execute(
            'SELECT 1 FROM issued WHERE request_id=? OR digest=?', (5, order.digest)
        ).fetchone()
        require(duplicate is None, 'GATE_ALREADY_ISSUED')
        state = workflow.verified_state()
        require(state == order.anchor, 'ANCHOR_CHANGED')
        proof = workflow.evidence()
        verify_phase(order, state, financial(workflow.reader, state), proof, 0)
        check_approval(book, order, state, proof)
        workflow._digest_at_48(order.intent, order.digest)
        account = account_loader(state.roles['gateSigner'])
        require(account.address.lower() == state.roles['gateSigner'], 'GATE_SIGNER_ROLE_MISMATCH')
        order.check_time('issue', state.block_time)
        message = encode_typed_data(full_message=typed_data(order.intent))
        signature = bytes(account.sign_message(message).signature)
        require(
            formal_verify(order.intent, signature, state.roles['gateSigner']), 'GATE_SIGNATURE_INVALID'
        )
        require(workflow.verified_state() == state, 'HEAD_CHANGED')
        order.check_time('issue', state.block_time)
        audit.execute(
            'INSERT INTO issued (digest,request_id,signature,block_number,block_hash) VALUES (?,?,?,?,?)',
            (order.digest, 5, '0x' + signature.hex(), state.block_number, state.block_hash),
        )
        order.check_time('issue', state.block_time)
    return dict(
        digest=order.digest,
        requestId=5,
        signer=account.address.lower(),
        signatureSHA256=sha256(signature).hexdigest(),
        block=state.block_hash,
    )


def main():
    _, order = load_order('issue')
    with closing(ApprovalReader()) as book, closing(
        sqlite3.connect(ISSUANCE.as_uri() + '?mode=rw', uri=True)
    ) as audit:
        result = issue(
            order, Request5Review(), book, audit, lambda role: _gate_account(PROJECT_ROOT, role)
        )
        print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
