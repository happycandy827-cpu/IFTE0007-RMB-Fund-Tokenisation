const fs=require('node:fs'), assert=require('node:assert/strict'), crypto=require('node:crypto')
const {simulate,units,money,nav,replay}=require('../src/finance.js'), db=require('../src/archive.json')
process.chdir(__dirname+'/..')
const html=fs.readFileSync('index.html','utf8')
const script=html.split('<script>')[1].split('</script>')[0]
const h=crypto.createHash('sha256').update(script).digest('base64')
assert(html.includes("script-src 'sha256-"+h+"'") && html.includes("connect-src 'none'"))
assert(!/<iframe|<script src=|<form\b|<link\b|<img src="http/i.test(html))
assert(!/[\u3400-\u9fff]/u.test(html))
for(const fn of fs.readdirSync('src'))assert(!/[\u3400-\u9fff]/u.test(fs.readFileSync('src/'+fn,'utf8')),fn)
console.log('PASS | inline script SHA-256, no external entry points, English source scan')
const b=db.before
const scenario=(x,t='14997')=>simulate(b,x,t)
for(const v of ['',' ','0','-1','0001','1,000','1e3','0.000001','0.009997','1.0000001','90000.000001','Infinity','3.','NaN','1..2','1 0'])assert(scenario(v).error,v)
for(const t of ['14997.01','111.111','-5','1.','', '1e3'])assert(scenario('1',t).error,t)
for(const [q,t,pay,gap] of [['1000','14997',100030,0],['10000','14997',1000300,0],['20000','14997',2000600,500900],['30000','14997',3000900,1501200],['1000','1000.30',100030,0],['1000','1000.29',100030,1],['1000','0',100030,100030],['0.009998','14997',1,0],['1.999999','14997',200,0],['90000','14997',9002700,7503000]]){
 const v=scenario(q,t);assert.equal(v.pay,BigInt(pay));assert.equal(v.gap,BigInt(gap))
 assert.equal(v.moved,gap?0n:v.pay);assert(v.token>=0n&&v.book>=0n)
 if(gap){assert.equal(v.net,v.n);assert.equal(v.supply,v.s);assert.equal(v.token,v.t);assert.equal(v.book,v.b)}
}
console.log('PASS | 16 invalid requests, 6 invalid token balances, 10 quote and coverage scenarios')
const limit=((BigInt(b.cashBookCents)+1n)*1000000000000n-1n)/BigInt(b.navE8)
const q=n=>units(n).replaceAll(',','')
assert.equal(scenario(q(limit)).gap,0n)
assert.equal(scenario(q(limit+1n)).gap,1n)
console.log('PASS | maximum covered quantity',q(limit),'next micro-unit fails')
assert.equal(replay(db).count,7)
assert.equal(replay({...db,after:{...db.after,recipientCashCents:100}}).count,6)
assert.equal(nav(100030000),'1.0003')
assert.equal(money(db.after.netAssetsCents),'89,026.70')
assert.equal(db.e20.length,10)
assert.equal(db.r5.at(-1)[0],'22:06:01')
assert.equal(db.times[34],'22:06:08')
assert.equal(Object.keys(db.refs).length,28)
console.log('PASS | 7/7 block 50 matches, deliberate 1-field mismatch detected, trace boundaries and 28 references')
if(process.argv.includes('--vectors')){
 for(let i=1;i<=321;i++){
  const u=(BigInt(i)*6578249377n)%90000000000n+1n, tok=Number((BigInt(i)*30493n)%1499701n)
  const v=scenario(q(u),money(tok).replaceAll(',',''))
  console.log('VECTOR',u.toString(),tok,v.pay.toString(),v.moved.toString(),v.supply.toString(),v.net.toString(),v.afterNAV.toString())
 }
}

const {holdings}=require('../src/finance.js')
for (const after of [false,true]){
 const d=after?db.after:db.before,a=holdings(d,after,'A'),b=holdings(d,after,'B')
 assert.equal(a.total+b.total,d.totalShareUnits)
 assert.equal(a.locked+b.locked,d.lockedShareUnits)
 assert.equal(a.estimate+b.estimate,BigInt(d.netAssetsCents))
 assert.equal(b.free,40000000000)
 assert.equal(a.total,after?49000000000:50000000000)
}
assert.equal(scenario('1000','1000.29').coverage,'99.99%')
assert.equal(scenario('1000','1000.30').coverage,'100.00%')
assert.equal(scenario('1000','0').limit,0n)
console.log('PASS | investor attribution, NAV valuation, zero cash, exact and one-fen cover')
