// The simulation is a fund-level liquidity test, not a holder eligibility check.
const SCALE = 1000000000000n
function parseUnits(field, precision) {
  const s=String(field).trim()
  if(s.length>24 || !/^(0|[1-9]\d*)(\.\d+)?$/.test(s)) return null
  const [whole,f='']=s.split('.')
  if(f.length>precision) return null
  return BigInt(whole+f.padEnd(precision,'0'))
}
function decimal(n, places, min=places) {
  const v=BigInt(n), sign=v<0n?'−':''
  const a=(v<0n?-v:v).toString().padStart(places+1,'0')
  const frac=places ? a.slice(-places).replace(/0+$/,'').padEnd(min,'0') : ''
  return sign+(places?a.slice(0,-places):a).replace(/\B(?=(\d{3})+(?!\d))/g,',')+(frac?'.'+frac:'')
}
const money=n=>decimal(n,2), units=n=>decimal(n,6,0), nav=n=>decimal(n,8,4)
function simulate(ledger,amount,token) {
  const q=parseUnits(amount,6), t=parseUnits(token,2)
  const n=BigInt(ledger.netAssetsCents), b=BigInt(ledger.cashBookCents), s=BigInt(ledger.totalShareUnits)
  if(q===null||q===0n) return {error:'Enter a positive quantity with up to six decimals, without commas.'}
  if(q>s) return {error:'The amount exceeds the outstanding supply of '+units(s)+' units.'}
  if(t===null||t>BigInt(ledger.cashTokenCents))return {error:'Use a token balance between 0 and '+money(ledger.cashTokenCents)+' RMB, with at most two decimals.'}
  const price=n*SCALE/s, pay=q*price/SCALE
  if(pay===0n) return {error:'The quote rounds down to zero fen. A zero payment cannot be approved.'}
  const bookGap=b>=pay?0n:pay-b,tokenGap=t>=pay?0n:pay-t
  const gap=bookGap>tokenGap?bookGap:tokenGap
  const ok=gap===0n
  const moved=ok?pay:0n, net=n-moved, supply=s-(ok?q:0n)
  const maxUnits=((b<t?b:t)+1n)*SCALE-1n
  const boundary=maxUnits/price
  return {coverage:decimal((b<t?b:t)*10000n/pay,2)+'%',limit:(b===0n||t===0n)?0n:boundary>s?s:boundary,price,q,pay,b,t,n,s,bookGap,tokenGap,gap,ok,moved,book:b-moved,token:t-moved,net,supply,afterNAV:supply?net*SCALE/supply:0n}
}
function replay(archive) {
  const b=archive.before,a=archive.after
  const v=simulate(b,'1000',money(b.cashTokenCents).replaceAll(',',''))
  const rows=[
    ['Fund cash book',b.cashBookCents,a.cashBookCents,v.book,money],
    ['Cash token balance',b.cashTokenCents,a.cashTokenCents,v.token,money],
    ['Investor A cash',b.recipientCashCents,a.recipientCashCents,BigInt(b.recipientCashCents)+v.moved,money],
    ['Net assets',b.netAssetsCents,a.netAssetsCents,v.net,money],
    ['Units outstanding',b.totalShareUnits,a.totalShareUnits,v.supply,units],
    ['Locked units',b.lockedShareUnits,a.lockedShareUnits,BigInt(b.lockedShareUnits)-v.q,units],
    ['NAV per unit',b.navE8,a.navE8,v.afterNAV,nav]
  ].map(([key,x,y,expected,fmt])=>({key,x:fmt(x),y:fmt(y),expected:fmt(expected),delta:(y>x?'+':'')+fmt(y-x),match:BigInt(y)===expected}))
  return {rows,count:rows.filter(r=>r.match).length,paid:v.moved}
}
// Historical attribution only. Wallet B is a residual, never a direct read.
function holdings(d,after,person){
 const a=person==='A'
 const free=a?d.holderShareUnits:d.totalShareUnits-d.holderShareUnits-d.lockedShareUnits
 const locked=a?(after?2:3)*1e9:0
 const total=free+locked
 return {free,locked,total,estimate:BigInt(total)*BigInt(d.navE8)/SCALE}
}
if(typeof module!=='undefined')module.exports={holdings,parseUnits,decimal,money,units,nav,simulate,replay}
