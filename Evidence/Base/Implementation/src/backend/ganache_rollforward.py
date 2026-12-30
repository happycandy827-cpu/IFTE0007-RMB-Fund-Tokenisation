"""Offline only. One reviewed owner Ganache v1 -> v2 case. No transport or signer."""
import hashlib
import json
import sys
from dataclasses import asdict
from pathlib import Path

from eth_utils import keccak

from .evidence import EvidenceError, verify_bytes
from .finance import redeem

ROOT = Path(__file__).resolve().parents[1]
OWNER = Path("evidence/stage_03/owner_approval_instance")
PRE = Path("evidence/stage_04/batch_03_preflight_20261216T223316Z")
FILES = {
    "deployment": OWNER / "deployment.json",
    "v1": OWNER / "owner_valuation_2026-12-16_v1.json",
    "model": Path("evidence/stage_01/financial_feasibility.json"),
    "receipt": OWNER / "request1_settlement_receipt_20261215.json",
    "after": OWNER / "request1_after_settlement_20261215.json",
    "rpc": PRE / "probe_20261216T223354774736Z/rpc.json",
    "A": PRE / "ganache_v2_A.json",
    "B": PRE / "ganache_v2_B.json",
    "review": PRE / "review_manifest.json",
}
# Trust is rooted in the previously reviewed bytes, never supplied by the candidate.
PINS = {
    "deployment": "1494ea9cd4287c57e3fa1f93ed0c71fa7ccb6780f46ddb7f537d56ca2e6d368e",
    "review": "89cd9bc74840aab47423dd8ffedf308bef3f750932fad32530a66ecf076f8079",
    "model": "138381d07c08e35fba5419888e6528e5008d2031c8c06e997891e0415e13aba0",
}
MANIFEST_KEYS = {"rpc": "observedRPC_SHA256", "v1": "previousEvidenceSHA256",
                 "receipt": "historicalReceiptSHA256", "after": "historicalAfterSHA256",
                 "A": "A_SHA256", "B": "B_SHA256"}
BLOCK = "0x509f94bf65ee0ed8370458a733034d64a447c41c2d930130ea3377039c8e95c0"
TX = "0x990e434ab67de6f7fb70918c7cd225d275bf63dedc39682dcc84346ce211d3c2"


def require(ok, code):
    if not ok:
        raise EvidenceError(code)


def inputs():
    data = {}
    for key, rel in FILES.items():
        path = ROOT / rel
        require(path.resolve() == path, "INPUT_PATH:" + key)
        try:
            data[key] = path.read_bytes()
        except OSError as exc:
            raise EvidenceError("INPUT_UNAVAILABLE:" + key) from exc
    return data


def _check_bytes(data):
    hashes = {}
    for key in FILES:
        require(type(data.get(key)) is bytes, "INPUT_MISSING:" + key)
        hashes[key] = hashlib.sha256(data[key]).hexdigest()
    for key, digest in PINS.items():
        require(hashes[key] == digest, "PIN:" + key)
    review = json.loads(data["review"])
    for key, field in MANIFEST_KEYS.items():
        require(hashes[key] == review[field], "PIN:" + key)
    return hashes


def _event(signature):
    return "0x" + keccak(text=signature).hex()


def _topic(address):
    return "0x" + address[2:].zfill(64)


