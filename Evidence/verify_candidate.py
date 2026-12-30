"""Passive audit. Run on a clean extraction with Python 3.12+."""
import hashlib,sys,subprocess,csv,json
from pathlib import Path
root=Path(__file__).resolve().parent
def check(ok,what):
    if not ok: raise SystemExit('FAIL '+str(what))
def manifest():
    lines=(root/'SHA256SUMS').read_text(encoding='utf8').splitlines()
    names={}
    for line in lines:
        v,k=line.split('  ',1)
        check(k not in names,k)
        names[k]=v
    nodes=list(root.rglob('*'))
    check(not any(f.is_symlink() for f in nodes),'symlink')
    files={f.relative_to(root).as_posix():f for f in nodes if f.is_file() and f!=root/'SHA256SUMS'}
    check(names.keys()==files.keys(),names.keys()^files.keys())
    for k,p in files.items():check(hashlib.sha256(p.read_bytes()).hexdigest()==names[k],k)
    print('PASS outer file set and SHA-256',len(names),'plus manifest',flush=True)
def replay(directory,script,*args):
    subprocess.run([sys.executable,'-I','-B','-S',script,*args],cwd=root/directory,check=True)
def archived_gate():
    path=root/'Extension/Prototype/Evidence'
    with (path/'index.csv').open(encoding='utf8',newline='') as f:idx=list(csv.DictReader(f))
    records=[json.loads(line) for line in (path/'observations.jsonl').read_bytes().splitlines()]
    check(len(records)==len(idx)==len({r['id'] for r in records})==216,'index')
    n=0
    for i,(ref,r) in enumerate(zip(idx,records),1):
        check(r['id']==ref['ID'] and int(ref['JSONL line'])==i and r['scope']=='PHASE_3_OFFLINE_SIMULATION',i)
        a=r['actual']
        check(r['passed'] and a==r['expected'] and ref['match']=='True',i)
        if i>201:continue
        if i<=169:
            if a['code']=='APPLIED':
                check(a['dispatch_delta']==1,i)
                continue
            delta,after=a['dispatch_delta'],a['after']
        else:delta,after=a[1:]
        check(delta==0 and after==r['inputs']['before'],i)
        n+=1
    check(n==175,'protected states')
    print('PASS archived Gate B | 216 observations | 175 blocked final steps with unchanged recorded snapshots',flush=True)
if __name__=='__main__':
    manifest()
    replay('Base','verify.py','--history-only')
    replay('Supplement','verify.py','--candidate','../Base')
    replay('Extension/Prototype','verify.py')
    archived_gate()
    replay('Research/P6','recalculate.py')
    manifest()
    print('PASS candidate | archived checks only')
