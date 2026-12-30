"""Request 5, v3, block 48 only. Read-only proposal and keyless preflight.
No change to the running API, v1 metadata, approval book or issuance service.
"""
import json
import time
from dataclasses import asdict, fields
from hashlib import sha256
from pathlib import Path
from eth_abi import encode
from agent_batch3 import reader_v3_reanchored as v3
from agent_batch3.post_request import _event_id, _reconcile
from agent_batch3.reviewed_request_v3 import _reviewed
from .chain_state import LocalHttpTransport
from .crypto_authorization import formal_digest, function_selector
from .eip712_offline import SettlementIntent, TYPES, typed_data
from .evidence import VerifiedEvidence
from .finance import Ledger
from .gate_service import IndependentGateService
from .local_workflow import LocalWorkflow, WorkflowError

ROOT = Path(__file__).resolve().parents[1]
STAGE = ROOT/'evidence/stage_04'
OWNER = ROOT/'evidence/stage_03/owner_approval_instance/deployment.json'
RUN = STAGE/'runs/44b0e99539b944f1a56bbb0ff8dd8c95'
TX = '0x55fe9d82091d5feb118001e420e623e2f92c3905568af5dc37120e7601a41f4c'
BLOCK = '0xf7f1039491301a3bafdd270c9e30e3b3551534aa4326a4f75123a95fa1c5439e'
DIGEST = '0x89df02b2aead83d7efcca504bc05be971470b47594363a88ea30e2ef4847fe34'


def require(ok, code):
    if not ok:
        raise WorkflowError(code)


def pinned():
    raw = (RUN/'output.raw').read_bytes()
    require(sha256(raw).hexdigest()=='0931dadcde75e14ca8359ad2c1727cb6273f8290a0918668e7f5026c59dab123','OUTPUT_PIN')
    obj = json.loads(raw)
    intent = SettlementIntent(**obj['intent'])
    require(obj['executionAuthorized'] is False and obj['decision']=='WAIT_FOR_HUMAN_REVIEW'
            and obj['blockHash']==BLOCK and obj['blockNumber']==48 and intent.requestId==5
            and '0x'+formal_digest(intent).hex()==obj['digest']==DIGEST, 'INTENT_PIN')
    return intent


def check_scope(i, epoch):
    require(epoch < i.expiry, 'REVIEW_EXPIRED')
    require(i == pinned() and '0x'+formal_digest(i).hex()==DIGEST,'INTENT_CHANGED')


def evidence_v3():
    # context authenticates the actual raw bytes of A, B and their observation,
    # checks the historical settlement once, then verifies the v3 unchanged carry.
    cfg, report, _ = v3.context()
    carried = report['v2']
    ledger = Ledger(**{field.name:carried[field.name] for field in fields(Ledger)})
    params = report['parameters']
    require(cfg['valuationVersion']==3 and params['evidenceHash']==pinned().evidenceHash
            and ledger.nav_e8()==carried['navE8'] and ledger.net_assets_cents==carried['netAssetsCents'],
            'V3_EVIDENCE')
    return VerifiedEvidence(v3.FILES['A'],params['evidenceHash'],params['pricingDateUTC'],
                            params['validUntil'],cfg['valuationVersion'],ledger)


class _ReaderTransport(LocalHttpTransport):
    def __init__(self):
        super().__init__('http://127.0.0.1:8545')
        self.calls = []

    def call(self, method, params):
        require(method in {'eth_chainId','eth_getBlockByNumber','eth_blockNumber','eth_call',
                           'eth_getCode','eth_getTransactionByHash','eth_getTransactionReceipt','txpool_content'},
                'READ_ONLY')
        result = super().call(method, params)
        self.calls.append(dict(method=method,params=params,result=result))
        return result

