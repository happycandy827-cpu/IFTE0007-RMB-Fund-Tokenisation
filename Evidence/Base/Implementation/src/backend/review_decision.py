"""Off-chain human rejection attestation; it can never authorize settlement."""
from .crypto_authorization import _library

def reject_action() -> str:
    _, _, keccak, _ = _library()
    return '0x' + keccak(text='REJECT_REDEMPTION_V2').hex()


def rejection_typed_data(*, chain_id: int, controller: str, digest: str,
                         request_id: int, nonce: int, expiry: int) -> dict:
    return {
        'types': {
            'EIP712Domain': [
                {'name': 'name', 'type': 'string'}, {'name': 'version', 'type': 'string'},
                {'name': 'chainId', 'type': 'uint256'}, {'name': 'verifyingContract', 'type': 'address'}],
            'ReviewDecision': [
                {'name': 'intentDigest', 'type': 'bytes32'}, {'name': 'requestId', 'type': 'uint256'},
                {'name': 'nonce', 'type': 'uint256'}, {'name': 'action', 'type': 'bytes32'},
                {'name': 'expiry', 'type': 'uint256'}]},
        'primaryType': 'ReviewDecision',
        'domain': {'name': 'HKRMBHumanReview', 'version': '1',
                   'chainId': chain_id, 'verifyingContract': controller},
        'message': {'intentDigest': digest, 'requestId': request_id, 'nonce': nonce,
                    'action': reject_action(), 'expiry': expiry}}


def verified_rejection_signer(data: dict, signature_hex: str) -> str:
    account, encode_typed_data, _, _ = _library()
    if not isinstance(signature_hex, str) or not signature_hex.startswith('0x') or len(signature_hex) != 132:
        raise ValueError('INVALID_REJECTION_SIGNATURE')
    try:
        message = encode_typed_data(full_message=data)
        return account.recover_message(message, signature=signature_hex).lower()
    except Exception as exc:
        raise ValueError('INVALID_REJECTION_SIGNATURE') from exc
