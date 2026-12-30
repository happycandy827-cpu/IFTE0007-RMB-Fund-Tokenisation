"""Single post-archive owner review. No Gate signing or transaction calls."""

from contextlib import closing
from dataclasses import asdict
from datetime import datetime, timezone
from hashlib import sha256
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import runpy
import sqlite3
import sys
import time
from zoneinfo import ZoneInfo

from . import api, request5_execution as downstream, request5_flow as flow
from . import request5_owner_approval as owner, request5_recheck as old, request5_review as original
from .chain_state import ChainSnapshot
from .crypto_authorization import formal_digest, recover_formal_signer, require_formal_crypto
from .eip712_offline import typed_data
from .request5_review import require

ARCHIVE = original.STAGE / 'S04-R5-ARCHIVE-20261218T212128Z'
BASE_PIN = '7c0ca60157b2b977c39cf8b0dd36126bd6e76e4b0dff1977d639c8c4c10540a3'
ROUND = 'S04-R5-OWNER-RENEW-20261218T212804Z'
OUT = original.STAGE / ROUND
PRIVATE = Path.home() / 'Library/Application Support/HKRMB-V2-Backups' / ROUND
OBS = OUT / 'observation.json'
PORT = 8766
RESERVE = 1200
UK = ZoneInfo('Europe/London')


def sha(data):
    return sha256(data).hexdigest()


def baseline():
    raw = (ARCHIVE / 'baseline.json').read_bytes()
    require(sha(raw) == BASE_PIN, 'BASELINE_PIN')
    return json.loads(raw)


def read_book(name):
    path = owner.BOOKS / name
    require(path.resolve() == path and not any(owner.BOOKS.glob(name + '-*')), 'UNSTABLE_BOOK')
    raw = path.read_bytes()
    require(not any(owner.BOOKS.glob(name + '-*')) and raw == path.read_bytes(), 'BOOK_CHANGED')
    return raw


def verify_books(folder=None):
    base = baseline()
    images = {}
    for name, pin in base['bookSHA256'].items():
        raw = read_book(name)
        require(sha(raw) == pin, 'BOOK_BASELINE_CHANGED')
        images[name] = raw
        with closing(sqlite3.connect(':memory:')) as db:
            db.deserialize(raw)
            db.execute('PRAGMA query_only=ON')
            require(
                db.execute('PRAGMA integrity_check').fetchall() == [('ok',)]
                and not db.execute('PRAGMA foreign_key_check').fetchall(),
                'BOOK_INTEGRITY',
            )
            if name == owner.ISSUANCE:
                require(
                    not db.execute(
                        'SELECT 1 FROM issued WHERE request_id=5 OR digest=?', (old.DIGEST,)
                    ).fetchall(),
                    'ISSUANCE_PRESENT',
                )
                continue
            require(
                db.execute(
                    "SELECT sql FROM sqlite_schema WHERE name='one_active_approval_per_nonce'"
                ).fetchall()
                == [(base['partialIndex'],)],
                'UNIQUE_INDEX',
            )
            require(
                db.execute(
                    "SELECT count(*) FROM approvals WHERE request_id=5 AND status IN ('Pending','Approved')"
                ).fetchone()
                == (0,),
                'ALREADY_ACTIVE',
            )
            db.row_factory = sqlite3.Row
            (main,) = db.execute('SELECT * FROM approvals WHERE request_id=5').fetchall()
            (history,) = db.execute('SELECT * FROM r5_approval_history').fetchall()
            require(
                main['status'] == 'Expired'
                and history['status'] == 'Approved'
                and all(history[k] == main[k] for k in main.keys() if k != 'status'),
                'ARCHIVE_CHANGED',
            )
            sig = bytes.fromhex(history['signature'][2:])
            intent = old.pinned()
            require(
                history['accepted_utc'] == base['acceptedUTC']
                and history['expired_epoch'] == intent.expiry <= time.time()
                and history['digest'] == base['digest'] == old.DIGEST
                and history['nonce'] == 0
                and json.loads(history['intent_json']) == asdict(intent)
                and sha(sig) == base['signatureSHA256']
                and recover_formal_signer(intent, sig) == history['signer'] == base['recoveredSigner'],
                'HISTORY_SIGNATURE',
            )
    if folder:
        for name, raw in images.items():
            with (folder / (name + '.before')).open('xb') as f:
                f.write(raw)
    return dict(
        baselineSHA256=BASE_PIN,
        bookSHA256=base['bookSHA256'],
        active=0,
        gateIssued=False,
        history='Approved',
        oldMain='Expired',
        oldDigest=old.DIGEST,
        signer=base['recoveredSigner'],
        oldAccepted=base['acceptedUTC'],
        index=base['partialIndex'],
    )


