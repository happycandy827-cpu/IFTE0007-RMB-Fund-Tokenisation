import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from reader import *
os.umask(0o077)
assert sys.argv[1:]==['once'] and not (RUN/'active.json').exists()
assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT).decode().strip()=='a09f71bcab4dc2de611894130d80371328e384aa'
tools=dict(name='read_final',maximumCalls=1,parameters=dict(type='object',properties={},additionalProperties=False),
           source='ORIGINAL_GANACHE_LOOPBACK',chainId=1337,blocks=[49,50],blockHashes=BH,transactions=TX,
           fixedMethods=['eth_chainId','eth_getBlockByNumber','eth_getTransactionReceipt','eth_call'],
           fixedStateCalls=FIELDS,requestId=5,networkArgumentsAllowed=False,
           outputSink=dict(name='record_output',maximumCalls=1,format='exact UTF-8 JSON argument, no chain access'))
write(RUN/'toolDefinitions.json',tools)
start=time.monotonic()
def wait(i):
    while time.monotonic()-start<480:
        if (RUN/('ready-'+i)).exists():return now()
        time.sleep(.08)
    raise TimeoutError('No retry')
info=dict(runId=RID,originalRunId=PARENT,settlementTx=TX[1],kind='结算后只读复核',
          taskSHA256=sha(RUN/'task.txt'),toolDefinitionsSHA256=sha(RUN/'toolDefinitions.json'),
          readerSHA256=sha(HERE/'reader.py'),hostStartedUTC=now(),clock='host UTC and monotonic',
          channel='SUPERVISED_HOSTED_CHANNEL',callerIdentity='UNVERIFIED',agentRunProven=False,
          executionAuthorized=False)
write(RUN/'run.json',info)
write(RUN/'active.json',dict(deadline=time.time()+480))
print('READY',RID,info['hostStartedUTC'],flush=True)
rpc=[]
try:
    t=wait('01')
    assert (RUN/'input-01.json').read_bytes()==b'{}'
    reply=collect(rpc)
    write(RUN/'rpc.json',rpc)
    write(RUN/'return-01.json',reply)
    returned=now()
    write(RUN/'calls.jsonl',(json.dumps(dict(atUTC=t,completedUTC=returned,request=dict(name='read_final',arguments={}),
        response=reply,exitCode=0,runId=RID),separators=(',',':'))+'\n').encode())
    (RUN/'done-01').touch(exist_ok=False)
    received=wait('02')
    raw=(RUN/'input-02.json').read_bytes()
    write(RUN/'output.raw',raw)
    output=json.loads(raw)
    ack=dict(sha256=sha(RUN/'output.raw'),decision=output.get('decision'))
    write(RUN/'return-02.json',ack)
    final=dict(**info,firstToolUTC=t,toolReturnedUTC=returned,outputReceivedUTC=received,
               endedAtUTC=now(),elapsedSeconds=time.monotonic()-start,readCalls=1,rawRPCCount=len(rpc),
               outputSHA256=ack['sha256'],traceSHA256=sha(RUN/'calls.jsonl'),rpcSHA256=sha(RUN/'rpc.json'),
               source=reply['source'],exitCode=0)
    write(RUN/'final.json',final)
    (RUN/'done-02').touch(exist_ok=False)
    print(ack,flush=True)
except Exception as exc:
    write(RUN/'failure.json',dict(utc=now(),error=repr(exc),reads=rpc))
    raise
