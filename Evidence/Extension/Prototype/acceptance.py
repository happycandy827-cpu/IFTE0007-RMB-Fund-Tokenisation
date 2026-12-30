"""Synthetic Phase 3 tests. No connection to any other project component."""
from pathlib import Path
import sys,csv,json,hashlib,collections
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,str(Path(__file__).resolve().parent))
from gate_b import Gate,U,DAY,START,state,tag,envelope,POLICY
def require(ok,what):
    if not ok:raise AssertionError(what)
def scenario(step):
    s=state()
    s['approved_sources']={'V1':dict(id='V1',kind='valuation',asof=START,until=START+DAY,interest=3000,next=1),
        'V2':dict(id='V2',kind='valuation',asof=START,until=START+DAY,interest=3000,next=2),
        'D1':dict(id='D1',kind='maturity',claim='term',asof=START+7*DAY,until=START+8*DAY,received=True),
        'D2':dict(id='D2',kind='maturity',claim='overnight',asof=START+DAY,until=START+8*DAY,received=True)}
    # Preloaded synthetic authorisation fixtures. No live or simulated signing service.
    s['attestations']=[tag(['approve',dict(id=1,payee='A',units=1000*U,fen=100030,version=1,evidence='V1',nonce=0,deadline=START+1500)]),
      tag(['approve',dict(id=2,payee='A',units=1000*U,fen=100030,version=2,evidence='V2',nonce=0,deadline=START+2000)]),
      tag(['recordMaturity',dict(source='D1',claim='term',fen=5503000,to='Controller',version=1,nonce=0)]),
      tag(['recordMaturity',dict(source='D2',claim='overnight',fen=2000000,to='Controller',version=1,nonce=0)])]
    if step in ['mintSetup']:return s
    s['minted']=2500000
    if step=='approveAllowance':return s
    if step=='fundSetup':s['allowance']=2500000;return s
    s.update(stage='Funded',book=2500000,token=2500000,overnight=2000000,term=5500000,assets=10000000)
    if step=='open':return s
    s.update(stage='Open',free={'A':60000*U,'B':40000*U},supply=100000*U,opened=START+200)
    if step=='publishValuation':return s
    s.update(version=1,evidence='V1',until=START+DAY,nav=100030000,assets=10003000,interest=3000,last_date=START)
    if step=='recordMaturity':s.update(wall=START+7*DAY+500,block=START+7*DAY+499)
    if step=='resumeRequests':s['paused']=True
    if step not in ('approve','cancel','revoke','settle'):return s
    s['free']['A']-=1000*U;s.update(next_id=2,locked=1000*U)
    s['orders'][1]=dict(holder='A',units=1000*U,status='Pending',nonce=0,approval=None)
    if step in ['revoke','settle']:
        s['orders'][1].update(nonce=1,approval=values('approve',s),issued=True)
    return s
def values(a,s):
    if a=='settle':return dict(id=1,approval=tag(s['orders'][1]['approval']))
    return dict(mintSetup=dict(to='F1',fen=2500000),approveAllowance=dict(spender='Controller',fen=2500000),
        fundSetup=dict(funder='F1',to='Controller',fen=2500000),open=dict(A=60000*U,B=40000*U),
        publishValuation=dict(source='V1',version=1,interest=3000,until=START+DAY),
        request=dict(units=1000*U,payee='A',version=1,evidence='V1'),cancel=dict(id=1),revoke=dict(id=1),
        approve=dict(id=1,payee='A',units=1000*U,fen=100030,version=1,evidence='V1',nonce=0,deadline=START+1500),
        pauseRequests={},resumeRequests={},recordMaturity=dict(source='D1',claim='term',fen=5503000,to='Controller',version=1,nonce=0))[a]
