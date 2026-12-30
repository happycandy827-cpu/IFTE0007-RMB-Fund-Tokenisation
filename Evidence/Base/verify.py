"""Validate a fresh extraction. This does not create a chain or a model session."""
from pathlib import Path
import hashlib,os,subprocess,sys,tempfile,shutil
if not __debug__: raise SystemExit("Use a Python interpreter without -O")
root=Path(__file__).resolve().parent
expected={}
for line in (root/'SHA256SUMS').read_text(encoding='utf-8').splitlines():
    h,n=line.split('  ',1)
    p=root/n
    if n in expected or p.is_symlink() or not p.resolve().is_relative_to(root) or not p.is_file():raise SystemExit('Invalid member: '+n)
    if hashlib.sha256(p.read_bytes()).hexdigest()!=h:raise SystemExit('Digest mismatch: '+n)
    expected[n]=h
entries=list(root.rglob('*'))
if any(p.is_symlink() for p in entries) or {p.relative_to(root).as_posix() for p in entries if not p.is_dir()}!=set(expected)|{'SHA256SUMS'}:raise SystemExit('Unexpected file set. Verify an untouched extraction.')
print('PASS | strict file set and SHA-256',len(expected),'members plus manifest',flush=True)
if '--manifest-only' in sys.argv:sys.exit(0)
python=[sys.executable,'-I','-B','-S']
env={**os.environ,'NODE_OPTIONS':'','NODE_PATH':''}
def run(args,cwd):
    subprocess.run(args,cwd=cwd,check=True,env=env)
run(python+['verify.py'],root/'Implementation')
c=root/'Console'
run(python+['tests/project.py'],c)
run(python+['Evidence/check.py'],root)
if '--history-only' in sys.argv:sys.exit(0)
with tempfile.TemporaryDirectory() as td:
    scratch=Path(td)/'Console'
    shutil.copytree(c,scratch)
    (scratch/'index.html').unlink()
    run(['node','build.cjs'],scratch)
    assert (scratch/'index.html').read_bytes()==(c/'index.html').read_bytes()
    print('PASS | byte-identical rebuild',flush=True)
    run(['node','tests/check.cjs'],scratch)
    run(python+['tests/compare.py',str(root/'Implementation/src')],scratch)
print('PASS | archived evidence and offline calculations. No new transaction or model run.')

