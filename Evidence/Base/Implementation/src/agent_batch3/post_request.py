"""One supervised request, one confirmed direct child of a reviewed baseline.

No model-supplied transaction hashes, addresses, request selectors, clocks or RPC.
The event selects the ID before any redemptionRequests call.
"""
from dataclasses import asdict
from copy import deepcopy
from eth_utils import keccak

from backend.chain_state import (ChainReader, ChainStateError, _address, _bytes, _quantity,
                                 _word_address)
from backend.crypto_authorization import formal_digest, function_selector, settle_action
from backend.eip712_offline import SettlementIntent
from backend.finance import nav_e8, quote_cash_cents
from agent_batch1.output_validation import validate_output
from agent_batch1.run_log import encode
from agent_batch1.tools import _json
from . import tools

FIXTURE = 'POST_REQUEST_FIXTURE_NOT_LIVE'


def check(condition, reason):
    if not condition:
        raise ChainStateError(reason)


def _hash(h):
    check(_bytes(h, 32) != bytes(32), 'EMPTY_HASH')
    return h.lower()


def _event_id(tx, receipt, block, approved_hash, base, permit):
    ctrl, share = (base['addresses'][k] for k in ('controller', 'share'))
    holder, units = permit['holder'], permit['shares']
    check(_quantity(receipt['status']) == 1, 'RECEIPT_FAILED')
    check(_quantity(tx['chainId']) == base['chainId'], 'TX_CHAIN')
    check(_hash(tx['hash']) == approved_hash and block['transactions'] == [approved_hash],
          'TX_MEMBERSHIP')
    for obj in (tx, receipt):
        check(_address(obj['from']) == holder and _address(obj['to']) == ctrl, 'TX_PARTIES')
    calldata = function_selector('request(uint256)') + format(units, '064x')
    check(_quantity(tx['value']) == 0 and _bytes(tx['input'], 36).hex() == calldata, 'TX_CALL')
    logs = receipt['logs']
    check(type(logs) is list and len(logs) == 3, 'LOG_COUNT')
    for obj in (tx, receipt, *logs):
        check(obj['blockNumber'] == block['number'] and obj['blockHash'] == block['hash']
              and obj['transactionIndex'] == '0x0', 'BLOCK_REFERENCE')
        if obj is not tx:
            check(obj['transactionHash'] == approved_hash, 'RECEIPT_TX')
    check(len(logs[-1]['topics']) == 3, 'EVENT_TOPICS')
    id_word = logs[-1]['topics'][1]
    rid = int.from_bytes(_bytes(id_word, 32), 'big')
    who = '0x' + _word_address(holder)
    events = (
        (share, 'Transfer(address,address,uint256)', [who, '0x'+_word_address(ctrl)]),
        (share, 'FundUnitsLocked(address,uint256)', [who]),
        (ctrl, 'RedemptionRequested(uint256,address,uint256)', [id_word, who]))
    for i, (emitter, signature, args) in enumerate(events):
        row = logs[i]
        check(row['removed'] is False and _quantity(row['logIndex']) == i
              and _address(row['address']) == emitter, 'LOG_ORIGIN')
        check(row['topics'] == ['0x'+keccak(text=signature).hex(), *args]
              and int.from_bytes(_bytes(row['data'], 32), 'big') == units, 'EVENT_FIELDS')
    check(rid > 0 and rid == base['book']['nextRequestId'], 'EVENT_ID')
    return rid


