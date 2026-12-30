"""Read-only checks of archived projections. Python standard library only."""
from pathlib import Path
from collections import Counter
from hashlib import sha256
import argparse,csv,json,re,zipfile
root=Path(__file__).resolve().parent
def require(ok,what):
    if not ok: raise SystemExit('Check failed: '+what)
def read(name):
    with (root/name).open(encoding='utf-8',newline='') as f:
        return list(csv.DictReader(f))
def digest(data): return sha256(data).hexdigest()
args=argparse.ArgumentParser(description=__doc__)
args.add_argument('--candidate',type=Path,help='Optional original Candidate 1.2 ZIP or extracted root')
target=args.parse_args().candidate
files=[p for p in root.rglob('*')]
require(not any(p.is_symlink() for p in files),'unexpected symlink')
lines=(root/'SHA256SUMS').read_text().splitlines()
manifest={k:h for h,k in (l.split('  ',1) for l in lines)}
require(len(lines)==len(manifest) and set(manifest)=={p.relative_to(root).as_posix() for p in files if p.is_file()}-{'SHA256SUMS'},'manifest file set')
for k,v in manifest.items():require(digest((root/k).read_bytes())==v,k)
mat=read('Review/Gate-Matrix.csv')
idx={(x['Contract'],x['Function'],x['ABI class']) for x in mat}
require(len(idx)==len(mat)==30 and Counter(k for _,_,k in idx)=={'write':24,'construction':3,'disabled':3},'matrix')
hist=read('Evidence/Historical-results.csv')
by={x['ID']:list(x.values()) for x in hist}
require(len(by)==len(hist)==150 and Counter(k[0] for k in by)==dict(G=43,X=37,L=14,M=18,V=9,P=27,S=2),'archive groups')
sources=read('Evidence/Sources.csv')
pins={x['Relative file']:x['SHA-256'] for x in sources if x['Base']=='Candidate'}
local={x['Relative file']:x['SHA-256'] for x in sources if x['Base']!='Candidate'}
require(len(pins)==68 and len(local)==42,'pins')
for k,r in by.items():
    require(r[5] in pins or r[5] in local,k+' source')
    if k[0] in 'GXLS':require(r[3]==r[4],k+' expected / observed')
    if k[0] in 'MP':require(r[4].startswith('PASS '+str(int(k[1:]))+(':' if k[0]=='M' else ' ')),k+' log')
    if k.startswith('V'):require(' | detected | ' in r[4],k+' summary')
require(sum(r[2]=='Memory EVM selector' and bool(re.fullmatch(r'0x[0-9a-f]{8}',r[-1])) for r in by.values())==12,'selectors')
for k,v in [('G03','HOST_OUTSIDE_APPROVAL_WINDOW'),('G42','GATE_ALREADY_ISSUED'),('X25','LOST_REPLY'),('X26','ATTEMPT_EXISTS_RECONCILE_FIRST'),('X37','RECEIPT_LOG_MISMATCH')]:
    require(by[k][4]==v,k)
txt=(root/'Evidence/Source-excerpts.txt').read_text()
for k,v in [('G19','AMOUNT_MISMATCH'),('X09','REQUEST5_SCOPE'),('X15','InvalidIntent')]:
    require(by[k][4]==v,k+' amount guard')
require(by['X15'][-1]=='0x7db5cbbe','amount selector')
for token in ['cashCents=i.cashCents + 1', "100031, 'AMOUNT_MISMATCH'",'wrong.arguments.cashCents++','WRONG_PROPOSAL','assert attempts == [ctrl] and not vm.receipts','second-debit-same-nav',by['P24'][4]]:
    require(token in txt,token)
links=read('Evidence/Version-links.csv')
require(len(links)==30,'links')
for a,b,c in (x.values() for x in links):
    require((local[a]==pins[b]) if c=='identical' else (c=='line 10 path only' and a=='tests/mock_cash_local.mjs'),a)
