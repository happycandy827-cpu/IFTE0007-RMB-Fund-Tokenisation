"""Offline only. Does not load the live reader, relay or supervisor."""
import sys, json
from pathlib import Path
from datetime import datetime,timezone
from hashlib import sha256
here=Path(__file__).resolve().parent
root=here.parents[2]
sys.path.insert(0,str(here))
if not __debug__:raise RuntimeError('checks disabled')

def replay():
    start=datetime.now(timezone.utc).isoformat()
    index=json.loads((here/'submission.json').read_bytes())
    for n,h in index['publicFileSHA256'].items():
        p=root/n
        assert p.resolve().is_relative_to(root)
        actual=sha256(p.read_bytes()).hexdigest()
        assert actual in (h,index['sourceSHA256'].get(n)),n
    import independent as audit
    base=audit.original.verify()
    cases=audit.original.prior_cases()
    result=audit.check()
    recorded=audit.read(audit.RUN/'independent.json')
    run=audit.read(audit.RUN/'final.json')
    host=audit.read(audit.RUN/'host_observation.json')
    assert result==recorded['result'] and result['status']=='PASS'
    assert recorded['startedUTC']>run['endedAtUTC'] and host['returnedHash']==result['rawOutputSHA256']
    assert index['postSettlement']['runId']==run['runId']
    assert host['returnedDecision']==result['expected']['decision']
    base['agentFinalRead']='SEPARATE_SUPERVISED_POST_SETTLEMENT_RUN'
    return dict(status='PASS',originalCase=base,existingCases=cases,postSettlementRun=run['runId'],
                agentDecision=host['returnedDecision'],independentResult=result,
                filesChecked=len(index['publicFileSHA256']),agentInvocationsDuringReplay=0,rpcDuringReplay=0,
                replayStartUTC=start,replayEndUTC=datetime.now(timezone.utc).isoformat())

if __name__=='__main__':print(json.dumps(replay(),indent=2,ensure_ascii=False))
