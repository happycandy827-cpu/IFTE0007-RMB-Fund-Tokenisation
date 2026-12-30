"""One private, temporary file relay to the existing read-only RequestSession."""
import json, os, time, sys, subprocess as sp, hashlib
from pathlib import Path
from agent_batch1 import run_log as log
from agent_batch1.tools import _json
from agent_batch3.reviewed_request_v3 import _reviewed
from agent_batch3.post_request import _Capture, RequestSession
from agent_batch3.reviewed_request import _ReadOnly
here=Path(__file__).resolve().parent
work=Path('<session-directory>')
anchor=here.parent/'S04-POST-V3-20261218T185405Z/post'
tx='0x55fe9d82091d5feb118001e420e623e2f92c3905568af5dc37120e7601a41f4c'
block='0xf7f1039491301a3bafdd270c9e30e3b3551534aa4326a4f75123a95fa1c5439e'
cutoff=1797624330
def read(path):return _json(path.read_bytes())
def store(path,obj):log.save(path,log.encode(obj))
def now():return int(time.time())
def pid():return int(sp.check_output(['/usr/sbin/lsof','-nP','-iTCP:8545','-sTCP:LISTEN','-t']))
before=read(here/'preflight.json')
assert __debug__ and not (here/'run-id').exists() and before['status']=='MATCH'
assert pid()==before['pid']==read(anchor/'ACCEPTANCE.json')['originalPid']
assert now()+600<cutoff and before['head']['hash']==block and before['head']['transactions']==[tx]
raw=(here/'session-rpc.jsonl').open('xb')
class Trace(_ReadOnly):
    def call(self,method,params):
        value=super().call(method,params)
        raw.write(log.encode(dict(utc=log.utc(),method=method,params=params,result=value)))
        raw.flush()
        return value
def capture():
    r=_reviewed()
    assert r['policy']['livePermit'] is None and r['base']['book']['nextRequestId']==5
    r['policy']=dict(r['policy'],livePermit=dict(txHash=tx,blockHash=block))
    c=_Capture(r,Trace(r['rpc']),now,fixture=False)
    assert c.rid==5 and c.expiry==cutoff and c.tip==before['head'] and c.inspect(5)==before['state']
    return c
cap=capture()
session=RequestSession(cap)
run=log.begin(log.HOSTED,(here/'task-template.txt').read_bytes().rstrip(b'\n'),profile=session)
rid=run.name
log.save(here/'run-id',rid.encode())
store(run/'before.json',dict(utc=log.utc(),pid=pid(),head=cap.tip,deadline=cutoff,requestId=cap.rid))
log.save(work/'active',rid.encode())
print('READY',rid,log.utc(),cutoff-now(),flush=True)
def reply(i,code,msg):
    temp=work/f'{i}.temp'
    store(temp,dict(exitCode=code,text=msg))
    os.rename(temp,work/f'{i}.reply')
try:
    failed=False
    answer=None
    index=None
    for i in range(16):
        q=work/f'{i}.in'
        while not q.exists() and now()<cutoff:time.sleep(.08)
        if not q.exists():break
        client,name,arg=read(q)
        assert client==rid
        log.save(run/f'input-{i:02}.json',q.read_bytes())
        if name=='record_output':
            answer=arg.encode()
            index=i
            break
        try:
            assert not failed and name in {t['name'] for t in session.defs}
            args=_json(arg)
            value=session.dispatch(name,args)
            code=0
        except Exception as exc:
            failed=True
            value={'error':getattr(exc,'code',str(exc)),'executionAuthorized':False}
            code=1
        text=log.encode(value).decode().rstrip('\n')
        log.record(rid,log.HOSTED,dict(name=name,arguments=_json(arg) if not failed else arg),value,code,profile=session)
        log.save(run/f'return-{i:02}.json',text.encode()+b'\n')
        reply(i,code,text)
        if failed:continue
    log.save(work/'closed',log.utc().encode())
    result=log.finish(rid,log.HOSTED,answer,0 if answer else 1,profile=session)
    if answer is not None:reply(index,0,log.sha(answer))
    print('RECORDED',result['validation'],flush=True)
    independent=dict(runId=rid,status='STOP',executionAuthorized=False,gate='Not reached',execution='Not reached')
    try:
        assert answer is not None and log.sha(answer)==result['outputSHA256']
        obj=_json(answer)
        assert obj['executionAuthorized'] is False
        second=capture()
        snap=second.inspect(5)['snapshot']
        request=snap['request']
        v=snap['valuation']
        book=second.state['book']
        balances=snap['balances']
        assert request['status']==1 and request['nextNonce']==0 and request['shares']==10**9
        assert request['recipient']==request['holder']==snap['roles']['investorA']=='0xffcf8fdee72ac11b5c542428b35eef5769c409f0'
        assert v['version']==3 and v['evidenceHash']=='0x3153f33edf7b80fe06ce38b167b61ab66be6760b16df14f3afd759ab328f1821'
        assert v['validUntil']==1797638400 and 1797552000<=snap['block_time']<cutoff
        assert balances['cashBookCents']==balances['cashTokenCents']==1499700 and balances['lockedShareUnits']==3000000000
        assert book['netAssetsCents']==9002700 and balances['totalShareUnits']==90000000000
        nav=book['netAssetsCents']*10**12//balances['totalShareUnits']
        cents=request['shares']*nav//10**12
        assert nav==v['navE8']==100030000 and cents==100030
        status=result['validation']['status']
        if obj['decision']=='WAIT_FOR_HUMAN_REVIEW':
            assert not failed and status=='REVIEW_ONLY' and all(obj[k]==val for k,val in second.candidate.items())
            intent=obj['intent']
            assert intent['requestId']==5 and intent['shares']==request['shares'] and intent['cashCents']==cents
            assert intent['recipient']==request['recipient'] and intent['nonce']==0 and intent['valuationVersion']==3
            assert intent['evidenceHash']==v['evidenceHash'] and intent['expiry']==min(v['validUntil'],snap['block_time']+3600)==cutoff
        else:assert status=='VALID_STOP_ONLY' and obj['decision']=='STOP_ESCALATE'
        assert pid()==before['pid']
        second.stable()
        independent.update(status=status,observedUTC=log.utc(),shares=request['shares'],recipient=request['recipient'],
                           businessNonce=request['nextNonce'],valuation=v,reviewExpiry=cutoff,navE8=nav,computedCents=cents)
    except Exception as ex:
        independent.update(error=getattr(ex,'code',str(ex) or type(ex).__name__),observedUTC=log.utc())
    finally:
        after=cap.reader._rpc('eth_getBlockByNumber',['latest',False])
        at=time.time()
        store(run/'after.json',dict(utc=log.utc(),epoch=at,head=after,matchesBefore=after==before['head']))
        if after!=before['head'] or at>=cutoff:independent.update(status='STOP',error='STALE_REVIEW' if at>=cutoff else 'HEAD_CHANGED')
        store(run/'independent.json',independent)
        print(independent,flush=True)
finally:
    if not (work/'closed').exists():log.save(work/'closed',log.utc().encode())
    raw.close()
