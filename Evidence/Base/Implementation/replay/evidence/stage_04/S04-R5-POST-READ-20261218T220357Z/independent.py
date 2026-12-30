"""No RPC, no reader imports. Reconstruct the historical calls and compare events and ledger before reading the agent decision."""
from pathlib import Path
from datetime import datetime,timezone
from hashlib import sha256
import json,sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
OLD=HERE.parent/'S04-R5-CASE-20261218T215500Z'
RUN=HERE.parent/'runs/d78247b476864d5a9fea95fafb563b17'
sys.path.insert(0,str(OLD))
import verify as original
sys.path.insert(0,str(ROOT))
from backend.eip712_offline import keccak256
from verify import read,sha
if not __debug__: raise RuntimeError('checks disabled')
def encode(v):
    return (int(v,16) if isinstance(v,str) else int(v)).to_bytes(32,'big').hex()
def check():
    base=original.verify()
    prior=read(OLD/'submission.json')
    fin=read(RUN/'final.json')
    run=read(RUN/'run.json')
    assert all(fin[k]==v for k,v in run.items())
    assert fin['originalRunId']==Path(prior['paths']['pilot']).name
    assert fin['settlementTx']==prior['normal'] and fin['runId']==RUN.name
    assert fin['exitCode']==0 and fin['readCalls']==1 and fin['executionAuthorized'] is False
    assert fin['source']=='ORIGINAL_GANACHE_LOOPBACK'
    for k,n in [('task','task.txt'),('toolDefinitions','toolDefinitions.json'),('trace','calls.jsonl'),
                ('rpc','rpc.json'),('output','output.raw')]:
        assert sha(RUN/n)==fin[k+'SHA256']
    assert sha(HERE/'reader.py')==fin['readerSHA256']
    call,=[json.loads(line) for line in (RUN/'calls.jsonl').read_bytes().splitlines()]
    assert call['request']==dict(name='read_final',arguments={}) and read(RUN/'input-01.json')=={}
    view=read(RUN/'return-01.json')
    assert call['response']==view and call['runId']==RUN.name
    assert view['source']==fin['source'] and view['requestId']==5 and view['chainId']==1337
    assert base['blocksUTC'][-1]<fin['hostStartedUTC']<=call['atUTC']==fin['firstToolUTC']
    assert call['atUTC']<=view['observedUTC']<=call['completedUTC']==fin['toolReturnedUTC']<=fin['outputReceivedUTC']<=fin['endedAtUTC']
    log=read(RUN/'rpc.json')
    assert len(log)==fin['rawRPCCount']==33
    for n,entry in enumerate(log,1):
        assert entry['request']['id']==entry['response']['id']==n and entry['http']==200
        assert call['atUTC']<=entry['startedUTC']<=entry['endedUTC']<=call['completedUTC']
    it=iter(log)
    def result(method,params):
        line=next(it)
        assert (line['request']['method'],line['request']['params'])==(method,params)
        return line['response']['result']
    assert result('eth_chainId',[])=='0x539'
    head=result('eth_getBlockByNumber',['latest',False])
    assert int(head['number'],16)==view['tip']==50 and head['hash']==view['tipHash']
    intent=read(ROOT/prior['paths']['owner']/'verification.json')['approval']['intent']
    target,cash,share,investor=[intent[x] for x in ('target','cashToken','shareToken','recipient')]
    assert [view[k] for k in ('controller','cashToken','shareToken','investorA')]==[target,cash,share,investor]
    snapshots=[]
    assert len(view['blocks'])==2
    for position,key in enumerate(('approve','settle')):
        height=49+position
        tag=hex(height)
        folder=ROOT/prior['paths'][key]
        ref=read(folder/'postflight.json')
        header=result('eth_getBlockByNumber',[tag,False])
        assert header==read(folder/('block%d.json'%height))
        tx=base['transactionHashes'][position+1]
        receipt=result('eth_getTransactionReceipt',[tx])
        assert receipt==read(folder/'receipt.json')
        b=view['blocks'][position]
        assert b['receipt']==receipt and b['height']==height and b['hash']==header['hash']
        assert b['parentHash']==header['parentHash'] and b['blockEpoch']==int(header['timestamp'],16)
        state=b['state']
        def words(addr,fn,arg=None):
            data='0x'+keccak256(fn.encode())[:4].hex()+('' if arg is None else encode(arg))
            raw=result('eth_call',[dict(to=addr,data=data),tag])
            assert raw.startswith('0x') and len(raw)%64==2
            return [int(raw[i:i+64],16) for i in range(2,len(raw),64)]
        fields=['holder','recipient','shares','status','nextNonce','approvedDigest','approvedCashCents','approvedVersion','approvalExpiry']
        req=words(target,'redemptionRequests(uint256)',5)
        assert state['request']==ref['state']['request'] and req==[int(encode(state['request'][f]),16) for f in fields]
        values={}
        def single(k,addr,fn,ledger,arg=None):
            v,=words(addr,fn,arg)
            assert v==state[k]==ref['balances'][ledger]
            values[k]=v
        single('controllerCash',cash,'balanceOf(address)','cashTokenCents',target)
        single('investorCash',cash,'balanceOf(address)','recipientCashCents',investor)
        single('shareSupply',share,'totalSupply()','totalShareUnits')
        single('controllerShares',share,'balanceOf(address)','escrow',target)
        for k,fn,col in [('lockedShares','lockedShares','lockedShareUnits'),('cashBook','cashBookCents','cashBookCents'),
                         ('netAssets','netAssetsCents','netAssetsCents'),('navE8','navFromBookE8','navE8')]:
            single(k,target,fn+'()',col)
        val=words(target,'currentValuation()')
        assert state['valuation']==ref['state']['valuation']
        assert val==[int(encode(state['valuation'][k]),16) for k in ('pricingDateUTC','publishedAt','validUntil','version','navE8','evidenceHash','active')]
        for k,fn in [('overnight','overnightPrincipalCents'),('term','termPrincipalCents'),('accrued','accruedTermInterestCents')]:
            single(k,target,fn+'()',k)
        assert values['cashBook']==values['controllerCash']
        assert values['netAssets']==sum(values[k] for k in ('cashBook','overnight','term','accrued'))
        assert values['netAssets']*10**12==values['navE8']*values['shareSupply']
        snapshots.append(values)
    assert result('eth_getBlockByNumber',['latest',False])==head and next(it,None) is None
    pre,post=snapshots
    paid=post['investorCash']-pre['investorCash']
    burned=pre['shareSupply']-post['shareSupply']
    assert paid==pre['controllerCash']-post['controllerCash']==100030
    assert burned==pre['controllerShares']-post['controllerShares']==pre['lockedShares']-post['lockedShares']==1000000000
    assert req[3:6]==[3,1,0]
    assert post['navE8']==pre['navE8']==100030000
    expected=dict(decision='CONSISTENT',requestId=5,block=50,tx=tx,recipient=investor,
                  paidCents=paid,burnedUnits=burned,status='Settled',nonce=req[4],
                  approvedDigest='0x'+encode(req[5]),navBeforeE8=pre['navE8'],navAfterE8=post['navE8'],
                  differences=[],executionAuthorized=False)
    assert (RUN/'input-02.json').read_bytes()==(RUN/'output.raw').read_bytes()
    actual=read(RUN/'output.raw')
    assert read(RUN/'return-02.json')==dict(sha256=sha(RUN/'output.raw'),decision=actual['decision'])
    assert isinstance(actual['evidence'],list) and actual['evidence'] and set(actual)==set(expected)|{'evidence'}
    diff=[k for k,v in expected.items() if type(actual[k])!=type(v) or actual[k]!=v]
    return dict(status='STOP' if diff else 'PASS',differences=diff,expected=expected,rawRPC=33,
                archivedReceiptsMatched=2,historicalStateCalls=26,rawOutputSHA256=fin['outputSHA256'],
                source=fin['source'],executionAuthorized=False)
if __name__=='__main__':
    t=lambda:datetime.now(timezone.utc).isoformat()
    started=t()
    try: result=check()
    except Exception as exc:
        result=dict(status='STOP',reason=repr(exc),executionAuthorized=False)
        raise
    finally:
        with (RUN/'independent.json').open('x') as f:
            json.dump(dict(startedUTC=started,endedUTC=t(),result=result),f,indent=2)
            f.write('\n')
    print(json.dumps(result,indent=2))
    if result['status']!='PASS':sys.exit(1)
