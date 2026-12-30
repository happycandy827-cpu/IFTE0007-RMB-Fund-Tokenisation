"""One owner approval for the fixed Request 5 review on the original test chain."""
import argparse
from contextlib import closing
from dataclasses import asdict
from datetime import datetime, timezone
from hashlib import sha256
from http.server import HTTPServer
import json
from pathlib import Path
from secrets import compare_digest, token_urlsafe
import sqlite3
import sys
import time

from . import api, request5_recheck as review
from .crypto_authorization import require_formal_crypto
from .local_workflow import LocalApprovalBook
from .request5_flow import checked_page
from .request5_review import require


BOOKS = api.config.PROJECT_ROOT / '.local-chain-stage03'
APPROVALS = 'owner_approvals.sqlite'
ISSUANCE = 'owner_gate_issuance.sqlite'
MINIMUM_PREPARE_SECONDS = 300
PAGE = '/owner-review?requestId=5&mode=approve'
PROPOSAL = '/v1/proposals/redemption/5'
PREPARE = '/v1/approvals/prepare'
SUBMIT = '/v1/approvals/submit'
ASSETS = {'/owner-review.css', '/ethers-review.js', '/owner-review.js'}


def utc():
    return datetime.now(timezone.utc).isoformat()


def capture_state():
    reader = review.Request5Review()
    state = reader.snapshot(5)
    controller_digest = reader.contract_digest()
    head = reader.head()
    require(head['hash'] == state.block_hash, 'HEAD_CHANGED')
    return dict(utc=utc(), head=head, snapshot=asdict(state), book=reader.verified_book,
                shares=reader.verified_shares, sourceSHA256=review.observation()['sourceSHA256'],
                controllerDigest=controller_digest, rpc=reader.calls)


def remaining():
    return review.pinned().expiry - time.time()


def save_json(path, data):
    with path.open('x', encoding='utf-8') as file:
        json.dump(data, file, indent=2, ensure_ascii=False)
        file.write('\n')


class ExistingApprovalBook(LocalApprovalBook):
    """Use the existing schema and refuse to create or migrate the database."""

    def __init__(self):
        self.db = sqlite3.connect((BOOKS / APPROVALS).as_uri() + '?mode=rw', uri=True)


def save_baseline(folder):
    prior = json.loads((review.ROOT / 'books-before.json').read_bytes())
    baseline = {}
    for name in (APPROVALS, ISSUANCE):
        path = BOOKS / name
        raw = path.read_bytes()
        digest = sha256(raw).hexdigest()
        require(not any(BOOKS.glob(name+'-*')) and digest == prior[name]['sha256'], 'BOOK_BASELINE_CHANGED')
        with closing(sqlite3.connect(':memory:')) as copy:
            copy.deserialize(raw)
            require(copy.execute('PRAGMA integrity_check').fetchone() == ('ok',), 'BOOK_INTEGRITY')
            if name == APPROVALS:
                require(copy.execute('SELECT COUNT(*) FROM approvals WHERE request_id=5').fetchone() == (0,),
                        'REQUEST5_APPROVAL_ALREADY_EXISTS')
        with (folder / (name+'.before')).open('xb') as file:
            file.write(raw)
        baseline[name] = dict(sha256=digest, size=len(raw))
    return baseline


class ApprovalServer(HTTPServer):
    def __init__(self, port, *, handler=None, seconds_left=remaining):
        super().__init__(('127.0.0.1', port), handler or ApprovalHandler)
        self.seconds_left = seconds_left
        self.authority = f'127.0.0.1:{self.server_port}'
        self.token = token_urlsafe(32)
        self.prepared = False
        self.accepted = False
        self.timeout = 1

    def get_request(self):
        connection, address = super().get_request()
        connection.settimeout(5)
        return connection, address


