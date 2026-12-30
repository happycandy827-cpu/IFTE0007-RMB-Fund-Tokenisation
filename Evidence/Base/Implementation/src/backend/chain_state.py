"""Read-only Ethereum JSON-RPC snapshot adapter. No provider configured by default.

Mock transport results are always untrusted. Live trust requires externally
verified RPC provenance and pinned deployed bytecode hashes for all 3 contracts.
"""

import hashlib
import json
import urllib.request
from dataclasses import dataclass
from urllib.parse import urlparse

from . import config
from .crypto_authorization import function_selector


class ChainStateError(ValueError):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def _bytes(value, length=None):
    if not isinstance(value, str) or not value.startswith('0x') or len(value) % 2:
        raise ChainStateError('RPC_FIELD_INVALID')
    try:
        raw = bytes.fromhex(value[2:])
    except ValueError as exc:
        raise ChainStateError('RPC_FIELD_INVALID') from exc
    if length is not None and len(raw) != length:
        raise ChainStateError('RPC_FIELD_INVALID')
    return raw


def _quantity(value):
    if not isinstance(value, str) or not value.startswith('0x') or not value[2:] or (len(value) > 3 and value[2] == '0'):
        raise ChainStateError('RPC_FIELD_INVALID')
    try:
        return int(value[2:], 16)
    except ValueError as exc:
        raise ChainStateError('RPC_FIELD_INVALID') from exc


def _address(value):
    return '0x' + _bytes(value, 20).hex()


def _selector(signature):
    return function_selector(signature)


def _word_address(value):
    return _bytes(value, 20).rjust(32, b'\0').hex()


def _decode_words(result, types):
    raw = _bytes(result, len(types)*32)
    output = []
    for index, kind in enumerate(types):
        word = raw[index*32:(index+1)*32]
        value = int.from_bytes(word, 'big')
        if kind == 'address':
            if word[:12] != bytes(12): raise ChainStateError('RPC_FIELD_INVALID')
            output.append('0x'+word[12:].hex())
        elif kind == 'bytes32': output.append('0x'+word.hex())
        elif kind == 'bool':
            if value not in (0,1): raise ChainStateError('RPC_FIELD_INVALID')
            output.append(bool(value))
        elif kind in ('uint64','uint8','uint256'):
            if value >= (1 << int(kind[4:])): raise ChainStateError('RPC_FIELD_INVALID')
            output.append(value)
        else: raise ChainStateError('ABI_TYPE_UNSUPPORTED')
    return output


class LocalHttpTransport:
    """Explicit loopback URL only. Requests never send a transaction."""
    def __init__(self, url: str):
        try:
            parsed = urlparse(url)
            port = parsed.port
        except (ValueError, TypeError) as exc:
            raise ChainStateError('RPC_URL_NOT_LOOPBACK') from exc
        if (parsed.scheme != 'http' or parsed.hostname not in ('127.0.0.1','localhost') or
            port is None or parsed.username or parsed.password or parsed.path not in ('','/') or
            parsed.query or parsed.fragment):
            raise ChainStateError('RPC_URL_NOT_LOOPBACK')
        self.url = url

    def call(self, method, params):
        body = json.dumps({'jsonrpc':'2.0','id':1,'method':method,'params':params}).encode()
        request = urllib.request.Request(self.url, body, {'Content-Type':'application/json'})
        try:
            with urllib.request.urlopen(request, timeout=4) as reply:
                if reply.status != 200: raise ChainStateError('RPC_UNAVAILABLE')
                raw = reply.read(1024*1024+1)
            if len(raw) > 1024*1024: raise ChainStateError('RPC_FIELD_INVALID')
            response = json.loads(raw)
        except (OSError, TimeoutError, ValueError) as exc:
            if isinstance(exc, ChainStateError): raise
            raise ChainStateError('RPC_UNAVAILABLE') from exc
        if not isinstance(response, dict) or response.get('jsonrpc') != '2.0' or response.get('id') != 1 or 'error' in response or 'result' not in response:
            raise ChainStateError('RPC_UNAVAILABLE')
        return response['result']


@dataclass(frozen=True)
class ChainSnapshot:
    chain_id: int
    block_number: int
    block_hash: str
    block_time: int
    lifecycle: int
    bindings_ready: bool
    requests_paused: bool
    valuation: dict
    request: dict
    balances: dict
    roles: dict
    controller: str
    share: str
    cash: str
    source: str = 'MOCK_RPC_TEST'
    trusted: bool = False


