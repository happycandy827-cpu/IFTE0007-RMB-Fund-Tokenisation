"""One future v3 review of Request 5. Executor operations never load the Gate key."""

import argparse
from contextlib import closing
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timedelta
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import time

from eth_abi import encode
from eth_utils import keccak

from . import config, request5_recheck as previous
from .chain_state import ChainSnapshot, LocalHttpTransport
from .crypto_authorization import formal_digest, formal_verify, function_selector
from .eip712_offline import SettlementIntent, TYPES
from .finance import redeem
from .gate_service import IndependentGateService
from .local_workflow import LocalApprovalBook, WorkflowError
from .request5_review import Request5Review, require

BOOKS = config.PROJECT_ROOT / '.local-chain-stage03'
ISSUANCE = BOOKS / 'owner_gate_issuance.sqlite'
ZERO = '0x' + '00' * 32
RESERVE = {'issue': 600, 'approve': 300, 'settle': 120}


@dataclass(frozen=True)
class Order:
    anchor: ChainSnapshot
    observed: int
    intent: SettlementIntent
    digest: str

    def check_time(self, step, block_time):
        require(
            self.observed >= previous.pinned().expiry
            and self.digest not in (previous.DIGEST, previous.original.DIGEST),
            'FRESH_REVIEW_REQUIRED',
        )
        now = time.time()
        require(self.observed <= now and block_time <= now, 'HOST_BEHIND_REVIEW_OR_BLOCK')
        require(now < self.intent.expiry <= self.anchor.valuation['validUntil'], 'INTENT_EXPIRED')
        require(self.intent.expiry - now >= RESERVE[step], 'INSUFFICIENT_TIME')

    def approved_request(self):
        i = self.intent
        return dict(
            self.anchor.request,
            approvedDigest=self.digest,
            nextNonce=i.nonce + 1,
            approvedCashCents=i.cashCents,
            approvedVersion=3,
            approvalExpiry=i.expiry,
        )


def load_order(step, argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    if step == 'execute':
        parser.add_argument('operation', choices=['approve', 'settle'])
    parser.add_argument('--observation', type=Path, required=True)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--digest', required=True)
    parser.add_argument('--confirm', required=True)
    args = parser.parse_args(argv)
    operation = getattr(args, 'operation', step)
    require(args.confirm == 'R5-' + operation.upper(), 'STEP_CONFIRMATION_REQUIRED')
    raw = args.observation.read_bytes()
    require(sha256(raw).hexdigest() == args.sha256, 'OBSERVATION_HASH')
    data = json.loads(raw)
    prior = previous.observation()
    for name in (
        'head',
        'state',
        'book',
        'shares',
        'proof',
        'sourceSHA256',
        'requestTx',
        'receiptSHA256',
        'original',
    ):
        require(data[name] == prior[name], 'OBSERVATION_DRIFT')
    observed = data['observedEpoch']
    require(
        type(observed) is int
        and observed >= previous.pinned().expiry
        and data['executionAuthorized'] is False,
        'FRESH_REVIEW_REQUIRED',
    )
    stamp = datetime.fromisoformat(data['observedUTC'])
    start = datetime.fromisoformat(data['startUTC'])
    duration = (stamp - start).total_seconds()
    require(
        stamp.utcoffset() == start.utcoffset() == timedelta(0)
        and int(stamp.timestamp()) == observed
        and stamp.timestamp() <= time.time()
        and 0 <= data['elapsedSeconds'] < 60
        and duration >= 0
        and abs(duration - data['elapsedSeconds']) < 1
        and data['v3InWindow'] is True
        and data['originalInWindow'] is False,
        'OBSERVATION_CLOCK',
    )
    anchor = ChainSnapshot(**prior['state'])
    intent = previous.derive(anchor, observed)
    require(
        args.digest not in (previous.DIGEST, previous.original.DIGEST)
        and args.digest == '0x' + formal_digest(intent).hex(),
        'FRESH_DIGEST_REQUIRED',
    )
    order = Order(anchor, observed, intent, args.digest)
    order.check_time(operation, anchor.block_time)
    return operation, order


class ApprovalReader(LocalApprovalBook):
    """Bypass schema initialization and refresh. Hold a consistent read until the step ends."""

    def __init__(self):
        path = BOOKS / 'owner_approvals.sqlite'
        self.db = sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)
        self.db.execute('PRAGMA query_only=ON')
        self.db.execute('BEGIN')


