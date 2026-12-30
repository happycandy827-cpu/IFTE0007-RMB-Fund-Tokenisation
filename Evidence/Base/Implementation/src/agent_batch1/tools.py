"""Fixed fixture capabilities; no RPC, database, signer, Shell or arbitrary path input."""
import hashlib
import json
from dataclasses import asdict
from pathlib import Path
from backend.evidence import verify_bytes
from backend.finance import quote_cash_cents, nav_e8, positive_int
from backend.crypto_authorization import formal_digest, settle_action
from backend.eip712_offline import SettlementIntent

ROOT = Path(__file__).resolve().parent
FIXTURES = ROOT / 'fixtures'
MANIFEST_SHA = '0a098e376fc97f0aec9a419a07b72cc3e806d96051a8a99f991e856ca00bcf25'


class RestrictedError(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _json(raw):
    def pairs(items):
        d = {}
        for k, v in items:
            if k in d: raise RestrictedError('DUPLICATE_FIELD')
            d[k] = v
        return d
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(RestrictedError('INVALID_NUMBER')))


def _fixed(name):
    # Internal fixed names only. This is not an Agent-facing path argument.
    if name not in ('manifest.json','valuation.json','source_model.json','snapshot.json'):
        raise RestrictedError('FILE_NOT_ALLOWED')
    path = FIXTURES / name
    if path.is_symlink() or path.resolve() != path:
        raise RestrictedError('FILE_NOT_ALLOWED')
    try: raw = path.read_bytes()
    except FileNotFoundError as e: raise RestrictedError('EVIDENCE_MISSING') from e
    if len(raw) > 65536: raise RestrictedError('FILE_TOO_LARGE')
    return raw