class ChainReader:
    def __init__(self, transport, *, expected_chain_id: int | None,
                 expected_controller: str = config.CONTROLLER,
                 expected_share: str = config.SHARE, expected_cash: str = config.CASH,
                 pinned_code_sha256: dict | None = None, live_provenance_verified: bool = False):
        self.transport = transport
        self.expected_chain_id = expected_chain_id
        self.addresses = {'controller':_address(expected_controller),'share':_address(expected_share),'cash':_address(expected_cash)}
        self.pins = pinned_code_sha256 or {}
        self.live_provenance_verified = live_provenance_verified

    def _rpc(self, method, params):
        if self.transport is None: raise ChainStateError('RPC_UNAVAILABLE')
        try:
            result = self.transport.call(method, params)
        except ChainStateError: raise
        except Exception as exc:
            raise ChainStateError('RPC_UNAVAILABLE') from exc
        if result is None: raise ChainStateError('RPC_FIELD_MISSING')
        return result

    def _call(self, address, signature, types, tag, argument=None):
        data = '0x'+_selector(signature)+(argument or '')
        result = self._rpc('eth_call',[{'to':address,'data':data},tag])
        return _decode_words(result,types)

    def read_request(self, request_id: int) -> ChainSnapshot:
        if type(request_id) is not int or not 0 < request_id < 2**256: raise ChainStateError('INVALID_REQUEST_ID')
        if self.expected_chain_id is None or self.expected_chain_id <= 0:
            raise ChainStateError('CHAIN_ID_UNPINNED')
        chain_id = _quantity(self._rpc('eth_chainId',[]))
        if chain_id != self.expected_chain_id: raise ChainStateError('WRONG_CHAIN_ID')
        number = _quantity(self._rpc('eth_blockNumber',[]))
        tag = hex(number)
        block = self._rpc('eth_getBlockByNumber',[tag,False])
        if not isinstance(block,dict) or not all(k in block for k in ('number','hash','timestamp')):
            raise ChainStateError('RPC_FIELD_MISSING')
        if _quantity(block['number']) != number: raise ChainStateError('RPC_BLOCK_CONFLICT')
        block_hash = '0x'+_bytes(block['hash'],32).hex()
        block_time = _quantity(block['timestamp'])
        code_hashes = {}
        for name,address in self.addresses.items():
            code = _bytes(self._rpc('eth_getCode',[address,tag]))
            if not code: raise ChainStateError('WRONG_CONTRACT_ADDRESS')
            code_hashes[name] = hashlib.sha256(code).hexdigest()
            if name in self.pins and code_hashes[name] != self.pins[name]:
                raise ChainStateError('CONTRACT_CODE_HASH_MISMATCH')
        ctrl,share,cash = (self.addresses[n] for n in ('controller','share','cash'))
        if (self._call(ctrl,'fundShare()',['address'],tag)[0] != share or
            self._call(ctrl,'mockCash()',['address'],tag)[0] != cash or
            self._call(share,'controller()',['address'],tag)[0] != ctrl or
            self._call(cash,'controller()',['address'],tag)[0] != ctrl):
            raise ChainStateError('WRONG_CONTRACT_ADDRESS')
        bindings = self._call(ctrl,'bindingsReady()',['bool'],tag)[0]
        lifecycle = self._call(ctrl,'lifecycle()',['uint8'],tag)[0]
        paused = self._call(ctrl,'requestsPaused()',['bool'],tag)[0]
        if lifecycle > 3 or not bindings: raise ChainStateError('INVALID_LIFECYCLE_OR_BINDING')
        v = self._call(ctrl,'currentValuation()',
                       ['uint64','uint64','uint64','uint256','uint256','bytes32','bool'],tag)
        valuation=dict(zip(('pricingDateUTC','publishedAt','validUntil','version','navE8','evidenceHash','active'),v))
        r = self._call(ctrl,'redemptionRequests(uint256)',
                       ['address','address','uint256','uint8','uint256','bytes32','uint256','uint256','uint256'],
                       tag,request_id.to_bytes(32,'big').hex())
        request=dict(zip(('holder','recipient','shares','status','nextNonce','approvedDigest','approvedCashCents','approvedVersion','approvalExpiry'),r))
        if request['status'] > 3: raise ChainStateError('INVALID_REQUEST_STATUS')
        cash_book = self._call(ctrl,'cashBookCents()',['uint256'],tag)[0]
        cash_balance = self._call(cash,'balanceOf(address)',['uint256'],tag,_word_address(ctrl))[0]
        supply = self._call(share,'totalSupply()',['uint256'],tag)[0]
        locked = self._call(ctrl,'lockedShares()',['uint256'],tag)[0]
        holder_shares = self._call(share,'balanceOf(address)',['uint256'],tag,_word_address(request['holder']))[0]
        if cash_balance != cash_book or locked > supply:
            raise ChainStateError('BALANCE_BOOK_CONFLICT')
        roles = {name:self._call(ctrl,name+'()',['address'],tag)[0] for name in
                 ('setupFunder','investorA','investorB','valuationPublisher','humanApprover','gateSigner','executor','abortGuardian')}
        if any(int(a,16)==0 for a in roles.values()) or len(set(roles.values())) != len(roles):
            raise ChainStateError('ROLE_CONFIGURATION_INVALID')
        after = self._rpc('eth_getBlockByNumber',[tag,False])
        if not isinstance(after,dict) or after.get('hash','').lower() != block_hash:
            raise ChainStateError('RPC_BLOCK_CONFLICT')
        # A mock can prove parsing behaviour, never actual network provenance.
        trusted = bool(isinstance(self.transport,LocalHttpTransport) and self.live_provenance_verified and
                       set(self.pins) == set(self.addresses) and all(self.pins[k] == code_hashes[k] for k in self.addresses))
        return ChainSnapshot(chain_id,number,block_hash,block_time,lifecycle,bindings,paused,valuation,
                             request,{'cashBookCents':cash_book,'cashTokenCents':cash_balance,
                                      'totalShareUnits':supply,'lockedShareUnits':locked,'holderShareUnits':holder_shares},
                             roles,ctrl,share,cash,'PINNED_LOCAL_RPC' if trusted else 'MOCK_OR_UNVERIFIED_RPC',trusted)
