"""Supervisor bookkeeping for the local pilot. A run ID is correlation, never authentication."""
import fcntl
import hashlib
import json
import re
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from .tools import ROOT, TOOL_DEFINITIONS, _fixed, MANIFEST_SHA, RestrictedError

RUNS = ROOT.parent / 'evidence/stage_04/runs'
MANUAL = 'MANUAL_OR_UNATTRIBUTED'
HOSTED = 'SUPERVISED_HOSTED_CHANNEL'
CLI = 'SUPERVISED_STDIO_CHANNEL'


def utc():
    return datetime.now(timezone.utc).isoformat()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(obj):
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True) + '\n').encode()


def save(path, data):
    with path.open('xb') as f:
        f.write(data)


def begin(channel, task, *, profile=None):
    """Supervisor calls before dispatch. task contains exact bytes to be delivered."""
    if channel not in (MANUAL, HOSTED, CLI) or type(task) is not bytes or not task.strip():
        raise RestrictedError('BAD_RUN_METADATA')
    run_id = uuid.uuid4().hex
    if profile is not None:
        task = task.replace(b'{{runId}}',run_id.encode())
    path = RUNS / run_id
    if path.resolve() != path:
        raise RestrictedError('UNSAFE_LOG_PATH')
    files = {'task': task, 'toolDefinitions': encode(TOOL_DEFINITIONS),
             'inputManifest': _fixed('manifest.json'), 'schema': (ROOT/'output.schema.json').read_bytes()}
    if sha(files['inputManifest']) != MANIFEST_SHA:
        raise RestrictedError('MANIFEST_HASH_MISMATCH')
    if profile is not None:
        files.update(profile.assets())
    path.mkdir(mode=0o700, parents=True, exist_ok=False)
    meta = {'runId': run_id, 'channel': channel, 'startedAtUTC': utc(),
            'callerIdentity': 'UNVERIFIED', 'agentRunProven': False}
    if profile is not None:
        meta['profile'] = profile.name
    for name, data in files.items():
        save(path/(name + ('.txt' if name == 'task' else '.json')), data)
        meta[name+'SHA256'] = sha(data)
    save(path/'calls.jsonl', b'')
    save(path/'run.json', encode(meta))
    return path


@contextmanager
def _locked(run_id, channel):
    if not re.fullmatch('[0-9a-f]{32}', run_id):
        raise RestrictedError('BAD_RUN_ID')
    path = RUNS / run_id
    if path.resolve() != path or any((path/n).is_symlink() for n in ('calls.jsonl','run.json')):
        raise RestrictedError('UNSAFE_LOG_PATH')
    with (path/'calls.jsonl').open('r+b') as log:
        fcntl.flock(log, fcntl.LOCK_EX)
        meta = json.loads((path/'run.json').read_bytes())
        if meta['runId'] != run_id or meta['channel'] != channel:
            raise RestrictedError('RUN_CHANNEL_MISMATCH')
        if (path/'final.json').exists() or (path/'output.raw').exists():
            raise RestrictedError('RUN_CLOSED')
        yield path, log, meta


def _check_profile(meta, profile):
    if meta.get('profile') != getattr(profile, 'name', None):
        raise RestrictedError('RUN_PROFILE_MISMATCH')
    if profile is not None and any(sha(b) != meta[k+'SHA256'] for k,b in profile.assets().items()):
        raise RestrictedError('RUN_CONFIG_CHANGED')


def record(run_id, channel, request, response, exit_code, *, profile=None):
    with _locked(run_id, channel) as (_, log, meta):
        _check_profile(meta, profile)
        if profile is None and (sha(encode(TOOL_DEFINITIONS)) != meta['toolDefinitionsSHA256'] or MANIFEST_SHA != meta['inputManifestSHA256']):
            raise RestrictedError('RUN_CONFIG_CHANGED')
        log.seek(0, 2)
        log.write(encode({'runId': run_id, 'atUTC': utc(), 'channel': channel,
                          'callerIdentity': 'UNVERIFIED', 'request': request,
                          'response': response, 'exitCode': exit_code}))
        log.flush()


def finish(run_id, channel, output, exit_code, *, profile=None):
    """Supervisor only. An absent output is explicit, never replaced with a candidate."""
    with _locked(run_id, channel) as (path, log, meta):
        _check_profile(meta, profile)
        trace = log.read()
        result = {**meta, 'endedAtUTC': utc(), 'exitCode': exit_code,
                  'traceSHA256': sha(trace), 'calls': len(trace.splitlines()),
                  'outputSHA256': None, 'executionAuthorized': False,
                  'outputKind': 'TOOL_RESPONSE' if channel == MANUAL else 'UNVERIFIED_TASK_OUTPUT'}
        if output is not None:
            save(path/'output.raw', output)
            result['outputSHA256'] = sha(output)
        if output is None or exit_code != 0:
            result['validation'] = {'status': 'NO_OUTPUT' if output is None else 'RUN_FAILED'}
        elif channel != MANUAL:
            from .output_validation import validate_output
            try:
                if profile is None and sha((ROOT/'output.schema.json').read_bytes()) != meta['schemaSHA256']:
                    raise RestrictedError('RUN_SCHEMA_CHANGED')
                result['validation'] = (validate_output(output.decode()) if profile is None
                                        else profile.validate(output.decode(), trace))
            except Exception as exc:
                result['validation'] = {'status':'REJECTED','code':getattr(exc,'code',type(exc).__name__)}
        save(path/'final.json', encode(result))
        return result
