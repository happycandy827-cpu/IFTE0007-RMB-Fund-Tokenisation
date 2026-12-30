"""Pinned local-chain proposal and signature validation; never loads a Gate key."""
import json
import sqlite3
from dataclasses import asdict
from pathlib import Path

from . import config
from .approvals_offline import ApprovalResult, ApprovalStatus
from .chain_state import ChainReader, ChainStateError, LocalHttpTransport
from .crypto_authorization import formal_digest, formal_verify, settle_action, function_selector, _library
from .eip712_offline import SettlementIntent, typed_data
from .evidence import verify_bytes
from .finance import quote_cash_cents
from .review_decision import rejection_typed_data, verified_rejection_signer


class WorkflowError(ValueError):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


class LocalWorkflow:
    """Only for the independently deployed Ganache test chain, not the Remix VM."""
    def __init__(self, manifest_path: Path):
        self.folder = manifest_path.parent
        m = json.loads(manifest_path.read_text())
        if m['environment'] not in ('INDEPENDENT_GANACHE_STAGE03','INDEPENDENT_GANACHE_STAGE03_OWNER_INSTANCE') or m['rpc'] != 'http://127.0.0.1:8545':
            raise WorkflowError('WRONG_LOCAL_ENVIRONMENT')
        self.manifest = m
        self.transport = LocalHttpTransport(m['rpc'])
        a = m['addresses']
        self.reader = ChainReader(self.transport, expected_chain_id=1337, expected_controller=a['controller'],
            expected_share=a['share'], expected_cash=a['cash'],
            pinned_code_sha256={k:v.removeprefix('0x') for k,v in m['codeSha256'].items()},
            live_provenance_verified=True)

    def snapshot(self, request_id: int):
        return self.reader.read_request(request_id)

    def evidence(self):
        meta = json.loads((self.folder / 'valuation_metadata.json').read_text())
        if meta['source'] not in ('ACADEMIC_SIMULATED_GANACHE_ONLY','ACADEMIC_SIMULATED_OWNER_INSTANCE_ONLY'):
            raise WorkflowError('WRONG_EVIDENCE_SOURCE')
        path = self.folder / meta['file']
        return verify_bytes(path.read_bytes(), expected_sha256=meta['sha256'],
            source_raw=config.FINANCIAL_MODEL.read_bytes(), file_name=meta['file'],
            expected_opened_at=meta['openedAt'], expected_pricing_date=meta['pricingDateUTC'])

    def proposal(self, request_id: int):
        s, e = self.snapshot(request_id), self.evidence()
        v, r = s.valuation, s.request
        if (not s.trusted or s.lifecycle != 2 or not s.bindings_ready or not v['active'] or
            r['status'] != 1 or r['holder'] == '0x' + '00' * 20):
            raise WorkflowError('REQUEST_OR_CHAIN_NOT_READY')
        if (v['evidenceHash'] != e.sha256 or v['version'] != e.intended_version or
            v['pricingDateUTC'] != e.pricing_date or v['validUntil'] != e.valid_until or
            v['navE8'] != e.ledger.nav_e8()):
            raise WorkflowError('VALUATION_EVIDENCE_MISMATCH')
        if s.block_time < e.pricing_date or s.block_time >= e.valid_until:
            raise WorkflowError('VALUATION_EXPIRED')
        expiry = min(s.block_time + 3600, e.valid_until)
        if expiry <= s.block_time:
            raise WorkflowError('APPROVAL_EXPIRED')
        quote = quote_cash_cents(r['shares'], v['navE8'])
        intent = SettlementIntent(chainId=s.chain_id, target=s.controller, action=settle_action(),
            shareToken=s.share, cashToken=s.cash, requestId=request_id, holder=r['holder'],
            recipient=r['recipient'], shares=r['shares'], cashCents=quote,
            valuationVersion=v['version'], evidenceHash=e.sha256, expiry=expiry,
            nonce=r['nextNonce'], configVersion=1)
        digest = '0x' + formal_digest(intent).hex()
        return {'environment': self.manifest['environment'], 'source': s.source,
                'blockNumber': s.block_number, 'blockHash': s.block_hash, 'blockTime': s.block_time,
                'navE8': v['navE8'], 'cashBookCents': s.balances['cashBookCents'],
                'cashTokenCents': s.balances['cashTokenCents'],
                'liquidity': 'SUFFICIENT' if quote <= min(s.balances['cashBookCents'],s.balances['cashTokenCents']) else 'INSUFFICIENT_LIQUIDITY',
                'evidenceFile': e.file_name, 'intent': asdict(intent),
                'typedData': typed_data(intent), 'digest': digest,
                'humanRole': s.roles['humanApprover'], 'testOnly': True}