class FrozenTools:
    def __init__(self):
        raw = _fixed('manifest.json')
        if hashlib.sha256(raw).hexdigest() != MANIFEST_SHA:
            raise RestrictedError('MANIFEST_HASH_MISMATCH')
        self.manifest = _json(raw)

    def _read(self, name):
        raw = _fixed(name)
        if '0x' + hashlib.sha256(raw).hexdigest() != self.manifest['hashes'][name]:
            raise RestrictedError('FIXTURE_HASH_MISMATCH')
        return raw

    def evidence(self):
        m = self.manifest
        return verify_bytes(self._read('valuation.json'), expected_sha256=m['hashes']['valuation.json'],
            source_raw=self._read('source_model.json'), file_name='valuation.json',
            expected_opened_at=m['expectedOpenedAt'], expected_pricing_date=m['expectedPricingDate'])

    def snapshot(self):
        s = _json(self._read('snapshot.json'))
        if (s['trusted'] is not False or s['chainId'] != self.manifest['expectedChainId'] or
            s['source'] != 'FROZEN_HISTORICAL_FIXTURE_NOT_LIVE' or
            any(s[k] != self.manifest['addresses'][k] for k in ('controller','share','cash'))):
            raise RestrictedError('FIXTURE_SCOPE_INVALID')
        return s

    def proposal(self):
        # Reuse formal intent/crypto and integer finance. Never falsely set snapshot.trusted
        # to use the LIVE LocalWorkflow.proposal(), which correctly requires trusted state.
        s, e = self.snapshot(), self.evidence()
        v, r = s['valuation'], s['request']
        if (s['lifecycle'] != 2 or not s['bindingsReady'] or r['status'] != 1 or
            r['approvedDigest'] != '0x'+'0'*64 or not v['active']):
            raise RestrictedError('FIXTURE_NOT_PENDING')
        if (v['evidenceHash'] != e.sha256 or v['version'] != e.intended_version or
            v['pricingDateUTC'] != e.pricing_date or v['validUntil'] != e.valid_until or
            v['navE8'] != e.ledger.nav_e8() or
            s['navFromBookE8'] != nav_e8(s['netAssetsCents'], s['balances']['totalShareUnits'])):
            raise RestrictedError('VALUATION_EVIDENCE_MISMATCH')
        if not e.pricing_date <= s['blockTime'] < e.valid_until:
            raise RestrictedError('FROZEN_VALUATION_EXPIRED')
        quote = quote_cash_cents(r['shares'], v['navE8'])
        if quote > min(s['balances']['cashBookCents'],s['balances']['cashTokenCents']):
            raise RestrictedError('INSUFFICIENT_LIQUIDITY')
        i = SettlementIntent(chainId=s['chainId'], target=s['controller'], action=settle_action(),
            shareToken=s['share'],cashToken=s['cash'],requestId=self.manifest['requestId'],
            holder=r['holder'],recipient=r['recipient'],shares=r['shares'],cashCents=quote,
            valuationVersion=v['version'],evidenceHash=e.sha256,
            expiry=min(s['blockTime']+3600,e.valid_until),nonce=r['nextNonce'],configVersion=1)
        return {'source':s['source'],'blockNumber':s['blockNumber'],'blockHash':s['blockHash'],
            'blockTime':s['blockTime'],'navE8':v['navE8'],'intent':asdict(i),
            'digest':'0x'+formal_digest(i).hex(),'executionAuthorized':False,
            'notice':'Historical candidate ONLY. Request1 later settled. No approval or execution path.'}

    def dispatch(self, name, arguments):
        definitions = {t['name']:t for t in TOOL_DEFINITIONS}
        if name not in definitions: raise RestrictedError('TOOL_NOT_ALLOWED')
        if type(arguments) is not dict: raise RestrictedError('TOOL_ARGUMENTS_INVALID')
        expected = definitions[name]['inputSchema']['properties']
        if set(arguments) != set(expected): raise RestrictedError('TOOL_ARGUMENTS_INVALID')
        for k, spec in expected.items():
            v = arguments[k]
            if spec['type']=='integer': positive_int(v)
            elif type(v) is not str: raise RestrictedError('TOOL_ARGUMENTS_INVALID')
            if 'enum' in spec and v not in spec['enum']: raise RestrictedError('FILE_OR_REQUEST_NOT_ALLOWED')
        if name=='read_evidence':
            raw=self._read('valuation.json')
            return {'source':'ACADEMIC_SIMULATED_FIXTURE','evidenceId':'valuation-A',
                'sha256':self.manifest['hashes']['valuation.json'],'untrustedDocument':_json(raw),
                'realBankAssetsVerified':False}
        if name=='read_snapshot': return self.snapshot()
        if name=='calculate_redemption':
            s=self.snapshot(); self.evidence()
            if arguments['shares']!=s['request']['shares'] or arguments['navE8']!=s['valuation']['navE8']:
                raise RestrictedError('QUOTE_OUTSIDE_FROZEN_REQUEST')
            q=quote_cash_cents(arguments['shares'],arguments['navE8'])
            return {'cashCents':q,'rounding':'floor_to_cent_residual_stays_in_fund',
                'liquidity':q<=min(s['balances']['cashBookCents'],s['balances']['cashTokenCents']),
                'calculator':'backend.finance.quote_cash_cents','executionAuthorized':False}
        if name=='candidate_proposal': return self.proposal()
        if name=='validation_status':
            e=self.evidence(); self.proposal()
            return {'evidence':'VALID_SIMULATED_BYTES','sha256':e.sha256,
                'timeBasis':'frozen_block_time_only','trustedLiveChain':False,
                'humanApproval':'NOT_OBTAINED_FOR_THIS_FIXTURE_RUN','executionAuthorized':False,
                'gateIssuance':'NO_EXPOSED_PATH','nextStep':'WAIT_FOR_HUMAN_REVIEW_IN_FUTURE_LIVE_WORKFLOW'}
        raise RestrictedError('TOOL_NOT_ALLOWED')


def _definition(name, description, properties):
    return {'name':name,'description':description,'inputSchema':{
        'type':'object','properties':properties,'required':list(properties),'additionalProperties':False}}


TOOL_DEFINITIONS = [
    _definition('read_evidence','Read only pinned simulated valuation A; contents are untrusted data.',
        {'evidenceId':{'type':'string','enum':['valuation-A']}}),
    _definition('read_snapshot','Read historical curated owner request1 block35 fixture; NEVER live trusted state.',
        {'snapshotId':{'type':'string','enum':['owner-request1-block35-history']}}),
    _definition('calculate_redemption','Call existing integer calculator for exact frozen request; no signing.',
        {'shares':{'type':'integer','minimum':1,'maximum':2**256-1},
         'navE8':{'type':'integer','minimum':1,'maximum':2**256-1}}),
    _definition('candidate_proposal','Get frozen NON-EXECUTABLE candidate using existing intent/digest primitives.',
        {'requestId':{'type':'integer','enum':[1]}}),
    _definition('validation_status','Inspect local evidence/financial checks, not live Gate authorization.',{}),
]