def precheck():
    require_formal_crypto()
    books = verify_books()
    r = original.Request5Review()
    s = r.verified_state()
    proof = r.evidence()
    ref = old.observation()
    require(
        asdict(s) == ref['state']
        and asdict(proof) == ref['proof']
        and r.verified_book == ref['book']
        and r.verified_shares == ref['shares']
        and r.head() == ref['head'],
        'STATE_DRIFT',
    )
    balances = downstream.financial(r.reader, s)
    require(
        balances
        == json.loads(
            (original.STAGE / 'S04-R5-EXEC-PREP-20261218T210148Z' / 'verified.json').read_bytes()
        )['actualBeforeAndAfter'],
        'FINANCIAL_DRIFT',
    )
    with closing(HTTPConnection('127.0.0.1', 8765, timeout=4)) as conn:
        conn.request('GET', '/v1/health')
        res = conn.getresponse()
        health = json.load(res)
        require(res.status == 200 and health['chainConnected'] and not health['signingEnabled'], 'STAGE3')
    now = datetime.now(timezone.utc)
    seconds = int(proof.valid_until - now.timestamp())
    require(
        s.block_time <= now.timestamp() and proof.pricing_date <= now.timestamp() and seconds >= 2100,
        'V3_WINDOW_TOO_SHORT',
    )
    return dict(
        utc=now.isoformat(),
        london=now.astimezone(UK).isoformat(),
        v3Remaining=seconds,
        books=books,
        stage3=health,
        state=asdict(s),
        balances=balances,
        proof=asdict(proof),
        head=r.head(),
        rpc=r.calls,
    )


def common_orders(path, pin, digest):
    # Exercise the same input reader as each CLI. No issuing or execution function is called.
    orders = {}
    for op in ('issue', 'approve', 'settle'):
        args = [] if op == 'issue' else [op]
        args += [
            '--observation',
            str(path),
            '--sha256',
            pin,
            '--digest',
            digest,
            '--confirm',
            'R5-' + op.upper(),
        ]
        name, order = downstream.load_order('issue' if op == 'issue' else 'execute', args)
        require(name == op, 'CLI_ROUTE')
        orders[name] = order
    require(orders['issue'] == orders['approve'] == orders['settle'], 'ORDER_DRIFT')
    return orders


class Profile:
    def __init__(self, path, pin, digest):
        self.path = path
        self.pin = pin
        self.DIGEST = digest
        self.order = common_orders(path, pin, digest)['issue']
        self.ref = json.loads(path.read_bytes())
        require(
            self.order.observed > datetime.fromisoformat(baseline()['verifiedUTC']).timestamp(),
            'OBSERVATION_PREDATES_ARCHIVE',
        )

    def pinned(self):
        require(sha(self.path.read_bytes()) == self.pin, 'OBSERVATION_CHANGED')
        return self.order.intent

    def remaining(self):
        return self.order.intent.expiry - time.time()

    def check_scope(self, i, epoch):
        require(i == self.pinned() and self.DIGEST == '0x' + formal_digest(i).hex(), 'INTENT_CHANGED')
        require(self.order.observed <= epoch <= i.expiry - RESERVE, 'REVIEW_WINDOW_CLOSED')

    def Request5Review(self):
        return Reader(self)


