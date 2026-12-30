"""Recheck the public projection against the enclosed archive only."""
from pathlib import Path
import hashlib,json,csv
if not __debug__: raise RuntimeError('Run without -O')
src=Path(__file__).resolve().parents[1]/'src/archive.json'
db=json.loads(src.read_bytes())
base=src.parents[2]/'Implementation'
class Tree:
    def read(self,name):return (base/name).read_bytes()
    def namelist(self):return [x.relative_to(base).as_posix() for x in base.rglob('*') if x.is_file()]
z=Tree()
def sha(b):return hashlib.sha256(b).hexdigest()
dig=db['pack']
assert dig=='217f101a586de69f763aba2a533de6aac2c850910b4148d7e6b53b771382c74e'
manifest_files={}
for line in z.read('SHA256SUMS').decode().splitlines():
    h,n=line.split(None,1)
    assert sha(z.read(n))==h and n not in manifest_files
    manifest_files[n]=h
assert len(manifest_files)==228 and set(z.namelist())==set(manifest_files)|{'SHA256SUMS'}
def read(path):return json.loads(z.read(path))
def rows(path):return list(map(json.loads,z.read(path).splitlines()))
ids={}
def item(code,part,title):
    names=[s for s in z.namelist() if s.endswith(part)]
    assert len(names)==1,names
    n=names[0]
    ids[code]=dict(path=n,hash=manifest_files[n],title=title,origin='Fig4E ZIP')
    return n
def time(t):return t[11:19]
def trace(entries):return [[time(e['atUTC']),e['request']['name']] for e in entries]
opening=read(item('E01','evidence/open/instance.json','Fund opening'))
assert opening['state']['blockNumber']==28 and int(opening['state']['netAssetsCents'])==10000000 and not opening['state']['valuationActive']
assert [r[3] for r in list(csv.reader(z.read(item('Split','figures/Ganache-opening.csv','Initial allocation')).decode().splitlines()))[1:3]]==['60000','40000']
r5log=rows(item('E06','44b0e99539b944f1a56bbb0ff8dd8c95/calls.jsonl','Proposal run'))
assert len(r5log)==6 and r5log[4]['response']['cashCents']==100030 and not r5log[5]['response']['executionAuthorized']
utc=list(csv.reader(z.read(item('UTC','evidence/review/Request-5-UTC.csv','39 recorded events')).decode().splitlines()))[1:]
assert len(utc)==39
ap=read(item('E08','S04-R5-APPROVE-20261218T214448Z/postflight.json','Approval at block 49'))
post=read(item('E09','S04-R5-SETTLE-20261218T214937Z/postflight.json','Ledger and settlement'))
assert post['controller'].lower()==opening['addresses']['controller'].lower()
assert ap['blockNumber']==49 and post['blockNumber']==50
assert post['transactionHash']==utc[29][-1] and ap['transactionHash']==utc[27][-1]
assert post['state']['request']['status']==3 and post['state']['valuation']['version']==3
b,a=post['before'],post['balances']
assert b==ap['balances'] and ap['state']['request']['approvedDigest']==utc[15][-1]
assert ap['state']['request']['status']==1 and ap['state']['request']['approvedCashCents']==100030
assert b['overnight']==2000000 and b['term']==5500000 and b['accrued']==3000
assert b['netAssetsCents']==9002700 and a['netAssetsCents']==8902670
assert b['cashBookCents']==1499700 and a['cashBookCents']==1399670
assert a['totalShareUnits']-a['holderShareUnits']-a['lockedShareUnits']==40000000000
assert b['totalShareUnits']-b['holderShareUnits']-b['lockedShareUnits']==40000000000
for col,diff in post['delta'].items():assert a[col]-b[col]==diff
for t in (b,a):
    assert t['cashBookCents']==t['cashTokenCents'] and t['netAssetsCents']==sum(t[n] for n in ['cashBookCents','overnight','term','accrued'])
    assert t['netAssetsCents']*10**12//t['totalShareUnits']==t['navE8']==100030000
