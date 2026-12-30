"""Locked research policy and template library. No live adapters."""
from datetime import datetime
from decimal import Decimal
def scaled(value,n):
    x=Decimal(value)*n
    if x!=int(x) or x<0: raise ValueError("Invalid precision")
    return int(x)
def fen(x): return scaled(x,100)
def units(x): return scaled(x,10**6)
def money(x): return f"{x//100}.{x%100:02}"
def utc(x):
    if not x.endswith('Z'): raise ValueError('UTC required')
    return datetime.fromisoformat(x[:-1])
def inspect(d):
    v,p,k,q,a,o=[d[t] for t in ('valuation','deposit','cash','request','review','observation')]
    flags=[]
    def mark(test,tag):
        if test: flags.append(tag)
    b,t,r,i,initial=map(fen,[k['book_rmb'],k['token_rmb'],v['receivable_rmb'],p['interest_rmb'],k['opening_rmb']])
    assets=b+fen(p['overnight_rmb'])+fen(p['term_rmb'])+r-fen(v['liabilities_rmb'])
    supply=units(v['supply_units'])
    nav=assets*10**12//supply
    price=units(q['units'])*v['nav_e8']//10**12
    host,head=map(utc,[o['utc'],o['block_utc']])
    mark(a['submitted']=='settlement_unknown','UNRESOLVED')
    mark(a['human']=='rejected','REFUSAL')
    mark(a['human']=='revoked','REVOKED')
    mark(max(host,head)>=utc(a['expiry']),'EXPIRED_WINDOW')
    mark(a['version']!=v['version'],'REVISION')
    mark(not utc(v['time'])<=head<=host<utc(v['valid_until']) or v['time']!=p['time'],'TIME')
    mark(q['holder']!=q['payee'] or q['status']!='Pending' or units(q['locked_units'])!=units(q['units']) or not price,'REQUEST')
    mark(v['nav_e8']!=nav,'NAV')
    mark(b==initial+i and r==i and i>0,'DOUBLE')
    mark('DOUBLE' not in flags and (b+r!=initial+i or (p['posting']=='received')!=(b==initial+i) or p['independent_confirmation'] not in (p['posting'],'missing')),'CONFLICT')
    mark(t<price,'TOKEN')
    mark(b<price,'BOOK')
    mark(b!=t,'DIVERGENCE')
    mark(v['origin']==p['origin'],'COMMON')
    mark(p['posting']=='received' and p['independent_confirmation']!='received','UNCONFIRMED')
    return dict(route='RECONCILE' if 'UNRESOLVED' in flags else ('HOLD' if flags else 'REFER'),
                flags=flags,reported_assets_rmb=money(assets),recomputed_nav_e8=nav,
                indicative_quote_rmb=money(price),book_gap_rmb=money(max(price-b,0)),
                token_gap_rmb=money(max(price-t,0)),execution_authorised=False)
# Multi-issue templates are composable. A route never changes in the explanation.
LIBRARY={
 'UNRESOLVED':'Operations must reconcile the receipt, payee cash, burn and register before retry or release. The outcome is unknown.',
 'REFUSAL':'Off-chain refusal blocks payment. The holder may cancel after confirming Pending status to recover locked units. No automatic release.',
 'REVOKED':'Revocation cleared authority and advanced the nonce. The holder may cancel if Pending. Reviewers must resolve the cause before fresh authority.',
 'EXPIRED_WINDOW':'Operations must stop at expiry, check final block time and prior issuance before any fresh review. A host deadline alone cannot invalidate on-chain authority.',
 'REVISION':'Operations must resolve the prior approval and obtain fresh review and authority for the revised version, even at the same price.',
 'TIME':'Reconcile record dates and both clocks before fresh review.',
 'REQUEST':'Operations must reconcile the holder, payee and locked units before review.',
 'NAV':'Fund accounting must resolve the valuation mismatch and reprice.',
 'DOUBLE':'Fund accounting should match the credit, remove the duplicated receivable and republish before repricing. The inflated quote could dilute remaining holders.',
 'CONFLICT':'The trustee should check the value date, posting cut-off and credit reference before reconciling the receivable. Timing remains uncertain.',
 'BOOK':'Treasury must substantiate book cash. Extra tokens alone cannot establish spendable book funds.',
 'TOKEN':'Treasury must trace token movements. Book assets cannot fund a transfer alone.',
 'DIVERGENCE':'Reconcile both balances and cover both gaps before referral. The cause is unknown.',
 'COMMON':'Matching origins give no independent corroboration.',
 'UNCONFIRMED':'The trustee must independently confirm the claimed credit before relying on collection.',
}
def template(d,a):
    p=d['deposit']; q=d['request']; v=d['valuation']
    intro='Indicative RMB '+a['indicative_quote_rmb']+' (units, nav_e8).'
    if not a['flags']:
        accounting=('The receipt replaces the receivable without new income.' if p['posting']=='received'
                    else 'Accrued income raises NAV but remains unavailable until collected.')
        parts=[accounting,'Both cash balances cover the floored quote. The reviewer should confirm the value date and lock before human review. No payment authority follows.']
    else:
        parts=[LIBRARY[f] for f in a['flags']]
        if 'DOUBLE' in a['flags']:
            corrected=(fen(a['reported_assets_rmb'])-fen(v['receivable_rmb']))*10**12//units(v['supply_units'])
            difference=fen(a['indicative_quote_rmb'])-units(q['units'])*corrected//10**12
            parts.append('Potential excess RMB '+money(difference)+'.')
        if 'REFUSAL' in a['flags'] or 'REVOKED' in a['flags']:
            parts.append(q['locked_units']+' units remain locked. No payment is recorded.')
        for tag,key in [('BOOK','book_gap_rmb'),('TOKEN','token_gap_rmb')]:
            if tag in a['flags']: parts.append('Shortfall RMB '+a[key]+'.')
    note=' '.join([intro]+parts+['All evidence is simulated.'])
    if len(note.split())>90: raise ValueError('Length limit')
    return note
