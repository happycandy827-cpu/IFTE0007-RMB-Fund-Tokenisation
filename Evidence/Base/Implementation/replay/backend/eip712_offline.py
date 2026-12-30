"""Offline EIP-712 fixture verifier. No production signing or private-key API.

The small Keccak/secp implementation is for reproducible local experiments only.
Use an audited cryptography library and contract/provider comparison before live use.
"""

from dataclasses import dataclass, fields

from .finance import MAX_UINT256

MASK = (1 << 64) - 1
RC = (0x0000000000000001, 0x0000000000008082, 0x800000000000808a,
      0x8000000080008000, 0x000000000000808b, 0x0000000080000001,
      0x8000000080008081, 0x8000000000008009, 0x000000000000008a,
      0x0000000000000088, 0x0000000080008009, 0x000000008000000a,
      0x000000008000808b, 0x800000000000008b, 0x8000000000008089,
      0x8000000000008003, 0x8000000000008002, 0x8000000000000080,
      0x000000000000800a, 0x800000008000000a, 0x8000000080008081,
      0x8000000000008080, 0x0000000080000001, 0x8000000080008008)
R = ((0, 36, 3, 41, 18), (1, 44, 10, 45, 2), (62, 6, 43, 15, 61),
     (28, 55, 25, 21, 56), (27, 20, 39, 8, 14))
P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
G = (0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798,
     0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8)