def check_approval(book, order, state, proof):
    i = order.intent
    require(
        i.requestId == 5
        and i.valuationVersion == 3
        and i.nonce == 0
        and i.shares == 1_000_000_000
        and i.cashCents == 100030
        and i.expiry == min(order.observed + 3600, proof.valid_until),
        'REQUEST5_SCOPE',
    )
    require(order.digest == '0x' + formal_digest(i).hex(), 'DIGEST_MISMATCH')
    raw, status, signer, _ = book._row(order.digest)
    require(status == 'Approved' and signer == state.roles['humanApprover'], 'OWNER_APPROVAL_REQUIRED')
    meta = book.db.execute(
        'SELECT request_id, nonce, created_at_block FROM approvals WHERE digest=?', (order.digest,)
    ).fetchone()
    require(
        meta == (5, 0, order.anchor.block_number)
        and json.dumps(json.loads(raw), sort_keys=True) == json.dumps(asdict(i), sort_keys=True),
        'STORED_SCOPE_CHANGED',
    )
    approval = book.result(order.digest)
    human = book.signature(order.digest)
    gate = IndependentGateService(expected_controller=order.anchor.controller, owner_local_mode=True)
    decision = gate.preflight(
        snapshot=state, evidence=proof, intent=i, approval=approval, human_signature=human
    )
    require(decision.may_sign and decision.code == 'READY_FOR_OWNER_LOCAL_GATE_SIGNER', decision.code)
    return human


def approve_data(intent, human, gate):
    abi = '(' + ','.join(kind for _, kind in TYPES) + ')'
    fields = asdict(intent)
    values = tuple(bytes.fromhex(fields[k][2:]) if kind == 'bytes32' else fields[k] for k, kind in TYPES)
    return (
        '0x'
        + function_selector('approve(' + abi + ',bytes,bytes)')
        + encode([abi, 'bytes', 'bytes'], [values, human, gate]).hex()
    )


def settle_data():
    return '0x' + function_selector('settle(uint256)') + encode(['uint256'], [5]).hex()


def verify_logs(operation, order, logs):
    i = order.intent

    def word(n):
        return '0x' + n.to_bytes(32, 'big').hex()

    def topic(name):
        return '0x' + keccak(text=name).hex()

    if operation == 'approve':
        expected = [
            (
                i.target,
                [topic('RedemptionApproved(uint256,bytes32,uint256,uint256,uint256)'), word(5)],
                '0x'
                + encode(
                    ['bytes32', 'uint256', 'uint256', 'uint256'],
                    [bytes.fromhex(order.digest[2:]), i.cashCents, 3, i.expiry],
                ).hex(),
            )
        ]
    else:
        transfer = topic('Transfer(address,address,uint256)')
        sender = word(int(i.target, 16))
        recipient = word(int(i.recipient, 16))
        expected = [
            (i.cashToken, [transfer, sender, recipient], word(i.cashCents)),
            (i.shareToken, [transfer, sender, ZERO], word(i.shares)),
            (i.shareToken, [topic('FundUnitsRedeemed(uint256)')], word(i.shares)),
            (
                i.target,
                [topic('RedemptionSettled(uint256,address,uint256,uint256)'), word(5), recipient],
                '0x' + encode(['uint256', 'uint256'], [i.shares, i.cashCents]).hex(),
            ),
        ]
    actual = [(log['address'].lower(), log['topics'], log['data']) for log in logs]
    require(actual == expected, 'RECEIPT_LOG_MISMATCH')