def _reconcile(s, book, shares, base, permit, rid):
    r, b, v = s.request, s.balances, s.valuation
    units = permit['shares']
    check(s.roles == base['roles'] and s.lifecycle == base['lifecycle']
          and s.bindings_ready and not s.requests_paused, 'ROLES_OR_STATE')
    check(permit['holder'] == permit['recipient'] == s.roles['investorA'] == r['holder']
          == r['recipient'] and r['shares'] == units, 'REQUEST_FIELDS')
    check(r['status'] == 1 and r['nextNonce'] == permit['businessNonce']
          and r['approvedDigest'] == '0x'+'00'*32
          and not any(r[k] for k in ('approvedCashCents', 'approvedVersion', 'approvalExpiry')),
          'REQUEST_STATUS_OR_NONCE')
    check(v['version'] == base['valuation']['version'], 'VALUATION_VERSION')
    check(v['evidenceHash'] == base['valuation']['evidenceHash'], 'VALUATION_HASH')
    check(v == base['valuation'] and v['active'], 'VALUATION_CHANGED')
    check(v['pricingDateUTC'] <= v['publishedAt'] <= s.block_time < v['validUntil'], 'BLOCK_WINDOW')
    check(book == dict(base['book'], nextRequestId=rid+1), 'BOOK_CHANGED')
    prior = base['shareBalances']
    check(0 < units <= prior['A'] and shares == dict(prior, A=prior['A']-units,
          escrow=prior['escrow']+units) and b['holderShareUnits'] == shares['A']
          and b['lockedShareUnits'] == shares['escrow'] == base['balances']['lockedShareUnits']+units,
          'LOCK_DELTA')
    check(all(b[k] == n for k,n in base['balances'].items() if k != 'lockedShareUnits')
          and sum(shares.values()) == b['totalShareUnits'], 'BALANCE_CHANGED')
    check(nav_e8(book['netAssetsCents'], b['totalShareUnits']) == v['navE8']
          == book['navFromBookE8'], 'NAV')
    cents = quote_cash_cents(units, v['navE8'])
    check(0 < cents <= min(b['cashBookCents'], b['cashTokenCents']), 'LIQUIDITY')
    return cents


