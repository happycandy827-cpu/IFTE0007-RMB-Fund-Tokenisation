"""Read-only receipt and request checks. No persistent permission, signing or agent."""
import os,sys,json,hashlib,time,datetime,subprocess as sp,shutil
from pathlib import Path
from backend.chain_state import LocalHttpTransport
from agent_batch3.reviewed_request_v3 import _reviewed
from agent_batch3.post_request import _Capture,_event_id
from agent_batch3.reader_v2 import READ_METHODS
E=Path(os.environ["J"])
B=E.parent
old=Path('evidence/stage_04/S04-GANACHE-V3-OWNER-20261218T003437Z/post')
txh='0x55fe9d82091d5feb118001e420e623e2f92c3905568af5dc37120e7601a41f4c'
bh='0xf7f1039491301a3bafdd270c9e30e3b3551534aa4326a4f75123a95fa1c5439e'
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def utc(t=None):return datetime.datetime.fromtimestamp(time.time() if t is None else t,datetime.timezone.utc).isoformat()
def save(n,x):
 with (E/n).open('x') as f:json.dump(x,f,indent=2)
mode=sys.argv[1]
assert __debug__ and mode in ('before','restore','original')
port=18545 if mode=='restore' else 8545
db=(Path(os.environ['T'])/'restore/leveldb' if mode=='restore' else Path('.local-chain-stage03')).resolve(strict=True)
pid=int(sp.check_output(['/usr/sbin/lsof','-nP','-iTCP:'+str(port),'-sTCP:LISTEN','-t']))
handles=sp.check_output(['/usr/sbin/lsof','-a','-p',str(pid),'-Fn'],text=True).splitlines()
launch=read(old/'launch.json')
previous=read(old/'ACCEPTANCE.json')
assert 'n'+str(db/'LOCK') in handles and 'n'+launch['node'] in handles
if mode=='before':
 assert pid==previous['originalPid'] and str(db)==launch['dbPath']
 assert sha(Path(previous['archive']))==previous['archiveSHA256']=='27eb7a5c742e4f533bb763d572d112ac38ad30bcff1cb8824bb19dbb13801b7a'
 for n,h in launch['sha256'].items():assert sha(Path(n))==h
log=(Path(os.environ['E'])/'preflight-rpc.jsonl').open('x')
class Read(LocalHttpTransport):
 def call(self,method,params):
  assert method in READ_METHODS|{'eth_getTransactionReceipt','eth_getTransactionByHash','web3_clientVersion','txpool_content'}
  result=super().call(method,params)
  print(json.dumps([method,params,result],separators=(',',':'),sort_keys=True),file=log,flush=True)
  return result
transport=Read('http://127.0.0.1:'+str(port))
rpc=transport.call
rev=_reviewed()
base=rev['base']
p=rev['policy']
assert p['livePermit'] is None and rpc('eth_chainId',[])=='0x539' and rpc('web3_clientVersion',[])==launch['client']
assert rpc('txpool_content',[])==dict(pending={},queued={})
rc=rpc('eth_getTransactionReceipt',[txh])
assert rc==read(E/'receipt-rpc.json')['result'] and rc['blockHash']==bh
tx=rpc('eth_getTransactionByHash',[txh])
head=rpc('eth_getBlockByNumber',[rc['blockNumber'],False])
assert head==rpc('eth_getBlockByNumber',['latest',False]) and head['hash']==bh and head['parentHash']==base['head'][1]
assert rpc('eth_getBlockByNumber',[hex(base['head'][0]),False])==read(old/'block.json')
rid=_event_id(tx,rc,head,txh,base,p)
owner=B/'owner-attempt'
run=(owner/'review-run.txt').read_text()
assert run.startswith('review-') and '/' not in run
packet=read(owner/'request.json')
assert packet['method']=='eth_sendTransaction' and read(owner/'response.raw')==dict(id=packet['id'],jsonrpc='2.0',result=txh)
for n in ['display','confirmed']:
 preview=read(B/run/(n+'.json'))
 assert preview['transactionForPreview']==packet['params'][0] and preview['liveReader']['snapshot']==base
assert all(tx['input' if k=='data' else k]==v for k,v in packet['params'][0].items())
# Ephemeral only. The on-disk policy stays disabled for agent use.
rev['policy']=dict(p,livePermit=dict(txHash=txh,blockHash=bh))
c=_Capture(rev,transport,lambda:int(time.time()),fixture=False)
assert c.rid==rid and c.tip==head
state=c.inspect(rid)
assert c.candidate['intent']['cashCents']==100030 and c.candidate['executionAuthorized'] is False
c.stable()
assert rpc('txpool_content',[])==dict(pending={},queued={})
log.close()
ts=int(head['timestamp'],16)
summary=dict(txHash=txh,blockHash=bh,blockNumber=int(head['number'],16),parentHash=head['parentHash'],stateRoot=head['stateRoot'],blockUTC=utc(ts),directChild=True,txCount=len(head['transactions']),status=int(rc['status'],16),gasUsed=int(rc['gasUsed'],16),sender=tx['from'],controller=tx['to'],accountNonce=int(tx['nonce'],16),valueWei=int(tx['value'],16),event='RedemptionRequested(uint256,address,uint256)',requestId=rid,holder='0x'+rc['logs'][2]['topics'][2][-40:],units=int(rc['logs'][2]['data'],16),businessNonce=state['snapshot']['request']['nextNonce'],valuationExpiryUTC=utc(base['valuation']['validUntil']),reviewExpiryUTC=utc(c.expiry),quoteCents=c.candidate['intent']['cashCents'],executionAuthorized=False,agentStarted=False,livePermit=None)
if mode=='before':
 for n,x in [('block',head),('receipt',rc),('transaction',tx),('request-anchor',summary),('launch',dict(launch,nodePid=pid,observedUTC=utc(),previousColdSHA256=previous['archiveSHA256']))]:save(n+'.json',x)
else:
 assert read(E/'request-anchor.json')==summary and read(E/'before.json')['state']==state
 assert (E/'before-rpc.jsonl').read_bytes()==(Path(os.environ['E'])/'preflight-rpc.jsonl').read_bytes()

accept=read(E/'ACCEPTANCE.json')
assert mode=='original' and pid==accept['originalPid'] and rid==5 and summary==accept['request']
assert sha(Path(accept['archive']))==accept['archiveSHA256']
assert c.expiry==1797624330 and int(time.time())+600<c.expiry
assert state==read(E/'original.json')['state'] and state['snapshot']['request']['nextNonce']==0
result=dict(status='MATCH',observed=utc(),reviewSecondsLeft=c.expiry-int(time.time()),pid=pid,head=head,summary=summary,verifiedAandB=p['anchor']['sourceSHA256'],state=state,rpcMatchesAccepted=True)
with (Path(os.environ['E'])/'preflight.json').open('x') as f:json.dump(result,f,indent=2)
print(result['observed'],pid,result['reviewSecondsLeft'],result['status'],state['snapshot']['request'],result['verifiedAandB'])