class Request5Review(LocalWorkflow):
    def __init__(self):
        require(sha256(OWNER.read_bytes()).hexdigest()=='1494ea9cd4287c57e3fa1f93ed0c71fa7ccb6780f46ddb7f537d56ca2e6d368e','DEPLOYMENT_PIN')
        super().__init__(OWNER)
        self.transport = self.reader.transport = _ReaderTransport()
        self.calls = self.transport.calls
        self.call = self.transport.call

    def head(self):
        block = self.call('eth_getBlockByNumber',['latest',False])
        require(block['number']=='0x30' and block['hash']==BLOCK and block['transactions']==[TX]
                and block['stateRoot']=='0x2ffcecff11857d1f9d6f6093261bcbaffe2a128f576a4b38b98a6dbe946f6f98',
                'HEAD_CHANGED')
        require(self.call('txpool_content',[])==dict(pending={},queued={}), 'POOL_CHANGED')
        return block

    def snapshot(self, request_id):
        require(type(request_id) is int and request_id==5,'REQUEST_SCOPE')
        i = pinned()
        check_scope(i, time.time())
        s = self.verified_state()
        check_scope(i,time.time())
        return s

    def verified_state(self):
        """Verify the original receipt and current ledger only. This grants no review lifetime."""
        i = pinned()
        ref = _reviewed()
        base = ref['base']
        head = self.head()
        parent = self.call('eth_getBlockByNumber',['0x2f',False])
        require(head['parentHash']==base['head'][1]==parent['hash'] and parent['stateRoot']==ref['stateRoot'],'PARENT')
        rid = _event_id(self.call('eth_getTransactionByHash',[TX]),self.call('eth_getTransactionReceipt',[TX]),
                        head,TX,base,ref['policy'])
        require(rid==5,'EVENT_ID')
        s = super().snapshot(rid)
        require(s.trusted and s.block_hash==BLOCK and s.block_number==48
                and s.block_time==int(head['timestamp'],16)<=time.time()
                and s.roles['humanApprover']==self.manifest['ownerHumanAddress'].lower(),'INSTANCE')
        book = {k:self.reader._call(s.controller,k+'()',['uint256'],'0x30')[0] for k in base['book']}
        shares = {k:self.reader._call(s.share,'balanceOf(address)',['uint256'],'0x30',a[2:].zfill(64))[0]
                  for k,a in [('A',s.roles['investorA']),('B',s.roles['investorB']),('escrow',s.controller)]}
        require(_reconcile(s,book,shares,base,ref['policy'],rid)==i.cashCents
                and self.reader._call(s.controller,'CONFIG_VERSION()',['uint256'],'0x30')[0]==i.configVersion,
                'BOOK_OR_CONFIG')
        require(self.head()==head,'HEAD_CHANGED')
        self.verified_book, self.verified_shares = book, shares
        return s

    def evidence(self):
        return evidence_v3()

    def proposal(self, request_id):
        review = super().proposal(request_id)
        i = pinned()
        require(review['intent']==asdict(i) and review['typedData']==typed_data(i)
                and review['digest']==DIGEST and review['liquidity']=='SUFFICIENT','PROPOSAL_DRIFT')
        check_scope(i,time.time())
        return review

    def contract_digest(self):
        return self._digest_at_48(pinned(), DIGEST)

    def _digest_at_48(self, i, expected):
        typ = '('+','.join(t for _,t in TYPES)+')'
        data = '0x'+function_selector('hashSettlementIntent('+typ+')')+encode(
            [typ],[tuple(bytes.fromhex(getattr(i,n)[2:]) if t=='bytes32' else getattr(i,n) for n,t in TYPES)]).hex()
        result = self.call('eth_call',[dict(to=i.target,data=data),'0x30'])
        require(result==expected,'CONTRACT_DIGEST')
        return result


def preflight():
    # The two readers independently load their inputs. No signing object is constructed.
    page, gate = Request5Review(), Request5Review()
    before = page.head()
    proposal = page.proposal(5)
    onchain = page.contract_digest()
    i = pinned()
    s, e = gate.snapshot(5), gate.evidence()
    check_scope(i,time.time())
    decision = IndependentGateService(expected_controller=s.controller,owner_local_mode=True).preflight(
        snapshot=s,evidence=e,intent=i,approval=None,human_signature=None)
    require(not decision.may_sign and not decision.signature_issued,'UNEXPECTED_PERMISSION')
    require(gate.head()==before==page.head(),'HEAD_CHANGED')
    check_scope(i,time.time())
    return dict(mode='READ_ONLY_NO_SIGNER',review=proposal,controllerDigest=onchain,
                snapshot=asdict(s),evidence=asdict(e),gate=asdict(decision),checkedEpoch=time.time(),
                executionAuthorized=False,approvalSupplied=False,pageRPC=page.calls,gateRPC=gate.calls)


if __name__=='__main__':
    import sys
    if len(sys.argv)!=1:
        sys.exit('No parameters permitted')
    try:
        print(json.dumps(preflight(),indent=2))
    except Exception as exc:
        print(json.dumps(dict(status='STOP',reason=str(exc),executionAuthorized=False)))
        sys.exit(1)
