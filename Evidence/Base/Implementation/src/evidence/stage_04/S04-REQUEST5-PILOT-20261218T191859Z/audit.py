"""Offline record check only. Does not open an agent, network, signer or permit."""
from pathlib import Path
import hashlib, json
assert __debug__
E=Path(__file__).resolve().parent
rid=(E/'run-id').read_text()
R=E.parent/'runs'/rid
def get(name):return json.loads((R/name).read_bytes())
def h(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def rows(p):return [json.loads(line) for line in p.read_bytes().splitlines()]
f=get('final.json')
host=get('host_observation.json')
assert f['runId']==host['runId']==rid
for n in ('task','inputManifest','pairManifest','schema','toolDefinitions','pinnedState'):
 assert h(R/(n+('.txt' if n=='task' else '.json')))==f[n+'SHA256']
assert (R/'task.txt').read_bytes()==(E/'task-template.txt').read_bytes().rstrip(b'\n').replace(b'{{runId}}',rid.encode())
assert h(R/'output.raw')==f['outputSHA256']==host['returnedHash']==get('record-output-ack.json')['text']
assert h(R/'calls.jsonl')==f['traceSHA256']
calls=rows(R/'calls.jsonl')
assert len(calls)==f['calls']==6
for i,t in enumerate(calls):
 run,name,arg=get(f'input-{i:02}.json')
 assert run==t['runId']==rid and t['request']==dict(name=name,arguments=json.loads(arg))
 assert t['exitCode']==0 and t['response']==get(f'return-{i:02}.json')
assert get('input-06.json')==[rid,'record_output',(R/'output.raw').read_text()]
s=get('pinnedState.json')['snapshot']
p=get('inputManifest.json')
b=get('before.json')
a=get('after.json')
assert a['head']==b['head']==json.loads((E/'preflight.json').read_bytes())['head'] and a['matchesBefore']
permit=p['livePermit']
assert b['head']['transactions']==[permit['txHash']]==[s['requestTxHash']] and b['head']['hash']==permit['blockHash']==s['block_hash']
assert b['head']['parentHash']==p['anchor']['blockHash'] and b['requestId']==5
rpc=rows(E/'session-rpc.jsonl')
assert all(t['method'] in ('eth_call','eth_chainId','eth_getBlockByNumber','eth_getTransactionReceipt','eth_getTransactionByHash','eth_getCode','eth_blockNumber') for t in rpc)
assert rpc[-1]['result']==a['head']
pair=get('pairManifest.json')
A=pair['valuation-A']['document']
B=pair['deposit-B']['document']
for n,ref in [('A','valuation-A'),('B','deposit-B')]:
 assert pair[ref]['sha256']=='0x'+p['anchor']['sourceSHA256'][n]
 assert pair[ref]==next(c['response'] for c in calls if c['request']['arguments'].get('evidenceId')==ref)
assert A['reference']==B['reference'] and A['observedEpoch']==B['observedEpoch']
assert A['interestStatus']==B['receiptStatus']=='ACCRUED_UNRECEIVED'
assert A['newCashReceiptCents']==A['additionalAccrualCents']==0
m=A['amountsCents']
assert m['termInterestAccruedUnreceived']==B['interestCents']==3000
assets=m['cash']+m['overnightPrincipal']+m['termPrincipal']+B['interestCents']-m['liabilities']
assert assets==m['netAssets']==get('pinnedState.json')['book']['netAssetsCents']==9002700
nav=assets*10**12//s['balances']['totalShareUnits']
o=get('output.raw')
d=get('independent.json')
intent=o['intent']
assert all(o[k]==v for k,v in calls[-1]['response'].items())
assert o['decision']==host['returnedDecision']=='WAIT_FOR_HUMAN_REVIEW'
assert f['validation']['status']==d['status']=='REVIEW_ONLY'
assert o['executionAuthorized'] is f['executionAuthorized'] is d['executionAuthorized'] is False
assert s['request']['status']==1 and s['request']['nextNonce']==intent['nonce']==0
assert s['request']['shares']==intent['shares']==s['balances']['lockedShareUnits']-A['lockedShareUnits']==10**9
assert intent['recipient']==s['request']['recipient']==s['roles']['investorA']
assert intent['evidenceHash']==s['valuation']['evidenceHash']==pair['valuation-A']['sha256']
assert intent['valuationVersion']==s['valuation']['version']==A['intendedVersion']==3
assert A['pricingDateEpoch']==B['asOfEpoch']==s['valuation']['pricingDateUTC']
assert nav==o['navE8']==100030000 and intent['requestId']==5
assert intent['cashCents']==intent['shares']*nav//10**12==d['computedCents']==100030
assert a['epoch']<intent['expiry']==b['deadline']==1797624330<s['valuation']['validUntil']==1797638400
print(json.dumps(dict(runId=rid,scope='offline archived evidence only',result='PASS',calls=len(calls),head=a['head']['hash'],observedAt=a['utc'],outputSHA256=h(R/'output.raw'),decision=o['decision'],cashCents=intent['cashCents'],executionAuthorized=False),indent=2))