def financial(reader, state):
    tag = hex(state.block_number)

    def uint(address, method, account=None):
        arg = account[2:].zfill(64) if account else None
        return reader._call(address, method, ['uint256'], tag, arg)[0]

    return dict(
        state.balances,
        netAssetsCents=uint(state.controller, 'netAssetsCents()'),
        navE8=uint(state.controller, 'navFromBookE8()'),
        escrow=uint(state.share, 'balanceOf(address)', state.controller),
        recipientCashCents=uint(state.cash, 'balanceOf(address)', state.request['recipient']),
        overnight=uint(state.controller, 'overnightPrincipalCents()'),
        term=uint(state.controller, 'termPrincipalCents()'),
        accrued=uint(state.controller, 'accruedTermInterestCents()'),
    )


def verify_phase(order, state, balances, proof, phase):
    base = order.anchor
    ledger = proof.ledger
    require(
        state.trusted
        and state.block_number == base.block_number + phase
        and state.valuation == base.valuation
        and proof.sha256 == order.intent.evidenceHash
        and proof.intended_version == 3,
        'WRONG_CHAIN_PHASE',
    )
    expected = base.request if phase == 0 else order.approved_request()
    recipient_cash = 1_000_300
    locked = base.balances['lockedShareUnits']
    if phase == 2:
        expected = dict(expected, status=3, approvedDigest=ZERO)
        ledger, amount = redeem(
            ledger, order.intent.shares, actual_cash_cents=base.balances['cashTokenCents']
        )
        require(amount == order.intent.cashCents, 'SETTLEMENT_QUOTE')
        recipient_cash += amount
        locked -= order.intent.shares
    require(state.request == expected, 'REQUEST_PHASE_MISMATCH')
    require(
        replace(
            state,
            block_number=base.block_number,
            block_hash=base.block_hash,
            block_time=base.block_time,
            request=base.request,
            balances=base.balances,
        )
        == base,
        'DEPLOYMENT_OR_ROLE_DRIFT',
    )
    require(
        balances
        == dict(
            cashBookCents=ledger.cash_cents,
            cashTokenCents=ledger.cash_cents,
            netAssetsCents=ledger.net_assets_cents,
            totalShareUnits=ledger.share_units,
            navE8=ledger.nav_e8(),
            lockedShareUnits=locked,
            escrow=locked,
            holderShareUnits=base.balances['holderShareUnits'],
            recipientCashCents=recipient_cash,
            overnight=ledger.overnight_cents,
            term=ledger.term_cents,
            accrued=ledger.interest_receivable_cents,
        ),
        'FINANCIAL_RECONCILIATION_FAILED',
    )


def verify_receipt(workflow, operation, order, data, tx_hash, parent_hash):
    receipt = workflow.call('eth_getTransactionReceipt', [tx_hash])
    require(
        receipt and receipt['status'] == '0x1' and receipt['transactionHash'] == tx_hash,
        'RECEIPT_MISSING_OR_REVERTED',
    )
    tx = workflow.call('eth_getTransactionByHash', [tx_hash])
    block = workflow.call('eth_getBlockByNumber', [receipt['blockNumber'], False])
    height = order.anchor.block_number + (1 if operation == 'approve' else 2)
    require(
        tx['blockNumber'] == block['number'] == receipt['blockNumber'] == hex(height)
        and tx['hash'] == tx_hash
        and tx['input'] == data
        and int(tx['value'], 16) == 0
        and tx['blockHash'] == block['hash'] == receipt['blockHash']
        and tx['from'] == receipt['from'] == order.anchor.roles['executor']
        and tx['to'] == receipt['to'] == order.intent.target
        and block['parentHash'] == parent_hash
        and block['transactions'] == [tx_hash]
        and order.observed <= int(block['timestamp'], 16) < order.intent.expiry,
        'UNEXPECTED_TRANSACTION',
    )
    for log in receipt['logs']:
        require(
            log['blockHash'] == block['hash']
            and log['transactionHash'] == tx_hash
            and log.get('removed', False) is False,
            'RECEIPT_LOG_ORIGIN',
        )
    verify_logs(operation, order, receipt['logs'])
    return receipt


def save_once(path, value):
    try:
        handle = path.open('x')
    except FileExistsError:
        raise WorkflowError('ATTEMPT_EXISTS_RECONCILE_FIRST') from None
    with handle as out:
        json.dump(value, out, indent=2)
        out.flush()
        os.fsync(out.fileno())


