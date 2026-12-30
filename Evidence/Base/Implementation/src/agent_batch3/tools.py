"""Supervisor constructs one session per pinned ID. Expose only dispatch to the model."""
import time
from copy import deepcopy

from agent_batch1 import run_log as log
from agent_batch1.tools import TOOL_DEFINITIONS, ROOT, _json, RestrictedError
from agent_batch1.output_validation import _shape
from agent_batch2.pair import A,B,manifest
from backend.finance import quote_cash_cents
from .reader import Capture, HERE, PIN, pinned, require

SOURCE = 'PINNED_LOCAL_RPC'


def schema():
    doc=_json((ROOT/'output.schema.json').read_bytes())
    normal,stop=doc['oneOf']
    for branch in (normal,stop):
        branch['properties']['source']['enum']=[SOURCE]
    refs=stop['properties']['evidenceRefs']
    refs['items']['enum']=[A,B,'owner-head']
    refs['maxItems']=3
    normal['properties']['evidenceRefs']=dict(refs,minItems=3)
    normal['required'].append('evidenceRefs')
    return doc


class Session:
    def __init__(self, capture: Capture, rid: int, *, diagnostic=False):
        self._capture=capture
        self._rid=rid
        self._state=capture.inspect(rid)
        if not diagnostic:
            require(self._state['eligibleForReview'],'NO_ELIGIBLE_REQUEST')
        self._diagnostic=diagnostic
        self._seen=set()
        self._candidate=None
        self.name='owner-readonly/'+capture.tip['hash']+'/'+str(rid)+('/diagnostic' if diagnostic else '/review')
        self.defs=deepcopy(TOOL_DEFINITIONS)
        for t in self.defs:
            spec=t['inputSchema']['properties']
            if 'requestId' in spec: spec['requestId']['enum']=[rid]
            if 'evidenceId' in spec: spec['evidenceId']['enum']=[A,B]
            if 'snapshotId' in spec: spec['snapshotId']['enum']=['owner-head']
            t['description']={
                'read_snapshot':'Pinned owner Ganache request and block only',
                'read_evidence':'Approved simulated material only, no bank confirmation',
                'calculate_redemption':'Integer cents for pinned request only',
                'candidate_proposal':'Review only. Cannot approve, sign or execute',
                'validation_status':'Read eligibility only, no Gate decision'
            }[t['name']]

    def assets(self):
        return {'inputManifest':pinned(HERE/'policy.json',PIN),'pairManifest':manifest(),
                'schema':log.encode(schema()),'toolDefinitions':log.encode(self.defs),
                'pinnedState':log.encode(self._state)}

    def dispatch(self,name,args):
        t=next((t for t in self.defs if t['name']==name),None)
        require(t is not None,'TOOL_NOT_ALLOWED')
        _shape(args,t['inputSchema'])
        s=self._state['snapshot']
        self._capture.stable()
        if name=='read_evidence':
            ref=args['evidenceId']
            self._seen.add(ref)
            return deepcopy(self._capture.sources[ref])
        if name=='read_snapshot':
            self._seen.add('owner-head')
            return deepcopy({'requestId':self._rid,'snapshot':s,'book':self._state['book']})
        if name=='calculate_redemption':
            require(args['shares']==s['request']['shares'] and args['navE8']==s['valuation']['navE8'],
                    'QUOTE_OUT_OF_SCOPE')
            cents=quote_cash_cents(args['shares'],args['navE8'])
            self._seen.add('quote')
            return {'cashCents':cents,'executionAuthorized':False}
        if name=='validation_status':
            status=self._capture.inspect(self._rid)
            return {'reasons':status['stopReasons'],'eligibleForReview':status['eligibleForReview'],
                    'executionAuthorized':False,'gate':'Not reached','execution':'Not reached'}
        require(name=='candidate_proposal','TOOL_NOT_ALLOWED')
        require(not self._diagnostic,'DIAGNOSTIC_ONLY')
        require({A,B,'owner-head','quote'}<=self._seen,'READS_REQUIRED')
        self._candidate=self._capture.proposal(self._rid)
        return deepcopy(self._candidate)

    def validate(self,raw,trace):
        require(type(raw) is str and len(raw.encode())<=32768,'OUTPUT_SIZE_INVALID')
        obj=_json(raw)
        stop=type(obj) is dict and obj.get('decision')=='STOP_ESCALATE'
        _shape(obj,schema()['oneOf'][int(stop)])
        require(set(obj['evidenceRefs'])==self._seen-{'quote'},'REFERENCE_MISMATCH')
        if not stop:
            require(self._candidate is not None and not self._diagnostic,'NO_CANDIDATE')
            require(all(obj[k]==v for k,v in self._candidate.items()),'INTENT_MISMATCH')
            require(int(time.time())<obj['intent']['expiry'],'STALE_REVIEW')
            self._capture.stable()
        return {'status':'VALID_STOP_ONLY' if stop else 'REVIEW_ONLY',
                'executionAuthorized':False,'gate':'Not reached','execution':'Not reached'}
