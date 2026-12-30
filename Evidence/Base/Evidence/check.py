"""Read-only semantic checks for selected records. Call via the outer verify.py."""
from pathlib import Path
from datetime import datetime, timezone
import sys, hashlib, json, csv, re

if not __debug__:
    raise SystemExit("Run without optimisation")
E = Path(__file__).resolve().parent
root = E.parent
I = root / 'Implementation'
P = I / 'replay/evidence/stage_04'
O = I / 'replay/evidence/stage_03/owner_approval_instance'
sys.path.insert(0, str(I / 'replay'))
from backend.eip712_offline import SettlementIntent, digest, keccak256

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def read(p):
    return json.loads(p.read_bytes())

def rows(p):
    with p.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.reader(stream))[1:]

def one(base, pattern):
    p, = base.glob(pattern)
    return read(p)

def extract(k):
    return read(E / 'Extracts' / (k + '.json'))

def lines(p):
    return [json.loads(s) for s in p.read_bytes().splitlines()]

def paths():
    for f in root.rglob('*.md'):
        for link in re.findall(r'\]\(([^)]+)\)', f.read_text(encoding='utf8')):
            if link.startswith(('https://','http://','#')):
                continue
            p = (f.parent / link.split('#')[0]).resolve()
            assert p.is_relative_to(root) and p.exists(), (f.name, link)
    trace = rows(I/'evidence/trace.csv')
    fig = rows(E/'Figure-sources.csv')
    assert len(trace) == len(fig) == 75
    for (k, _, _, orig, path), (alias, source, copy, checksum, label) in zip(trace, fig):
        assert (k, orig) == (alias, source)
        if path.startswith('Historical source'):
            assert not copy and not checksum
        else:
            assert copy == 'Implementation/' + path and sha(root/copy) == checksum
            assert (label == 'Exact bytes') == (source == checksum)
    sources = {}
    for k, name, _, source, path, checksum, omit, lang, limit in rows(E/'Provenance.csv'):
        assert k not in sources and path == 'Extracts/' + k + '.json'
        assert sha(E/path) == checksum and re.fullmatch('[0-9a-f]{64}', source)
        assert omit and limit and lang and source != checksum
        sources[k] = (name, source)
    assert len(sources) == 14
    for k, _, origin, path, h in rows(root/'Console/Source-Index.csv'):
        if origin == 'Local archive':
            assert sources[k] == (Path(path).name, h)
        else:
            assert sha(I/path) == h
    notes = read(root/'Console/Holder-Notes.json')['events']
    assert len(notes) == 5
    for k, note in zip(['R2Receipt','R2After','R3Early','R4Plan','R4After'], notes):
        assert sources[k] == (note['source'], note['originalSHA256'])
        a = extract(k)
        for field, value in note['extract'].items():
            if k == 'R2After' and field == 'receiptStatus':
                assert value == extract('R2Receipt')['status']
            else:
                assert a.get('intent', a)[field] == value
    print('PASS | guide links, 75 figure rows and 14 extracts. Original-only hashes are provenance labels.')
    return sources

sources = paths()
roles = read(O/'request1_after_settlement_20261215.json')['roles']
addr = {k:v.lower() for k,v in read(I/'evidence/open/instance.json')['addresses'].items()}
zero = '0x' + '00'*32
unit = 10**9
snap = read(I/'src/agent_batch1/fixtures/snapshot.json')
a = one(O,'request1_after_approval*')
b = one(O,'request1_after_settlement*')
clock = extract('Clock')
for n, pat, status in [(36,'request1_onchain*',1),(37,'request1_settlement_receipt*',1),(38,'request1_duplicate*json',0)]:
    rc = one(O,pat)
    assert int(rc['blockNumber'],16)==n and int(rc['status'],16)==status
    if n != 38:
        assert rc['blockHash'] == (a if n == 36 else b)['blockHash']
