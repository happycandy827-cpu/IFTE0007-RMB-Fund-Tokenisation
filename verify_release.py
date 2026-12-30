"""Check the repository copy before invoking the archived read-only verifier."""
import hashlib
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
INDEX = ROOT / 'SHA256SUMS'
EXPECTED = {}
for line in INDEX.read_text(encoding='utf-8').splitlines():
    digest, path = line.split('  ', 1)
    if path in EXPECTED or path.startswith('/') or '..' in Path(path).parts:
        raise SystemExit('Invalid manifest path')
    EXPECTED[path] = digest

FILES = {}
for item in ROOT.iterdir():
    if item.name in ('.git', 'SHA256SUMS'):
        continue
    for leaf in (item, *item.rglob('*')):
        if leaf.is_symlink():
            raise SystemExit('A symbolic link is not allowed')
        if leaf.is_file():
            FILES[leaf.relative_to(ROOT).as_posix()] = leaf
if FILES.keys() != EXPECTED.keys():
    raise SystemExit('Use a fresh checkout. Missing or unexpected files: ' +
                     str(sorted(FILES.keys() ^ EXPECTED.keys())))
for path, leaf in FILES.items():
    if hashlib.sha256(leaf.read_bytes()).hexdigest() != EXPECTED[path]:
        raise SystemExit('SHA-256 mismatch: ' + path)
print('PASS release SHA-256',len(FILES),'files plus manifest',flush=True)
subprocess.run([sys.executable, '-I', '-B', '-S', 'verify_candidate.py'],
               cwd=ROOT / 'Evidence', check=True)
print('PASS release | archived records only')
