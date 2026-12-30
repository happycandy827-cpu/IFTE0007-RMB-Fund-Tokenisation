"""Loopback-only Stage 3 HTTP API. Run with the pinned rmb-fund-v2 Conda Python."""

import hashlib
import json
import sys
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer, ThreadingHTTPServer
from urllib.parse import urlparse

from . import config
from .crypto_authorization import require_formal_crypto
from .evidence import EvidenceError, verify_file
from .finance import FinancialError, decimal_units, quote_cash_cents
from .gate import ApprovalClaim, GateContext, evaluate
from .local_workflow import LocalWorkflow, LocalApprovalBook, WorkflowError
from .review_decision import rejection_typed_data
from .eip712_offline import SettlementIntent
from .crypto_authorization import function_selector

MAX_BODY = 16 * 1024
LOCAL_WORKFLOW = None
LOCAL_APPROVALS = None
REQUEST5_MODE = False


def _fields(obj: object, required: set[str], optional: set[str] = frozenset()) -> dict:
    if not isinstance(obj, dict) or not required.issubset(obj) or set(obj) - required - optional:
        raise ValueError("INVALID_REQUEST_FIELDS")
    return obj


def _number(obj: dict, key: str, *, allow_zero: bool = False) -> int:
    return decimal_units(obj[key], allow_zero=allow_zero)


def _evidence_result(e):
    return {"status": "VALID_OFFLINE_EVIDENCE", "source": "local_file", "onChainVerified": False,
            "fileId": e.file_name, "sha256": e.sha256, "pricingDateUTC": str(e.pricing_date),
            "validUntil": str(e.valid_until), "intendedVersion": str(e.intended_version),
            "cashCents": str(e.ledger.cash_cents), "netAssetsCents": str(e.ledger.net_assets_cents),
            "shareUnits": str(e.ledger.share_units), "navE8": str(e.ledger.nav_e8())}