class Reader(original.Request5Review):
    def __init__(self, profile):
        super().__init__()
        self.profile = profile

    def proposal(self, request_id):
        profile = self.profile
        i = profile.pinned()
        profile.check_scope(i, time.time())
        require(type(request_id) is int and request_id == 5, 'REQUEST_SCOPE')
        s = self.verified_state()
        e = self.evidence()
        ref = profile.ref
        require(
            s == profile.order.anchor
            and self.verified_book == ref['book']
            and self.verified_shares == ref['shares']
            and asdict(e) == ref['proof']
            and old.derive(s, profile.order.observed) == i,
            'STATE_DRIFT',
        )
        downstream.verify_phase(profile.order, s, downstream.financial(self.reader, s), e, 0)
        return dict(
            environment=self.manifest['environment'],
            source=s.source,
            blockNumber=s.block_number,
            blockHash=s.block_hash,
            blockTime=s.block_time,
            navE8=s.valuation['navE8'],
            cashBookCents=s.balances['cashBookCents'],
            cashTokenCents=s.balances['cashTokenCents'],
            liquidity='SUFFICIENT',
            evidenceFile=e.file_name,
            intent=asdict(i),
            typedData=typed_data(i),
            digest=profile.DIGEST,
            humanRole=s.roles['humanApprover'],
            observedEpoch=profile.order.observed,
            observationSHA256=profile.pin,
            candidateSource='DETERMINISTIC_REVIEW',
            originalRunId=original.RUN.name,
            testOnly=True,
        )

    def contract_digest(self):
        return self._digest_at_48(self.profile.pinned(), self.profile.DIGEST)


def script(profile):
    raw = (Path(__file__).parent / 'owner_review.js').read_bytes()
    require(
        sha(raw) == '3ce0282c7008346a8d7db09d4c5c4e26005b266f6d6a94c63ab2578aec9dce05', 'PAGE_SCRIPT_PIN'
    )
    js = raw.decode()
    for source, target in [
        (old.OBSERVATION_SHA256, profile.pin),
        (str(old.observation()['observedEpoch']), str(profile.order.observed)),
        (old.DIGEST, profile.DIGEST),
        (str(old.pinned().expiry), str(profile.pinned().expiry)),
    ]:
        require(source in js, 'MISSING_PAGE_PIN')
        js = js.replace(source, target)
    # Only this dedicated server uses the new fixed review. Stage 3 files remain intact.
    return js.replace(
        "if (local!==data.digest", "if (!second || Date.now()>1000*(i.expiry-1200) || local!==data.digest"
    ).encode()


