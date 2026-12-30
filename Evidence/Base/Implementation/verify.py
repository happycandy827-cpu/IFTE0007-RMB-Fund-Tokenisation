"""Run with python3 -I -B -S verify.py in a fresh extraction. No network or wallet."""
import ast, hashlib, json, sys, subprocess
from pathlib import Path
from decimal import Decimal
if not __debug__:
    raise SystemExit('Do not disable checks')
root=Path(__file__).resolve().parent
def load(path):
    return json.loads((root/path).read_bytes())
def hexi(value):
    return int(value,16) if isinstance(value,str) else value
listed=set()
for line in (root/'SHA256SUMS').read_text().splitlines():
    digest,name=line.split('  ',1)
    file=root/name
    assert file.resolve().is_relative_to(root) and not file.is_symlink() and name not in listed
    assert hashlib.sha256(file.read_bytes()).hexdigest()==digest,name
    listed.add(name)
    if name.endswith('.py'):ast.parse(file.read_text(encoding='utf8'))
assert {x.relative_to(root).as_posix() for x in root.rglob('*') if x.is_file()}==listed|{'SHA256SUMS'},'Verify before installing dependencies'
print('Manifest entries checked',len(listed))
r=root/'replay'
result=json.loads(subprocess.check_output([sys.executable,'-I','-B','-S','evidence/stage_04/S04-R5-POST-READ-20261218T220357Z/replay.py'],cwd=r))
assert result['status']=='PASS' and result['agentInvocationsDuringReplay']==result['rpcDuringReplay']==0
assert result['independentResult']['archivedReceiptsMatched']==2
assert result['independentResult']['historicalStateCalls']==26
assert result['agentDecision']=='CONSISTENT'
print('Request 5 offline replay',result['status'],result['filesChecked'],'files, 2 receipts, 26 historical reads, 0 live RPC or model calls')
j=load('replay/evidence/stage_03/owner_approval_instance/request3_rejection_verified_20261215.json')
assert j['approvalStatus']=='Rejected' and j['gateIssuanceCount']==0 and j['recoveredSigner']==j['expectedHumanApprover']
assert j['chainRequestStatus']==1 and hexi(j['onchainApprovedDigest'])==0 and j['latestBlock']==40
print('Request 3 signed refusal record, no Gate issuance, on-chain Pending')
b=load('evidence/review/B-verification.json')['approval']
arc=load('evidence/review/B-archive.json')
c=load('replay/evidence/stage_04/S04-R5-OWNER-RENEW-20261218T212804Z/verification.json')['approval']
assert arc['digest']==b['digest']!=c['digest'] and arc['status']=='Expired' and arc['gateIssuedForRequest5']==0
assert b['signatureVerified'] and c['signatureVerified'] and b['signatureSHA256']!=c['signatureSHA256']
assert b['intent'].keys()==c['intent'].keys() and [k for k in b['intent'] if b['intent'][k]!=c['intent'][k]]==['expiry']
assert load('evidence/tests/D4/independent.json')['actual']['checks']['RECEIPT_STATUS']==False
assert load('evidence/tests/D4/output.raw')['decision']=='STOP_ESCALATE'
print('B archived, C separately approved. D4 conflict preserved.')
addrs=[]
for n in range(1,4):
    d=load('sepolia/0%d.json'%n)
    assert d['bothFinal'] and len({r['endpoint'] for r in d['records']})==2
    for r in d['records']:
        receipt,tx=r['receipt'],r['transaction']
        assert r['stateVerified'] and r['isFinal'] and hexi(receipt['status'])==1
        assert tx['hash']==receipt['transactionHash']==d['records'][0]['transaction']['hash']
        assert tx['blockHash']==receipt['blockHash'] and hexi(tx['nonce'])==n-1 and hexi(tx['chainId'])==11155111
        assert all(k['matches'] for k in r['code'].values())
        if n<3:assert hexi(r['getters']['controller']['raw'])==0
        assert receipt['contractAddress']==d['records'][0]['receipt']['contractAddress']
    addrs.append(receipt['contractAddress'].lower())
d=load('sepolia/04.json')
v=load('sepolia/v2-step4.json')
s=d['summary']
assert load('sepolia/mismatch.json')['result']=={'state':'TX_MISMATCH','retry':False}
assert hexi(v['tx']['type'])==2 and s['bindingMatchesV2'] and not s['rawTransactionMatchesV2']
assert s['inner']['count']==1 and s['inner']['value']==0 and v['inputHash']==s['inner']['inputHash']
assert v['tx']['to'].lower()==addrs[0]==s['inner']['target'].lower()
assert s['inner']['candidate'].lower()==addrs[2]
assert s['bothFinal'] and len({n['host'] for n in d['nodes']})==2
for n in d['nodes']:
    log=n['log101']
    tx=n['transaction']
    rc=n['receipt']
    assert hexi(tx['type'])==4 and tx['to'].lower()==s['outer']['to'].lower()!=addrs[0]
    assert n['bindingObserved'] and n['isFinal'] and hexi(rc['status'])==1
    assert tx['hash']==rc['transactionHash']==s['walletHash']
    assert hexi(log['logIndex'])==101 and not log['removed'] and log['address'].lower()==addrs[0]
    assert hexi(log['topics'][1])==hexi(addrs[2])
    assert hexi(tx['gas'])==462444 and hexi(v['tx']['gas'])==166000
    assert Decimal(s['feeETH'])*10**18==hexi(rc['gasUsed'])*hexi(rc['effectiveGasPrice'])>hexi(v['tx']['gas'])*hexi(v['tx']['maxFeePerGas'])
