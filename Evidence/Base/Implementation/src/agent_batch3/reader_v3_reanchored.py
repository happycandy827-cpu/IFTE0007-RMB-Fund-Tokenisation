"""Read-only v3 review after the single, verified empty child of the prior anchor."""
import json
import sys
import time
from pathlib import Path

from agent_batch1.tools import _json
from . import reader_v3 as previous
from .reader_v3 import (ROOT, FILES, _read, check, check_window, digest,
                        compare_snapshot, prior)

EVIDENCE = ROOT / 'evidence/stage_04/S04-GANACHE-V3-REANCHOR-20261218T001032Z'
POLICY = Path(__file__).resolve().with_name('policy_v3_reanchored.json')
PIN = '0335394078a59b66f22c9af07599a0e4139fc6851c4b074a155cb91913bd8954'
HEADER = '32dcbaff93443982d009b934ae34634882b3bc53533fcf81aac81002c50dc5a0'
SNAPSHOT = '7ea4137bdd2cbb549199b1e4ea9c7ff441900ab3b485303625b85618ad21a8fd'


def _pinned(path, sha):
    raw = _read(path)
    check(digest(raw) == sha, 'PIN_' + path.name)
    return _json(raw)


def _child(parent, root, block, current, window):
    height, block_hash, stamp = current['head']
    n, h, ts = parent['head']
    check(height == n+1 == int(block['number'],16) and block['parentHash'] == h
          and block['hash'] == block_hash and ts < stamp == int(block['timestamp'],16), 'CHILD')
    check_window(window, stamp)
    check(block['stateRoot'] == root and block['transactions'] == [] and
          block['withdrawals'] == [] and int(block['gasUsed'],16) == 0, 'EMPTY_STATE')
    check(current == dict(parent,head=current['head'],pending=current['head']), 'BUSINESS_CHANGE')


def _previous():
    previous.context()
    cfg, report, hist, parent, root = previous._previous()
    snapshot = _pinned(EVIDENCE/'post.json', SNAPSHOT)['snapshot']
    header = _pinned(EVIDENCE/'child-header.json', HEADER)
    _child(parent,root,header,snapshot,_pinned(previous.POLICY,previous.PIN))
    # Include the parent in every new capture, as well as the earlier deployment anchors.
    n, h, _ = parent['head']
    anchors = {**cfg['anchors'], str(n):h}
    return dict(cfg,anchors=anchors), report, hist, dict(snapshot,anchors=anchors), root


def _verify(policy, raw, state):
    ctx = previous._verify(policy, raw, state)
    old = _pinned(previous.POLICY, previous.PIN)
    check({k:v for k,v in old.items() if k not in ('anchor','sha256','evidenceHash')} ==
          {k:v for k,v in policy.items() if k not in ('anchor','sha256','evidenceHash')}, 'SCOPE_CHANGE')
    obs = _json(raw['observation'])
    check(obs['observedEpoch'] >= policy['anchor']['blockTime'] and
          obs['parentObservationSHA256'] == old['sha256']['observation'] and
          obs['creditScanFrom'] == old['anchor']['blockNumber'] and
          obs['creditScanTo'] == policy['anchor']['blockNumber'] and
          obs['creditCount'] == 0, 'INTERVAL_CREDIT')
    return ctx


def context():
    policy = _pinned(POLICY, PIN)
    raw = {k:_read(EVIDENCE/name) for k,name in FILES.items()}
    return _verify(policy, raw, _previous())


def read_current():
    """Post-publication, pre-request only. Matching does not grant a live permit."""
    out = dict(status='STOP', policySHA256=PIN, executionAuthorized=False, agentStarted=False,
               gate='Not reached', execution='Not reached', mode='OWNER_LOCAL_RPC')
    try:
        ctx = context()
        cfg, report, _ = ctx
        r = prior._reader(cfg)
        s = prior._capture(r,cfg)
        out.update(snapshot=s, observedEpoch=int(time.time()), expectedParameters=report['parameters'])
        check(s['readerTrusted'] is True,'PROVENANCE')
        compare_snapshot(s,ctx,out['observedEpoch'])
        prev = report['anchor']
        header = r._rpc('eth_getBlockByNumber',[hex(prev['blockNumber']),False])
        check(header['hash']==prev['blockHash'] and header['stateRoot']==prev['stateRoot'],'BASE_HEADER')
        head = r._rpc('eth_getBlockByNumber',['latest',False])
        check(head['hash']==s['head'][1] and int(head['number'],16)==s['head'][0],'HEAD_CHANGED')
        check(int(time.time())<s['valuation']['validUntil'],'HOST_WINDOW')
        out.update(status='READ_ONLY_MATCH', stateRoot=head['stateRoot'], receiptReviewRequired=True)
    except (ValueError, OSError, TypeError, KeyError, IndexError, AttributeError, RuntimeError) as exc:
        out['reason'] = getattr(exc, 'code', type(exc).__name__)
    return out


if __name__ == '__main__':
    if len(sys.argv)!=1:
        sys.exit('No arguments accepted')
    result = read_current()
    print(json.dumps(result,indent=2))
    sys.exit(0 if result['status']=='READ_ONLY_MATCH' else 1)