class LocalApprovalBook:
    """Exact digest/nonce records; a signature alone never becomes a production approval."""
    def __init__(self, path: Path):
        self.db = sqlite3.connect(path)
        self.db.execute('''CREATE TABLE IF NOT EXISTS approvals (
            digest TEXT PRIMARY KEY, request_id INTEGER NOT NULL, nonce INTEGER NOT NULL,
            intent_json TEXT NOT NULL, status TEXT NOT NULL, signer TEXT,
            signature TEXT, reason TEXT, origin TEXT NOT NULL DEFAULT 'LOCAL_TEST_SIGNATURE',
            created_at_block INTEGER)''')
        columns={row[1] for row in self.db.execute('PRAGMA table_info(approvals)')}
        if 'origin' not in columns:
            self.db.execute("ALTER TABLE approvals ADD COLUMN origin TEXT NOT NULL DEFAULT 'LOCAL_TEST_SIGNATURE'")
        if 'created_at_block' not in columns:
            self.db.execute('ALTER TABLE approvals ADD COLUMN created_at_block INTEGER')
        self.db.execute("CREATE UNIQUE INDEX IF NOT EXISTS one_active_approval_per_nonce ON approvals(request_id,nonce) WHERE status IN ('Pending','Approved')")
        self.db.execute('''CREATE TABLE IF NOT EXISTS review_decisions (
            digest TEXT PRIMARY KEY, action TEXT NOT NULL, signature TEXT NOT NULL,
            signer TEXT NOT NULL, observed_block INTEGER NOT NULL)''')
        self.db.commit()

    def create(self, proposal: dict, workflow: LocalWorkflow | None = None):
        intent = SettlementIntent(**proposal['intent'])
        if proposal['digest'] != '0x' + formal_digest(intent).hex():
            raise WorkflowError('DIGEST_MISMATCH')
        active=self.db.execute("SELECT digest FROM approvals WHERE request_id=? AND nonce=? AND status IN ('Pending','Approved')",
                               (intent.requestId,intent.nonce)).fetchall()
        if workflow is not None:
            for old_digest, in active:
                self.refresh(old_digest,workflow)
        try:
            with self.db:
                self.db.execute('INSERT INTO approvals(digest,request_id,nonce,intent_json,status,created_at_block) VALUES(?,?,?,?,?,?)',
                    (proposal['digest'], intent.requestId, intent.nonce, json.dumps(asdict(intent), sort_keys=True),
                     'Pending',proposal.get('blockNumber')))
        except sqlite3.IntegrityError as exc:
            raise WorkflowError('REQUEST_NONCE_ALREADY_PREPARED') from exc
        return 'Pending'

    def _row(self, digest):
        row = self.db.execute('SELECT intent_json,status,signer,signature FROM approvals WHERE digest=?',(digest,)).fetchone()
        if row is None: raise WorkflowError('UNKNOWN_APPROVAL')
        return row

    def reject(self, digest, reason='HUMAN_REJECTED'):
        raise PermissionError('SIGNED_REJECTION_REQUIRED')

    def reject_signed(self, digest: str, expiry: int, signature_hex: str, workflow: LocalWorkflow):
        raw,status,_,_=self._row(digest)
        if status!='Pending': raise WorkflowError('APPROVAL_NOT_PENDING')
        intent=SettlementIntent(**json.loads(raw))
        s=workflow.snapshot(intent.requestId)
        if not s.trusted or s.chain_id!=intent.chainId or s.controller!=intent.target.lower():
            raise WorkflowError('CHAIN_STATE_UNTRUSTED')
        if s.request['status']!=1 or s.request['nextNonce']!=intent.nonce:
            raise WorkflowError('REQUEST_NOT_PENDING')
        if s.block_time>=intent.expiry or s.valuation['version']!=intent.valuationVersion or s.valuation['evidenceHash']!=intent.evidenceHash:
            raise WorkflowError('APPROVAL_STALE')
        if type(expiry) is not int or not s.block_time<expiry<=intent.expiry:
            raise WorkflowError('REJECTION_EXPIRED')
        data=rejection_typed_data(chain_id=intent.chainId,controller=intent.target,digest=digest,
                                  request_id=intent.requestId,nonce=intent.nonce,expiry=expiry)
        try: signer=verified_rejection_signer(data,signature_hex)
        except ValueError as exc: raise WorkflowError('INVALID_REJECTION_SIGNATURE') from exc
        if signer!=s.roles['humanApprover']:
            raise WorkflowError('WRONG_HUMAN_SIGNER')
        with self.db:
            self.db.execute('INSERT INTO review_decisions VALUES (?,?,?,?,?)',
                            (digest,'REJECT',signature_hex,signer,s.block_number))
            cur=self.db.execute("UPDATE approvals SET status='Rejected',reason='SIGNED_HUMAN_REJECTION' WHERE digest=? AND status='Pending'",(digest,))
            if cur.rowcount!=1: raise WorkflowError('APPROVAL_NOT_PENDING')
        return self.result(digest)

    def confirm_onchain_revoke(self, digest: str, tx_hash: str, workflow: LocalWorkflow):
        """A human-role on-chain revoke receipt is required; a UI toggle is insufficient."""
        raw,status,_,_=self._row(digest)
        if status!='Approved': raise WorkflowError('APPROVAL_NOT_APPROVED')
        intent=SettlementIntent(**json.loads(raw))
        s=workflow.snapshot(intent.requestId)
        if not s.trusted or s.request['status']!=1 or int(s.request['approvedDigest'],16)!=0 or s.request['nextNonce']<intent.nonce+2:
            raise WorkflowError('ONCHAIN_REVOKE_NOT_CONFIRMED')
        if not isinstance(tx_hash,str) or len(tx_hash)!=66 or not tx_hash.startswith('0x'):
            raise WorkflowError('INVALID_TX_HASH')
        receipt=workflow.transport.call('eth_getTransactionReceipt',[tx_hash])
        tx=workflow.transport.call('eth_getTransactionByHash',[tx_hash])
        _,_,keccak,_=_library()
        topic='0x'+keccak(text='ApprovalRevoked(uint256)').hex()
        if (not isinstance(receipt,dict) or not isinstance(tx,dict) or receipt.get('status')!='0x1' or
            tx.get('from','').lower()!=s.roles['humanApprover'] or tx.get('to','').lower()!=s.controller or
            tx.get('input','').lower()!='0x'+function_selector('revoke(uint256)')+format(intent.requestId,'064x') or
            int(receipt.get('blockNumber','0x0'),16)>s.block_number or
            not any(log.get('address','').lower()==s.controller and len(log.get('topics',[]))>=2 and
                    log['topics'][0].lower()==topic and int(log['topics'][1],16)==intent.requestId
                    for log in receipt.get('logs',[]))):
            raise WorkflowError('ONCHAIN_REVOKE_NOT_CONFIRMED')
        with self.db:
            self.db.execute('INSERT INTO review_decisions VALUES (?,?,?,?,?)',
                            (digest,'ONCHAIN_REVOKE',tx_hash,s.roles['humanApprover'],s.block_number))
            cur=self.db.execute("UPDATE approvals SET status='Revoked',reason='HUMAN_ONCHAIN_REVOKE' WHERE digest=? AND status='Approved'",(digest,))
            if cur.rowcount!=1: raise WorkflowError('APPROVAL_NOT_APPROVED')
        return self.result(digest)

    def accept_signature(self, digest, signature_hex, workflow: LocalWorkflow):
        raw,status,_,_ = self._row(digest)
        if status != 'Pending': raise WorkflowError('APPROVAL_NOT_PENDING')
        intent=SettlementIntent(**json.loads(raw))
        if not isinstance(signature_hex,str) or not signature_hex.startswith('0x'):
            raise WorkflowError('INVALID_SIGNATURE')
        try: signature=bytes.fromhex(signature_hex[2:])
        except ValueError as exc: raise WorkflowError('INVALID_SIGNATURE') from exc
        proposal=workflow.proposal(intent.requestId)
        current_intent = {**proposal['intent'], 'expiry': intent.expiry}
        if current_intent != asdict(intent):
            raise WorkflowError('STALE_OR_SCOPE_CHANGED')
        if intent.expiry <= proposal['blockTime'] or intent.expiry > workflow.evidence().valid_until:
            raise WorkflowError('APPROVAL_EXPIRED')
        if proposal['liquidity'] != 'SUFFICIENT': raise WorkflowError('INSUFFICIENT_LIQUIDITY')
        if not formal_verify(intent,signature,proposal['humanRole']):
            raise WorkflowError('WRONG_HUMAN_SIGNER')
        owner=workflow.manifest.get('ownerHumanAddress','').lower()
        source='OWNER_WALLET_SIGNATURE_LOCAL' if owner and owner==proposal['humanRole'] else 'LOCAL_TEST_SIGNATURE'
        with self.db:
            cur=self.db.execute("UPDATE approvals SET status='Approved',signer=?,signature=?,origin=? WHERE digest=? AND status='Pending'",
                (proposal['humanRole'],signature_hex,source,digest))
            if cur.rowcount != 1: raise WorkflowError('APPROVAL_NOT_PENDING')
        return ApprovalResult(ApprovalStatus.APPROVED,'LOCAL_TEST_APPROVED',digest,
                              proposal['humanRole'],source=source,execution_authorized=True)

    def result(self, digest):
        _,status,signer,_=self._row(digest)
        source=self.db.execute('SELECT origin FROM approvals WHERE digest=?',(digest,)).fetchone()[0]
        return ApprovalResult(ApprovalStatus(status), status.upper(), digest, signer,
            source=source, execution_authorized=status=='Approved')

    def refresh(self, digest, workflow: LocalWorkflow):
        raw,status,_,_=self._row(digest)
        if status in ('Rejected','Used','Stale','Expired','Revoked'):
            return self.result(digest)
        intent=SettlementIntent(**json.loads(raw))
        snapshot=workflow.snapshot(intent.requestId)
        if snapshot.request['status']==3:
            next_status='Used'
        elif snapshot.request['status']!=1 or snapshot.valuation['version']!=intent.valuationVersion or snapshot.valuation['evidenceHash']!=intent.evidenceHash:
            next_status='Stale'
        elif snapshot.block_time>=intent.expiry or snapshot.block_time>=snapshot.valuation['validUntil']:
            next_status='Expired'
        elif snapshot.request['approvedDigest'].lower() == digest.lower():
            next_status='Approved'
        elif snapshot.request['nextNonce']!=intent.nonce:
            next_status='Stale'
        else:
            next_status=status
        if next_status!=status:
            with self.db:
                self.db.execute('UPDATE approvals SET status=?,reason=? WHERE digest=?',
                    (next_status,'ACTUAL_CHAIN_STATE',digest))
        return self.result(digest)

    def signature(self,digest):
        _,status,_,sig=self._row(digest)
        return bytes.fromhex(sig[2:]) if status=='Approved' and sig else None

    def close(self): self.db.close()
