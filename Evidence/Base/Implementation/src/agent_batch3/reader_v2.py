"""Supervisor-only read of the reviewed Ganache rollover before any new request."""
import hashlib
import json
from pathlib import Path
import sys
import time

from backend import ganache_rollforward as roll
from backend.chain_state import ChainReader, ChainStateError, LocalHttpTransport, _word_address
from backend.crypto_authorization import CryptoUnavailable
from backend.evidence import EvidenceError
from backend.finance import nav_e8

POLICY = Path(__file__).resolve().with_name("policy_v2.json")
PIN = "37a38fe10182b65f0413b114189967751a35b2ddc99a6189b63cb1ee56fb4454"
READ_METHODS = frozenset(("eth_chainId", "eth_blockNumber", "eth_getBlockByNumber",
                          "eth_getCode", "eth_call"))


def check(ok, code):
    if not ok:
        raise ChainStateError(code)


class _OwnerRPC(LocalHttpTransport):
    def call(self, method, params):
        check(method in READ_METHODS and self.url == "http://127.0.0.1:8545", "RPC_SCOPE")
        return super().call(method, params)


def _context():
    check(POLICY.resolve() == POLICY, "POLICY_PATH")
    raw = POLICY.read_bytes()
    check(hashlib.sha256(raw).hexdigest() == PIN, "POLICY_PIN")
    cfg = json.loads(raw)
    files = roll.inputs()
    # Same byte set for validation and decoding. No second read or user-supplied pins.
    report = roll._verify(files)
    dep, hist = (json.loads(files[k]) for k in ("deployment", "rpc"))
    h = report["inputsSHA256"]
    check(cfg["chainId"] == dep["state"]["chainId"] == 1337 and cfg["rpc"] == dep["rpc"]
          and cfg["deploymentSHA256"] == h["deployment"] and cfg["addresses"] == hist["addresses"]
          and cfg["codeSHA256"] == hist["codeSHA256"] and cfg["anchors"]["43"] == roll.BLOCK
          and cfg["previousEvidenceSHA256"] == h["v1"] and cfg["reviewIds"] == []
          and cfg["diagnosticOnly"] == 4, "OWNER_POLICY")
    check(cfg["valuationVersion"] == report["intendedVersion"] == 2 and
          cfg["sourceSHA256"] == {k: h[k] for k in ("A", "B")} and
          report["parameters"]["evidenceHash"] == "0x"+h["A"], "SOURCE_POLICY")
    return cfg, report, hist


def _reader(cfg):
    a = cfg["addresses"]
    return ChainReader(_OwnerRPC(cfg["rpc"]), expected_chain_id=cfg["chainId"],
                       expected_controller=a["controller"], expected_share=a["share"],
                       expected_cash=a["cash"], pinned_code_sha256=cfg["codeSHA256"],
                       live_provenance_verified=True)


def _head(reader, tag):
    b = reader._rpc("eth_getBlockByNumber", [tag, False])
    return (int(b["number"], 16), b["hash"], int(b["timestamp"], 16))


def _capture(reader, cfg):
    # ChainReader verifies bytecode, bindings and ABI. Strip request 4 immediately.
    s = reader.read_request(cfg["diagnosticOnly"])
    tip = (s.block_number, s.block_hash, s.block_time)
    check(s.block_number >= 43, "SHORT_HISTORY")
    check(s.chain_id == cfg["chainId"] and
          all(getattr(s, name) == addr for name, addr in cfg["addresses"].items()), "DEPLOYMENT")
    anchors = {}
    for n, digest in cfg["anchors"].items():
        number, actual, _ = _head(reader, hex(int(n)))
        check(number == int(n) and actual == digest, "ANCHOR_"+n)
        anchors[n] = actual
    tag = hex(s.block_number)
    book = {key: reader._call(s.controller, key+"()", ["uint256"], tag)[0]
            for key in ("nextRequestId", "openedAt", "netAssetsCents", "navFromBookE8",
                        "overnightPrincipalCents", "termPrincipalCents", "accruedTermInterestCents")}
    shares = {key: reader._call(s.share, "balanceOf(address)", ["uint256"], tag, _word_address(addr))[0]
              for key, addr in (("A", s.roles["investorA"]), ("B", s.roles["investorB"]),
                                ("escrow", s.controller))}
    pending = _head(reader, "pending")
    check(_head(reader, tag) == tip and _head(reader, "latest") == tip, "HEAD_CHANGED")
    check(int(reader._rpc("eth_chainId", []), 16) == s.chain_id, "CHAIN_CHANGED")
    return {"chainId": s.chain_id, "addresses": reader.addresses, "codeSHA256": reader.pins,
            "anchors": anchors, "head": tip, "pending": pending, "pendingEqualsHead": pending == tip,
            "nextBlockTimeVerified": False, "lifecycle": s.lifecycle, "bindingsReady": s.bindings_ready,
            "requestsPaused": s.requests_paused, "valuation": s.valuation, "roles": s.roles,
            "book": book, "balances": {k:v for k,v in s.balances.items() if k!="holderShareUnits"},
            "shareBalances": shares, "readerTrusted": s.trusted}