assert [s['blockNumber'] for s in (snap,a,b)] == [35,36,37]
assert a['blockTime'] < b['blockTime'] < clock['before']['timestamp'] < b['valuation']['pricingDateUTC'] <= b['valuation']['publishedAt'] <= snap['blockTime'] == clock['oldFutureBlock35'] < clock['after']['timestamp']
assert (clock['before']['block'], clock['after']['block']) == (38,39)
assert b['request']['status']==3 and a['request']['status']==1
assert a['balances']['cashBookCents']-b['balances']['cashBookCents']==b['recipientCashCents']-a['recipientCashCents']==1000300
for field in ('lockedShareUnits','totalShareUnits'):
    assert a['balances'][field]-b['balances'][field]==10*unit
log, result, old = map(extract,['R1log','R1out','Legacy'])
assert [[r['atUTC'][11:19],r['request']['name']] for r in log] == read(root/'Console/src/archive.json')['old']
assert len(log)==6 and all(r['exitCode']==0 and r['atUTC'][:10]=='2026-12-16' for r in log)
assert extract('History')['operatorRecordDateUTC'] < log[0]['atUTC'][:10]
assert log[2]['result']['blockHash']==snap['blockHash']==result['blockHash']
assert log[1]['result']['sha256']==snap['valuation']['evidenceHash']
assert log[3]['request']['arguments']==dict(shares=10*unit,navE8=100030000)
assert 10*unit*snap['navFromBookE8']//10**12==log[3]['result']['cashCents']==result['intent']['cashCents']==1000300
assert result['intent']==dict(requestId=1,shares=10*unit,cashCents=1000300)
assert log[4]['result']['digest']==result['digest']==a['request']['approvedDigest']!=zero
assert log[5]['result']['timeBasis']=='frozen_block_time_only' and log[5]['result']['humanApproval']=='NOT_OBTAINED_FOR_THIS_FIXTURE_RUN'
assert result['executionAuthorized'] is old['newAgentRun'] is old['executionAuthorized'] is False
assert old['batch1']['recorded']==dict(decision=result['decision'],cashCents=1000300) and result['decision']=='WAIT_FOR_HUMAN_REVIEW'
assert [old['batch1'][k] for k in ('traceSHA256','outputSHA256')]==[sources[k][1] for k in ('R1log','R1out')]
print('PASS | R1 clock reversal identified, payment and retrospective digest linked. No inference of prior agent approval.')

def receipt(r, block, sender, events):
    assert r['from'].lower()==sender and r['to'].lower()==addr['controller']
    assert int(r['blockNumber'],16)==block and int(r['status'],16)==1
    assert len(r['logs'])==len(events)
    for j,(log,(contract,name,topics,data)) in enumerate(zip(r['logs'],events)):
        assert not log['removed'] and int(log['logIndex'],16)==j
        assert log['address'].lower()==addr[contract]
        assert log['topics'][0]=='0x'+keccak256(name.encode()).hex()
        assert [int(t,16) for t in log['topics'][1:]]==topics
        assert log['data']==('0x' if data is None else '0x'+format(data,'064x'))

pre, rc, post, check = map(extract,['R2Before','R2Receipt','R2After','R2Check'])
i=pre['intent']
B=roles['investorB']
assert pre['requestId']==i['requestId']==post['requestId']==check['requestId']==2
assert pre['chainBlock']==39 and pre['chainTime']==clock['after']['timestamp']
assert pre['approvalStatus']=='Approved' and pre['recoveredSigner']==roles['humanApprover']
assert pre['digest']=='0x'+digest(SettlementIntent(**i)).hex()
assert i['holder']==i['recipient']==B and i['target']==addr['controller'] and i['chainId']==1337
assert i['shares']==unit and i['cashCents']==100030 and i['nonce']==0
assert pre['gateIssued'] is False and pre['request']==dict(status=1,nextNonce=0,approvedDigest=zero)
receipt(rc,40,B,[('share','Transfer(address,address,uint256)',[int(addr['controller'],16),int(B,16)],unit),
                 ('share','FundUnitsReleased(address,uint256)',[int(B,16)],unit),
                 ('controller','RedemptionCancelled(uint256)',[2],None)])
