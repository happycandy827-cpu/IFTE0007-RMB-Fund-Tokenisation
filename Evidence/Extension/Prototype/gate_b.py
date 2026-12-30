"""Phase 3. Single-process policy simulator. No network, provider, key or payment code."""
from copy import deepcopy
from threading import RLock
from json import dumps
from hashlib import sha256

U=10**6
DAY=86400
START=20000*DAY
ROLES={'Funder':'F1','Executor':'X1','Publisher':'V1','Reviewer':'R1','Approver':'H1','Risk':'K1','Holder':'A'}
# function -> target, calling principal, distinct review principal (or holder self)
POLICY={
    'mintSetup':('Cash','F1','R1'),
    'approveAllowance':('Cash','F1','R1'),
    'fundSetup':('Controller','F1','R1'),
    'open':('Controller','X1','R1'),
    'publishValuation':('Controller','V1','R1'),
    'request':('Controller','holder','self'),
    'cancel':('Controller','holder','self'),
    'approve':('Controller','X1','H1'),
    'revoke':('Controller','H1','H1'),
    'settle':('Controller','X1','R1'),
    'pauseRequests':('Controller','X1','K1'),
    'resumeRequests':('Controller','X1','K1'),
    'recordMaturity':('Controller','X1','H1')}
class Stop(Exception):pass
def check(test,reason):
    if not test:raise Stop(reason)
