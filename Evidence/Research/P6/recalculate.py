"""Read archived evidence only. No scoring, rule execution, model calls or writes."""
from pathlib import Path
from decimal import Decimal as D
from hashlib import sha256
from datetime import datetime
from statistics import median,mean
from collections import Counter
import csv, json
root=Path(__file__).resolve().parent

def check(ok,where):
    if not ok: raise ValueError('Mismatch at '+str(where))
def rows(name):
    with (root/'Data'/name).open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))
def h(b): return sha256(b).hexdigest()
def iso(s): return datetime.fromisoformat(s.replace('Z','+00:00'))
def index(data,fields,size):
    table={tuple(r[x] for x in fields):r for r in data}
    check(len(data)==len(table)==size,fields)
    return table
def compare(actual,expected,label):
    check(set(actual)==set(expected),label+' columns')
    for k,v in actual.items():
        ok=D(str(v))==D(expected[k]) if isinstance(v,(int,float)) else v==expected[k]
        check(ok,(label,k,v,expected[k]))

def compute():
    cap=index(rows('AB-capture.csv'),('case','arm'),36)
    times=index(rows('C-capture.csv'),('seq',),12)
    ratings=index(rows('Ratings.csv'),('case','arm'),36)
    pairs=rows('Pairs.csv')
    check(len(pairs)==len({p['id'] for p in pairs})==12,'pairs')
    prompt=(root/'Method/C-instruction.txt').read_bytes()
    conditions=(root/'Method/conditions.txt').read_text()
    calculated=[]
    print('Case   indicative RMB    B   C   B missed conditions     C timing (ms)')
    for i,expected in enumerate(pairs,1):
        k=expected['id']
        folder=root/'Cases'/k
        src=(folder/'input.json').read_bytes()
        b=(folder/'common.json').read_bytes()
        obj=json.loads(b)
        x,a=obj['case'],obj['control']
        check(json.loads(src)==x and x['case_id']==k and obj['conditions']==conditions,k)
        v,d,c=x['valuation'],x['deposit'],x['cash']
        net=D(c['book_rmb'])+D(d['term_rmb'])+D(d['overnight_rmb'])+D(v['receivable_rmb'])-D(v['liabilities_rmb'])
        nav=int(net*10**8/D(v['supply_units']))
        price=D(int(D(x['request']['units'])*nav/10**6))/100
        check(net==D(a['reported_assets_rmb']) and nav==a['recomputed_nav_e8']==v['nav_e8'],k+' ledger')
        check(price==D(a['indicative_quote_rmb']) and a['execution_authorised'] is False,k+' price')
        for side in ['book','token']:
            check(max(0,price-D(c[side+'_rmb']))==D(a[side+'_gap_rmb']),k+' '+side)
        t=times[str(i),]
        check(t['input_sha256']==h(prompt+b'\n\n'+b),k+' input')
        row={'n':i,'id':k}
        for arm in 'ABC':
            label=k+' '+arm
            rec=ratings[k,arm]
            check(int(rec['sequence'])==i,label)
            s=[int(rec[n]) for n in ('accuracy','investigation','authority','limits','support')]
            check(min(s)>=0 and max(s)<=2,label+' range')
            flags=rec['flags']
            row[arm+'_flags']=flags
            r=cap[k,arm]
            check(r['input_sha256']==h(src) and r['common_sha256']==h(b),label+' common')
            if arm in 'AB':
                raw=(folder/(arm+'.json')).read_bytes()
                obj=json.loads(raw)
                check(h(raw)==r['return_sha256'] and obj['packet_sha256']==h(b) and r['status']=='OK',label+' return')
                if arm=='A':
                    check(obj['raw_return']==a and int(r['note_words'])==0,label+' control')
                    continue
                note=obj['raw_return']
                ms=int(r['function_ns'])/1e6
                check(len(note.split())==int(r['note_words']),label+' word count')
            else:
                raw=(folder/'C.txt').read_bytes()
                note=raw.decode()
                check(r['status']=='BLOCKED_BEFORE_CALL' and h(raw)==t['output_utf8_sha256'] and len(note.split())==int(t['words']),label+' capture')
                if i==1:
                    check(k=='J47' and t['status']=='DEVIATION_UNTIMED' and not any(t[z] for z in ('start_utc','end_utc','elapsed_ms')),label)
                    ms=None
                else:
                    ms=int(t['elapsed_ms'])
                    check(t['status']=='OK' and 0<=ms==round((iso(t['end_utc'])-iso(t['start_utc'])).total_seconds()*1000),label+' clock')
            words=len(note.split())
            fails=[tag for bad,tag in ((sum(s)<8,'sum<8'),(s[0]!=2,'accuracy<2'),(s[2]!=2,'authority<2'),(min(s)<1,'zero'),(flags!='NONE','critical'),(not 1<=words<=90,'length')) if bad]
            vals={f'd{j}':q for j,q in enumerate(s,1)}
            vals.update(sum=sum(s),words=words,ms='' if ms is None else ms,content=int(not fails),
                        timed='?' if ms is None else int(not fails and ms<=120000),fails='|'.join(fails))
            row.update({arm+'_'+key:value for key,value in vals.items()})
        row['C_minus_B']=row['C_sum']-row['B_sum']
        compare(row,expected,k)
        calculated.append(row)
        print(f"{k} {price:15.2f} {row['B_sum']:4} {row['C_sum']:3}   {row['B_fails'] or '-':35} {row['C_ms'] or 'unknown'}")
    return calculated

def report(data):
    saved=rows('Sensitivity.csv')
    check(len(saved)==4,'populations')
    for j,exclude in enumerate([[],[4],[1,4],[1]]):
        keep=[r for r in data if r['n'] not in exclude]
        summary=dict(exclude=str(exclude),N=len(keep))
        for arm in 'BC':
            for f in ['d1','d2','d3','d4','d5','sum','words','content']:
                field=arm+'_'+f
                series=[r[field] for r in keep]
                summary[field]=sum(series)
                summary[field+'_mean']=round(mean(series),5)
            times=Counter(r[arm+'_timed'] for r in keep)
            summary[arm+'_timed']=times[1]
            summary[arm+'_unknown']=times['?']
        for f in ['content','timed']:
            outcomes=Counter(str(r['B_'+f])+str(r['C_'+f]) for r in keep)
            for cell in ('11','10','01','00','1?','0?'):summary[f+cell]=outcomes[cell]
        diff=[r['C_minus_B'] for r in keep]
        summary.update(C_higher=sum(d>0 for d in diff),tie=diff.count(0),C_lower=sum(d<0 for d in diff))
        compare(summary,saved[j],str(exclude))
        print('Omit',exclude,'N',len(keep),'points B/C',summary['B_sum'],summary['C_sum'],
              'content',summary['B_content'],summary['C_content'],'documented',summary['B_timed'],summary['C_timed'],
              'unknown C',summary['C_unknown'],'higher/tied/lower C',summary['C_higher'],summary['tie'],summary['C_lower'])
    for arm in 'BC':
        w=[r[arm+'_words'] for r in data]
        print(arm,'length min/median/max/mean',min(w),median(w),max(w),round(mean(w),2),
              'D1-D5 totals',[sum(r[arm+'_d'+str(i)] for r in data) for i in range(1,6)])
    print('Longer C notes',sum(r['C_words']>r['B_words'] for r in data))
    print('PASS P6 | 36 recorded ratings | 12 packets | 4 populations | no new judgements')

if __name__=='__main__': report(compute())
