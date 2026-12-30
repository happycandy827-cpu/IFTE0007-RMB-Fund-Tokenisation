"""Read-only request adapter for the approved v3 snapshot. No caller-supplied permit."""
import time
from pathlib import Path

from agent_batch2.pair import A, B
from . import reader_v3_reanchored as reader
from .post_request import check
from .reviewed_request import _read, _ReadOnly, _session

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / 'evidence/stage_04/S04-GANACHE-V3-OWNER-20261218T003437Z/post'
POLICY_PIN = '4e06365e7fb972effe87968bd19c53ca38d4b4e9390750fe4d4210f36745e32c'


def _reviewed():
    p = _read(HERE/'post_policy_v3.json', POLICY_PIN)
    ref = _read(BASE/'PRE_REQUEST_BASELINE.json', p['baselineSHA256'])
    header = _read(BASE/'block.json', ref['filesSHA256']['block.json'])
    pre = _read(BASE/'reader_v3.json', ref['filesSHA256']['reader_v3.json'])
    s = pre['snapshot']
    ctx = reader.context()
    cfg, report, _ = ctx
    check(p['scope'] == 'OWNER_ONE_NEW_REQUEST' and
          ref['scope'] == 'V3_POST_PUBLICATION_PRE_REQUEST_ONLY' and
          ref['requireDirectChild'] and ref['requireSingleTransaction'] and
          ref['newRequestId'] is None and ref['executionAuthorized'] is False and
          all(v == ref[k] for k, v in p['anchor'].items()), 'BASELINE')
    check(pre['status'] == 'READ_ONLY_MATCH' and s['readerTrusted'] is True and
          ref['reviewedPolicySHA256'] == pre['policySHA256'] == reader.PIN and
          pre['expectedParameters'] == report['parameters'] and
          cfg['sourceSHA256'] == ref['sourceSHA256'] and
          ref['history'] == s['anchors'] and header['parentHash'] == report['anchor']['blockHash'] and
          header['stateRoot'] == ref['stateRoot'] == pre['stateRoot'] and
          header['transactions'] == [ref['publicationTransaction']] and
          s['head'] == [int(header['number'],16), header['hash'], int(header['timestamp'],16)] ==
          [ref['blockNumber'], ref['blockHash'], ref['timestamp']], 'PUBLICATION_PIN')
    check(all(s[k] == ref[k] for k in ('chainId','addresses','roles','codeSHA256','book',
                                      'balances','shareBalances','valuation')) and
          p['holder'] == p['recipient'] == s['roles']['investorA'], 'BASELINE_STATE')
    reader.compare_snapshot(s, ctx, pre['observedEpoch'])
    sources = {label:dict(sha256='0x'+cfg['sourceSHA256'][k],
                          document=_read(reader.EVIDENCE/reader.FILES[k], cfg['sourceSHA256'][k]))
               for k, label in [('A', A), ('B', B)]}
    return dict(policy=p, base=s, stateRoot=header['stateRoot'], sources=sources, rpc=cfg['rpc'])


def open_review():
    """Enable only with a newly reviewed, pinned pair of actual transaction and block hashes."""
    review = _reviewed()
    permit = review['policy']['livePermit']
    check(type(permit) is dict and set(permit) == {'txHash','blockHash'}, 'NO_LIVE_PERMIT')
    return _session(review, _ReadOnly(review['rpc']), lambda: int(time.time()), fixture=False)
