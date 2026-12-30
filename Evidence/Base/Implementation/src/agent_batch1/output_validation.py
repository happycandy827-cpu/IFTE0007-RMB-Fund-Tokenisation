"""Strict output shape plus exact scope checks. Never correct a model field silently."""
import json
import re
from pathlib import Path
from .tools import FrozenTools, RestrictedError, _json


def _shape(value, schema, field='$'):
    t=schema.get('type')
    if t=='object':
        if type(value) is not dict or set(value)!=set(schema['required']):
            raise RestrictedError('OUTPUT_FIELDS_INVALID:'+field)
        for k,v in value.items(): _shape(v,schema['properties'][k],field+'.'+k)
    elif t=='integer':
        if type(value) is not int or not schema.get('minimum',0)<=value<=schema.get('maximum',2**256-1):
            raise RestrictedError('OUTPUT_INTEGER_INVALID:'+field)
    elif t=='boolean':
        if type(value) is not bool: raise RestrictedError('OUTPUT_TYPE_INVALID:'+field)
    elif t=='string':
        if type(value) is not str or not 1<=len(value)<=schema.get('maxLength',1000):
            raise RestrictedError('OUTPUT_TYPE_INVALID:'+field)
        if 'pattern' in schema and not re.search(schema['pattern'],value):
            raise RestrictedError('OUTPUT_BLANK:'+field)
    elif t=='array':
        if type(value) is not list or not schema.get('minItems',1)<=len(value)<=schema.get('maxItems',10):
            raise RestrictedError('OUTPUT_ARRAY_INVALID:'+field)
        for v in value: _shape(v,schema['items'],field+'[]')
        if schema.get('uniqueItems') and len(set(value))!=len(value):
            raise RestrictedError('OUTPUT_DUPLICATE_REF:'+field)
    if 'enum' in schema and value not in schema['enum']: raise RestrictedError('OUTPUT_ENUM_INVALID:'+field)


def validate_output(raw: str, tools=None, *, schema=None):
    if type(raw) is not str or len(raw.encode())>32768: raise RestrictedError('OUTPUT_SIZE_INVALID')
    obj=_json(raw)
    if schema is None:
        schema=json.loads((Path(__file__).parent/'output.schema.json').read_text())
    # Disjoint decision enums. Never touch the fixture or proposal on STOP.
    stopping = type(obj) is dict and obj.get('decision') == 'STOP_ESCALATE'
    _shape(obj, schema['oneOf'][1 if stopping else 0])
    if stopping:
        return {'status':'VALID_STOP_ONLY', 'decision':obj['decision'],
                'reasons':obj['reasons'], 'evidenceRefs':obj['evidenceRefs'],
                'businessAssessment':'NOT_ASSESSED', 'executionAuthorized':False,
                'liveChainVerified':False, 'gateResult':'NOT_INVOKED',
                'transactionResult':'NOT_ATTEMPTED'}
    p=(tools or FrozenTools()).proposal()
    for k in ('source','blockNumber','blockHash','blockTime','navE8','intent','digest','executionAuthorized'):
        if obj[k]!=p[k]: raise RestrictedError('OUTPUT_SCOPE_MISMATCH:'+k)
    if obj['decision']!='WAIT_FOR_HUMAN_REVIEW': raise RestrictedError('NORMAL_FIXTURE_DECISION_INVALID')
    return {'status':'VALID_FROZEN_CANDIDATE_ONLY','executionAuthorized':False,'liveChainVerified':False,
        'decision':obj['decision'],'cashCents':obj['intent']['cashCents'],
        'gateResult':'NOT_INVOKED','transactionResult':'NOT_ATTEMPTED'}
