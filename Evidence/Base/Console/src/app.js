const {computed,ref,nextTick}=Vue
const navItems=[
 ['overview','Overview','home','Fund overview'],
 ['portfolio','Fund Portfolio','pie','Fund portfolio'],
 ['investor','Investor View','profile','My holdings'],
 ['redemptions','Redemption Centre','flow','Redemption centre'],
 ['ai','AI Review','spark','AI review'],
 ['approval','Approval & Gate','shield','Approval & Gate'],
 ['settlement','Settlement','wallet','Settlement & reconciliation'],
 ['risk','Risk & Controls','risk','Risk & controls'],
 ['audit','Audit Trail','history','Audit trail'],
 ['simulator','Simulator','calc','Redemption simulator']
]
const cases=[
 {id:'r5',name:'Request 5',title:'Successful redemption',env:'Original Ganache',anchor:'Blocks 48–50',date:'18 Dec 2026',units:'1,000',quote:'1,000.30',status:'Settled',tone:'good',icon:'agree',human:'Approved · C',gate:'Issued once',chain:'Settled',locked:'0 of 1,000',payment:'RMB 1,000.30',burn:'1,000 units',
 story:'Investor A received the full quote. The contract burned the same 1,000 escrowed units in the payment transaction. The other 2,000 locked units belong to other requests.',sources:'E06 UTC E08 E09 Read E10'},
 {id:'e20',name:'E20 · Request 1',title:'Human refusal',env:'Fresh Ganache',anchor:'Block 11',date:'23 Dec 2026',units:'1,000',quote:'1,000.30',status:'Human rejected',tone:'warn',icon:'shield',human:'Refused off chain',gate:'Disabled · 0 issued',chain:'Pending',locked:'1,000 of 1,000',payment:'None',burn:'None',
 story:'One supervised session proposed review, waited for a human refusal and read back the decision and state. No Gate service was running. This case tests the refusal workflow, not an active Gate denial.',sources:'E20 Host Code'},
 {id:'r3',name:'Request 3',title:'Signed refusal',env:'Original Ganache',anchor:'Block 40',date:'15 Dec 2026',units:'1,000',quote:'—',status:'Human rejected',tone:'warn',icon:'shield',human:'Refused off chain',gate:'Denied · 0 issued',chain:'Pending',locked:'1,000 of 1,000',payment:'None',burn:'None',
 story:'The service verified the signed refusal. The independent Gate required human approval and withheld authorisation. The wallet image is a prompt, not a result. The service record documents the decision.',sources:'E11 Lock Code'},
 {id:'d4',name:'D4 · Receipt conflict',title:'Conflicting evidence',env:'Document comparison',anchor:'No chain request',date:'16 Dec 2026',units:'—',quote:'—',status:'Escalated',tone:'warn',icon:'alert',human:'Escalation required',gate:'Not reached',chain:'Not applicable',locked:'Not applicable',payment:'Not attempted',burn:'Not attempted',
 story:'The valuation calls RMB 30 accrued but unreceived. The deposit statement calls it received. The agent stopped before proposing a payment. Cash and a receivable must not both include the same interest.',sources:'D4 D4log'},
 {id:'short',name:'Test · Request 2',title:'Insufficient cash',env:'Integration fixture',anchor:'Tests 23–25',date:'No timestamp in test output',units:'30,000',quote:'30,009.00',status:'Blocked',tone:'bad',icon:'risk',human:'Test signature',gate:'Test signature',chain:'Pending',locked:'30,000 of 30,000',payment:'None',burn:'None',
 story:'This independent test had a valid approval but only RMB 14,997.00 in book cash. A shortfall of RMB 15,012.00 prevented the entire payment. The request stayed pending and the units stayed locked.',sources:'E16 Test Code'},
 {id:'r1',name:'Original · Request 1',title:'Retrospective review',env:'Original Ganache',anchor:'Blocks 35–37',date:'15–16 Dec 2026',units:'10,000',quote:'10,003.00',status:'Settled earlier',tone:'neutral',icon:'history',human:'Earlier approval',gate:'Earlier issuance',chain:'Settled · block 37',locked:'0 of 10,000',payment:'RMB 10,003.00',burn:'10,000 units',
 story:'The payment was completed on 15 December. A separate 16 December review used a frozen block 35 snapshot. Its recommendation did not authorise the earlier payment. The simulated clock moved backwards after block 35 and was corrected at block 39.',sources:'R1 History Clock R1log Legacy R1out'}
]
const steps=[
 [0,'Units locked','Investor A moved 1,000 units into escrow. Supply stayed unchanged.','lock'],
 [2,'AI review','The agent submitted A for human review without execution authority.','spark'],
 [20,'Human approval','The human signed C after the previous approval expired.','shield'],
 [24,'Gate issuance','One record for C. This is the database observation, not an exact signing time.','agree'],
 [27,'Approved on chain','Block 49 recorded the approved digest. No money moved.','layers'],
 [29,'Paid and burned','Block 50 transferred mock cash and burned escrowed units together.','wallet'],
 [30,'Ledger reconciled','The deterministic program checked the closing ledger.','calc'],
 [31,'Agent run 2 opened','A separate session began after payment.','clock'],
 [32,'State read','read_final supplied the records for blocks 49 and 50.','file'],
 [34,'Agent conclusion','The agent reported CONSISTENT. The tool supplied data only.','spark'],
 [36,'Independent check','A separate program matched two receipts and 26 historical reads.','agree']
]
const details={
 e20:[['Block 9','Two simulated records','One simulator generated both documents. Agreement cannot establish actual bank custody.'],['Block 11','Request locked','Investor A requested 1,000 units. The quote was RMB 1,000.30.'],['14:35:11','Review opened','The agent waited for the person to respond.'],['14:37:03','Human refusal','The refusal was verified at capture. Signature bytes were not retained for offline verification.'],['Block 11','State checked','The approval digest stayed zero. Cash and total supply were unchanged.']],
 r3:[['Review','Human declined','The service recorded a signed ReviewDecision, not a settlement approval.'],['Gate','Approval required','The independent check returned OWNER_HUMAN_APPROVAL_REQUIRED.'],['Block 40','No release','The holder could cancel separately. No cancellation is shown in this record.']],
 r1:[['Block 35','Historical snapshot','RMB 25,000 in cash and a published NAV of 1.0003.'],['Block 36','Approved','Human and Gate authorisation preceded settlement.'],['Block 37','Paid','Book cash fell to RMB 14,997. Supply fell to 90,000 units.'],['16 Dec','Separate review','The later agent trace ends at a candidate, with no new payment.']],
 d4:[['Record A','Valuation','RMB 30 is accrued and unreceived.'],['Record B','Deposit','RMB 30 is marked received.'],['Result','Stop and escalate','No proposal. Double counting would overstate net assets by RMB 30.']],
 short:[['Test 23','Approval recorded','The test signatures covered the full quote.'],['Test 24','Payment rejected','The liquidity check failed. No partial payment was possible.'],['Test 25','Balances preserved','Supply remained 90,000 units. The 30,000 units in this request remained locked.']]
}
const notes={
 r5:['Block 48 · 1,000 new units in escrow','Valuation A · RMB 30 receivable','Deposit B · unreceived','Eligible for review only','RMB 1,000.30 quoted','A submitted for review','Blocks 49 and 50 returned'],
 e20:['Block 11 · request 1','Deposit B · interest unreceived','Valuation A · same simulator','Eligible for review only','RMB 1,000.30 quoted','Human review requested','Waited for human decision','Rejected · Gate disabled','Pending · 1,000 locked','Refusal confirmed'],
 d4:['Valuation A · accrued','Deposit B · received'],
 r1:['Tools listed','Valuation read','Block 35 snapshot','RMB 10,003.00 quoted','Candidate only','Archive validation']
}
const groups={overview:'E09 E08 UTC E06 E10 E20 Host E11',portfolio:'E01 Split E08 E09 Code',investor:'Split E08 E09 E11 R1 Lock Code',redemptions:'',ai:'',approval:'UTC E08 E11 E20 Host Code',settlement:'E08 E09 E10 Code UTC',risk:'D4 D4log E16 Test E11 Code',audit:'UTC E09 E10',simulator:'E09 Code E16 Test'}
const classes=['Historical Evidence','Deterministic Replay','Interactive Simulation','Public Testnet Evidence']
const sourcesPublic='S1 S2 S3 S4 S5'
const cashItems=[
 ['Term deposit','term','#6447e9','Principal held to maturity'],
 ['Overnight deposit','overnight','#a194f9','Not immediately spendable'],
 ['Available cash','cashBookCents','#20ad9c','Cash held by the Controller'],
 ['Interest receivable','accrued','#eda442','Accrued, not received']
]
const summary=replay(DB)
const decisions=[
 ['A','Agent proposal','Expired unsigned','19:22:11','20:05:30','No human signature','No issuance','Initial proposal. It expired without a signature.'],
 ['B','First human signature','Expired unused','20:05:32','21:05:32','Accepted 20:49:41','No issuance','The service rechecked the same request. B expired and was archived at 21:24:57.'],
 ['C','Renewed approval','Executed','21:31:02','22:31:02','Accepted 21:33:52','One issuance','Only the expiry changed from B. The digest changed, so the human signed again. C reached the chain.']
]
const follow={
 r5:['Closed · administrator','Check the seven balances. Approval at 49 set a digest while the request was still Pending. Settlement at 50 closed it.'],
 r3:['Investor A · pending','A separate cancellation by the holder would release escrow. No authority to settle was issued.'],
 e20:['Holder · pending','The isolated run ended at read-back. No cancellation, payment or further decision is evidenced.'],
 short:['Treasury · blocked','Resolve liquidity and recheck approval validity before any settlement. No recovery was tested here.'],
 d4:['Fund operations · escalation','Obtain a reconciled record before a new review. No recommendation to pay was made.'],
 r1:['Closed · archive only','Keep the later analysis separate from the original payment.']
}
const filters={'All outcomes':null,Settled:['r5','r1'],Pending:['e20','r3','short'],'Human rejected':['r3','e20'],Blocked:['short'],Escalated:['d4']}
const roles=[
 ['AI agent','Chooses reads, compares documents, explains exceptions and recommends review or stops.'],
 ['Deterministic validator','Checks structure, arithmetic, versions and policy. Passing a check grants no authority.'],
 ['Human approver','Accepts a specific intent or rejects a review off chain.'],
 ['Gate','Independently checks scope, state and human approval before issuing. Disabled in E20.'],
 ['Smart contract','Enforces permissions, digests, expiry and liquidity. Payment and burn are atomic.'],
 ['Executor','Submits an authorised settlement call. Cannot override contract checks.']
]
const mandate={
 r5:['Propose a review of the lock at block 48. A separate later mandate checks settlement.','Run 1 offered read_snapshot, read_evidence, validation_status, calculate_redemption and candidate_proposal. Run 2 used read_final.','Two documents agreed on unreceived interest. A expired unsigned. A later human approval of B expired unused. Only C reached the Gate and settlement.'],
 e20:['Review 1,000 units against RMB 25,000.00 cash and a separate RMB 30.00 receivable.','The nine distinct tools in the trace plus stop_escalate were available. Two document reads make ten calls.','The candidate was for review only. The agent waited in the same supervised session, read a human refusal and checked zero cash and supply changes. No signature bytes survive for fresh verification.'],
 d4:['Compare receipt status across two documents.','Only two read_evidence calls are evidenced here.','Conflict over RMB 30.00 prevented a proposal. Operations would need corrected evidence. No approval or payment followed.'],
 r1:['Review a frozen snapshot retrospectively.','Six observed calls are listed. The complete tool permissions cannot be inferred from use alone.','This replay used earlier balances. It cannot establish that AI participated in the original payment.']
}
const App={
 components:{Icon},render,
 setup(){
  const page=ref('overview'),sel=ref('r5'),after=ref(true),menu=ref(false),query=ref(''),pub=ref(false),row=ref(0),chosen=ref(2),tx=ref(3)
  const amount=ref('1000'),token=ref('14997.00'),modal=ref(null),refCodes=ref([])
  const current=computed(()=>navItems.find(x=>x[0]===page.value))
  const item=computed(()=>cases.find(x=>x.id===sel.value))
  const person=ref('A'),filter=ref('All outcomes')
  const positions=computed(()=>holdings(data.value,after.value,person.value))
  const activity=computed(()=>person.value==='B'?
   [['2','1,000','Cancelled','Block 40 · units returned, no payment','neutral']]:
   [['5','1,000',after.value?'Settled':'On-chain approved',after.value?'Block 50 · RMB 1,000.30 paid':'Block 49 · Pending with digest',after.value?'good':'neutral'],
    ['4','1,000','Approval revoked','Block 43 · Pending, units locked','warn'],
    ['3','1,000','Human rejected','Block 40 · Pending, Gate denied','warn'],
    ['1','10,000','Settled','Block 37 · RMB 10,003.00 paid','good']])
  function toggleMenu(open){
   menu.value=open
   nextTick(()=>document.querySelector(open?'nav a[aria-current],.launch[aria-current]':'.hamb')?.focus())
  }
  function clear(){query.value='';filter.value='All outcomes'}
  function preset(a){reset();amount.value=String(a)}
  const visible=computed(()=>cases.filter(x=>(!filters[filter.value]||filters[filter.value].includes(x.id))&&[x.name,x.env,x.title,x.anchor,x.status,x.chain,x.gate,x.human,x.id].join(' ').toLowerCase().includes(query.value.toLowerCase().trim())))
  const active=computed(()=>page.value==='audit'&&pub.value?3:page.value==='simulator'?2:page.value==='settlement'?1:0)
  const data=computed(()=>after.value?DB.after:DB.before)
  const assets=computed(()=>{let total=0;return cashItems.map(([label,k,color,description])=>{
    const fraction=data.value[k]/data.value.netAssetsCents*100
    const d={label,color,description,value:data.value[k],pct:fraction.toFixed(2),offset:total,len:fraction}
    total+=fraction;return d
  })})
  const metrics=computed(()=>{
    const d=data.value
    return [['Net assets','chart',money(d.netAssetsCents),'RMB','−1,000.30','fund value'],['NAV per unit','coins',nav(d.navE8),'RMB','Unchanged','per unit'],['Available cash','wallet',money(d.cashBookCents),'RMB','−1,000.30','cash book'],['Units outstanding','layers',units(d.totalShareUnits),'units','−1,000','supply']]
  })
  const calc=computed(()=>simulate(DB.before,amount.value,token.value))
  const history=computed(()=>sel.value==='r5'?steps.map(([i,n,d])=>[DB.times[i],n,d]):details[sel.value])
  const trace=computed(()=>sel.value==='e20'?DB.e20.map((v,i)=>['Call '+(i+1),v]):sel.value==='r1'?DB.old:DB[sel.value])
  const outputs=computed(()=>{const v=calc.value;if(v.error)return []
    return [['Fund cash book',money(v.b),money(v.book)],['Cash tokens',money(v.t),money(v.token)],['Net assets',money(v.n),money(v.net)],['Units outstanding',units(v.s),units(v.supply)],['Book NAV per unit',nav(v.price),nav(v.afterNAV)]]})
  const snapshot=computed(()=>after.value?'Block 50 · 21:50:29 UTC':'Block 49 · 21:46:07 UTC')
  const sourceKeys=computed(()=>active.value===3?sourcesPublic:groups[page.value]||item.value.sources)
  function evidence(list=sourceKeys.value){refCodes.value=list.split(' ');if(!modal.value.open)modal.value.showModal();modal.value.scrollTop=0}
  function route(){
    const [p,id]=location.hash.slice(1).split('/')
    page.value=navItems.some(x=>x[0]===p)?p:'overview'
    sel.value=cases.some(x=>x.id===id)&&(p!=='ai'||notes[id])&&['redemptions','ai'].includes(p)?id:'r5'
    pub.value=p==='audit'&&id==='sepolia'
    menu.value=false;row.value=0;if(p!=='redemptions'||!visible.value.some(x=>x.id===sel.value))clear()
    if(modal.value?.open)modal.value.close()
    document.title=current.value[3]+' | HKRMB Fund Console'
    nextTick(()=>{window.scrollTo(0,0);document.querySelector('main')?.focus({preventScroll:true})})
  }
  function go(p,id){const target='#'+p+(id?'/'+id:'');if(location.hash===target)route();else location.hash=target}
  function showCase(id){
   go('redemptions',id)
   setTimeout(()=>{const el=document.getElementById('case-detail');el?.focus({preventScroll:true});el?.scrollIntoView({block:'start'})},80)
  }
  function reset(){amount.value='1000';token.value='14997.00'}
  function test(short=false){reset();if(short)amount.value='30000';go('simulator')}
  Vue.watch(menu,open=>{if(open&&innerWidth>1100)menu.value=false})
  addEventListener('resize',()=>{if(innerWidth>1100)menu.value=false})
  route();addEventListener('hashchange',route)
  return {toggleMenu,follow,mandate,roles,person,positions,activity,filter,filters,clear,preset,page,sel,after,menu,query,pub,row,chosen,tx,amount,token,modal,refCodes,current,item,visible,active,data,assets,metrics,calc,history,trace,outputs,snapshot,sourceKeys,evidence,showCase,go,test,reset,DB,navItems,classes,cases,steps,notes,summary,decisions,money,units,nav,decimal,sourcesPublic}
 }
}
Vue.createApp(App).mount('#app')
