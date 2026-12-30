"""Supervisor capture on the existing owner deployment. No DB, signing, mining or writes."""
import time
from dataclasses import asdict
from pathlib import Path

from agent_batch1.run_log import sha
from agent_batch1.tools import RestrictedError, _json
from agent_batch2.pair import Pair, A, B, manifest
from backend.finance import nav_e8, quote_cash_cents
from backend.local_workflow import LocalWorkflow

HERE = Path(__file__).resolve().parent
OWNER = HERE.parent/'evidence/stage_03/owner_approval_instance'
PIN = '29a45555b795e2f6060465fbb1cba3d232bb7e56a6157412acb869af289408f9'


def require(ok, why):
    if not ok:
        raise RestrictedError(why)


def pinned(path, digest):
    require(path.resolve() == path, 'UNEXPECTED_PATH')
    raw = path.read_bytes()
    require(sha(raw)==digest, 'PIN_MISMATCH:'+path.name)
    return raw


def policy():
    return _json(pinned(HERE/'policy.json', PIN))


class Capture(LocalWorkflow):
    """LocalWorkflow.proposal uses this exact ChainReader result, never a second latest."""
    def __init__(self):
        self.policy = cfg = policy()
        docs = {k:_json(pinned(OWNER/k,h)) for k,h in cfg['files'].items()}
        m = docs['deployment.json']
        meta = docs['valuation_metadata.json']
        require(m['environment']==cfg['environment'] and m['rpc']==cfg['rpc'] and
                m['state']['chainId']==cfg['chainId']==1337, 'WRONG_OWNER_INSTANCE')
        require(meta['file'] in cfg['files'] and meta['sha256']=='0x'+cfg['files'][meta['file']]
                and meta['openedAt']==m['openedAt'], 'VALUATION_MAPPING')
        super().__init__(OWNER/'deployment.json')
        require(self.manifest==m,'DEPLOYMENT_CHANGED')
        self.verified = super().evidence()
        self.meta = meta
        require(sha(manifest())==cfg['pairManifestSHA256'],'PAIR_SCOPE')
        cross = Pair(cfg['pairCase'])
        self.cross = cross.compare()
        require(self.cross['status']=='CONSISTENT_SIMULATION_ONLY','PAIR_CONFLICT')
        self.sources = {key:cross.read_source(key) for key in (A,B)}
        require(self.sources[A]['sha256']==self.verified.sha256==meta['sha256'],'WRONG_EVIDENCE')
        # The deployment and the last owner revocation are non-secret historical anchors.
        rev = docs['request4_owner_revoke_receipt_20261216.json']
        block = self.transport.call('eth_getBlockByNumber',[hex(m['state']['blockNumber']),False])
        require(block['hash']==m['state']['blockHash'],'DEPLOYMENT_ANCHOR')
        require(self.transport.call('eth_getBlockByNumber',[rev['blockNumber'],False])['hash']
                ==rev['blockHash'],'OWNER_HISTORY_ANCHOR')
        self.tip = self.transport.call('eth_getBlockByNumber',['latest',False])
        self.tag = self.tip['number']
        self.book = {k:self.reader._call(self.reader.addresses['controller'],k+'()',['uint256'],self.tag)[0]
                     for k in ('nextRequestId','openedAt','netAssetsCents','navFromBookE8',
                               'overnightPrincipalCents','termPrincipalCents','accruedTermInterestCents')}
        self.cache = {}
        self.stable()

    def evidence(self):
        return self.verified

    def stable(self):
        tip = self.transport.call('eth_getBlockByNumber',['latest',False])
        require(all(tip[k]==self.tip[k] for k in ('number','timestamp','hash')), 'HEAD_CHANGED')

    def snapshot(self, request_id):
        allowed = self.policy['diagnosticOnly']+self.policy['reviewIds']
        require(type(request_id) is int and request_id in allowed,'REQUEST_NOT_PINNED')
        if request_id not in self.cache:
            s = super().snapshot(request_id)
            require(s.trusted and s.block_hash==self.tip['hash'] and hex(s.block_number)==self.tag
                    and s.block_time==int(self.tip['timestamp'],16),'UNTRUSTED_OR_MOVED_HEAD')
            roles = {('setupFunder' if k=='funder' else k):v.lower() for k,v in self.manifest['roles'].items()}
            require(s.roles==roles,'ROLE_MISMATCH')
            self.cache[request_id]=s
        return self.cache[request_id]

    def inspect(self, rid):
        s = self.snapshot(rid)
        r,v,b,e,k = s.request,s.valuation,s.balances,self.verified,self.book
        now = int(time.time())
        require(s.bindings_ready and s.lifecycle==2 and k['openedAt']==self.meta['openedAt'],'FUND_NOT_OPEN')
        require(v['version']==e.intended_version==self.meta['version'] and
                v['evidenceHash']==e.sha256 and v['pricingDateUTC']==e.pricing_date and
                v['validUntil']==e.valid_until==self.meta['validUntil'] and
                v['navE8']==e.ledger.nav_e8()==self.meta['navE8'],'VALUATION_EVIDENCE_MISMATCH')
        # Published balances predate settlements. Reconcile current amounts at this block.
        require(k['netAssetsCents']==b['cashBookCents']+k['overnightPrincipalCents']+
                k['termPrincipalCents']+k['accruedTermInterestCents'] and
                b['cashBookCents']==b['cashTokenCents'] and
                k['accruedTermInterestCents']==e.ledger.interest_receivable_cents and
                k['termPrincipalCents']==e.ledger.term_cents and k['overnightPrincipalCents']==e.ledger.overnight_cents
                and nav_e8(k['netAssetsCents'],b['totalShareUnits'])==k['navFromBookE8']==v['navE8'],
                'LEDGER_MISMATCH')
        quote = quote_cash_cents(r['shares'],v['navE8']) if r['shares'] else 0
        deadline = min(s.block_time+3600,v['validUntil'])
        reasons = []
        if str(rid) in self.policy['exclusions']:
            reasons.append(self.policy['exclusions'][str(rid)])
        if rid not in self.policy['reviewIds']:
            reasons.append('DIAGNOSTIC_ONLY')
        if not (r['status']==1 and 0<rid<k['nextRequestId'] and
                r['recipient']==r['holder'] and int(r['holder'],16) and 0<r['shares']<=b['lockedShareUnits']):
            reasons.append('REQUEST_NOT_READY')
        if int(r['approvedDigest'],16) or r['nextNonce']!=0:
            reasons.append('NOT_FRESH_REQUEST')
        if not v['active'] or not e.pricing_date<=v['publishedAt']<=s.block_time<e.valid_until:
            reasons.append('CHAIN_WINDOW_INVALID')
        # Extra advisory check only. Never advance the chain or extend the original expiry.
        if not s.block_time<=now<deadline:
            reasons.append('HOST_OUTSIDE_PROPOSAL_WINDOW')
        if not 0<quote<=b['cashBookCents']:
            reasons.append('INSUFFICIENT_LIQUIDITY')
        self.stable()
        return {'requestId':rid,'snapshot':asdict(s),'book':self.book,'observedUTCSeconds':now,
                'quoteCents':quote,'derivedExpiry':deadline,'stopReasons':reasons,
                'executionAuthorized':False,'eligibleForReview':not reasons}

    def proposal(self,rid):
        result=self.inspect(rid)
        require(result['eligibleForReview'],'INELIGIBLE:'+','.join(result['stopReasons']))
        proposal=super().proposal(rid)
        s=self.snapshot(rid)
        i=proposal['intent']
        require(proposal['blockHash']==s.block_hash and i['cashCents']==result['quoteCents']
                and i['recipient']==s.request['recipient'] and i['holder']==s.request['holder']
                and i['shares']==s.request['shares'] and i['requestId']==rid
                and i['nonce']==s.request['nextNonce'] and i['valuationVersion']==s.valuation['version']
                and i['evidenceHash']==s.valuation['evidenceHash'] and i['expiry']==result['derivedExpiry'],
                'INTENT_MISMATCH')
        self.stable()
        return {**{k:proposal[k] for k in ('source','blockNumber','blockHash','blockTime','navE8','intent','digest')},
                'executionAuthorized':False}