def _settlement(receipts, deployment, after):
    # Only a single receipt is admissible. Multiple logs corroborate one debit.
    require(len(receipts) == 1, "SETTLEMENT_COUNT")
    r = receipts[0]
    addr = {k: v.lower() for k, v in deployment["addresses"].items()}
    ctrl = addr["controller"]
    owner = deployment["roles"]["investorA"].lower()
    require(r["status"] == "0x1" and r["transactionHash"] == TX and
            r["from"] == deployment["roles"]["executor"].lower() and r["to"] == ctrl and
            int(r["blockNumber"], 16) == after["blockNumber"] == 37 and
            r["blockHash"] == after["blockHash"] and after["chainId"] == 1337, "RECEIPT")
    logs = r["logs"]
    require(len(logs) == 4, "LOG_COUNT")
    for i, log in enumerate(logs):
        require(log["removed"] is False and int(log["logIndex"], 16) == i and
                all(log[k] == r[k] for k in ("blockNumber","blockHash","transactionHash","transactionIndex")),
                "LOG_ORIGIN")
    payment, burn, redeemed, settled = logs
    transfer = _event("Transfer(address,address,uint256)")
    require(settled["address"] == ctrl and settled["topics"] == [
        _event("RedemptionSettled(uint256,address,uint256,uint256)"), hex_word(1), _topic(owner)]
        and len(settled["data"]) == 130, "REQUEST_EVENT")
    shares = int(settled["data"][2:66], 16)
    cents = int(settled["data"][66:], 16)
    require(payment["address"] == addr["cash"] and
            payment["topics"] == [transfer, _topic(ctrl), _topic(owner)] and
            payment["data"] == hex_word(cents), "CASH_TRANSFER")
    require(burn["address"] == redeemed["address"] == addr["share"] and
            burn["topics"] == [transfer, _topic(ctrl), hex_word(0)] and
            redeemed["topics"] == [_event("FundUnitsRedeemed(uint256)")] and
            burn["data"] == redeemed["data"] == hex_word(shares), "BURN")
    q = after["request"]
    require(q["holder"] == q["recipient"] == owner and q["status"] == 3 and
            q["approvedVersion"] == 1 and q["shares"] == shares == 10_000_000_000 and
            q["approvedCashCents"] == cents == after["recipientCashCents"] == 1_000_300, "SETTLED_STATE")
    return shares, cents


def hex_word(n):
    return "0x" + n.to_bytes(32, "big").hex()


def _ledger_row(ledger):
    return {**asdict(ledger), "netAssetsCents": ledger.net_assets_cents, "navE8": ledger.nav_e8()}


def _compare_book(ledger, book, balances):
    require(balances["cashTokenCents"] == balances["cashBookCents"] == ledger.cash_cents and
            balances["totalShareUnits"] == ledger.share_units and
            book["overnightPrincipalCents"] == ledger.overnight_cents and
            book["termPrincipalCents"] == ledger.term_cents and
            book["accruedTermInterestCents"] == ledger.interest_receivable_cents and
            book["netAssetsCents"] == ledger.net_assets_cents and
            book["navFromBookE8"] == ledger.nav_e8(), "BOOK_MISMATCH")


def _compare_drafts(a, b, review, ledger, v1, opened):
    # Semantic checks are separate from byte pins for diagnostic tests only.
    scope = review["scope"]
    require(a["reference"]["chainId"] == 1337, "CHAIN")
    require(a["reference"] == scope, "ANCHOR")
    require(a["previousVersion"] == v1.intended_version and a["intendedVersion"] == 2 and
            a["previousEvidenceHash"] == v1.sha256, "PREDECESSOR")
    require(a["settledRequestId"] == 1 and a["settlementTransaction"] == TX, "SETTLEMENT_LINK")
    require(a["schema"] == "owner.simulated.rollforward.v2" and b["schema"] == "simulated.term-interest.v1"
            and a["currency"] == b["currency"] == "RMB" and a["simulationOnly"] is b["simulationOnly"] is True
            and (a["sourceId"], b["sourceId"]) == ("valuation-A", "deposit-B")
            and a["sourceFinancialModelSHA256"] == PINS["model"], "SOURCE")
    require(a["openedAtEpoch"] == opened and
            a["pricingDateEpoch"] == b["asOfEpoch"] == v1.valid_until and
            a["validUntilEpoch"] == v1.valid_until + 86400, "WINDOW")
    require(b["receiptStatus"] == "ACCRUED_UNRECEIVED", "RECEIPT_STATUS")
    require(b["termPrincipalCents"] == ledger.term_cents and
            b["interestCents"] == ledger.interest_receivable_cents, "DEPOSIT_AMOUNT")
    expected = dict(cash=ledger.cash_cents, overnightPrincipal=ledger.overnight_cents,
                    termPrincipal=ledger.term_cents, termInterestAccruedUnreceived=ledger.interest_receivable_cents,
                    liabilities=ledger.liabilities_cents, netAssets=ledger.net_assets_cents)
    require(a["amountsCents"] == expected and a["fundSharesBaseUnits"] == ledger.share_units
            and a["navE8"] == ledger.nav_e8(), "DRAFT_LEDGER")
    require(review["proposedParameters"] == dict(pricingDateUTC=a["pricingDateEpoch"],
            validUntil=a["validUntilEpoch"], accruedInterestCents=ledger.interest_receivable_cents,
            evidenceHash="0x" + review["A_SHA256"]), "PARAMETERS")


