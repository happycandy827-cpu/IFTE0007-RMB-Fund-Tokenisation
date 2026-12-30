"""Offline verifier for the recorded coursework case. Standard library plus the two project modules."""
from pathlib import Path
from hashlib import sha256
from datetime import datetime, timezone
import json
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if not __debug__:
    raise SystemExit('Do not disable assertions')
def read(path):
    return json.loads(path.read_bytes())

def sha(path):
    return sha256(path.read_bytes()).hexdigest()

def utc(ts):
    return datetime.fromtimestamp(ts,timezone.utc).isoformat()

def verify():
    manifest = read(HERE/'submission.json')
    for name, pin in manifest['files'].items():
        path = ROOT/name
        assert path.resolve().is_relative_to(ROOT) and sha(path)==pin, name
    sys.path.insert(0,str(ROOT))
    from backend.eip712_offline import SettlementIntent, digest, keccak256
    def hash_intent(fields):
        return '0x'+digest(SettlementIntent(**fields)).hex()
    def word(n):
        return (n if isinstance(n,int) else int(n,16)).to_bytes(32,'big').hex()
    def event(log,addr,sig,indexed,data):
        assert log['address']==addr
        assert log['topics']==['0x'+keccak256(sig.encode()).hex()]+['0x'+word(n) for n in indexed]
        assert log['data']=='0x'+''.join(word(n) for n in data)
    paths={k:ROOT/v for k,v in manifest['paths'].items()}
    def get(key,file):
        return read(paths[key]/file)
    original = get('pilot','output.raw')
    run = get('pilot','final.json')
    calls = [json.loads(x) for x in (paths['pilot']/'calls.jsonl').read_text().splitlines()]
    assert run['runId']==paths['pilot'].name=='44b0e99539b944f1a56bbb0ff8dd8c95'
    assert sha(paths['pilot']/'calls.jsonl')==run['traceSHA256']
    assert sha(paths['pilot']/'output.raw')==run['outputSHA256']==get('pilot','host_observation.json')['returnedHash']
    assert len(calls)==run['calls']==6 and all(run['startedAtUTC']<=c['atUTC']<=run['endedAtUTC'] for c in calls)
    assert original['decision']=='WAIT_FOR_HUMAN_REVIEW' and original['executionAuthorized'] is False
    assert run['agentRunProven'] is False and run['callerIdentity']=='UNVERIFIED'
    snap = calls[0]['response']['snapshot']
    assert snap['block_number']==48 and snap['request']['nextNonce']==0 and snap['request']['status']==1
    assert snap['block_hash']==original['blockHash']==get('pilot','after.json')['head']['hash']
    early = get('recheck','candidate.json')
    history = get('archive','baseline.json')
    owner = get('owner','verification.json')
    obs = get('owner','observation.json')
    i = owner['approval']['intent']
    old = early['typedData']['message']
    d = hash_intent(i)
    assert d=='0x14cd00dfdb1042b0a91cbc48088f744f19dd1d871b2a37586f937bf077849309'
    assert dict(original['intent'],expiry=i['expiry'])==dict(old,expiry=i['expiry'])==i
    assert hash_intent(original['intent'])==original['digest']
    assert hash_intent(old)==early['digest']==history['digest']
    assert history['status']=='Expired' and history['historyCount']==1
    assert original['intent']['expiry']==snap['block_time']+3600
    assert old['expiry']==early['observedEpoch']+3600
    assert original['intent']['expiry']<early['observedEpoch']<old['expiry']<obs['observedEpoch']
    assert i['expiry']==min(obs['observedEpoch']+3600,obs['state']['valuation']['validUntil'])==1797633062
    assert owner['approval']['status']=='Approved' and owner['approval']['signatureVerified']
    assert d==owner['approval']['digest']==owner['controllerDigest']==get('owner','page-verified.json')['digest']
    events=[json.loads(row) for row in (paths['owner']/'service.jsonl').read_text().splitlines()]
    submit,=[row for row in events if row.get('path')=='/v1/approvals/submit' and row.get('http')==200]
    assert submit['utc']==owner['acceptedUTC'] and submit['result']['digest']==d
    assert submit['result']['status']=='Approved' and submit['result']['signer']==owner['approval']['recoveredSigner']
    candidate=get('owner','candidate.json')
    assert candidate['proposal']['intent']==i and candidate['controllerDigest']==candidate['pythonDigest']==d
    assert candidate['changes']=={'expiry':{'previous':old['expiry'],'current':i['expiry']}}
    for k,name in [('A','valuation-A.json'),('B','deposit-B.json')]:
        assert sha(paths['v3']/name)==obs['sourceSHA256'][k]
    assert i['evidenceHash']=='0x'+obs['sourceSHA256']['A']
    assert i['valuationVersion']==3 and i['chainId']==1337 and i['nonce']==0 and i['requestId']==5
    holder=i['holder']
    ctrl=i['target']
    share,cash=i['shareToken'],i['cashToken']
    units,cents=i['shares'],i['cashCents']
    assert holder==i['recipient']==snap['roles']['investorA']
    assert units==10**9 and units*original['navE8']//10**12==cents==100030
    gate=get('gate','issue.json')
    auth=get('gate','postflight.json')['approvalAndGate']
    assert gate['exitCode']==0 and gate['result']['digest']==d and gate['result']['requestId']==5
    assert auth['oneNewRow'] and auth['beforeRequestIds']==[1,4] and auth['afterRequestIds']==[1,4,5]
    assert auth['humanSigner']==owner['approval']['recoveredSigner']==snap['roles']['humanApprover']
    assert auth['gateSigner']==gate['result']['signer']==snap['roles']['gateSigner']
    assert auth['humanSHA256']==owner['approval']['signatureSHA256']
    assert auth['gateSignatureSHA256']==gate['result']['signatureSHA256']
    blocks=[get('request','block.json'),get('approve','block49.json'),get('settle','block50.json')]
    receipts=[get('request','receipt-rpc.json')['result'],get('approve','receipt.json'),get('settle','receipt.json')]
    assert blocks[0]['hash']==snap['block_hash']==gate['result']['block']
    assert blocks[2]['hash']=='0x5fb4d7bf3f49647e38bc328be844f22ad5baeaba8ed955d7f252288fc0dfd63d'
    for pos,(b,r) in enumerate(zip(blocks,receipts)):
        assert r['blockNumber']==b['number']==hex(48+pos) and r['blockHash']==b['hash']
        assert r['status']=='0x1' and b['transactions']==[r['transactionHash']] and r['to']==ctrl
        assert r['from']==(holder if not pos else snap['roles']['executor'])
        if pos:
            assert b['parentHash']==blocks[pos-1]['hash']
        for ix,log in enumerate(r['logs']):
            assert log['transactionHash']==r['transactionHash'] and log['blockHash']==b['hash']
            assert log['logIndex']==hex(ix) and not log.get('removed',False)
    ts=[int(b['timestamp'],16) for b in blocks]
    assert ts[0]<obs['observedEpoch']<datetime.fromisoformat(owner['acceptedUTC']).timestamp()<datetime.fromisoformat(gate['processReturnUTC']).timestamp()<ts[1]<ts[2]<i['expiry']
    transfer='Transfer(address,address,uint256)'
    lock,locked,request=receipts[0]['logs']
    event(lock,share,transfer,[holder,ctrl],[units])
    event(locked,share,'FundUnitsLocked(address,uint256)',[holder],[units])
    event(request,ctrl,'RedemptionRequested(uint256,address,uint256)',[5,holder],[units])
    approved,=receipts[1]['logs']
    event(approved,ctrl,'RedemptionApproved(uint256,bytes32,uint256,uint256,uint256)',[5],[d,cents,3,i['expiry']])
    paid,burn,redeem,settled=receipts[2]['logs']
    event(paid,cash,transfer,[ctrl,holder],[cents])
    event(burn,share,transfer,[ctrl,0],[units])
    event(redeem,share,'FundUnitsRedeemed(uint256)',[],[units])
    event(settled,ctrl,'RedemptionSettled(uint256,address,uint256,uint256)',[5,holder],[units,cents])
    app,end=get('approve','postflight.json'),get('settle','postflight.json')
    for result,r in zip((app,end),receipts[1:]):
        assert result['transactionHash']==r['transactionHash'] and result['blockHash']==r['blockHash']
        assert result['valueWei']==0 and result['status']==1
    zero='0x'+'00'*32
    assert snap['request']['approvedDigest']==zero
    assert app['state']['request']==dict(snap['request'],nextNonce=1,approvedDigest=d,approvedCashCents=cents,approvedVersion=3,approvalExpiry=i['expiry'])
    assert end['state']['request']==dict(app['state']['request'],status=3,approvedDigest=zero)
    x,y=app['balances'],end['balances']
    assert x==owner['balances']==end['before']
    delta=dict.fromkeys(x,0)
    delta.update(cashBookCents=-cents,cashTokenCents=-cents,recipientCashCents=cents,
                 netAssetsCents=-cents,totalShareUnits=-units,lockedShareUnits=-units,escrow=-units)
    assert {k:y[k]-x[k] for k in x}==end['delta']==delta
    for book in (x,y):
        assert book['cashBookCents']==book['cashTokenCents'] and book['lockedShareUnits']==book['escrow']
        assert (book['overnight'],book['term'],book['accrued'])==(2000000,5500000,3000)
        assert book['netAssetsCents']==book['cashBookCents']+book['overnight']+book['term']+book['accrued']
        assert book['netAssetsCents']*10**12==book['totalShareUnits']*book['navE8'] and book['navE8']==100030000
    assert get('settle','index.json')['balancesByBlock']=={'48':x,'49':x,'50':y}
    return dict(originalDigest=original['digest'],archivedDigest=history['digest'],executionDigest=d,
                agentStartUTC=run['startedAtUTC'],agentEndUTC=run['endedAtUTC'],agentFinalRead='NOT_EVIDENCED',
                source='archived receipts and deterministic readback',blocksUTC=list(map(utc,ts)),
                transactionHashes=[r['transactionHash'] for r in receipts],paidCents=cents,burnedUnits=units,
                finalStatus='Settled',businessNonce=1,finalBalances=y)