def normal(s,a):
    x=deepcopy(s)
    if a=='mintSetup':x['minted']=2500000
    elif a=='approveAllowance':x['allowance']=2500000
    elif a=='fundSetup':x.update(stage='Funded',allowance=0,book=2500000,token=2500000,term=5500000,overnight=2000000,assets=10000000)
    elif a=='open':x.update(stage='Open',opened=s['block'],free={'A':60000*U,'B':40000*U},supply=100000*U)
    elif a=='publishValuation':x.update(last_date=START,nav=100030000,assets=10003000,interest=3000,version=1,evidence='V1',until=START+DAY)
    elif a=='request':
        x['free']['A']=59000*U;x.update(next_id=2,locked=1000*U)
        x['orders'][1]=dict(holder='A',units=1000*U,status='Pending',nonce=0,approval=None)
    elif a=='approve':x['orders'][1].update(approval=values('approve',s),issued=True,nonce=1)
    elif a=='revoke':x['orders'][1].update(approval=None,nonce=2)
    elif a=='cancel':
        x['orders'][1].update(approval=None,status='Cancelled');x['free']['A']=60000*U;x['locked']=0
    elif a=='settle':
        x['orders'][1].update(approval=None,status='Settled');x['paid']['A']=100030
        x.update(book=2399970,token=2399970,assets=9902970,locked=0,supply=99000*U)
    elif a=='recordMaturity':x.update(term=0,interest=0,book=8003000,token=8003000,minted=8003000,until=0,maturity_nonce=1)
    elif a in ('pauseRequests','resumeRequests'):x['paused']=a=='pauseRequests'
    else:raise ValueError(a)
    return x
def plan(g,a,params=None,actor=None):
    st=g.snapshot();who=actor or ('A' if POLICY[a][1]=='holder' else POLICY[a][1])
    return envelope(st,a,who,values(a,st) if params is None else params)
def person(c):return c['actor'] if POLICY[c['action']][2]=='self' else POLICY[c['action']][2]
def attempt(g,c,**kw):
    return g.execute(c,c['actor'],g.confirm(c,person(c),'CONFIRM'),**kw)
records=[]
def add(id,a,label,inputs,expected,actual):
    records.append(dict(id=id,scope='PHASE_3_OFFLINE_SIMULATION',action=a,condition=label,inputs=inputs,expected=expected,actual=actual,passed=expected==actual))
def matrix():
    for i,a in enumerate(POLICY,1):
        for j,(label,code) in enumerate([('valid','APPLIED'),('missing','NO_REVIEW'),('wrong caller','ROLE'),
          ('wrong reviewer','REVIEWER'),('refused','REFUSED'),('wrong target','SCOPE'),('wrong function','SCOPE'),
          ('invalid fields','PARAMETERS'),('changed after consent','CHANGED'),('expired consent','TIME'),
          ('unconfirmed state','RECONCILE'),('replay after success','CONSUMED'),('new consent after refusal','APPLIED')],1):
            s=scenario(a);g=Gate(s);c=plan(g,a)
            if label=='wrong target':c['target']='Elsewhere'
            if label=='wrong function':c['function']='other'
            if label=='invalid fields':c['params']['foreign']=1
            caller='Unknown' if label=='wrong caller' else c['actor']
            sign='Guest' if label=='wrong reviewer' else person(c)
            if label=='unconfirmed state':g.advance(known=False)
            if label=='new consent after refusal':
                require(g.execute(c,caller,g.confirm(c,sign,'DECLINE'))=='REFUSED' and not g.calls,a)
            t=None if label=='missing' else g.confirm(c,sign,'DECLINE' if label=='refused' else 'CONFIRM')
            if label=='changed after consent':c['params']['foreign']=1
            if label=='expired consent':g.advance(wall=c['expires'])
            if label=='replay after success':require(g.execute(c,caller,t)=='APPLIED',a)
            pre=g.snapshot();calls=g.calls;out=g.execute(c,caller,t)
            after=normal(pre,a) if code=='APPLIED' else pre
            add(f'B{i:02}-{j:02}',a,label,dict(before=pre,call=c,principal=caller,ticket=t,events=g.events),
                dict(code=code,dispatch_delta=int(code=='APPLIED'),after=after),
                dict(code=out,dispatch_delta=g.calls-calls,after=g.snapshot()))
