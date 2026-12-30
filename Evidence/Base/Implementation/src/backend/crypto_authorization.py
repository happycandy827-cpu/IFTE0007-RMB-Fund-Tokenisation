"""Maintained eth-account adapter. Never falls back to local reference crypto."""

from .eip712_offline import SettlementIntent, typed_data


class CryptoUnavailable(RuntimeError):
    pass


PINNED_ETH_ACCOUNT = '0.13.7'


def _library():
    try:
        from eth_account import Account, __version__
        from eth_account.messages import encode_typed_data
        from eth_utils import keccak
        from eth_keys.constants import SECPK1_N
    except (ImportError, OSError) as exc:
        raise CryptoUnavailable('CRYPTO_DEPENDENCY_UNAVAILABLE') from exc
    if __version__ != PINNED_ETH_ACCOUNT:
        raise CryptoUnavailable('CRYPTO_VERSION_MISMATCH')
    return Account, encode_typed_data, keccak, SECPK1_N


def require_formal_crypto() -> None:
    """Fail closed at service startup as well as at each authorization check."""
    _library()


def function_selector(signature: str) -> str:
    _, _, keccak, _ = _library()
    return keccak(text=signature)[:4].hex()


def settle_action() -> str:
    _, _, keccak, _ = _library()
    return '0x' + keccak(text='SETTLE_REDEMPTION_V2').hex()


def formal_digest(intent: SettlementIntent) -> bytes:
    _, encode_typed_data, keccak, _ = _library()
    msg = encode_typed_data(full_message=typed_data(intent))
    return keccak(b'\x19' + msg.version + msg.header + msg.body)


def recover_formal_signer(intent: SettlementIntent, signature: bytes) -> str:
    account, encode_typed_data, _, curve_order = _library()
    if not isinstance(signature, bytes) or len(signature) != 65:
        raise ValueError('INVALID_SIGNATURE_LENGTH')
    r = int.from_bytes(signature[:32], 'big')
    s = int.from_bytes(signature[32:64], 'big')
    if not 1 <= r < curve_order or not 1 <= s <= curve_order // 2 or signature[64] not in (27, 28):
        raise ValueError('NON_CANONICAL_SIGNATURE')
    msg = encode_typed_data(full_message=typed_data(intent))
    try:
        return account.recover_message(msg, signature=signature).lower()
    except Exception as exc:
        raise ValueError('INVALID_SIGNATURE') from exc


def formal_verify(intent: SettlementIntent, signature: bytes, expected_signer: str) -> bool:
    if not isinstance(expected_signer, str) or not expected_signer.startswith('0x') or len(expected_signer) != 42:
        raise ValueError('INVALID_EXPECTED_SIGNER')
    try:
        return recover_formal_signer(intent, signature) == expected_signer.lower()
    except ValueError:
        return False