def _compare(snapshot, context, now):
    cfg, report, hist = context
    ledger, params = report["v2"], report["parameters"]
    k, balances = snapshot["book"], snapshot["balances"]
    v = snapshot["valuation"]
    n, _, ts = snapshot["head"]
    check(snapshot["roles"] == hist["diagnosticRequest4Snapshot"]["roles"], "ROLE_MISMATCH")
    check(snapshot["lifecycle"] == 2 and snapshot["bindingsReady"] and
          not snapshot["requestsPaused"] and k["openedAt"] == hist["book"]["openedAt"], "FUND_STATE")
    check(v["version"] == cfg["valuationVersion"], "VALUATION_VERSION")
    check(n > report["anchor"]["blockNumber"], "NOT_AFTER_ANCHOR")
    check(v["active"] is True, "INACTIVE")
    check(v["evidenceHash"] == params["evidenceHash"], "VALUATION_HASH")
    start, end = params["pricingDateUTC"], params["validUntil"]
    check((v["pricingDateUTC"], v["validUntil"]) == (start, end), "VALUATION_DATES")
    check(start <= v["publishedAt"] <= ts < end, "BLOCK_WINDOW")
    # Conservative host check on a stale or forward-shifted chain. No clock adjustments.
    check(ts <= now < end, "HOST_WINDOW")
    check(balances["cashBookCents"] == balances["cashTokenCents"] == ledger["cash_cents"], "CASH")
    check(k["overnightPrincipalCents"] == ledger["overnight_cents"] and
          k["termPrincipalCents"] == ledger["term_cents"] and
          k["accruedTermInterestCents"] == ledger["interest_receivable_cents"], "COMPONENTS")
    net = (balances["cashBookCents"] + k["overnightPrincipalCents"] + k["termPrincipalCents"]
           + k["accruedTermInterestCents"] - ledger["liabilities_cents"])
    check(net == ledger["netAssetsCents"] == k["netAssetsCents"], "NET_ASSETS")
    supply = balances["totalShareUnits"]
    check(supply == ledger["share_units"] == sum(snapshot["shareBalances"].values()), "SUPPLY")
    check(k["nextRequestId"] == hist["book"]["nextRequestId"] and
          snapshot["shareBalances"] == hist["shareBalances"] and
          balances["lockedShareUnits"] == snapshot["shareBalances"]["escrow"], "REQUEST_OR_LOCK_CHANGED")
    check(nav_e8(net, supply) == k["navFromBookE8"] == ledger["navE8"] == v["navE8"], "NAV")


def _inspect(*, simulated_reader=None, simulated_now=None):
    # Only the internal test hook can inject a reader. It can never report a live match.
    simulated = simulated_reader is not None
    result = {"mode": "SIMULATED_SNAPSHOT" if simulated else "OWNER_LOCAL_RPC",
              "status": "STOP", "executionAuthorized": False, "agentStarted": False,
              "gate": "Not reached", "execution": "Not reached", "policySHA256": PIN}
    try:
        context = _context()
        cfg, report, _ = context
        result["inputsSHA256"] = report["inputsSHA256"]
        result["expectedParameters"] = report["parameters"]
        if simulated:
            reader = simulated_reader
        else:
            check(simulated_now is None, "CLOCK_OVERRIDE")
            reader = _reader(cfg)
        snapshot = _capture(reader, cfg)
        result["snapshot"] = snapshot
        if simulated:
            check(not snapshot["readerTrusted"], "MOCK_TRUST")
        else:
            check(snapshot["readerTrusted"] and snapshot["codeSHA256"] == cfg["codeSHA256"], "PROVENANCE")
        observed = simulated_now if simulated else int(time.time())
        check(type(observed) is int, "CLOCK")
        result["observedEpoch"] = observed
        _compare(snapshot, context, observed)
        result["status"] = "SIMULATED_MATCH" if simulated else "READ_ONLY_MATCH"
    except (ChainStateError, EvidenceError, CryptoUnavailable, OSError, KeyError, TypeError, ValueError,
            AttributeError, IndexError) as exc:
        result["reason"] = getattr(exc, "code", type(exc).__name__)
    return result


def read_current():
    """No argument, no requests for approval, no caller-selected input, URL or timestamp."""
    return _inspect()


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("No arguments accepted")
    result = read_current()
    print(json.dumps(result, indent=2))
    sys.exit(0 if result["status"] == "READ_ONLY_MATCH" else 1)