def more():
    for i,(a,delta,bad,reason) in enumerate([
        ('mintSetup',{},dict(fen=2500001),'PARAMETERS'),('approveAllowance',{},dict(spender='B'),'PARAMETERS'),
        ('fundSetup',dict(allowance=1),{},'FUNDING'),('open',{},dict(A=60001*U),'PARAMETERS'),
        ('publishValuation',{},dict(source='missing'),'SOURCE'),('request',{},dict(payee='B'),'PARAMETERS'),
        ('request',dict(paused=True),{},'REQUEST'),('request',{},dict(units=1),'REQUEST'),
        ('request',dict(until=START+1000),{},'VALUATION'),('cancel',{},dict(id=72),'NOT_PENDING'),
        ('approve',{},dict(fen=100031),'PARAMETERS'),('approve',{},dict(nonce=1),'PARAMETERS'),
        ('approve',{},dict(deadline=START+1000),'AUTH_TIME'),('approve',dict(gate_online=False),{},'ISSUE_SCOPE'),
        ('settle',dict(token=100029),{},'CASH'),('settle',dict(book=100029,assets=7603029),{},'CASH'),
        ('settle',dict(incident=True),{},'CASH'),('settle',dict(version=2),{},'AUTHORITY'),
        ('resumeRequests',dict(incident=True),{},'INCIDENT'),('pauseRequests',dict(paused=True),{},'INTAKE'),
        ('revoke',{},dict(id=11),'NOT_PENDING'),('recordMaturity',{},dict(fen=5503001),'PARAMETERS'),
        ('recordMaturity',dict(gate_online=False),{},'MATURITY'),
        ('cancel',{},None,'OWNER'),('request',{},dict(version=3),'PARAMETERS'),
        ('approve',dict(attestations=[]),{},'ATTESTATION'),('recordMaturity',dict(attestations=[]),{},'ATTESTATION'),
        ('recordMaturity',{},dict(nonce=1),'PARAMETERS'),('approve',{},dict(deadline=START+1600),'ATTESTATION'),
        ('settle',dict(wall=START+1500),{},'AUTHORITY'),('request',dict(bound=False),{},'BINDING'),
        ('publishValuation',dict(block=START+1001),{},'TIME')],1):
        s=scenario(a);s.update(delta);g=Gate(s);c=plan(g,a,actor='B' if bad is None else None);c['params'].update(bad or {})
        result=attempt(g,c)
        add(f'F{i:02}',a,'business boundary',dict(before=s,call=c,events=g.events),[reason,0,s],[result,g.calls,g.snapshot()])