class Handler(owner.ApprovalHandler):
    def _review_asset(self):
        if self.path != '/owner-review.js':
            return super()._review_asset()
        raw = self.server.page_script
        self.send_response(200)
        self.send_header('Content-Type', 'text/javascript; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _handle(self, method):
        server = self.server
        try:
            body = None
            if method == 'POST':
                require(server.armed, 'READ_ONLY')
                size = int(self.headers.get('Content-Length', '-1'))
                require(
                    0 < size <= api.MAX_BODY and self.headers.get_content_type() == 'application/json',
                    'INVALID_BODY',
                )
                body = json.loads(self.rfile.read(size))
                require(
                    sha(read_book(owner.ISSUANCE)) == baseline()['bookSHA256'][owner.ISSUANCE],
                    'ISSUANCE_CHANGED',
                )
                if self.path == owner.PREPARE:
                    verify_books()
                else:
                    require(sha(read_book(owner.APPROVALS)) == server.pending_sha, 'PENDING_CHANGED')
            status, result = flow.dispatch(method, self.path, body, server.book, profile=server.profile)
            if method == 'POST' and self.path == owner.PREPARE:
                server.prepared = True
                server.pending_sha = sha(read_book(owner.APPROVALS))
            if method == 'POST' and self.path == owner.SUBMIT:
                server.accepted = True
        except (ValueError, TypeError, OSError, RuntimeError, sqlite3.Error, KeyError) as exc:
            status, result = 409, dict(code=getattr(exc, 'code', 'STOP_AND_VERIFY'))
        self._reply(status, result)


def configure(server, profile, book):
    api.REQUEST5_MODE = True
    api.LOCAL_WORKFLOW = profile.Request5Review()
    server.profile = profile
    server.book = book
    server.page_script = script(profile)
    server.armed = False
    server.pending_sha = None


def freeze():
    require(not OBS.exists(), 'ALREADY_OBSERVED')
    path = old.ROOT / 'observe.py'
    require(
        sha(path.read_bytes()) == '8b02373eaece39df95a970e1bf70cfafa9dc067cf59aee37c68b276375858ece',
        'OBSERVER_PIN',
    )
    record = runpy.run_path(str(path))['observe']()
    owner.save_json(OBS, record)
    i = old.derive(ChainSnapshot(**record['state']), record['observedEpoch'])
    digest = '0x' + formal_digest(i).hex()
    profile = Profile(OBS, sha(OBS.read_bytes()), digest)
    require(profile.remaining() >= 2100, 'INSUFFICIENT_REVIEW_WINDOW')
    return profile


def describe(profile):
    reader = profile.Request5Review()
    p = reader.proposal(5)
    p['validUntil'] = reader.evidence().valid_until
    digest = reader.contract_digest()
    reader.head()
    require(digest == p['digest'] == profile.DIGEST, 'CONTROLLER_DRIFT')
    previous = asdict(old.pinned())
    changes = {k: dict(previous=previous[k], current=v) for k, v in p['intent'].items() if previous[k] != v}
    require(list(changes) == ['expiry'], 'UNEXPECTED_DIFF')
    return dict(
        checkedUTC=owner.utc(),
        london=datetime.now(UK).isoformat(),
        expiryUTC=datetime.fromtimestamp(profile.pinned().expiry, timezone.utc).isoformat(),
        reviewStopUTC=datetime.fromtimestamp(profile.pinned().expiry - RESERVE, timezone.utc).isoformat(),
        controllerDigest=digest,
        pythonDigest='0x' + formal_digest(profile.pinned()).hex(),
        sourceSHA256=profile.ref['sourceSHA256'],
        priorDigest=old.DIGEST,
        changes=changes,
        proposal=p,
        consumers={k: v.digest for k, v in common_orders(OBS, profile.pin, profile.DIGEST).items()},
        executionAuthorized=False,
        rpc=reader.calls,
    )


def start():
    require(
        sys.argv[1:] == ['--one-owner-review'] and Path(sys.prefix).name == 'rmb-fund-v2',
        'DEDICATED_SESSION_ONLY',
    )
    require(
        PRIVATE.is_dir() and PRIVATE.resolve() == PRIVATE and PRIVATE.stat().st_mode & 0o777 == 0o700,
        'PRIVATE_DIR',
    )
    require(not (PRIVATE / 'endpoint.private.json').exists() and not OBS.exists(), 'ONE_SESSION')
    require(json.loads((OUT / 'isolated.json').read_bytes())['status'] == 'PASS', 'PREFLIGHT_REQUIRED')
    with owner.ApprovalServer(
        PORT, handler=Handler, seconds_left=lambda: profile.remaining() - RESERVE
    ) as server:
        ready = precheck()
        owner.save_json(OUT / 'before.json', ready)
        verify_books(PRIVATE)
        profile = freeze()
        report = describe(profile)
        owner.save_json(OUT / 'candidate.json', report)
        with closing(owner.ExistingApprovalBook()) as book:
            configure(server, profile, book)
            verify_books()
            origin = 'http://' + server.authority
            owner.save_json(
                PRIVATE / 'endpoint.private.json',
                dict(origin=origin, url=origin + owner.PAGE + '#approval=' + server.token),
            )
            print(
                json.dumps(dict(utc=owner.utc(), event='LISTENING_READ_ONLY', digest=profile.DIGEST)),
                flush=True,
            )
            while not server.accepted and profile.remaining() > RESERVE:
                if not server.armed and (PRIVATE / 'verified.json').is_file():
                    attestation = json.loads((PRIVATE / 'verified.json').read_bytes())
                    require(
                        attestation['digest'] == profile.DIGEST
                        and attestation['script'] == sha(server.page_script)
                        and profile.remaining() >= 2100,
                        'PAGE_ATTESTATION',
                    )
                    verify_books()
                    server.armed = True
                    print(
                        json.dumps(dict(utc=owner.utc(), event='ARMED', digest=profile.DIGEST)), flush=True
                    )
                server.handle_request()
            print(
                json.dumps(
                    dict(
                        utc=owner.utc(), event='CLOSED', prepared=server.prepared, accepted=server.accepted
                    )
                ),
                flush=True,
            )


if __name__ == '__main__':
    os.umask(0o077)
    start()