def tag(obj):
    return sha256(dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def quote(q,nav):return q*nav//10**12
def state():
    return dict(instance='SIM-3',stage='Unfunded',bound=True,minted=0,allowance=0,book=0,token=0,
                assets=0,term=0,overnight=0,interest=0,supply=0,free={'A':0,'B':0},paid={'A':0,'B':0},
                locked=0,paused=False,version=0,evidence='',until=0,nav=0,opened=0,next_id=1,orders={},
                prior_links={},maturity_nonce=0,attestations=[],known=True,gate_online=True,wall=START+1000,block=START+998,
                approved_sources={},policy_version=1,incident=False)
def invariants(s):
    check(s['supply']==sum(s['free'].values())+s['locked'],'SUPPLY')
    check(s['locked']==sum(r['units'] for r in s['orders'].values() if r['status']=='Pending'),'ESCROW')
    check(s['assets']==sum(s[k] for k in ['term','overnight','book','interest']),'ASSETS')
    check(min(s['book'],s['token'],s['locked'],*s['free'].values())>=0,'NEGATIVE')
    check(s['minted']<=10003000,'CAP')
    if s['stage']!='Unfunded':
        check(s['minted']==s['token']+sum(s['paid'].values()),'CASH_SUPPLY')
def envelope(s,action,caller,params,ttl=120):
    target,_,_=POLICY[action]
    return dict(instance=s['instance'],policy_version=s['policy_version'],action=action,target=target,
                function='approve' if action=='approveAllowance' else action,actor=caller,
                params=deepcopy(params),expires=s['wall']+ttl)
def evaluate(s,call,principal,person):
    a=call['action'];p=call['params'];now=s['wall'];head=s['block']
    target,actor,reviewer=POLICY[a]
    check(set(call)=={'action','target','function','actor','instance','params','expires','policy_version'},'FORMAT')
    check(call['target']==target and call['instance']==s['instance'] and
          call['function']==('approve' if a=='approveAllowance' else a) and
          call['policy_version']==s['policy_version'],'SCOPE')
    check(principal==call['actor'] and (principal in s['free'] if actor=='holder' else principal==actor),'ROLE')
    check(person==(principal if reviewer=='self' else reviewer),'REVIEWER')
    check(head<=now and type(call['expires']) is int and now<call['expires']<=now+300,'TIME')
    check(s['known'],'RECONCILE')
    check(s['bound'],'BINDING')
    check(type(call['policy_version']) is int and isinstance(p,dict),'FORMAT')
    def exact(**expected):check(tag(p)==tag(expected),'PARAMETERS')
    def positive(n):check(type(n) is int and n>0,'QUANTITY')
    def active():
        check(s['version']>0 and s['evidence'] and now<s['until'] and head<s['until'],'VALUATION')
    def funded():
        check(s['stage']=='Unfunded','LIFECYCLE')
    if a=='mintSetup':
        funded();exact(to='F1',fen=2500000);check(s['minted']==0,'MINTED');s['minted']=2500000
    elif a=='approveAllowance':
        funded();exact(spender='Controller',fen=2500000)
        check(s['minted']==2500000 and not s['allowance'],'ALLOWANCE');s['allowance']=2500000
    elif a=='fundSetup':
        funded();exact(funder='F1',to='Controller',fen=2500000)
        check(s['minted']==s['allowance']==2500000 and s['token']==s['book']==s['supply']==0,'FUNDING')
        s.update(stage='Funded',allowance=0,book=2500000,token=2500000,term=5500000,overnight=2000000,assets=10000000)
    elif a=='open':
        exact(A=60000*U,B=40000*U)
        check(s['stage']=='Funded' and not s['supply'] and s['book']==s['token']==2500000 and not s['incident'],'LIFECYCLE')
        s.update(stage='Open',opened=head,free=dict(p),supply=100000*U)
    else:
        check(s['stage']=='Open','LIFECYCLE')
        if a=='publishValuation':
            src=s['approved_sources'].get(p.get('source'))
            check(src and src['kind']=='valuation' and src['next']==s['version']+1,'SOURCE')
            exact(source=src['id'],version=src['next'],interest=src['interest'],until=src['until'])
            check(src['asof']%DAY==0 and src['asof']<=head<=now<src['until']<=src['asof']+2*DAY and
                  src['asof']>=s.get('last_date',0) and src['interest'] in ([0,3000] if s['term'] else [0]),'SOURCE_TIME')
            s['assets']+=p['interest']-s['interest']
            s.update(last_date=src['asof'],version=p['version'],until=p['until'],evidence=p['source'],
                     interest=p['interest'],nav=s['assets']*10**12//s['supply'])
        elif a=='recordMaturity':
            src=s['approved_sources'].get(p.get('source'))
            check(src and src['kind']=='maturity' and src['received'] and src['asof']<=head<=now<src['until'],'ARRIVAL')
            claim=src['claim']
            check(claim in ('term','overnight') and head>=s['opened']+(7 if claim=='term' else 1)*DAY and
                  s[claim]>0 and (claim!='term' or s['interest']==3000) and s['gate_online'],'MATURITY')
            amount=s[claim]+(s['interest'] if claim=='term' else 0)
            exact(source=src['id'],claim=claim,fen=amount,to='Controller',version=s['version'],nonce=s['maturity_nonce'])
            check(tag([a,p]) in s['attestations'],'ATTESTATION')
            s[claim]=0;s['until']=0;s['maturity_nonce']+=1
            if claim=='term':s['interest']=0
            for k in ('token','book','minted'):s[k]+=amount
        elif a in ('pauseRequests','resumeRequests'):
            exact();check(s['paused']==(a=='resumeRequests'),'INTAKE')
            if a=='resumeRequests':check(not s['incident'],'INCIDENT')
            s['paused']=a=='pauseRequests'
        elif a=='request':
            active(); q=p['units'];positive(q);prev=p.get('previous')
            expected=dict(units=q,payee=principal,version=s['version'],evidence=s['evidence'])
            if 'previous' in p:
                positive(prev);old=s['orders'].get(prev)
                check(old and old['holder']==principal and old['status']=='Cancelled' and prev not in s['prior_links'],'OLD_REQUEST')
                expected['previous']=prev
            exact(**expected)
            check(not s['paused'] and q<=s['free'][principal] and quote(q,s['nav'])>0,'REQUEST')
            rid=s['next_id'];check(rid not in s['orders'],'ID_COLLISION')
            if prev:s['prior_links'][prev]=rid
            s['orders'][rid]=dict(holder=principal,units=q,status='Pending',nonce=0,approval=None)
            s['next_id']+=1;s['free'][principal]-=q;s['locked']+=q
        else:
            rid=p['id'];positive(rid);r=s['orders'].get(rid)
            check(r and r['status']=='Pending','NOT_PENDING')
            owner=r['holder'];q=r['units']
            if a=='cancel':
                exact(id=rid);check(principal==owner,'OWNER')
                r.update(status='Cancelled',approval=None);s['free'][owner]+=q;s['locked']-=q
            elif a=='revoke':
                exact(id=rid);check(r['approval'] is not None,'NO_APPROVAL')
                r['approval']=None;r['nonce']+=1
            elif a=='approve':
                active();value=quote(q,s['nav'])
                exact(id=rid,payee=owner,units=q,fen=value,version=s['version'],evidence=s['evidence'],nonce=r['nonce'],deadline=p['deadline'])
                check(s['gate_online'] and not r['approval'] and not r.get('issued'),'ISSUE_SCOPE')
                check(type(p['deadline']) is int and now<p['deadline']<=s['until'],'AUTH_TIME')
                check(0<value<=min(s['token'],s['book']) and s['token']==s['book'],'CASH')
                check(tag([a,p]) in s['attestations'],'ATTESTATION')
                r.update(approval=dict(p),issued=True);r['nonce']+=1
            elif a=='settle':
                active();v=r['approval'];check(v and v['deadline']>now and v['version']==s['version']
                      and v['evidence']==s['evidence'] and v['nonce']+1==r['nonce'],'AUTHORITY')
                value=quote(q,s['nav'])
                check(v['payee']==owner and v['units']==q and v['fen']==value and v['id']==rid,'ORDER')
                exact(id=rid,approval=tag(v))
                check(0<value<=s['token']==s['book'] and not s['incident'],'CASH')
                r.update(status='Settled',approval=None)
                s['locked']-=q;s['supply']-=q;s['assets']-=value;s['paid'][owner]+=value
                s['token']-=value;s['book']-=value
            else:raise Stop('UNSUPPORTED')
    invariants(s)
    return s

class Gate:
    """Trusted test harness supplies principals, state and decisions separately.
    No cryptographic identity, external signer, real token or persistent authority."""
    def __init__(self,s):
        self._s=deepcopy(s);self._review={};self._used=set();self._lock=RLock()
        self.events=[];self.calls=0;self._pending=None;self._epoch=0
    def snapshot(self):
        with self._lock:
            state_copy=deepcopy(self._s)
            if self._pending:state_copy['known']=False
            return state_copy
    def advance(self,**changes):
        # Harness only. No business caller can set these fields in an envelope.
        with self._lock:
            check(not self._pending,'RECONCILE')
            check(set(changes)<=set('wall block gate_online incident known'.split()),'CLOCK_FIELDS')
            check(all(changes.get(k,self._s[k])>=self._s[k] for k in ('wall','block')),'CLOCK_REVERSED')
            self._s.update(changes)
    def context(self):
        return tag([self._epoch,{k:v for k,v in self._s.items() if k not in ('wall','block')}])
    def confirm(self,call,person,decision):
        with self._lock:
            key='SIM-'+str(len(self._review)+1)
            self._review[key]=(person,decision,tag(call),self.context(),self._s['wall'])
            self.events.append(['SIMULATED_REVIEW',key,*self._review[key],deepcopy(call)])
            return key
    def execute(self,call,principal,ticket=None,*,fixture_loss=None):
        with self._lock:
            try:
                check(not self._pending and self._s['known'],'RECONCILE')
                check(ticket in self._review,'NO_REVIEW')
                check(ticket not in self._used,'CONSUMED')
                who,d,plan,ctx,t=self._review[ticket]
                check(d=='CONFIRM','REFUSED')
                call=deepcopy(call)
                check(tag(call)==plan and self.context()==ctx,'CHANGED')
                check(0<=self._s['wall']-t<300 and call['expires']<=t+300,'TIME')
                check(call['action'] in POLICY,'UNSUPPORTED')
                check(fixture_loss in (None,'applied','absent'),'BAD_FIXTURE')
                result=evaluate(deepcopy(self._s),call,principal,who)
            except (KeyError,TypeError,ValueError,AttributeError,ZeroDivisionError,Stop) as e:
                reason=str(e) if isinstance(e,Stop) else 'FORMAT'
                self.events.append(['BLOCKED',reason]);return reason
            self._used.add(ticket);self._epoch+=1;self.events.append(['ATTEMPT',ticket,plan])
            # The sole simulated execution boundary. No external effects.
            self.calls+=1
            if fixture_loss:
                self._pending=(ticket,deepcopy(result if fixture_loss=='applied' else self._s))
                self.events.append(['RECONCILE',ticket]);return 'RECONCILE'
            self._s=result;self.events.append(['APPLIED',ticket,tag(result)]);return 'APPLIED'
    def reconcile(self,observed,reviewer):
        with self._lock:
            if not self._pending or reviewer!='K1':return 'DENIED'
            key,truth=self._pending
            if observed is None or tag(observed)!=tag(truth):return 'RECONCILE'
            self._s=deepcopy(truth);self._pending=None;self._epoch+=1
            self.events.append(['RESOLVED',key,tag(truth)]);return 'RESOLVED'