def dispatch(method: str, path: str, body: object | None = None) -> tuple[int, dict]:
    """Pure request dispatcher for offline tests; every chain or signing path fails closed."""
    if REQUEST5_MODE:
        from .request5_flow import dispatch as dispatch5
        if REQUEST5_MODE == 'recheck':
            from . import request5_recheck
            return dispatch5(method, path, body, LOCAL_APPROVALS, profile=request5_recheck)
        return dispatch5(method, path, body, LOCAL_APPROVALS)
    if method == "GET" and path == "/v1/health":
        connected=False
        if LOCAL_WORKFLOW is not None:
            try: connected=LOCAL_WORKFLOW.snapshot(1).trusted
            except (ValueError, OSError): connected=False
        return 200, {"service": "stage03-local" if connected else "stage03-offline",
                     "status": "PARTIAL_IMPLEMENTATION_LOCAL_TEST" if connected else "PARTIAL_IMPLEMENTATION_OFFLINE_MODULES",
                     "stage2B": "Pending — Valuation Date Constraint", "chainConnected": connected,
                     "signingEnabled": False, "agentRunning": False}
    if LOCAL_WORKFLOW is not None and method == "GET" and path.startswith('/v1/proposals/redemption/'):
        request_id = path.removeprefix('/v1/proposals/redemption/')
        if not request_id.isdecimal() or int(request_id) < 1: raise ValueError('INVALID_REQUEST_ID')
        return 200, LOCAL_WORKFLOW.proposal(int(request_id))
    if LOCAL_WORKFLOW is not None and method == "POST" and path == '/v1/approvals/prepare':
        obj = _fields(body, {'requestId'})
        if type(obj['requestId']) is not int or obj['requestId'] < 1: raise ValueError('INVALID_REQUEST_ID')
        proposal = LOCAL_WORKFLOW.proposal(obj['requestId'])
        LOCAL_APPROVALS.create(proposal,LOCAL_WORKFLOW)
        return 200, {'status':'Pending','digest':proposal['digest'], 'review':proposal,
                     'testOnly':True, 'canSignGate':False}
    if LOCAL_WORKFLOW is not None and method == "POST" and path == '/v1/approvals/submit':
        obj = _fields(body, {'digest','humanSignature'})
        result = LOCAL_APPROVALS.accept_signature(obj['digest'],obj['humanSignature'],LOCAL_WORKFLOW)
        return 200, {'status':result.status.value,'digest':result.digest,
                     'signer':result.signer,'testOnly':True,'canSignGate':False}
    if LOCAL_WORKFLOW is not None and method == "POST" and path == '/v1/approvals/rejection/prepare':
        obj=_fields(body,{'digest'})
        raw,status,_,_=LOCAL_APPROVALS._row(obj['digest'])
        if status!='Pending': raise WorkflowError('APPROVAL_NOT_PENDING')
        intent=SettlementIntent(**json.loads(raw))
        snapshot=LOCAL_WORKFLOW.snapshot(intent.requestId)
        if not snapshot.trusted or snapshot.request['status']!=1 or snapshot.valuation['version']!=intent.valuationVersion:
            raise WorkflowError('APPROVAL_STALE')
        expiry=min(intent.expiry,snapshot.block_time+900)
        if expiry<=snapshot.block_time: raise WorkflowError('REJECTION_EXPIRED')
        return 200, {'digest':obj['digest'], 'typedData':rejection_typed_data(chain_id=intent.chainId,
            controller=intent.target,digest=obj['digest'],request_id=intent.requestId,
            nonce=intent.nonce,expiry=expiry), 'testOnly':True}
    if LOCAL_WORKFLOW is not None and method == "POST" and path == '/v1/approvals/reject':
        obj=_fields(body,{'digest','expiry','humanSignature'})
        result=LOCAL_APPROVALS.reject_signed(obj['digest'],obj['expiry'],obj['humanSignature'],LOCAL_WORKFLOW)
        return 200, {'status':result.status.value,'digest':result.digest,'testOnly':True,'canSignGate':False}
    if LOCAL_WORKFLOW is not None and method == "POST" and path == '/v1/approvals/revoke/confirm':
        obj=_fields(body,{'digest','transactionHash'})
        result=LOCAL_APPROVALS.confirm_onchain_revoke(obj['digest'],obj['transactionHash'],LOCAL_WORKFLOW)
        return 200, {'status':result.status.value,'digest':result.digest,'testOnly':True,'canSignGate':False}
    if LOCAL_WORKFLOW is not None and method == "GET" and path.startswith('/v1/approvals/revoke/prepare/'):
        digest=path.removeprefix('/v1/approvals/revoke/prepare/')
        if len(digest)!=66 or not digest.startswith('0x'): raise ValueError('INVALID_DIGEST')
        raw,status,_,_=LOCAL_APPROVALS._row(digest)
        if status!='Approved': raise WorkflowError('APPROVAL_NOT_APPROVED')
        intent=SettlementIntent(**json.loads(raw))
        s=LOCAL_WORKFLOW.snapshot(intent.requestId)
        if (not s.trusted or s.request['status']!=1 or
            s.request['approvedDigest'].lower()!=digest.lower() or
            s.roles['humanApprover'].lower()!=LOCAL_WORKFLOW.manifest['ownerHumanAddress'].lower()):
            raise WorkflowError('ONCHAIN_APPROVAL_NOT_CURRENT')
        return 200, {'digest':digest,'requestId':intent.requestId,'chainId':s.chain_id,
                     'controller':s.controller,'humanApprover':s.roles['humanApprover'],
                     'cashCents':intent.cashCents,'shares':intent.shares,'recipient':intent.recipient,
                     'valuationVersion':intent.valuationVersion,'evidenceHash':intent.evidenceHash,
                     'callData':'0x'+function_selector('revoke(uint256)')+format(intent.requestId,'064x'),
                     'testOnly':True}
    if LOCAL_WORKFLOW is not None and method == "GET" and path.startswith('/v1/approvals/'):
        digest=path.removeprefix('/v1/approvals/')
        if len(digest)!=66 or not digest.startswith('0x'): raise ValueError('INVALID_DIGEST')
        result=LOCAL_APPROVALS.refresh(digest,LOCAL_WORKFLOW)
        return 200, {'status':result.status.value,'digest':result.digest,
                     'testOnly':True,'canSignGate':False}
    if method == "GET" and (path == "/v1/chain/state" or path.startswith("/v1/requests/") or path.startswith("/v1/transactions/")):
        return 503, {"code": "CHAIN_UNAVAILABLE", "source": "none", "onChainVerified": False}
    if method == "POST" and path == "/v1/evidence/valuations/verify":
        obj = _fields(body, {"fileId", "expectedSha256"})
        if not isinstance(obj["fileId"], str) or not isinstance(obj["expectedSha256"], str):
            raise ValueError("INVALID_REQUEST_FIELDS")
        e = verify_file(obj["fileId"], expected_sha256=obj["expectedSha256"])
        return 200, _evidence_result(e)
    if method == "POST" and path == "/v1/finance/quote":
        obj = _fields(body, {"shares", "navE8", "cashBookCents", "actualCashCents"})
        shares = _number(obj, "shares")
        nav = _number(obj, "navE8")
        book = _number(obj, "cashBookCents", allow_zero=True)
        actual = _number(obj, "actualCashCents", allow_zero=True)
        amount = quote_cash_cents(shares, nav)
        liquid = amount <= book and amount <= actual
        return 200, {"source": "caller_supplied_offline", "cashCents": str(amount),
                     "rounding": "floor_to_cent", "liquidity": "SUFFICIENT_OFFLINE" if liquid else "INSUFFICIENT_LIQUIDITY",
                     "onChainVerified": False, "canSettle": False}
    if method == "POST" and path == "/v1/gate/evaluate":
        required = {"fileId", "nowUTC", "valuationActive", "valuationVersion", "valuationHash",
                    "navE8", "requestId", "requestPending", "holder", "recipient", "shares",
                    "cashCents", "nonce", "cashBookCents", "tokenBalanceCents", "chainId",
                    "target", "shareToken", "cashToken", "action"}
        obj = _fields(body, required, {"approval"})
        if obj["fileId"] not in (config.VALUATION_FILE, None):
            raise EvidenceError("EVIDENCE_NOT_APPROVED_FOR_PERIOD")
        if type(obj["valuationActive"]) is not bool or type(obj["requestPending"]) is not bool:
            raise ValueError("INVALID_REQUEST_FIELDS")
        for key in ("holder", "recipient", "valuationHash", "target", "shareToken", "cashToken", "action"):
            if not isinstance(obj[key], str):
                raise ValueError("INVALID_REQUEST_FIELDS")
        e = verify_file(config.VALUATION_FILE) if obj["fileId"] else None
        approval = None
        if "approval" in obj:
            a = _fields(obj["approval"], {"requestId", "holder", "recipient", "shares", "cashCents",
                                          "valuationVersion", "evidenceHash", "nonce", "expiry", "chainId",
                                          "target", "shareToken", "cashToken", "action"})
            for key in ("holder", "recipient", "evidenceHash", "target", "shareToken", "cashToken", "action"):
                if not isinstance(a[key], str):
                    raise ValueError("INVALID_REQUEST_FIELDS")
            approval = ApprovalClaim(_number(a, "requestId"), a["holder"], a["recipient"],
                                     _number(a, "shares"), _number(a, "cashCents"),
                                     _number(a, "valuationVersion"), a["evidenceHash"],
                                     _number(a, "nonce", allow_zero=True), _number(a, "expiry"),
                                     _number(a, "chainId"), a["target"], a["shareToken"], a["cashToken"], a["action"])
        ctx = GateContext(e, _number(obj, "nowUTC"), obj["valuationActive"],
                          _number(obj, "valuationVersion", allow_zero=True), obj["valuationHash"],
                          _number(obj, "navE8", allow_zero=True), _number(obj, "requestId"),
                          obj["requestPending"], obj["holder"], obj["recipient"],
                          _number(obj, "shares"), _number(obj, "cashCents", allow_zero=True),
                          _number(obj, "nonce", allow_zero=True),
                          _number(obj, "cashBookCents", allow_zero=True),
                          _number(obj, "tokenBalanceCents", allow_zero=True), approval,
                          _number(obj, "chainId"), obj["target"], obj["shareToken"], obj["cashToken"], obj["action"])
        decision = evaluate(ctx)
        return 200, {"code": decision.code, "offlineChecksPassed": decision.offline_checks_passed,
                     "canSign": False, "chainVerified": False, "humanSignatureVerified": False,
                     "source": "caller_supplied_offline_fixture"}
    if method == "POST" and path in ("/v1/proposals/redemption", "/v1/approvals/prepare", "/v1/approvals/submit", "/v1/execution/prepare", "/v1/agent/proposals", "/v1/replay/evaluate"):
        return 501, {"code": "NOT_IMPLEMENTED_OR_AUTHORIZED", "canSign": False}
    return 404, {"code": "NOT_FOUND"}


