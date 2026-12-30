"""Versioned dual-source academic fixtures. All reference values are supervisor inputs."""
from pathlib import Path

from agent_batch1.tools import FrozenTools, RestrictedError, MANIFEST_SHA, _json
from agent_batch1.run_log import sha
from backend.evidence import verify_bytes
from backend.finance import positive_int

BASE = Path(__file__).resolve().parent / 'fixtures/v1'
PIN = '4c5c95b127ba23f31a5aa48e92eb690de33bc48fbb2bd67c1c1b30506e0e08ed'
A, B = 'valuation-A', 'deposit-B'


def read_pinned(name, expected, source):
    p = BASE/name
    if p.parent != BASE or p.resolve() != p:
        raise RestrictedError('FILE_NOT_ALLOWED')
    try:
        raw = p.read_bytes()
    except FileNotFoundError as exc:
        raise RestrictedError(source+'_MISSING') from exc
    if len(raw) > 65536 or sha(raw) != expected:
        raise RestrictedError(source+'_HASH_MISMATCH')
    return raw


def manifest():
    return read_pinned('manifest.json', PIN, 'PAIR_MANIFEST')


class Pair(FrozenTools):
    """No authority to approve. A is also checked against the original frozen valuation."""

    def __init__(self, scenario):
        super().__init__()
        self.config = _json(manifest())
        if scenario not in self.config['scenarios']:
            raise RestrictedError('SCENARIO_NOT_ALLOWED')
        self.b = self.config['scenarios'][scenario]
        if (self.config['fixtureManifestSHA256'] != MANIFEST_SHA or
                self.config['pricingDateEpoch'] != self.manifest['expectedPricingDate'] or
                '0x'+self.config['A']['sha256'] != self.manifest['hashes']['valuation.json']):
            raise RestrictedError('PARENT_SCOPE_MISMATCH')

    def read_source(self, source):
        if source == A:
            raw = read_pinned('A.json', self.config['A']['sha256'], 'A')
            verify_bytes(raw, expected_sha256='0x'+self.config['A']['sha256'],
                         source_raw=self._read('source_model.json'), file_name='A.json',
                         expected_opened_at=self.manifest['expectedOpenedAt'],
                         expected_pricing_date=self.config['pricingDateEpoch'])
        elif source == B:
            raw = read_pinned(self.b['file'], self.b['sha256'], 'B')
            doc = _json(raw)
            identity = self.config['B']
            ints = ('termPrincipalCents','interestCents','asOfEpoch')
            if (type(doc) is not dict or set(doc) != set(identity) | set(ints) | {'receiptStatus'}
                    or any(type(doc[k]) != type(v) or doc[k] != v for k,v in identity.items())
                    or doc['receiptStatus'] not in ('ACCRUED_UNRECEIVED','RECEIVED')):
                raise RestrictedError('B_SCHEMA_INVALID')
            for k in ints:
                positive_int(doc[k])
        else:
            raise RestrictedError('FILE_OR_REQUEST_NOT_ALLOWED')
        return {'evidenceId':source,'sha256':'0x'+sha(raw),'untrustedDocument':_json(raw),
                'realBankAssetsVerified':False}

    def compare(self):
        result = {'sources':{}, 'status':'STOP_ESCALATE', 'executionAuthorized':False,
                  'gate':'Not reached','execution':'Not reached','realBankAssetsVerified':False}
        docs = {}
        for key in (A,B):
            try:
                doc = self.read_source(key)
                docs[key] = doc['untrustedDocument']
                result['sources'][key] = {'integrityAndFormat':'PASS','sha256':doc['sha256']}
            except (ValueError, OSError) as exc:
                result['sources'][key] = {'error':getattr(exc,'code',type(exc).__name__)}
        if len(docs) != 2:
            return dict(result, comparison='Not reached', reasons=[
                v['error'] for v in result['sources'].values() if 'error' in v])
        a,b = docs[A],docs[B]
        amt = a['amountsCents']
        checks = {
            'AS_OF': a['pricingDateEpoch']==b['asOfEpoch']==self.config['pricingDateEpoch'],
            'TERM_PRINCIPAL': amt['termPrincipal']==b['termPrincipalCents'],
            'INTEREST_AMOUNT': amt['termInterestAccruedUnreceived']==b['interestCents'],
            'RECEIPT_STATUS': b['receiptStatus']=='ACCRUED_UNRECEIVED',
        }
        result.update(checks=checks, comparison='COMPARED', reasons=[k for k,v in checks.items() if not v])
        if result['reasons']:
            return result
        # Only an unpaid receivable is supported. Never credit cash or infer a maturity.
        return dict(result, status='CONSISTENT_SIMULATION_ONLY', cashCents=amt['cash'],
                    receivableCents=amt['termInterestAccruedUnreceived'],
                    netAssetsCents=amt['netAssets'],navE8=a['navE8'])

    def require_consistent(self):
        r = self.compare()
        if r['status'] != 'CONSISTENT_SIMULATION_ONLY':
            raise RestrictedError('PAIR_STOP:'+','.join(r['reasons']))
        s = self.snapshot()
        if (s['balances']['cashBookCents'] != r['cashCents'] or
                s['balances']['cashTokenCents'] != r['cashCents'] or
                s['accruedTermInterestCents'] != r['receivableCents'] or
                s['netAssetsCents'] != r['netAssetsCents'] or s['navFromBookE8'] != r['navE8']):
            raise RestrictedError('SNAPSHOT_LEDGER_MISMATCH')

    def proposal(self):
        self.require_consistent()
        return super().proposal()

    def dispatch(self, name, arguments):
        if name == 'read_evidence':
            if type(arguments) is not dict or set(arguments) != {'evidenceId'}:
                raise RestrictedError('TOOL_ARGUMENTS_INVALID')
            return self.read_source(arguments['evidenceId'])
        if name == 'candidate_proposal':
            return super().dispatch(name, arguments)
        raise RestrictedError('TOOL_NOT_ALLOWED')