class _Capture:
    """Private to the supervisor. Fixture time is injected only by the offline harness."""
    def __init__(self, reviewed, transport, clock, *, fixture):
        base, p = reviewed['base'], reviewed['policy']
        self.clock, self.sources, self.reviewed = clock, reviewed['sources'], reviewed
        self.source = FIXTURE if fixture else tools.SOURCE
        self.tx_hash = h = _hash(p['fixtureTxHash'] if fixture else p['livePermit']['txHash'])
        check(fixture or h != p['fixtureTxHash'], 'FIXTURE_FORBIDDEN')
        a = base['addresses']
        self.reader = cr = ChainReader(transport, expected_chain_id=base['chainId'],
            expected_controller=a['controller'], expected_share=a['share'], expected_cash=a['cash'],
            pinned_code_sha256=base['codeSHA256'], live_provenance_verified=not fixture)
        rpc = cr._rpc
        check(_quantity(rpc('eth_chainId', [])) == base['chainId'], 'WRONG_CHAIN_ID')
        n, parent, timestamp = base['head']
        for number, digest in {**base['anchors'], str(n):parent}.items():
            anchor = rpc('eth_getBlockByNumber', [hex(int(number)), False])
            check(_quantity(anchor['number']) == int(number) and anchor['hash'] == digest, 'ANCHOR')
            if int(number) == n:
                check(anchor['stateRoot'] == reviewed['stateRoot']
                      and _quantity(anchor['timestamp']) == timestamp, 'BASE_HEADER')
        self.tip = tip = rpc('eth_getBlockByNumber', [hex(n+1), False])
        check(tip['number'] == hex(n+1) and tip['parentHash'] == parent and _hash(tip['hash']) != parent
              and _quantity(tip['timestamp']) >= timestamp, 'NOT_DIRECT_CHILD')
        if not fixture:
            check(tip['hash'] == _hash(p['livePermit']['blockHash']), 'UNAPPROVED_BLOCK')
        tx = rpc('eth_getTransactionByHash', [h])
        receipt = rpc('eth_getTransactionReceipt', [h])
        self.rid = rid = _event_id(tx, receipt, tip, h, base, p)
        check(_quantity(tip['timestamp']) < base['valuation']['validUntil'], 'BLOCK_WINDOW')
        self.stable()
        s = cr.read_request(rid)
        check(s.trusted is (not fixture), 'PROVENANCE')
        tag = tip['number']
        check((s.block_number, s.block_hash, s.block_time) ==
              (n+1, tip['hash'], _quantity(tip['timestamp'])), 'SNAPSHOT_BLOCK')
        book = {k:cr._call(s.controller, k+'()', ['uint256'], tag)[0] for k in base['book']}
        shares = {k:cr._call(s.share, 'balanceOf(address)', ['uint256'], tag, _word_address(addr))[0]
                  for k,addr in [('A',s.roles['investorA']), ('B',s.roles['investorB']), ('escrow',s.controller)]}
        version = cr._call(s.controller, 'CONFIG_VERSION()', ['uint256'], tag)[0]
        check(version == p['configVersion'], 'CONFIG_VERSION')
        cents = _reconcile(s, book, shares, base, p, rid)
        self.expiry = min(s.block_time+p['reviewSeconds'], s.valuation['validUntil'])
        self.stable()
        self.state = dict(eligibleForReview=True, stopReasons=[], book=book,
            snapshot=dict(asdict(s), source=self.source, shareBalances=shares, requestTxHash=h,
                          parentHash=parent, executionAuthorized=False))
        r, v = s.request, s.valuation
        intent = SettlementIntent(chainId=s.chain_id, target=s.controller, action=settle_action(),
            shareToken=s.share, cashToken=s.cash, requestId=rid, holder=r['holder'],
            recipient=r['recipient'], shares=r['shares'], cashCents=cents, valuationVersion=v['version'],
            evidenceHash=v['evidenceHash'], expiry=self.expiry, nonce=r['nextNonce'], configVersion=version)
        self.candidate = dict(source=self.source, blockNumber=s.block_number, blockHash=s.block_hash,
            blockTime=s.block_time, navE8=v['navE8'], intent=asdict(intent),
            digest='0x'+formal_digest(intent).hex(), executionAuthorized=False)

    def stable(self):
        rpc, tip = self.reader._rpc, self.tip
        check(_quantity(rpc('eth_chainId', [])) == self.reviewed['base']['chainId'], 'CHAIN_CHANGED')
        check(rpc('eth_blockNumber', []) == tip['number'] and
              rpc('eth_getBlockByNumber', [tip['number'], False]) == tip and
              rpc('eth_getBlockByNumber', ['latest', False]) == tip, 'HEAD_CHANGED')
        now = self.clock()
        check(type(now) is int and _quantity(tip['timestamp']) <= now <
              self.reviewed['base']['valuation']['validUntil'], 'HOST_WINDOW')
        check(now < getattr(self, 'expiry', now+1), 'STALE_REVIEW')

    def inspect(self, rid):
        check(type(rid) is int and rid == self.rid, 'REQUEST_SCOPE')
        return deepcopy(self.state)

    def proposal(self, rid):
        self.inspect(rid)
        self.stable()
        return deepcopy(self.candidate)


class RequestSession(tools.Session):
    """Only dispatch goes to the model. Supervisor keeps the session and validates output."""
    def __init__(self, capture):
        super().__init__(capture, capture.rid)
        self.name = 'post-request/'+capture.source+'/'+capture.tx_hash
        self.output_schema = tools.schema()
        for branch in self.output_schema['oneOf']:
            branch['properties']['source']['enum'] = [capture.source]
        for t in self.defs:
            if t['name'] == 'read_snapshot':
                t['description'] = capture.source+' | One pinned request only'

    def assets(self):
        c = self._capture
        return dict(inputManifest=encode(c.reviewed['policy']), pairManifest=encode(c.sources),
                    schema=encode(self.output_schema), toolDefinitions=encode(self.defs),
                    pinnedState=encode(self._state))

    def proposal(self):
        check(self._candidate is not None, 'NO_CANDIDATE')
        return self._candidate

    def validate(self, raw, trace):
        result = validate_output(raw, tools=self, schema=self.output_schema)
        check(set(_json(raw)['evidenceRefs']) == self._seen-{'quote'}, 'REFERENCE_MISMATCH')
        if result['decision'] != 'STOP_ESCALATE':
            self._capture.stable()
        return dict(status='VALID_STOP_ONLY' if result['decision']=='STOP_ESCALATE' else 'REVIEW_ONLY',
                    executionAuthorized=False, gate='Not reached', execution='Not reached')