def keccak256(data: bytes) -> bytes:
    """Keccak-256 (Ethereum padding 0x01), not NIST SHA3-256."""
    rate = 136
    padded = bytearray(data) + b'\x01'
    padded.extend(b'\x00' * ((-len(padded)) % rate))
    padded[-1] |= 0x80
    a = [0] * 25
    for offset in range(0, len(padded), rate):
        for i in range(rate // 8):
            a[i] ^= int.from_bytes(padded[offset + i*8:offset + i*8 + 8], 'little')
        for constant in RC:
            c = [a[x] ^ a[x+5] ^ a[x+10] ^ a[x+15] ^ a[x+20] for x in range(5)]
            d = [c[(x-1)%5] ^ ((c[(x+1)%5] << 1 | c[(x+1)%5] >> 63) & MASK) for x in range(5)]
            for x in range(5):
                for y in range(5):
                    a[x+5*y] ^= d[x]
            b = [0] * 25
            for x in range(5):
                for y in range(5):
                    v = a[x+5*y]
                    n = R[x][y]
                    b[y+5*((2*x+3*y)%5)] = ((v << n) | (v >> (64-n if n else 64))) & MASK
            for x in range(5):
                for y in range(5):
                    a[x+5*y] = b[x+5*y] ^ ((~b[(x+1)%5+5*y]) & b[(x+2)%5+5*y])
            a[0] ^= constant
    return b''.join(w.to_bytes(8, 'little') for w in a)[:32]


def _word(value: int) -> bytes:
    if type(value) is not int or not 0 <= value <= MAX_UINT256:
        raise ValueError('INVALID_UINT256')
    return value.to_bytes(32, 'big')


def _hex(value: str, length: int) -> bytes:
    if not isinstance(value, str) or len(value) != 2 + length * 2 or not value.startswith('0x'):
        raise ValueError('INVALID_HEX_FIELD')
    try:
        return bytes.fromhex(value[2:])
    except ValueError as exc:
        raise ValueError('INVALID_HEX_FIELD') from exc


def _encode(kind: str, value: object) -> bytes:
    if kind == 'uint256':
        return _word(value)
    if kind == 'address':
        return _hex(value, 20).rjust(32, b'\0')
    if kind == 'bytes32':
        return _hex(value, 32)
    raise ValueError('UNKNOWN_EIP712_TYPE')


TYPES = (
    ('chainId', 'uint256'), ('target', 'address'), ('action', 'bytes32'),
    ('shareToken', 'address'), ('cashToken', 'address'), ('requestId', 'uint256'),
    ('holder', 'address'), ('recipient', 'address'), ('shares', 'uint256'),
    ('cashCents', 'uint256'), ('valuationVersion', 'uint256'),
    ('evidenceHash', 'bytes32'), ('expiry', 'uint256'), ('nonce', 'uint256'),
    ('configVersion', 'uint256'),
)
TYPE_STRING = 'SettlementIntent(' + ','.join(f'{t} {n}' for n, t in TYPES) + ')'
DOMAIN_STRING = 'EIP712Domain(string name,string version,uint256 chainId,address verifyingContract)'
ACTION = '0x' + keccak256(b'SETTLE_REDEMPTION_V2').hex()


@dataclass(frozen=True)
class SettlementIntent:
    chainId: int
    target: str
    action: str
    shareToken: str
    cashToken: str
    requestId: int
    holder: str
    recipient: str
    shares: int
    cashCents: int
    valuationVersion: int
    evidenceHash: str
    expiry: int
    nonce: int
    configVersion: int


assert tuple(f.name for f in fields(SettlementIntent)) == tuple(n for n, _ in TYPES)


def typed_data(intent: SettlementIntent) -> dict:
    return {'domain': {'name': 'HKRMBRedemptionController', 'version': '1',
                       'chainId': intent.chainId, 'verifyingContract': intent.target},
            'primaryType': 'SettlementIntent',
            'types': {'SettlementIntent': [{'name': n, 'type': t} for n, t in TYPES],
                      'EIP712Domain': [{'name': 'name', 'type': 'string'}, {'name': 'version', 'type': 'string'},
                                       {'name': 'chainId', 'type': 'uint256'}, {'name': 'verifyingContract', 'type': 'address'}]},
            'message': {n: getattr(intent, n) for n, _ in TYPES}}


def digest(intent: SettlementIntent) -> bytes:
    domain = keccak256(keccak256(DOMAIN_STRING.encode()) +
                       keccak256(b'HKRMBRedemptionController') + keccak256(b'1') +
                       _word(intent.chainId) + _encode('address', intent.target))
    struct_hash = keccak256(keccak256(TYPE_STRING.encode()) +
                            b''.join(_encode(t, getattr(intent, n)) for n, t in TYPES))
    return keccak256(b'\x19\x01' + domain + struct_hash)


def _add(a, b):
    if a is None: return b
    if b is None: return a
    if a[0] == b[0] and (a[1] + b[1]) % P == 0: return None
    if a == b:
        if a[1] == 0: return None
        slope = 3*a[0]*a[0]*pow(2*a[1], -1, P) % P
    else:
        slope = (b[1]-a[1])*pow((b[0]-a[0]) % P, -1, P) % P
    x = (slope*slope-a[0]-b[0]) % P
    return x, (slope*(a[0]-x)-a[1]) % P


def _mul(k: int, point):
    out = None
    while k:
        if k & 1: out = _add(out, point)
        point = _add(point, point)
        k >>= 1
    return out


def address_from_public(point) -> str:
    if point is None or not 0 <= point[0] < P or not 0 <= point[1] < P:
        raise ValueError('INVALID_PUBLIC_KEY')
    return '0x' + keccak256(point[0].to_bytes(32, 'big') + point[1].to_bytes(32, 'big'))[-20:].hex()


def recover_signer(message_digest: bytes, signature: bytes) -> str:
    """Accept OpenZeppelin ECDSA's 65-byte, low-s, v=27/28 signature."""
    if len(message_digest) != 32 or len(signature) != 65:
        raise ValueError('INVALID_SIGNATURE_LENGTH')
    r = int.from_bytes(signature[:32], 'big')
    s = int.from_bytes(signature[32:64], 'big')
    v = signature[64]
    if not 1 <= r < N or not 1 <= s <= N//2 or v not in (27, 28):
        raise ValueError('INVALID_SIGNATURE')
    x = r  # Ethereum's ecrecover uses recid 0/1 (no x = r + n branch)
    y2 = (pow(x, 3, P) + 7) % P
    y = pow(y2, (P+1)//4, P)
    if y*y % P != y2:
        raise ValueError('INVALID_SIGNATURE_POINT')
    if y % 2 != v - 27: y = P - y
    point = (x, y)
    if _mul(N, point) is not None:
        raise ValueError('INVALID_SIGNATURE_POINT')
    z = int.from_bytes(message_digest, 'big') % N
    inverse = pow(r, -1, N)
    public = _add(_mul(s*inverse % N, point), _mul((-z*inverse) % N, G))
    if public is None:
        raise ValueError('INVALID_SIGNATURE')
    return address_from_public(public)


def verify_signer(intent: SettlementIntent, signature: bytes, expected_address: str) -> bool:
    _hex(expected_address, 20)
    try:
        return recover_signer(digest(intent), signature).lower() == expected_address.lower()
    except ValueError:
        return False