assert post['tx']==rc['transactionHash'] and post['block']==40
assert post['requestStatus']==check['chainStatus']==2 and post['backendApprovalStatus']=='Stale'
assert check['gateIssuanceCount']==0 and check['gateResult']=='OWNER_HUMAN_APPROVAL_REQUIRED'
assert post['approvedDigestAfter']==zero
assert pre['balances']['lockedShareUnits']==post['lockedBefore']==2*unit and post['lockedAfter']==unit
assert pre['balances']['cashBookCents']==post['cashBefore']==post['cashAfter']==1499700
assert pre['balances']['totalShareUnits']==post['supplyBefore']==post['supplyAfter']==90*unit
print('PASS | R2 off-chain approval, no recorded issuance, three cancellation logs and unchanged cash and supply. Intention is self-reported.')

early=extract('R3Early')
reject=one(O,'request3_rejection_verified*')
assert early['blockNumber']==34 and early['intent']['requestId']==reject['requestId']==3
assert reject['latestBlock']==40 and early['digest']!=reject['digest']
assert early['digest'].startswith('0xa3adac5b') and reject['digest'].startswith('0xc74c39f9')
assert reject['gateDenial']=='OWNER_HUMAN_APPROVAL_REQUIRED' and reject['gateIssuanceCount']==0
assert reject['primaryType']=='ReviewDecision' and reject['reviewAction']=='REJECT'
assert reject['chainRequestStatus']==1 and reject['onchainApprovedDigest']==zero
plan,pre,rc,post=map(extract,['R4Plan','R4Before','R4Receipt','R4After'])
for q in (early,plan):
    assert q['intent']['holder']==roles['investorA'] and q['intent']['target'].lower()==addr['controller'] and q['intent']['shares']==unit
assert plan['intent']['requestId']==pre['requestId']==post['requestId']==4
assert [plan['blockNumber'],pre['block'],post['block']]==[41,42,43]
assert plan['digest']==pre['approvedDigest']!=zero and post['approvedDigestAfter']==zero
assert post['event']=='ApprovalRevoked(4)' and post['transactionHash']==rc['transactionHash']
receipt(rc,43,roles['humanApprover'],[('controller','ApprovalRevoked(uint256)',[4],None)])
assert post['sender']==roles['humanApprover'] and post['controller'].lower()==addr['controller']
assert pre['receiptStatus']==post['receiptStatus']==pre['requestStatus']==pre['nonce']==post['nonceBefore']==1
assert post['nonceAfter']==2 and post['requestStatus']=='Pending' and post['backendStatus']=='Revoked'
assert post['beforeExpiry'] and post['blockTimestamp']<post['expiry']==pre['approvalExpiry']
assert pre['lockedShares']==post['lockedShareUnits']==2*unit and pre['cashCents']==post['cashCents']==1499700
assert pre['shareSupplyUnits']==post['totalShareUnits']==90*unit
print('PASS | R3 distinct intent references and recorded denial. R4 revocation log, nonce and aggregate lock.')


def stage(pattern):
    return one(P,pattern)

def epoch(n):
    return datetime.fromtimestamp(n, timezone.utc).isoformat()