def _verify(data):
    hashes = _check_bytes(data)
    d, review, rpc, receipt, after, a, b = (json.loads(data[k]) for k in
        ("deployment", "review", "rpc", "receipt", "after", "A", "B"))
    s = rpc["diagnosticRequest4Snapshot"]  # block-level values only, never reuse request 4
    scope = review["scope"]
    addr = {k: v.lower() for k, v in d["addresses"].items()}
    require(d["environment"] == "INDEPENDENT_GANACHE_STAGE03_OWNER_INSTANCE" and
            d["state"]["chainId"] == rpc["chainId"] == scope["chainId"] == s["chain_id"] == 1337 and
            addr == rpc["addresses"] and scope["controller"] == addr["controller"] and
            all(s[k] == addr[k] and d["codeSha256"][k] == "0x"+rpc["codeSHA256"][k] for k in addr)
            and d["state"]["blockHash"] == rpc["anchor28"]["hash"], "DEPLOYMENT")
    require(scope["blockNumber"] == s["block_number"] == int(rpc["head"]["number"],16) == 43 and
            scope["blockHash"] == s["block_hash"] == rpc["head"]["hash"] == BLOCK and
            s["lifecycle"] == 2 and s["bindings_ready"] and rpc["headUnchanged"], "ANCHOR")
    v1 = verify_bytes(data["v1"], expected_sha256="0x"+review["previousEvidenceSHA256"],
                      source_raw=data["model"], file_name=FILES["v1"].name,
                      expected_opened_at=d["openedAt"], expected_pricing_date=1797379200)
    v = s["valuation"]
    require(d["openedAt"] == rpc["book"]["openedAt"] and v == after["valuation"] and
            v["active"] and v["version"] == v1.intended_version == 1 and
            v["evidenceHash"] == rpc["valuationEvidenceSHA256"] == v1.sha256 and
            v["pricingDateUTC"] == v1.pricing_date and v["validUntil"] == v1.valid_until and
            v["navE8"] == v1.ledger.nav_e8(), "V1_STATE")
    shares, cents = _settlement([receipt], d, after)
    ledger, payout = redeem(v1.ledger, shares, actual_cash_cents=v1.ledger.cash_cents)
    require(payout == cents and ledger.net_assets_cents == v1.ledger.net_assets_cents - cents,
            "PAYMENT_MISMATCH")
    _compare_book(ledger, after, after["balances"])
    _compare_book(ledger, rpc["book"], s["balances"])
    require(rpc["cashBalances"]["controller"] == ledger.cash_cents and
            sum(rpc["shareBalances"].values()) == ledger.share_units and
            rpc["shareBalances"]["escrow"] == s["balances"]["lockedShareUnits"], "TOKEN_BALANCES")
    _compare_drafts(a, b, review, ledger, v1, d["openedAt"])
    return {"scope": "GANACHE_OWNER_43_OFFLINE_ONLY", "status": "DRAFT_VERIFIED_OFFLINE",
            "inputsSHA256": hashes, "anchor": scope, "v1": _ledger_row(v1.ledger),
            "singleDebit": {"requestId": 1, "tx": TX, "block": after["blockNumber"],
                            "shares": shares, "cashCents": cents},
            "v2": _ledger_row(ledger), "intendedVersion": 2, "parameters": review["proposedParameters"],
            "historicalTimes": {"publishedAt": v["publishedAt"], "settlementBlockTime": after["blockTime"],
                                "timestampInversion": after["blockTime"] < v["publishedAt"]},
            "publisher": s["roles"]["valuationPublisher"], "executionAuthorized": False,
            "liveWindow": "NOT_CHECKED", "publishedVersionAndHash": "NOT_TESTED",
            "agentProposal": "NOT_TESTED"}


def verify_ganache_v2():
    """Fixed input entry point. This report is not a live eligibility or authorization object."""
    return _verify(inputs())


if __name__ == "__main__":
    try:
        require(len(sys.argv) == 1, "NO_ARGUMENTS_ALLOWED")
        print(json.dumps(verify_ganache_v2(), indent=2))
    except EvidenceError as exc:
        print(json.dumps({"status": "REJECTED", "reason": exc.code, "executionAuthorized": False}))
        sys.exit(1)