class Handler(BaseHTTPRequestHandler):
    def _review_asset(self):
        name = urlparse(self.path).path
        filename = {'/owner-review': 'owner_review.html', '/owner-revoke': 'owner_revoke.html',
                    '/owner-review.js': 'owner_review.js',
                    '/owner-review.css': 'owner_review.css', '/owner-revoke.js': 'owner_revoke.js'}.get(name)
        if REQUEST5_MODE and name == '/ethers-review.js':
            filename = 'ethers-review.js'
        if filename is None or LOCAL_WORKFLOW is None or not LOCAL_WORKFLOW.manifest['environment'].endswith('OWNER_INSTANCE'):
            self.send_error(404)
            return
        if filename == 'ethers-review.js':
            raw = (config.PROJECT_ROOT/'node_modules/ethers/dist/ethers.umd.min.js').read_bytes()
            if hashlib.sha256(raw).hexdigest() != '9a85a5aa81305f85e6546452fd2093a8a68932bed3cec4f6491e4d031a90bc95':
                self.send_error(503)
                return
        else:
            raw = (Path(__file__).parent / filename).read_bytes()
        if REQUEST5_MODE and filename == 'owner_review.html':
            raw = raw.replace(b'<script src="/owner-review.js"', b'<script src="/ethers-review.js" defer></script><script src="/owner-review.js"')
        self.send_response(200)
        content_type = 'text/html' if filename.endswith('.html') else 'text/css' if filename.endswith('.css') else 'text/javascript'
        self.send_header('Content-Type', content_type + '; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy', "default-src 'none'; script-src 'self'; connect-src 'self' http://127.0.0.1:8545; style-src 'self'; base-uri 'none'; form-action 'none'")
        self.send_header('Content-Length', str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _reply(self, status: int, value: dict) -> None:
        data = json.dumps(value, sort_keys=True, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _handle(self, method: str) -> None:
        try:
            if method == "POST":
                size = int(self.headers.get("Content-Length", "-1"))
                if size < 0 or size > MAX_BODY or self.headers.get("Content-Type", "").split(";")[0].strip() != "application/json":
                    raise ValueError("INVALID_BODY")
                raw = self.rfile.read(size)
                body = json.loads(raw.decode("utf-8"))
            else:
                body = None
            status, payload = dispatch(method, urlparse(self.path).path, body)
        except (ValueError, UnicodeError, json.JSONDecodeError, FinancialError, EvidenceError, WorkflowError) as exc:
            status, payload = 400, {"code": getattr(exc, "code", "INVALID_REQUEST")}
        self._reply(status, payload)

    def do_GET(self):
        if urlparse(self.path).path in ('/ethers-review.js', '/owner-review', '/owner-review.js', '/owner-review.css', '/owner-revoke', '/owner-revoke.js'):
            self._review_asset()
            return
        self._handle("GET")

    def do_POST(self):
        self._handle("POST")


def main() -> None:
    import argparse
    parser = argparse.ArgumentParser(description="Offline API; loopback only; no signer or RPC")
    parser.add_argument("--port", type=int, default=8763)
    parser.add_argument("--local-manifest", type=Path, default=None,
                        help="Explicitly opt into the independent Ganache test environment only")
    parser.add_argument('--request5-review', action='store_true',
                        help='Separate v3 Request 5 review and keyless Gate preflight, no writes')
    parser.add_argument('--request5-recheck', action='store_true',
                        help='Fixed second review only. No approvals database or issuer.')
    args = parser.parse_args()
    if args.request5_recheck and (args.local_manifest or args.request5_review):
        parser.error('Choose a single workflow')
    if Path(sys.prefix).name != 'rmb-fund-v2':
        raise RuntimeError('BACKEND_CONDA_ENV_REQUIRED')
    require_formal_crypto()
    global LOCAL_WORKFLOW, LOCAL_APPROVALS, REQUEST5_MODE
    if args.request5_recheck:
        from .request5_recheck import Request5Review
        LOCAL_WORKFLOW = Request5Review()
        REQUEST5_MODE = 'recheck'
        LOCAL_WORKFLOW.proposal(5)
    elif args.request5_review:
        if args.local_manifest is not None:
            parser.error('Request 5 and historical modes are mutually exclusive')
        from .request5_review import Request5Review
        LOCAL_WORKFLOW = Request5Review()
        REQUEST5_MODE = True
        LOCAL_WORKFLOW.proposal(5)
    elif args.local_manifest is not None:
        LOCAL_WORKFLOW=LocalWorkflow(args.local_manifest)
        LOCAL_WORKFLOW.snapshot(1)  # refuse startup without pinned actual chain and bindings
        db_name='owner_approvals.sqlite' if LOCAL_WORKFLOW.manifest['environment'].endswith('OWNER_INSTANCE') else 'approvals.sqlite'
        LOCAL_APPROVALS=LocalApprovalBook(config.PROJECT_ROOT/'.local-chain-stage03'/db_name)
    if not 0 <= args.port <= 65535:
        parser.error("port out of range")
    # SQLite approval connection is confined to this thread in the local test mode.
    server_class = HTTPServer if LOCAL_WORKFLOW is not None else ThreadingHTTPServer
    server = server_class(("127.0.0.1", args.port), Handler)
    print(json.dumps({"event": "API_STARTED", "address": server.server_address,
                      "python": sys.executable, "cryptoLibrary": "eth-account==0.13.7", "chainConnected": LOCAL_WORKFLOW is not None,
                      "signingEnabled": False}), flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()


if __name__ == "__main__":
    main()