def recovery():
    for index,pre in enumerate([False,True],1):
        s=scenario('settle' if pre else 'approve')
        if not pre:s['orders'][1]['external_receipt']='fixture-issued'
        g=Gate(s);old=plan(g,'settle' if pre else 'approve')
        g.advance(wall=START+1500,block=START+1500)
        out=[attempt(g,plan(g,old['action'],old['params']))]
        g.advance(gate_online=False)
        out.append(attempt(g,plan(g,'cancel')))
        released=g.snapshot();out.extend([released['free']['A'],released['locked'],released['orders'][1]['status']])
        g.advance(gate_online=True)
        out.append(attempt(g,plan(g,'publishValuation',dict(source='V2',version=2,interest=3000,until=START+DAY))))
        q=dict(previous=1,units=1000*U,payee='A',version=1,evidence='V1')
        out.append(attempt(g,plan(g,'request',q)))
        q.update(version=2,evidence='V2')
        out.append(g.execute(plan(g,'request',q),'A'))
        out.append(attempt(g,plan(g,'request',q)))
        out.append(attempt(g,plan(g,'request',q)))
        out.append(attempt(g,plan(g,old['action'],old['params'])))
        fresh=dict(id=2,units=1000*U,payee='A',version=2,evidence='V2',fen=100030,deadline=START+2000,nonce=0)
        call=plan(g,'approve',fresh)
        out.append(g.execute(call,'X1'));out.append(attempt(g,call))
        out.append(attempt(g,plan(g,'settle',dict(id=2,approval=tag(fresh)))))
        final=g.snapshot();out.extend([final['orders'][1]['status'],final['orders'][2]['status'],final['prior_links'][1],final['paid']['A'],final['supply'],final['locked']])
        add('R0'+str(index),'renewal','post-approval expiry' if pre else 'pre-approval expiry',
            dict(before=s,old_call=old,after_release=released,new_order=q,fresh=fresh,final=final,events=g.events),
            ['AUTHORITY' if pre else 'AUTH_TIME','APPLIED',60000*U,0,'Cancelled','APPLIED','PARAMETERS','NO_REVIEW','APPLIED','OLD_REQUEST','NOT_PENDING','NO_REVIEW','APPLIED','APPLIED','Cancelled','Settled',2,100030,99000*U,0],out)
    for n,(op,loss) in enumerate([('settle','applied'),('settle','absent'),('approve','applied'),('approve','absent')],3):
        s=scenario(op);g=Gate(s);c=plan(g,op);cancel=plan(g,'cancel')
        out=[attempt(g,c,fixture_loss=loss),g.snapshot()['known'],attempt(g,c),attempt(g,cancel),g.calls]
        valid=normal(s,op) if loss=='applied' else s
        out.extend([g.reconcile(None,'K1'),g.reconcile(valid,'A'),g.reconcile(dict(valid,book=1),'K1'),g.reconcile(valid,'K1')])
        out.extend([attempt(g,cancel),g.snapshot()['paid']['A'],g.snapshot()['locked']])
        paid=op=='settle' and loss=='applied'
        add(f'R{n:02}',op,'reply lost / '+loss,dict(before=s,attempt=c,observed=valid,events=g.events,after=g.snapshot()),
          ['RECONCILE',False,'RECONCILE','RECONCILE',1,'RECONCILE','DENIED','RECONCILE','RESOLVED','NOT_PENDING' if paid else 'APPLIED',100030 if paid else 0,0],out)
    s=scenario('settle');g=Gate(s);c=plan(g,'settle');t=g.confirm(c,person(c),'CONFIRM')
    with ThreadPoolExecutor(max_workers=2) as pool:res=sorted(pool.map(lambda _:g.execute(c,'X1',t),range(2)))
    add('R07','settle','concurrent attempts',dict(before=s,call=c,events=g.events),[['APPLIED','CONSUMED'],1,100030],[res,g.calls,g.snapshot()['paid']['A']])
    s=scenario('settle');g=Gate(s);cancel=plan(g,'cancel');pay=plan(g,'settle');t=g.confirm(pay,'R1','CONFIRM')
    ans=[attempt(g,cancel),g.execute(pay,'X1',t),g.calls,g.snapshot()['paid']['A']]
    add('R08','cancel','cancellation wins race',dict(before=s,cancel=cancel,pay=pay,events=g.events),['APPLIED','CHANGED',1,0],ans)
    s=scenario('settle');g=Gate(s);c=plan(g,'settle')
    ans=[attempt(g,plan(g,'pauseRequests')),attempt(g,c),g.snapshot()['paused'],g.snapshot()['paid']['A']]
    add('R09','pauseRequests','intake pause is not a payment halt',dict(before=s,call=c,events=g.events),['APPLIED','APPLIED',True,100030],ans)
    s=scenario('recordMaturity');s.update(block=START+DAY+300,wall=START+DAY+301)
    g=Gate(s);c=plan(g,'recordMaturity',dict(source='D2',claim='overnight',fen=2000000,to='Controller',version=1,nonce=0))
    ans=[attempt(g,plan(g,'recordMaturity')),attempt(g,c),attempt(g,c),attempt(g,plan(g,'request')),g.calls]
    after=g.snapshot();ans.extend([after[k] for k in ['term','overnight','interest','assets','token','book','until']])
    add('R10','recordMaturity','overnight only, no double credit',dict(before=s,events=g.events,after=after),
        ['ARRIVAL','APPLIED','MATURITY','VALUATION',1,5500000,0,3000,10003000,4500000,4500000,0],ans)
    s=scenario('mintSetup');g=Gate(s)
    steps='mintSetup approveAllowance fundSetup open publishValuation request approve settle'.split()
    seq=[attempt(g,plan(g,x)) for x in steps];end=g.snapshot()
    add('R11','lifecycle','eight linked synthetic transitions',dict(before=s,events=g.events,final=end),
        ['APPLIED']*8+[8,2399970,100030,99000*U,0,9902970],seq+[g.calls,end['book'],end['paid']['A'],end['supply'],end['locked'],end['assets']])
    s=scenario('settle');g=Gate(s);old=plan(g,'settle')
    seq=[attempt(g,plan(g,'revoke')),attempt(g,old),attempt(g,plan(g,'approve')),attempt(g,plan(g,'cancel'))]
    end=g.snapshot()
    add('R12','revoke','revocation does not release escrow, invalidates prior approval',dict(before=s,events=g.events,after=end),
        ['APPLIED','AUTHORITY','PARAMETERS','APPLIED',2,60000*U,0],seq+[end['orders'][1]['nonce'],end['free']['A'],end['paid']['A']])
    # A fresh valuation removes the receivable. The old price must not carry forward.
    s=scenario('settle')
    s['approved_sources']['V2']['interest']=0
    fresh=dict(id=2,payee='A',units=1000*U,version=2,evidence='V2',nonce=0,fen=100000,deadline=START+2200)
    s['attestations'].append(tag(['approve',fresh]))
    g=Gate(s);g.advance(wall=START+1501,block=START+1501)
    seq=[attempt(g,plan(g,'settle')),attempt(g,plan(g,'cancel')),
         attempt(g,plan(g,'publishValuation',dict(source='V2',version=2,interest=0,until=START+DAY))),
         attempt(g,plan(g,'request',dict(previous=1,units=1000*U,payee='A',version=2,evidence='V2'))),
         attempt(g,plan(g,'approve',dict(fresh,fen=100030))),attempt(g,plan(g,'approve',fresh)),
         attempt(g,plan(g,'settle',dict(id=2,approval=tag(fresh))))]
    end=g.snapshot()
    add('R13','renewal','new valuation changes the quote',dict(before=s,events=g.events,final=end),
        ['AUTHORITY','APPLIED','APPLIED','APPLIED','PARAMETERS','APPLIED','APPLIED',100000,100000000,9900000],seq+[end['paid']['A'],end['nav'],end['assets']])
    s=scenario('settle');s.update(incident=True,paused=True,gate_online=False,until=0)
    g=Gate(s);ans=[attempt(g,plan(g,'cancel')),g.snapshot()['free']['A'],g.snapshot()['locked'],g.calls]
    add('R14','cancel','known pending order, service off and intake paused',dict(before=s,events=g.events,after=g.snapshot()),['APPLIED',60000*U,0,1],ans)
    s=scenario('settle');g=Gate(s);c=plan(g,'settle');t=g.confirm(c,'R1','CONFIRM')
    ans=[g.execute(c,'X1',t,fixture_loss='absent'),g.reconcile(s,'K1'),g.execute(c,'X1',t),g.calls,attempt(g,c),g.calls,g.snapshot()['paid']['A']]
    add('R15','settle','definitively absent, old ticket invalid, new consent required',dict(before=s,events=g.events,after=g.snapshot()),['RECONCILE','RESOLVED','CONSUMED',1,'APPLIED',2,100030],ans)

if __name__=='__main__':
    folder=Path(sys.argv[1]);folder.mkdir(exist_ok=False);matrix();more();recovery()
    with (folder/'observations.jsonl').open('x') as trace,(folder/'index.csv').open('x',newline='') as idx:
        w=csv.writer(idx);w.writerow(['ID','action','condition','expected','observed','match','JSONL line'])
        for i,r in enumerate(records,1):
            trace.write(json.dumps(r,sort_keys=True)+'\n')
            def label(x):return x['code'] if isinstance(x,dict) else json.dumps(x)
            w.writerow([r['id'],r['action'],r['condition'],label(r['expected']),label(r['actual']),r['passed'],i])
    bad=[x['id'] for x in records if not x['passed']]
    print('PHASE 3 SIMULATED ONLY',len(records),'rows, mismatched IDs:',bad)
    require(not bad,'See observations')