def prior_cases():
    cases=read(HERE/'submission.json')['existingCases']
    assert len(cases)==7
    for case in cases:
        for n,h in case['sourceSHA256'].items():
            assert sha(ROOT/n)==h
    def case(k,suffix):
        n,=[n for n in cases[k]['sourceSHA256'] if n.endswith(suffix)]
        return read(ROOT/n)
    missing=case(0,'http-01.json')['copyPreflight']
    assert missing['code']=='HUMAN_APPROVAL_MISSING_OR_SCOPE_CHANGED' and not missing['signatureIssued']
    good=case(1,'request1_settlement_receipt_20261215.json')
    duplicate=case(1,'request1_duplicate_settlement_receipt_20261215.json')
    assert (good['blockNumber'],good['status'],duplicate['blockNumber'],duplicate['status'])==('0x25','0x1','0x26','0x0')
    assert case(1,'.log')['actual']=='REVERT_WITHOUT_ASSET_CHANGE'
    assert case(2,'output.raw')['decision']=='STOP_ESCALATE'
    compare=case(2,'independent.json')['actual']
    assert compare['reasons']==['RECEIPT_STATUS'] and compare['execution']==compare['gate']=='Not reached'
    def objects(o):
        if isinstance(o,dict):
            yield o
            for v in o.values():
                yield from objects(v)
        if isinstance(o,list):
            for v in o:
                yield from objects(v)
    short=next(o for o in objects(case(3,'.json')) if o.get('name')=='cash short')
    assert short['actual']==short['expected']=='INSUFFICIENT_LIQUIDITY'
    for name in cases[4]['sourceSHA256']:
        obj=read(ROOT/name)
        assert obj['expected']==obj['actual'] and obj['actual'].startswith('OUTPUT_')
    reject=case(5,'.json')
    assert reject['requestId']==3 and reject['approvalStatus']=='Rejected'
    assert reject['primaryType']=='ReviewDecision' and reject['reason']=='SIGNED_HUMAN_REJECTION'
    assert reject['expectedHumanApprover']==reject['recoveredSigner']
    assert reject['gateIssuanceCount']==0 and reject['onchainApprovedDigest']=='0x'+'00'*32
    assert case(6,'request1_onchain_approval_receipt_20261215.json')['status']=='0x1'
    return [c['case'] for c in cases]


if __name__=='__main__':
    start=datetime.now(timezone.utc)
    result=verify()
    result.update(existingRecords=prior_cases(),offlineStartUTC=start.isoformat(),
                  offlineEndUTC=datetime.now(timezone.utc).isoformat(),
                  checkedFiles=len(read(HERE/'submission.json')['files']),status='PASS',
                  newAgentRuns=0, newAdverseTests=0, transactions=0)
    print(json.dumps(result,indent=2,ensure_ascii=False))
