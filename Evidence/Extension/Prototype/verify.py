"""Passive file-set and digest verification. Never imports the experiment."""
from pathlib import Path
from hashlib import sha256
import csv,json
def require(ok):
    if not ok:raise ValueError('Archive or record mismatch')
root=Path(__file__).resolve().parent
def digest(f):return sha256(f.read_bytes()).hexdigest()
def manifest(f):
    return {p:h for h,p in [line.split('  ',1) for line in f.read_text().splitlines()]}
actual={p.relative_to(root).as_posix():digest(p) for p in root.rglob('*') if p.is_file() and p!=root/'SHA256SUMS'}
require(actual==manifest(root/'SHA256SUMS'))
print('Exact archive verified',len(actual))