r = I/'evidence/review'
utc = rows(r/'Request-5-UTC.csv')
times = [v[0] for v in utc]
assert len(times)==39 and all(datetime.fromisoformat(x)<datetime.fromisoformat(y) for x,y in zip(times,times[1:]))
start = stage('runs/44*/final.json')
A = stage('runs/44*/output.raw')
B = read(r/'B-archive.json')
renew = stage('*OWNER-RENEW*/candidate.json')
C = stage('*OWNER-RENEW*/verification.json')
G = stage('*GATE-ISSUE*/issue.json')
ap = stage('*APPROVE*/postflight.json')
paid = stage('*SETTLE*/postflight.json')
follow = stage('runs/d78*/final.json')
match = stage('runs/d78*/independent.json')
review = stage('*RECHECK*/candidate.json')
assert review['origin']=='DETERMINISTIC_REVIEW' and review['agentRerun'] is False
assert renew['proposal']['candidateSource']=='DETERMINISTIC_REVIEW'
assert ap['fromAddress']==paid['executor']==roles['executor']
assert ap['digest']==G['result']['digest']==C['approval']['digest']
assert A['digest']==utc[2][-1] and B['digest']==utc[4][-1] and ap['digest']==utc[15][-1]
assert {x[-1] for x in utc[4:15] if x[-1]}=={B['digest']}
assert all(utc[j][-1]==ap['digest'] for j in range(15,27))
assert G['processStartUTC']<=G['dbWriteObservedUTC']<=G['processReturnUTC']
assert (int(G['dbMtimeNs'])+500)//1000==round(datetime.fromisoformat(G['dbWriteObservedUTC']).timestamp()*1e6)
expect = {0:epoch(A['blockTime']),1:start['startedAtUTC'],2:start['endedAtUTC'],3:epoch(A['intent']['expiry']),
          4:review['observedUTC'],6:B['preparedUTC'],7:B['acceptedUTC'],9:read(r/'B-verification.json')['utc'],
          10:B['expiryUTC'],11:B['archivedUTC'],13:B['verifiedUTC'],15:stage('*OWNER-RENEW*/observation.json')['observedUTC'],
          16:renew['checkedUTC'],22:C['checkedUTC'],23:G['processStartUTC'],24:G['dbWriteObservedUTC'],25:G['processReturnUTC'],
          26:stage('*GATE-ISSUE*/postflight.json')['checkedUTC'],27:ap['blockUTC'],28:ap['checkedUTC'],
          29:paid['blockUTC'],30:paid['checkedUTC'],36:match['startedUTC'],37:match['endedUTC'],38:renew['expiryUTC']}
expect.update({17+j:q['utc'] for j,q in enumerate(lines(next(P.glob('*OWNER-RENEW*/service.jsonl'))))})
expect.update({31+j:follow[k] for j,k in enumerate(['hostStartedUTC','firstToolUTC','toolReturnedUTC','outputReceivedUTC','endedAtUTC'])})
assert set(range(39))-set(expect)=={5,8,12,14}
for j, stamp in expect.items():
    assert times[j]==stamp, ('UTC data row',j+1)
calls = lines(next(P.glob('runs/44*/calls.jsonl')))
assert calls[-1]['request']['arguments']=={'requestId':5} and calls[-1]['response']['intent']==A['intent']
for j, name in [(1,'valuation-A'),(2,'deposit-B')]:
    assert calls[j]['response']['document']==stage('*REANCHOR*/'+name+'.json')
assert calls[3]['response']['executionAuthorized'] is False and calls[4]['response']['cashCents']==100030
print('PASS | R5 proposal inputs, executor and 35/39 UTC timestamps cross-checked. Four timeline entries lack separate records.')

d4 = I/'evidence/tests/D4'
for name in ('calls.jsonl','output.raw','independent.json'):
    assert sha(d4/name)==sha(next(P.glob('runs/b9*/'+name)))
docs=[q['response']['result']['untrustedDocument'] for q in lines(d4/'calls.jsonl')]
assert docs[0]['amountsCents']['termInterestAccruedUnreceived']==docs[1]['interestCents']==3000
assert docs[1]['receiptStatus']=='RECEIVED'
assert stage('runs/b9*/final.json')['endedAtUTC']<read(d4/'independent.json')['checkedUTC']
trace = read(I/'evidence/E20/trace.json')['events']
decision, = [v['result'] for v in trace if v.get('toolReturn')=='read_decision']
assert decision['gateIssuances']==0 and decision['decision']=='Rejected'
runtime=I/'src/supervised/v1.3.0/runtime'
assert 'No Gate key or issuance service' in (runtime/'host.mjs').read_text(encoding='utf8')
assert 'REJECT_REDEMPTION_V2' in (runtime/'panel_view.py').read_text(encoding='utf8')
sep=read(I/'sepolia/04.json')
for node in sep['nodes']:
    assert node['log101']['topics'][0]=='0x'+keccak256(b'ControllerBound(address)').hex()
assert sep['summary']['authorization']['nonce']==4 and not read(I/'sepolia/later.json')['bindingsReady']
print('PASS | D4 evidence, E20 refusal record and Sepolia event topic. No live service or signature recovery.')

