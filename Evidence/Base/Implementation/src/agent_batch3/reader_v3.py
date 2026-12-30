"""One reviewed carry of existing receivables. No signing, mutations or request permission."""
import json
import sys
import time
from hashlib import sha256
from pathlib import Path

from agent_batch1.tools import _json
from backend.finance import nav_e8
from . import reader_v2 as prior
from .reviewed_request import _reviewed

check = prior.check
ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / 'evidence/stage_04/S04-GANACHE-V3-20261217T235453Z'
POLICY = Path(__file__).resolve().with_name('policy_v3.json')
PIN = 'a0bf03f3c7edac4b2f1ae771625feebe1132b68f5690e74c4cd4c5fce82c6886'
FILES = {'A':'valuation-A.json', 'B':'deposit-B.json', 'observation':'deposit-observation.json'}


def digest(raw):
    return sha256(raw).hexdigest()


def _read(path):
    check(path.resolve() == path and path.stat().st_size <= 65536, 'INPUT_SCOPE')
    return path.read_bytes()


def _previous():
    # This adapter checks the archived v2 at its own observed time, never as a current valuation.
    cfg, report, hist = prior._context()
    old = _reviewed()
    return cfg, report, hist, old['base'], old['stateRoot']


def anchor(base, root):
    n, h, ts = base['head']
    return dict(chainId=base['chainId'], controller=base['addresses']['controller'],
                blockNumber=n, blockHash=h, stateRoot=root, blockTime=ts)


def check_window(policy, epoch):
    check(type(epoch) is int and policy['pricingDateUTC'] <= epoch < policy['validUntil'], 'WINDOW')


def _integer_json(value):
    # Decimal numbers cannot compare equal to base-unit integers by coercion.
    if isinstance(value, dict):
        return all((v is True if k=='simulationOnly' else _integer_json(v)) for k,v in value.items())
    if isinstance(value, list):
        return all(_integer_json(v) for v in value)
    return type(value) in (int,str)


def _verify(policy, raw, previous):
    cfg, report, hist, base, root = previous
    v, b, bal = base['valuation'], base['book'], base['balances']
    start, end = policy['pricingDateUTC'], policy['validUntil']
    check(type(policy['valuationVersion']) is int and type(policy['priorVersion']) is int, 'POLICY_VERSION')
    check(policy['scope'] == 'OWNER_NO_ACTIVITY_CARRY' and policy['reviewIds'] == [], 'SCOPE')
    check(policy['anchor'] == anchor(base, root), 'ANCHOR')
    check(policy['priorVersion'] == v['version'] and policy['priorHash'] == v['evidenceHash']
          and policy['valuationVersion'] == v['version']+1, 'PREDECESSOR')
    check(type(start) is int and type(end) is int and start == v['validUntil']
          and start % 86400 == 0 and end-start == 86400, 'POLICY_DATES')
    for name in FILES:
        check(type(raw.get(name)) is bytes and digest(raw[name]) == policy['sha256'][name], 'PIN_'+name)
    a, d, obs = (_json(raw[name]) for name in ('A','B','observation'))
    check(all(_integer_json(x) for x in (policy,a,d,obs)), 'DATA_TYPE')
    check(a['schema'] == 'owner.simulated.carry.v1' and d['schema'] == 'simulated.term-interest.v2'
          and obs['schema'] == 'simulated.deposit-observation.v1'
          and a['sourceId'] == 'valuation-A' and d['sourceId'] == 'deposit-B'
          and all(doc['simulationOnly'] is True and doc['currency']=='RMB' for doc in (a,d,obs)), 'SOURCE')
    check(all(doc['reference']==policy['anchor'] for doc in (a,d,obs)), 'REFERENCE')
    check(a['previousEvidenceHash'] == v['evidenceHash'] and a['previousVersion'] == v['version']
          and a['intendedVersion'] == policy['valuationVersion']
          and a['openedAtEpoch'] == b['openedAt'], 'PREDECESSOR')
    check(a['pricingDateEpoch'] == d['asOfEpoch'] == obs['asOfEpoch'] == start
          and a['validUntilEpoch']==end, 'SOURCE_DATES')
    for doc in (a,d,obs):
        check_window(policy,doc['observedEpoch'])
    check(d['observationSHA256']==digest(raw['observation']) and d['observedEpoch']==obs['observedEpoch']
          and obs['previousBSHA256']==cfg['sourceSHA256']['B']
          and obs['observedEpoch']<=a['observedEpoch'], 'DEPOSIT_LINK')
    check(obs['cashToken']==base['addresses']['cash'] and obs['maturityNonce']==0
          and obs['scanFromBlock']==0 and obs['maturityLogCount']==0
          and obs['scanToBlock']==base['head'][0] and obs['incomingCashLogCount']==0
          and obs['incomingFromBlock']==base['head'][0] and obs['recordedInterestPaidCents']==0
          and obs['termEligibleFromEpoch']==b['openedAt']+7*86400
          and obs['observedEpoch']<obs['termEligibleFromEpoch'], 'DEPOSIT_ACTIVITY')
    check(d['receiptStatus']==obs['receiptStatus']==a['interestStatus']=='ACCRUED_UNRECEIVED', 'RECEIPT_STATUS')
    check(d['termPrincipalCents']==obs['termPrincipalCents']==b['termPrincipalCents']
          and d['interestCents']==obs['interestCents']==b['accruedTermInterestCents'], 'DEPOSIT_AMOUNT')
    amounts = a['amountsCents']
    check(a['additionalAccrualCents']==a['newCashReceiptCents']==0 and
          amounts['termInterestAccruedUnreceived']==d['interestCents']==policy['accruedInterestCents'],
          'INTEREST_CARRY')
    ledger = report['v2']
    check(amounts == dict(cash=ledger['cash_cents'], overnightPrincipal=ledger['overnight_cents'],
          termPrincipal=ledger['term_cents'], termInterestAccruedUnreceived=ledger['interest_receivable_cents'],
          liabilities=ledger['liabilities_cents'], netAssets=ledger['netAssetsCents']), 'LEDGER')
    net = amounts['cash']+amounts['overnightPrincipal']+amounts['termPrincipal']+d['interestCents']-amounts['liabilities']
    check(net == b['netAssetsCents'] == amounts['netAssets']
          and a['fundSharesBaseUnits']==bal['totalShareUnits']==ledger['share_units']
          and a['lockedShareUnits']==bal['lockedShareUnits']
          and a['navE8']==nav_e8(net,a['fundSharesBaseUnits'])==ledger['navE8'], 'SUPPLY_OR_NAV')
    params = dict(pricingDateUTC=start, validUntil=end, accruedInterestCents=d['interestCents'],
                  evidenceHash='0x'+policy['sha256']['A'])
    check(params['evidenceHash']==policy['evidenceHash'], 'PUBLISH_HASH')
    # Reuse the v2 ledger comparator, changing only the reviewed valuation and ancestry.
    pins = dict(cfg, valuationVersion=policy['valuationVersion'],
                sourceSHA256={k:policy['sha256'][k] for k in ('A','B')},
                anchors={**cfg['anchors'],str(base['head'][0]):base['head'][1]})
    return pins, dict(v2=ledger, anchor=policy['anchor'], parameters=params), hist