assert b['totalShareUnits']-a['totalShareUnits']==10**9
assert b['cashBookCents']-a['cashBookCents']==a['recipientCashCents']-b['recipientCashCents']==100030
assert b['lockedShareUnits']==3000000000 and a['lockedShareUnits']==2000000000
second=trace(rows(item('Read','d78247b476864d5a9fea95fafb563b17/calls.jsonl','Read-only follow-up')))
assert second==[['22:06:01','read_final']]
postcheck=read(item('E10','S04-R5-POST-READ-20261218T220357Z/submission.json','Independent comparison'))
assert postcheck['independentCheck']['result']['expected']['decision']=='CONSISTENT' and not postcheck['independentCheck']['result']['differences']
r3v=read(item('E11','request3_rejection_verified_20261215.json','Signed refusal record'))
assert (r3v['gateIssuanceCount'],r3v['observedAtBlock'],r3v['chainRequestStatus'],r3v['approvalStatus'])==(0,40,1,'Rejected')
item('Lock','evidence/refusal/J2.txt','Request 3 escrow note')
e=read(item('E20','evidence/E20/trace.json','Same-session review'))['events']
calls=[q for q in e if 'toolCall' in q]
results={q['toolReturn']:q.get('result') for q in e if 'toolReturn' in q}
assert [time(v['time']) for v in e if v.get('stage')=='H2']==['14:35:11','14:36:55','14:37:03']
assert len(calls)==10 and results['read_after']['locked']==10**9 and results['read_after']['status']=='Pending' and results['read_after']['block']==11
assert not results['read_after']['cashDelta'] and not results['read_after']['supplyDelta'] and results['read_decision']['gateIssuances']==0
assert results['read_snapshot']['cashBook']==results['read_snapshot']['balance']==2500000 and results['calculate_redemption']['cashCents']==100030
assert b'No Gate key or issuance service' in z.read(item('Host','v1.3.0/runtime/host.mjs','E20 service isolation'))
assert b'ISSUANCE_PRESENT' in z.read(ids['Host']['path'])
sim=z.read(item('E16','evidence/tests/integration.txt','Liquidity assertions')).decode().splitlines()[22:25]
assert all(k.startswith('PASS') for k in sim)
test=z.read(item('Test','src/tests/integration_local.mjs','Integration fixture')).decode()
assert '3_000_900n' in test and '1_499_700n' in test
ctrl=z.read(item('Code','src/contracts/HKRMBRedemptionController.sol','Controller logic'))
assert ctrl==(base/'src/contracts/HKRMBRedemptionController.sol').read_bytes()
assert b'shares * navE8 / PAYMENT_DENOMINATOR' in ctrl and b'cashBookCents < amount || mockCash.balanceOf(address(this)) < amount' in ctrl
d4=read(item('D4','evidence/tests/D4/independent.json','Receipt comparison'))
assert d4['actual']['reasons']==['RECEIPT_STATUS']
d4calls=rows(item('D4log','evidence/tests/D4/calls.jsonl','Conflict trace'))
d4src=[q['response']['result']['untrustedDocument'] for q in d4calls]
assert d4src[0]['amountsCents']['termPrincipal']==d4src[1]['termPrincipalCents']==5500000
assert d4src[0]['amountsCents']['termInterestAccruedUnreceived']==d4src[1]['interestCents']==3000 and d4src[1]['receiptStatus']=='RECEIVED'
orig=read(item('R1','request1_after_settlement_20261215.json','Original payment'))
assert orig['request']['approvedCashCents']==1000300 and orig['request']['shares']==10000000000 and orig['request']['status']==3
assert orig['blockNumber']==37 and orig['balances']['cashBookCents']==1499700
for code in ('History','Clock','Legacy','R1log','R1out'):
    ids[code]=db['refs'][code]
    assert ids[code]['origin']=='Local archive'
assert len(db['old'])==6
pub=[]
for i in range(1,4):
    data=read(item('S'+str(i),'sepolia/0%d.json'%i,['FundShare deployment','MockRMBCash deployment','Controller deployment'][i-1]))
    r=data['records'][0]; rc=r['receipt']
    assert data['bothFinal'] and rc['status']=='0x1'
    pub.append([int(rc['blockNumber'],16),r['blockUTC'][:19],rc['transactionHash'],rc['contractAddress']])
q=read(item('S4','sepolia/04.json','FundShare binding'))['summary']
assert q['receiptStatus']==1 and q['bothFinal'] and q['bindingMatchesV2'] and not q['rawTransactionMatchesV2']
assert q['v2']=='TX_MISMATCH' and q['retry']==False and q['step5']=='HOLD'
p=read(item('S5','sepolia/later.json','Binding state'))
assert q['gasLimitV2']==166000 and q['gasLimitActual']==462444 and p['nonceLatest']==5
assert p['block']==12383144 and not p['bindingsReady'] and int(p['cashController'],16)==0 and p['shareController'].lower()==pub[2][3]
pub.append([q['observedBlock'],q['blockUTC'][:19],q['walletHash'],q['events'][0]['contract']])
for i,key in enumerate(['share','cash','shareController']):
    assert p[key].lower()==pub[i][3].lower()
    pub[i][3]=p[key]
payload=dict(pack=dig,refs=ids,before=b,after=a,times=[time(r[0]) for r in utc],hashes=[utc[i][-1] for i in (0,27,29)],intents=[utc[i][-1] for i in (3,4,15)],r5=trace(r5log)+second,e20=[q['toolCall'] for q in calls],reason=calls[5]['arguments']['businessReason'],explanation=calls[-1]['arguments']['resultExplanation'],d4=trace(d4calls),old=db["old"],public=pub,fee={k:q[k] for k in ['gasLimitV2','gasLimitActual','gasUsed','v2CapETH','feeETH','overPlannedCapETH']})
out=json.dumps(payload,indent=2,sort_keys=True,ensure_ascii=False)+'\n'
assert src.read_text()==out
h=json.loads((src.parents[1]/'Holder-Notes.json').read_bytes())['events']
x,y,t,u,v=[e['extract'] for e in h]
assert x['status']=='0x1' and int(x['blockNumber'],16)==y['block']==40
assert y['requestStatus']==2 and y['lockedBefore']-y['lockedAfter']==10**9 and y['cashBefore']==y['cashAfter']
assert t['requestId']==3 and u['requestId']==v['requestId']==4 and t['shares']==u['shares']==10**9
assert v['block']==43 and v['requestStatus']=='Pending' and v['nonceAfter']==2 and v['lockedShareUnits']==2*10**9
print('PASS | 23 source files verified, 5 external provenance entries excluded from byte verification. Holder extracts checked for consistency only.')