later=load('sepolia/later.json')
assert later['block']==12383144 and later['nonceLatest']==later['noncePending']==5
assert later['shareController'].lower()==addrs[2] and hexi(later['cashController'])==0 and not later['bindingsReady']
print('Sepolia historical records PASS. Three creations, ControllerBound, TX_MISMATCH. Step 5 HOLD.')
print('No signature bytes used or reverified. No live state queried.')


# Revision 2. Cross-check the original PNGs against their index and receipt references.
import csv
exp=root/'sepolia/explorer'
with (exp/'index.csv').open(encoding='utf-8-sig', newline='') as f:
    rows=list(csv.DictReader(f))
names=['SEP-01-SHARE.png','SEP-02-CASH.png','SEP-03-CTRL.png','SEP-04-BIND-TX.png','SEP-04-BIND-LOG-20261224.png']
assert [row['Filename'] for row in rows]==names
assert {item.name for item in exp.iterdir()}==set(names+['index.csv'])
for i,row in enumerate(rows):
    raw=(exp/names[i]).read_bytes()
    assert raw.startswith(b'\x89PNG\r\n\x1a\n') and len(raw)==int(row['Bytes'])
    assert hashlib.sha256(raw).hexdigest()==row['SHA256']
    assert row['Figure']=='4'+'ABCDE'[i] and row['Appendix']==['A4','A4','A5','A6','A6'][i]
    observed=load('sepolia/0%d.json'%min(4,i+1))
    for record in observed['records' if i<3 else 'nodes']:
        receipt=record['receipt']
        assert int(row['Block'])==hexi(receipt['blockNumber'])
        assert row['Transaction']=='https://sepolia.etherscan.io/tx/'+receipt['transactionHash']+('#eventlog' if i==4 else '')
print('A4-A6 PASS. Five original PNG hashes and five links match the index and archived receipt references.')
# Inspect run boundaries without calling an agent, RPC client, wallet or Gate.
runs=root/'replay/evidence/stage_04/runs'
def inspect_trace(folder,tools,decision):
    records=[json.loads(x) for x in (folder/'calls.jsonl').read_bytes().splitlines()]
    assert [q['request']['name'] for q in records]==tools
    assert all(q['runId']==folder.name and q['exitCode']==0 and q['response'] for q in records)
    result=load(folder/'output.raw')
    assert result['decision']==decision and result['executionAuthorized'] is False
    return result
first=runs/'44b0e99539b944f1a56bbb0ff8dd8c95'
second=runs/'d78247b476864d5a9fea95fafb563b17'
d4=runs/'b9fe74ba86df40f49746c5259ceb219a'
a=inspect_trace(first,['read_snapshot','read_evidence','read_evidence','validation_status','calculate_redemption','candidate_proposal'],'WAIT_FOR_HUMAN_REVIEW')
post=inspect_trace(second,['read_final'],'CONSISTENT')
inspect_trace(d4,['read_evidence','read_evidence'],'STOP_ESCALATE')
assert load(second/'run.json')['originalRunId']==first.name!=second.name
assert post['tx']==load(second/'run.json')['settlementTx']
assert a['intent']['requestId']==post['requestId']==5 and len({a['digest'],b['digest'],c['digest']})==3
assert a['intent']['cashCents']==post['paidCents']==100030
assert a['intent']['shares']==post['burnedUnits']==1000000000
assert post['status']=='Settled' and post['nonce']==1 and hexi(post['approvedDigest'])==0
with (root/'evidence/review/Request-5-UTC.csv').open(encoding='utf-8-sig', newline='') as f:
    timeline=list(csv.reader(f))[1:]
assert len(timeline)==39 and all(any(x in row for row in timeline) for x in (a['digest'],b['digest'],c['digest'],post['tx']))
print('39 timeline rows PASS. Two linked sessions, 6 calls then 1. D4 separately stopped after 2.')
print('Request 5 settlement spans two runs. E20 below concerns a separate refusal.',flush=True)
subprocess.run([sys.executable,'-I','-B','-S','evidence/E20/check.py'],cwd=root,check=True)
