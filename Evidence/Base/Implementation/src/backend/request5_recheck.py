"""Single supervised re-review. No refresh parameters and no signing capability."""
from dataclasses import asdict
from hashlib import sha256
import json
import time

from . import request5_review as original
from .chain_state import ChainSnapshot
from .crypto_authorization import formal_digest, settle_action
from .eip712_offline import SettlementIntent, typed_data
from .finance import quote_cash_cents
from .request5_review import require

ROOT = original.STAGE/'S04-R5-RECHECK-20261218T195905Z'
OBSERVATION_SHA256 = 'c6efe4e2e34979f2faff87528d202aab3c9dffe48b0f4e0a15452c6e701749e1'
DIGEST = '0x167783545a7a9a23e0a1e053afe512df1482678ef4994a822184243c7691d0ce'


def observation():
    raw = (ROOT/'observation.json').read_bytes()
    require(sha256(raw).hexdigest() == OBSERVATION_SHA256, 'OBSERVATION_CHANGED')
    return json.loads(raw)


def derive(s, observed):
    old = original.pinned()
    r, v = s.request, s.valuation
    require(type(observed) is int and old.expiry <= observed < v['validUntil']
            and s.block_time <= observed and v['pricingDateUTC'] <= observed, 'REVIEW_ANCHOR')
    require(s.trusted and s.block_hash == original.BLOCK and s.block_number == 48
            and v['active'] and r['status'] == 1 and int(r['approvedDigest'],16) == 0,
            'HEAD_OR_REQUEST_CHANGED')
    # verified_state has checked the receipt, deployment, balances and CONFIG_VERSION().
    i = SettlementIntent(chainId=s.chain_id, target=s.controller, action=settle_action(),
        shareToken=s.share, cashToken=s.cash, requestId=5, holder=r['holder'],
        recipient=r['recipient'], shares=r['shares'],
        cashCents=quote_cash_cents(r['shares'], v['navE8']), valuationVersion=v['version'],
        evidenceHash=v['evidenceHash'], expiry=min(observed + 3600,v['validUntil']),
        nonce=r['nextNonce'], configVersion=old.configVersion)
    require(asdict(i) == dict(asdict(old),expiry=i.expiry) and i.expiry > observed, 'SCOPE_DRIFT')
    return i


def pinned():
    o = observation()
    require(o['requestTx'] == original.TX and o['original']['digest'] == original.DIGEST
            and o['original']['runId'] == original.RUN.name and not o['originalInWindow']
            and o['v3InWindow'] and o['executionAuthorized'] is False, 'REVIEW_ORIGIN')
    i = derive(ChainSnapshot(**o['state']), o['observedEpoch'])
    require('0x'+formal_digest(i).hex() == DIGEST != original.DIGEST, 'REVIEW_PIN')
    return i


def check_scope(i, epoch):
    expected = pinned()
    require(observation()['observedEpoch'] <= epoch < expected.expiry, 'REVIEW_EXPIRED')
    require(i == expected and '0x'+formal_digest(i).hex() == DIGEST, 'INTENT_CHANGED')


class Request5Review(original.Request5Review):
    def snapshot(self, request_id):
        require(type(request_id) is int and request_id == 5, 'REQUEST_SCOPE')
        i, o = pinned(), observation()
        check_scope(i, time.time())
        s = self.verified_state()
        require(asdict(s) == o['state'] and self.verified_book == o['book']
                and self.verified_shares == o['shares'] and derive(s, o['observedEpoch']) == i,
                'OBSERVATION_DRIFT')
        check_scope(i, time.time())
        return s

    def proposal(self, request_id):
        s, e = self.snapshot(request_id), self.evidence()
        i, o = pinned(), observation()
        require(asdict(e) == o['proof'] and e.sha256 == i.evidenceHash
                and e.intended_version == i.valuationVersion and e.valid_until == s.valuation['validUntil']
                and e.ledger.nav_e8() == s.valuation['navE8'], 'EVIDENCE_CHANGED')
        check_scope(i, time.time())
        return dict(environment=self.manifest['environment'], source=s.source, blockNumber=s.block_number,
                    blockHash=s.block_hash, blockTime=s.block_time, navE8=s.valuation['navE8'],
                    cashBookCents=s.balances['cashBookCents'], cashTokenCents=s.balances['cashTokenCents'],
                    liquidity='SUFFICIENT', evidenceFile=e.file_name, intent=asdict(i),
                    typedData=typed_data(i), digest=DIGEST, humanRole=s.roles['humanApprover'],
                    observedEpoch=o['observedEpoch'], observationSHA256=OBSERVATION_SHA256,
                    candidateSource='DETERMINISTIC_REVIEW', originalRunId=original.RUN.name, testOnly=True)

    def contract_digest(self):
        return self._digest_at_48(pinned(), DIGEST)