def context():
    raw = _read(POLICY)
    check(digest(raw)==PIN, 'POLICY_PIN')
    policy = _json(raw)
    inputs = {k:_read(EVIDENCE/name) for k,name in FILES.items()}
    return _verify(policy, inputs, _previous())


def compare_snapshot(snapshot, ctx, now):
    cfg, report, _ = ctx
    check(snapshot['chainId']==cfg['chainId'] and snapshot['addresses']==cfg['addresses']
          and snapshot['codeSHA256']==cfg['codeSHA256'] and snapshot['anchors']==cfg['anchors'], 'DEPLOYMENT')
    prior._compare(snapshot, ctx, now)
    check(snapshot['valuation']['publishedAt']>=report['anchor']['blockTime'], 'PUBLISHED_TIME')


def read_current():
    """Post-publication, pre-request only. Matching does not grant a live permit."""
    out = dict(status='STOP', policySHA256=PIN, executionAuthorized=False, agentStarted=False,
               gate='Not reached', execution='Not reached', mode='OWNER_LOCAL_RPC')
    try:
        ctx = context()
        cfg, report, _ = ctx
        r = prior._reader(cfg)
        s = prior._capture(r,cfg)
        out.update(snapshot=s, observedEpoch=int(time.time()), expectedParameters=report['parameters'])
        check(s['readerTrusted'] is True,'PROVENANCE')
        compare_snapshot(s,ctx,out['observedEpoch'])
        prev = report['anchor']
        header = r._rpc('eth_getBlockByNumber',[hex(prev['blockNumber']),False])
        check(header['hash']==prev['blockHash'] and header['stateRoot']==prev['stateRoot'],'BASE_HEADER')
        head = r._rpc('eth_getBlockByNumber',['latest',False])
        check(head['hash']==s['head'][1] and int(head['number'],16)==s['head'][0],'HEAD_CHANGED')
        check(int(time.time())<s['valuation']['validUntil'],'HOST_WINDOW')
        out.update(status='READ_ONLY_MATCH', stateRoot=head['stateRoot'], receiptReviewRequired=True)
    except (ValueError, OSError, TypeError, KeyError, IndexError, AttributeError, RuntimeError) as exc:
        out['reason'] = getattr(exc, 'code', type(exc).__name__)
    return out


if __name__ == '__main__':
    if len(sys.argv)!=1:
        sys.exit('No arguments accepted')
    result = read_current()
    print(json.dumps(result,indent=2))
    sys.exit(0 if result['status']=='READ_ONLY_MATCH' else 1)