def execute(operation, order, workflow, book, audit, journal, submit):
    require(operation in ('approve', 'settle'), 'UNKNOWN_OPERATION')
    phase = 0 if operation == 'approve' else 1
    order.check_time(operation, order.anchor.block_time)
    proof = workflow.evidence()
    before = workflow.reader.read_request(5) if phase else workflow.verified_state()
    initial = financial(workflow.reader, before)
    verify_phase(order, before, initial, proof, phase)
    workflow._digest_at_48(order.intent, order.digest)
    human = check_approval(book, order, order.anchor, proof)
    row = audit.execute(
        'SELECT signature,block_number,block_hash FROM issued WHERE request_id=5 AND digest=?',
        (order.digest,),
    ).fetchone()
    require(
        row and row[1:] == (order.anchor.block_number, order.anchor.block_hash), 'GATE_RECORD_REQUIRED'
    )
    gate = bytes.fromhex(row[0][2:])
    require(formal_verify(order.intent, gate, before.roles['gateSigner']), 'GATE_SIGNATURE_INVALID')
    data = approve_data(order.intent, human, gate)
    if phase:
        prior = json.loads((journal / 'approve.receipt.json').read_bytes())
        verified = json.loads((journal / 'approve.verified.json').read_bytes())
        require(
            verified['digest'] == order.digest
            and verified['balances'] == initial
            and verified['transactionHash'] == prior['transactionHash'],
            'APPROVAL_NOT_VERIFIED',
        )
        receipt = verify_receipt(
            workflow, 'approve', order, data, prior['transactionHash'], order.anchor.block_hash
        )
        require(
            receipt == prior and receipt['blockHash'] == before.block_hash, 'APPROVAL_RECEIPT_CHANGED'
        )
        data = settle_data()
    else:
        require(before == order.anchor, 'ANCHOR_CHANGED')
    tx = dict(to=before.controller, data=data, gas=hex(800000), value='0x0')
    tx['from'] = before.roles['executor']
    require(workflow.call('eth_call', [tx, 'latest']) == '0x', 'SIMULATION_FAILED')
    require(
        workflow.call('txpool_content', []) == dict(pending={}, queued={})
        and workflow.call('eth_getBlockByNumber', ['latest', False])['hash'] == before.block_hash,
        'HEAD_OR_POOL_CHANGED',
    )
    order.check_time(operation, before.block_time)
    # Exclusive durable marker prevents automatic resubmission even on lost RPC responses.
    save_once(
        journal / (operation + '.attempt.json'),
        dict(digest=order.digest, block=before.block_hash, epoch=time.time(), balances=initial),
    )
    order.check_time(operation, before.block_time)
    tx_hash = submit(tx)
    save_once(journal / (operation + '.hash.json'), dict(transactionHash=tx_hash))
    receipt = verify_receipt(workflow, operation, order, data, tx_hash, before.block_hash)
    save_once(journal / (operation + '.receipt.json'), receipt)
    after = workflow.reader.read_request(5)
    final = financial(workflow.reader, after)
    require(after.block_hash == receipt['blockHash'], 'HEAD_CHANGED_AFTER_TRANSACTION')
    verify_phase(order, after, final, proof, phase + 1)
    result = dict(
        operation=operation,
        digest=order.digest,
        transactionHash=tx_hash,
        block=after.block_hash,
        request=after.request,
        balances=final,
    )
    save_once(journal / (operation + '.verified.json'), result)
    return result


def main():
    operation, order = load_order('execute')
    os.umask(0o077)
    journal = BOOKS / ('r5-' + order.digest)
    journal.mkdir(mode=0o700, exist_ok=True)
    with closing(ApprovalReader()) as book, closing(
        sqlite3.connect(ISSUANCE.as_uri() + '?mode=ro', uri=True)
    ) as audit:
        rpc = LocalHttpTransport('http://127.0.0.1:8545')
        result = execute(
            operation,
            order,
            Request5Review(),
            book,
            audit,
            journal,
            lambda tx: rpc.call('eth_sendTransaction', [tx]),
        )
        print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