class ApprovalHandler(api.Handler):
    def do_GET(self):
        if self.headers.get('Host') != self.server.authority:
            return self._reply(403, {'code': 'LOOPBACK_HOST_REQUIRED'})
        if self.path != PAGE and self.path != PROPOSAL and self.path not in ASSETS:
            return self._reply(404, {'code': 'REQUEST5_ONLY'})
        super().do_GET()

    def do_POST(self):
        if self.path not in (PREPARE, SUBMIT):
            return self._reply(404, {'code': 'REQUEST5_ONLY'})
        token = self.headers.get('X-Request5-Approval-Session', '')
        if (self.headers.get('Host') != self.server.authority or
                self.headers.get('Origin') != 'http://' + self.server.authority or
                not compare_digest(token.encode(), self.server.token.encode())):
            return self._reply(403, {'code': 'OWNER_SESSION_REQUIRED'})
        if self.path == PREPARE and (self.server.prepared or self.server.seconds_left() < MINIMUM_PREPARE_SECONDS):
            return self._reply(409, {'code': 'ALREADY_PREPARED' if self.server.prepared else 'INSUFFICIENT_REVIEW_TIME'})
        if self.path == SUBMIT and (not self.server.prepared or self.server.accepted):
            return self._reply(409, {'code': 'APPROVAL_NOT_PENDING'})
        super().do_POST()

    def _reply(self, status, value):
        if self.command == 'GET' and self.path == PROPOSAL and status == 200:
            value['approvalSessionRequired'] = True
        if self.command == 'POST' and self.path in (PREPARE, SUBMIT):
            if status == 200 and value.get('digest') == review.DIGEST:
                if self.path == PREPARE and value.get('status') == 'Pending':
                    self.server.prepared = True
                if self.path == SUBMIT and value.get('status') == 'Approved':
                    self.server.accepted = True
            print(json.dumps(dict(utc=utc(), path=self.path, http=status, result=value)), flush=True)
        super()._reply(status, value)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--session-dir', required=True, type=Path)
    parser.add_argument('--port', type=int, default=8766)
    args = parser.parse_args()
    folder = args.session_dir.resolve(strict=True)
    require(folder.is_dir() and folder.stat().st_mode & 0o777 == 0o700 and not any(folder.iterdir()),
            'EMPTY_PRIVATE_SESSION_DIR_REQUIRED')
    require(Path(sys.prefix).name == 'rmb-fund-v2', 'BACKEND_CONDA_ENV_REQUIRED')
    require(args.port not in (8545, 8765), 'SEPARATE_PORT_REQUIRED')
    require_formal_crypto()
    require(remaining() >= MINIMUM_PREPARE_SECONDS, 'INSUFFICIENT_REVIEW_TIME')
    baseline = save_baseline(folder)
    state = capture_state()
    page = checked_page(profile=review)
    require(page['digest'] == state['controllerDigest'] == review.DIGEST, 'CONTRACT_DIGEST')
    require(remaining() >= MINIMUM_PREPARE_SECONDS, 'INSUFFICIENT_REVIEW_TIME')
    save_json(folder / 'preflight.json', dict(baseline=baseline, state=state, page=page,
                                               remainingSeconds=int(remaining())))
    api.REQUEST5_MODE = 'recheck'
    api.LOCAL_WORKFLOW = review.Request5Review()
    with ApprovalServer(args.port) as server, closing(ExistingApprovalBook()) as approval_book:
        api.LOCAL_APPROVALS = approval_book
        require(all(sha256((BOOKS/name).read_bytes()).hexdigest() == entry['sha256']
                    for name, entry in baseline.items()), 'BOOK_BASELINE_CHANGED')
        origin = 'http://' + server.authority
        save_json(folder / 'endpoint.private.json', dict(origin=origin, url=origin+PAGE+'#approval='+server.token))
        print(json.dumps(dict(utc=utc(), event='LISTENING', address=origin, digest=review.DIGEST,
                              expires=page['intent']['expiry'])), flush=True)
        try:
            while not server.accepted and remaining() > 0:
                server.handle_request()
        finally:
            api.LOCAL_APPROVALS = None
            print(json.dumps(dict(utc=utc(), event='CLOSED', prepared=server.prepared,
                                  accepted=server.accepted)), flush=True)


if __name__ == '__main__':
    main()