states=read('Evidence/R5-states.csv')
require(len(states)==3,'blocks')
a,b,c=[[int(v) if v not in ['True','False'] else v for v in list(s.values())[1:]] for s in states]
require([t[:4] for t in (a,b,c)]==[[48,1,0,'False'],[49,1,1,'True'],[50,3,1,'False']],'phase')
require(a[6:]==b[6:] and b[4:6]==c[4:6]==[100030,3],'approval and retained terms')
q=b[6]; pay=q*b[-1]//10**12
require(q==10**9 and pay==100030 and [y-x for x,y in zip(b[7:],c[7:])]==[-pay,-pay,pay,-pay,-q,-q,-q,0],'settlement deltas')
for t in (a,b,c):
    require(t[7]==t[8] and t[12]==t[13] and t[10]*10**12//t[11]==t[14]==100030000,'NAV, escrow and cash')
print('OK | exact files and hashes | 30 matrix rows | 150 archive rows | R5 stored terms, cash, escrow, NAV and deltas')
if not target:
    print('No external candidate checked. Project-only files are trace references.')
    raise SystemExit
z=None if target.is_dir() else zipfile.ZipFile(target)
def get(name):
    if z:
        require(z.namelist().count(name)==1,name)
        return z.read(name)
    p=(target/name).resolve()
    require(target.resolve() in p.parents,name)
    return p.read_bytes()
for name,h in pins.items():require(digest(get(name))==h,name)
def obj(pattern):
    keys=[k for k in pins if pattern in k]
    require(len(keys)==1,pattern)
    return json.loads(get(keys[0]))
abi=set()
for symbol,name in [('C','HKRMBRedemptionController'),('M','MockRMBCash'),('F','HKRMBFundShare')]:
    for item in obj('/artifacts/'+name+'.json')['abi']:
        fn=item.get('name','constructor')
        if item['type']=='constructor':kind='construction'
        elif item.get('stateMutability') in ('nonpayable','payable'):kind='write'
        elif symbol=='F' and fn in ['transfer','transferFrom','approve'] and item.get('stateMutability')=='pure':kind='disabled'
        else: continue
        abi.add((symbol,fn,kind))
require(abi==idx,'ABI coverage')
g,h,s=[json.loads(get(x['Candidate file'])) for x in states]
for x,r in zip(states,[g,h,s]):
    st=r['state'];rq=st['request']
    data=[st['block_number'],rq['status'],rq['nextNonce'],bool(int(rq['approvedDigest'],16)),rq['approvedCashCents'],rq['approvedVersion'],rq['shares']]
    data.extend(r['balances'][key] for key in 'cashBookCents cashTokenCents recipientCashCents netAssetsCents totalShareUnits lockedShareUnits escrow navE8'.split())
    require(list(map(str,data))==list(x.values())[1:] and rq['holder']==rq['recipient'],'state projection')
require(g['approvalAndGate']['oneNewRow'] and h['state']['request']['approvedDigest']==s['previousDigest']==g['digest'],'approval linkage')
renew=obj('S04-R5-OWNER-RENEW-'); prior=obj('S04-R5-RECHECK-')
intent=prior['typedData']['message']; renewed=renew['proposal']['intent']
require(set(intent)==set(renewed) and len(intent)==15 and [k for k in intent if str(intent[k])!=str(renewed[k])]==['expiry'] and renewed==g['intent'],'B/C terms')
for path,expected in [('APPROVE',49),('SETTLE',50)]:
    rec=json.loads(get(next(k for k in pins if 'S04-R5-'+path+'-' in k and k.endswith('/receipt.json'))))
    require(int(str(rec['status']),0)==1 and int(str(rec['blockNumber']),0)==expected and rec['transactionHash']==(h if expected==49 else s)['transactionHash'],'receipt')
before=obj('R2Before.json');after=obj('R2After.json');denial=obj('R2Check.json')
require(before['approvalStatus']=='Approved' and before['gateIssued']==False and after['requestStatus']==2 and after['lockedBefore']-after['lockedAfter']==10**9 and denial['gateIssuanceCount']==0,'R2')
r=obj('R4After.json')
require(r['nonceAfter']==r['nonceBefore']+1==2 and int(r['approvedDigestAfter'],16)==0 and r['lockedShareUnits']==obj('R4Before.json')['lockedShares'],'R4')
trace=obj('E20/trace.json')['events']
require([e['toolCall'] for e in trace if 'toolCall'in e]=='read_snapshot read_evidence read_evidence validation_status calculate_redemption candidate_proposal wait_for_review read_decision read_after conclude'.split(),'E20 calls')
returns={e['toolReturn']:e.get('result') for e in trace if 'toolReturn'in e}
require(returns['read_decision']['decision']=='Rejected' and returns['read_decision']['gateIssuances']==0 and returns['read_after']['status']=='Pending' and returns['read_after']['locked']==10**9,'E20 refusal')
require(obj('D4/output.raw')['decision']==obj('D4/independent.json')['actual']['status']=='STOP_ESCALATE','D4')
for k in ['S01','S02']:
    data=json.loads(get(by[k][5]))
    require(data['actual']==by[k][4] and data['expected']==by[k][3],k)
print('OK | 68 selected Candidate files | compiled interfaces | R5 B/C, approval and settlement | R2/R4 | E20 | D4 | S01-02')
print('No live run, bank check, signer recovery or model authentication.')

