"""Policy adapter for this reviewed rollover only. No live permission in this batch."""
import time
from hashlib import sha256
from pathlib import Path

from agent_batch1.tools import _json
from agent_batch2.pair import A, B
from backend import ganache_rollforward as roll
from backend.chain_state import ChainStateError, LocalHttpTransport
from . import reader_v2 as prior
from .post_request import RequestSession, _Capture, check

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / 'evidence/stage_04/S04-GANACHE-V2-OWNER-20261217T224342Z/post'
POLICY_PIN = 'c5365dcf3b1b1d7c9d092ad6c1ae705d6752589e490927016230161451642360'


def _read(path, pin):
    check(path.resolve() == path, 'UNEXPECTED_PATH')
    raw = path.read_bytes()
    check(sha256(raw).hexdigest() == pin, 'INPUT_PIN')
    return _json(raw)


def _reviewed():
    p = _read(HERE/'post_policy.json', POLICY_PIN)
    context = prior._context()
    cfg, report, _ = context
    pre = _read(BASE/'reader_v2.json', p['baselineFiles']['reader_v2.json'])
    header = _read(BASE/'block.json', p['baselineFiles']['block.json'])
    b = pre['snapshot']
    check(p['scope'] == 'OWNER_ONE_NEW_REQUEST' and pre['status'] == 'READ_ONLY_MATCH'
          and pre['policySHA256'] == prior.PIN and pre['inputsSHA256'] == report['inputsSHA256']
          and pre['expectedParameters'] == report['parameters'] and b['readerTrusted'] is True
          and b['head'] == [int(header['number'],16), header['hash'], int(header['timestamp'],16)]
          and all(b[k] == cfg[k] for k in ('chainId','addresses','anchors','codeSHA256')), 'BASELINE')
    # Historical eligibility only. _Capture checks the new block and the observation separately.
    prior._compare(b, context, pre['observedEpoch'])
    sources = {label:{'sha256':'0x'+cfg['sourceSHA256'][k],
                      'document':_read(roll.ROOT/roll.FILES[k], cfg['sourceSHA256'][k])}
               for k,label in [('A', A), ('B', B)]}
    return dict(policy=p, base=b, stateRoot=header['stateRoot'], sources=sources, rpc=cfg['rpc'])


class _ReadOnly(LocalHttpTransport):
    def call(self, method, params):
        check(method in prior.READ_METHODS | {'eth_getTransactionReceipt','eth_getTransactionByHash'}
              and self.url == 'http://127.0.0.1:8545', 'RPC_SCOPE')
        return super().call(method, params)


def _session(review, transport, clock, *, fixture):
    try:
        return RequestSession(_Capture(review, transport, clock, fixture=fixture))
    except ChainStateError:
        raise
    except (TypeError, KeyError, IndexError, AttributeError, ValueError, OverflowError) as exc:
        raise ChainStateError('INVALID_REQUEST_RECORD') from exc


def open_review():
    """Supervisor only. A separately approved policy must pin txHash and blockHash first."""
    review = _reviewed()
    permit = review['policy']['livePermit']
    check(type(permit) is dict and set(permit) == {'txHash','blockHash'}, 'NO_LIVE_PERMIT')
    return _session(review, _ReadOnly(review['rpc']), lambda: int(time.time()), fixture=False)
