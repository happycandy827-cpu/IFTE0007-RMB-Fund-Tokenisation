"""Fixed original Ganache history. No user-selectable endpoints, addresses, calldata or transactions."""
from pathlib import Path
from datetime import datetime, timezone
import json, os, sys, subprocess, time, hashlib, http.client
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT))
from backend.eip712_offline import keccak256
RID='d78247b476864d5a9fea95fafb563b17'
RUN=HERE.parent/'runs'/RID
PARENT='44b0e99539b944f1a56bbb0ff8dd8c95'
TX=['0x7b3d5433a97aae27ff8c219aae8ec4d08246aeab38d1652e387afc749a52e4e8','0xf89820a5f81cae859eb73e0b56f7826f2077dd41bafa713813cb5862c5a0eff6']
BH=['0xc53da37bedc16b57ce4d32d5d35580eae922ec814753e3d32ba06b5aa8853a08',
    '0x5fb4d7bf3f49647e38bc328be844f22ad5baeaba8ed955d7f252288fc0dfd63d']
CTRL='0xd24e0999b5df9a9f7602e0a3f97005a586a766b5'
SHARE='0x5b597794fe6fd1a498ee07329edfd9948758c507'
CASH='0x2bb4224c331ff2331181deaac97b80e45024d4f8'
A='0xffcf8fdee72ac11b5c542428b35eef5769c409f0'
BASE=HERE.parent/'S04-POST-V3-20261218T185405Z/post'
if not __debug__: raise RuntimeError('checks required')
def now(): return datetime.now(timezone.utc).isoformat()
def read(p): return json.loads(p.read_bytes())
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,data):
    with p.open('xb') as h:
        h.write(data if isinstance(data,bytes) else (json.dumps(data,ensure_ascii=False,indent=2)+'\n').encode())
        h.flush()
        os.fsync(h.fileno())
def word(x): return (x if isinstance(x,int) else int(x,16)).to_bytes(32,'big').hex()
def data(method,arg=None):return '0x'+keccak256(method.encode())[:4].hex()+('' if arg is None else word(arg))
FIELDS=[
    ('request',CTRL,'redemptionRequests(uint256)',5),('controllerCash',CASH,'balanceOf(address)',CTRL),
    ('investorCash',CASH,'balanceOf(address)',A),('shareSupply',SHARE,'totalSupply()',None),
    ('controllerShares',SHARE,'balanceOf(address)',CTRL),('lockedShares',CTRL,'lockedShares()',None),
    ('cashBook',CTRL,'cashBookCents()',None),('netAssets',CTRL,'netAssetsCents()',None),
    ('navE8',CTRL,'navFromBookE8()',None),('valuation',CTRL,'currentValuation()',None),
    ('overnight',CTRL,'overnightPrincipalCents()',None),('term',CTRL,'termPrincipalCents()',None),
    ('accrued',CTRL,'accruedTermInterestCents()',None)]
def collect(log):
    pid=int(subprocess.check_output(['/usr/sbin/lsof','-nP','-iTCP:8545','-sTCP:LISTEN','-t']))
    files=subprocess.check_output(['/usr/sbin/lsof','-a','-p',str(pid),'-Fn'],text=True).splitlines()
    assert pid==read(BASE/'ACCEPTANCE.json')['originalPid'] and 'n'+str(ROOT/'.local-chain-stage03/LOCK') in files
    def rpc(method,params):
        assert method in ('eth_chainId','eth_getBlockByNumber','eth_getTransactionReceipt','eth_call')
        req=dict(id=len(log)+1,jsonrpc='2.0',method=method,params=params)
        record=dict(startedUTC=now(),request=req)
        log.append(record)
        c=http.client.HTTPConnection('127.0.0.1',8545,timeout=5)
        try:
            c.request('POST','/',json.dumps(req),{'Content-Type':'application/json'})
            res=c.getresponse()
            raw=json.loads(res.read())
            record.update(endedUTC=now(),http=res.status,response=raw)
            assert res.status==200 and raw['id']==req['id'] and raw.get('result') is not None, method
            return raw['result']
        finally:c.close()
    chain=rpc('eth_chainId',[])
    assert chain=='0x539'
    tip=rpc('eth_getBlockByNumber',['latest',False])
    blocks=[]
    for height in (49,50):
        tag=hex(height)
        block=rpc('eth_getBlockByNumber',[tag,False])
        assert block['hash']==BH[height-49] and block['transactions']==[TX[height-49]]
        rc=rpc('eth_getTransactionReceipt',[TX[height-49]])
        state={}
        for key,addr,method,arg in FIELDS:
            raw=rpc('eth_call',[dict(to=addr,data=data(method,arg)),tag])
            assert len(raw)==2+64*({'request':9,'valuation':7}.get(key,1))
            words=[raw[n:n+64] for n in range(2,len(raw),64)]
            if key=='request':
                state[key]=dict(zip(['holder','recipient','shares','status','nextNonce','approvedDigest',
                                    'approvedCashCents','approvedVersion','approvalExpiry'],
                                   ['0x'+v[24:] if j<2 else '0x'+v if j==5 else int(v,16) for j,v in enumerate(words)]))
            elif key=='valuation':
                state[key]=dict(zip(['pricingDateUTC','publishedAt','validUntil','version','navE8','evidenceHash','active'],
                                    ['0x'+v if j==5 else int(v,16) for j,v in enumerate(words)]))
            else: state[key]=int(raw,16)
        blocks.append(dict(height=height,hash=block['hash'],parentHash=block['parentHash'],
                           blockEpoch=int(block['timestamp'],16),receipt=rc,state=state))
    assert rpc('eth_getBlockByNumber',['latest',False])['hash']==tip['hash']
    return dict(source='ORIGINAL_GANACHE_LOOPBACK',chainId=int(chain,16),tip=int(tip['number'],16),tipHash=tip['hash'],
                observedUTC=now(),controller=CTRL,investorA=A,shareToken=SHARE,cashToken=CASH,
                requestId=5,blocks=blocks)

if __name__=='__main__':
    assert sys.argv[1:]==['probe']
    records=[]
    try:
        result=collect(records)
        print(json.dumps(dict(utc=now(),source=result['source'],tip=result['tip'],rpcCount=len(records),
                              historicalTags=[49,50],status='AVAILABLE')))
    except Exception as exc:
        write(HERE/'probe-failure.json',dict(utc=now(),error=repr(exc),calls=records))
        raise
