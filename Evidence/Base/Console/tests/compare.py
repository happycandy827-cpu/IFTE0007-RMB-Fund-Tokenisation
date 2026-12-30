"""Optional independent cross-check against the original finance.py. No backend startup."""
import runpy, subprocess, json, sys
from pathlib import Path
if not __debug__: raise RuntimeError('Run without -O')
root=Path(__file__).resolve().parents[1]
b=json.loads((root/'src/archive.json').read_text())['before']
m=runpy.run_path(str(Path(sys.argv[1])/'backend/finance.py'))
l=m['Ledger'](b['cashBookCents'],b['overnight'],b['term'],b['accrued'],0,b['totalShareUnits'])
count=covered=0
for s in subprocess.check_output(['node',str(root/'tests/check.cjs'),'--vectors'],text=True).splitlines():
    if not s.startswith('VECTOR '):continue
    q,t,pay,moved,supply,net,nav=map(int,s.split()[1:])
    assert m['quote_cash_cents'](q,l.nav_e8())==pay
    try:
        new,paid=m['redeem'](l,q,actual_cash_cents=t)
        covered+=1
    except m['FinancialError'] as err:
        assert err.code=='INSUFFICIENT_LIQUIDITY'
        new,paid=l,0
    assert (paid,new.share_units,new.net_assets_cents,new.nav_e8())==(moved,supply,net,nav)
    count+=1
assert count==321 and 0<covered<count
print('PASS | original Python ledger vs JavaScript BigInt |',count,'scenarios |',covered,'covered |',count-covered,'blocked')
