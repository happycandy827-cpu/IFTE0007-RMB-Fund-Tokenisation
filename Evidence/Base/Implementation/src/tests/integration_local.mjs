import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';
import ganache from 'ganache';
import { BrowserProvider, ContractFactory, Wallet, keccak256, toUtf8Bytes } from 'ethers';

const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const artifacts=Object.fromEntries(['MockRMBCash','HKRMBFundShare','HKRMBRedemptionController'].map(n=>[n,JSON.parse(fs.readFileSync(path.join(root,'artifacts',`${n}.json`),'utf8'))]));
const provider=ganache.provider({logging:{quiet:true},chain:{chainId:1337,hardfork:'shanghai'},wallet:{deterministic:true,totalAccounts:12}});
const eth=new BrowserProvider(provider);
const initial=Object.values(provider.getInitialAccounts()); // deterministic test accounts only; never output keys
const offline=i=>new Wallet(initial[i].secretKey);
const users=await Promise.all(Array.from({length:10},(_,i)=>eth.getSigner(i)));
const address=await Promise.all(users.map(u=>u.getAddress()));
const [funder,a,b,publisher,human,gate,executor,guardian,outsider]=users;
const roles={funder:address[0],investorA:address[1],investorB:address[2],valuationPublisher:address[3],humanApprover:address[4],gateSigner:address[5],executor:address[6],abortGuardian:address[7]};
const types={SettlementIntent:[
  ['chainId','uint256'],['target','address'],['action','bytes32'],['shareToken','address'],['cashToken','address'],['requestId','uint256'],['holder','address'],['recipient','address'],['shares','uint256'],['cashCents','uint256'],['valuationVersion','uint256'],['evidenceHash','bytes32'],['expiry','uint256'],['nonce','uint256'],['configVersion','uint256']
].map(([name,type])=>({name,type})),MaturityIntent:[
  ['chainId','uint256'],['target','address'],['action','bytes32'],['shareToken','address'],['cashToken','address'],['claimId','bytes32'],['principalCents','uint256'],['interestCents','uint256'],['arrivalEvidenceHash','bytes32'],['expiry','uint256'],['nonce','uint256'],['configVersion','uint256']
].map(([name,type])=>({name,type})),AbortIntent:[
  ['chainId','uint256'],['target','address'],['action','bytes32'],['cashToken','address'],['funder','address'],['cashCents','uint256'],['readyAt','uint256'],['expiry','uint256'],['nonce','uint256'],['configVersion','uint256']
].map(([name,type])=>({name,type}))};
let checks=0;
async function pass(label,fn){await fn();console.log(`PASS ${++checks}: ${label}`);}
async function reject(label,fn){let failed=false;try{const tx=await fn();await tx.wait();}catch{failed=true;}assert(failed,`${label}: unexpectedly accepted`);console.log(`PASS ${++checks}: ${label} rejected`);}
async function now(){return BigInt((await provider.request({method:'eth_getBlockByNumber',params:['latest',false]})).timestamp);}
const ev=s=>keccak256(toUtf8Bytes(s));
async function deploy(name,signer,args){const art=artifacts[name];const c=await new ContractFactory(art.abi,art.evm.bytecode.object,signer).deploy(...args);const receipt=await c.deploymentTransaction().wait();console.log('RECEIPT deploy',name,JSON.stringify({hash:receipt.hash,gasUsed:receipt.gasUsed.toString(),status:receipt.status}));return c;}
async function fixture(){
 const share=await deploy('HKRMBFundShare',executor,[address[6]]);
 const cash=await deploy('MockRMBCash',executor,[address[0],address[6]]);
 const ctrl=await deploy('HKRMBRedemptionController',executor,[await share.getAddress(),await cash.getAddress(),roles]);
 await(await share.connect(executor).bindController(await ctrl.getAddress())).wait();
 await(await cash.connect(executor).bindController(await ctrl.getAddress())).wait();
 assert(await ctrl.bindingsReady());
 await(await cash.connect(funder).mintSetup()).wait();
 await(await cash.connect(funder).approve(await ctrl.getAddress(),2_500_000)).wait();
 await(await ctrl.connect(funder).fundSetup()).wait();
 return {share,cash,ctrl};
}
const domain=async ctrl=>({name:'HKRMBRedemptionController',version:'1',chainId:1337,verifyingContract:await ctrl.getAddress()});
async function signed(ctrl,kind,intent,wrongGate=false,otherDomain=null){
 const d=otherDomain||await domain(ctrl);
 return [await offline(4).signTypedData(d,{[kind]:types[kind]},intent),await offline(wrongGate?8:5).signTypedData(d,{[kind]:types[kind]},intent)];
}
async function valuation(ctrl,interest,label){
 const t=await now(), day=(t/86400n)*86400n;
 await(await ctrl.connect(publisher).publishValuation(day,day+172799n,interest,ev(label))).wait();
 return await ctrl.currentValuation();
}
async function settlement(ctrl,share,cash,requestId,version,expiry=null){
 const r=await ctrl.redemptionRequests(requestId);
 return {chainId:1337n,target:await ctrl.getAddress(),action:await ctrl.SETTLE_ACTION(),shareToken:await share.getAddress(),cashToken:await cash.getAddress(),requestId:BigInt(requestId),holder:r.holder,recipient:r.recipient,shares:r.shares,cashCents:await ctrl.quoteCashCents(r.shares,version.navE8),valuationVersion:version.version,evidenceHash:version.evidenceHash,expiry:expiry??(await now())+1800n,nonce:r.nextNonce,configVersion:1n};
}
async function maturity(ctrl,share,cash,claimId,principal,interest,nonce=0n){return {chainId:1337n,target:await ctrl.getAddress(),action:await ctrl.MATURITY_ACTION(),shareToken:await share.getAddress(),cashToken:await cash.getAddress(),claimId,principalCents:principal,interestCents:interest,arrivalEvidenceHash:ev('approved deposit arrival evidence'),expiry:(await now())+3600n,nonce,configVersion:1n};}

// Normal lifecycle, evidence amendment, access control, liquidity and accounting.
const {share,cash,ctrl}=await fixture();
await pass('three contracts bound, setup assets and shares not yet issued',async()=>{
 assert.equal(await ctrl.lifecycle(),1n);
 assert.equal(await ctrl.netAssetsCents(),10_000_000n);
 assert.equal(await ctrl.cashBookCents(),2_500_000n);
 assert.equal(await share.totalSupply(),0n);
});
await reject('outsider open',()=>ctrl.connect(outsider).open({gasLimit:800000}));
await pass('open issues 60,000 and 40,000 shares',async()=>{
 await(await ctrl.connect(executor).open()).wait();
 assert.equal(await share.balanceOf(address[1]),60_000_000_000n);
 assert.equal(await share.balanceOf(address[2]),40_000_000_000n);
 assert.equal(await ctrl.navFromBookE8(),100_000_000n);
});
await reject('prelaunch abort cannot be scheduled after issuance',()=>ctrl.connect(funder).schedulePrelaunchAbort({gasLimit:200000}));
await pass('initial NAV 1.0000, then RMB 30 accrual NAV 1.0003',async()=>{
 const v1=await valuation(ctrl,0,'initial asset evidence');assert.equal(v1.navE8,100_000_000n);
 const v2=await valuation(ctrl,3000,'accrued interest evidence');assert.equal(v2.navE8,100_030_000n);assert.equal(v2.version,2n);
});
await reject('future valuation date',async()=>ctrl.connect(publisher).publishValuation(((await now())/86400n+1n)*86400n,(await now())+170000n,3000,ev('future'),{gasLimit:300000}));
await reject('zero-payment microscopic redemption',()=>ctrl.connect(a).request(1,{gasLimit:400000}));
await pass('investor locks own 10,000 shares; supply unchanged',async()=>{
 await(await ctrl.connect(a).request(10_000_000_000n)).wait();
 assert.equal(await share.balanceOf(await ctrl.getAddress()),10_000_000_000n);
 assert.equal(await share.totalSupply(),100_000_000_000n);
});
let v=await ctrl.currentValuation(),intent=await settlement(ctrl,share,cash,1,v);
assert.equal(intent.cashCents,1_000_300n);
let [h,g]=await signed(ctrl,'SettlementIntent',intent);
await reject('missing human signature',()=>ctrl.connect(outsider).approve(intent,'0x',g,{gasLimit:400000}));
await reject('wrong Gate signature',async()=>ctrl.connect(outsider).approve(intent,h,(await signed(ctrl,'SettlementIntent',intent,true))[1],{gasLimit:400000}));
await reject('cash amount tampered',()=>ctrl.connect(outsider).approve({...intent,cashCents:intent.cashCents+1n},h,g,{gasLimit:400000}));
await reject('recipient tampered',()=>ctrl.connect(outsider).approve({...intent,recipient:address[8]},h,g,{gasLimit:400000}));
await reject('wrong chain ID',()=>ctrl.connect(outsider).approve({...intent,chainId:1n},h,g,{gasLimit:400000}));
await reject('wrong target contract',()=>ctrl.connect(outsider).approve({...intent,target:address[8]},h,g,{gasLimit:400000}));
await pass('exact dual-signed approval recorded',async()=>{await(await ctrl.connect(outsider).approve(intent,h,g)).wait();assert.notEqual((await ctrl.redemptionRequests(1)).approvedDigest,'0x'+'00'.repeat(32));});
await reject('same approval nonce replay',()=>ctrl.connect(outsider).approve(intent,h,g,{gasLimit:400000}));
await reject('outsider settlement',()=>ctrl.connect(outsider).settle(1,{gasLimit:500000}));
await pass('same-day NAV evidence revision invalidates old approval',async()=>{
 v=await valuation(ctrl,3000,'corrected valuation evidence');assert.equal(v.version,3n);
 assert.equal(v.navE8,100_030_000n);
});
await reject('settle with stale valuation approval',()=>ctrl.connect(executor).settle(1,{gasLimit:500000}));
await pass('reapproval of exact revised intent',async()=>{
 intent=await settlement(ctrl,share,cash,1,v);
 [h,g]=await signed(ctrl,'SettlementIntent',intent);
 await(await ctrl.connect(outsider).approve(intent,h,g)).wait();
});
await pass('atomic RMB 10,003 payout and 10,000 share burn',async()=>{
 const receipt=await(await ctrl.connect(executor).settle(1)).wait();
 console.log('RECEIPT settle',JSON.stringify({hash:receipt.hash,gasUsed:receipt.gasUsed.toString(),status:receipt.status}));
 assert.equal(await cash.balanceOf(address[1]),1_000_300n);
 assert.equal(await ctrl.cashBookCents(),1_499_700n);
 assert.equal(await cash.balanceOf(await ctrl.getAddress()),1_499_700n);
 assert.equal(await share.totalSupply(),90_000_000_000n);
 assert.equal(await ctrl.netAssetsCents(),9_002_700n);
 assert.equal(await ctrl.navFromBookE8(),100_030_000n);
 assert.equal(await ctrl.lockedShares(),0n);
});
await reject('repeated settlement',()=>ctrl.connect(executor).settle(1,{gasLimit:500000}));
await pass('insufficient liquidity for 30,000 share request; request remains pending',async()=>{
 await(await ctrl.connect(a).request(30_000_000_000n)).wait();
 intent=await settlement(ctrl,share,cash,2,v);assert.equal(intent.cashCents,3_000_900n);
 [h,g]=await signed(ctrl,'SettlementIntent',intent);
 await(await ctrl.connect(outsider).approve(intent,h,g)).wait();
});
await reject('cash shortfall: no partial payout or burn',()=>ctrl.connect(executor).settle(2,{gasLimit:600000}));
await pass('failed settle left balances and request unchanged',async()=>{
 assert.equal(await ctrl.cashBookCents(),1_499_700n);
 assert.equal(await share.totalSupply(),90_000_000_000n);
 assert.equal((await ctrl.redemptionRequests(2)).status,1n);
 assert.equal(await ctrl.lockedShares(),30_000_000_000n);
});
await pass('pause blocks new requests but permits cancellation',async()=>{
 await(await ctrl.connect(executor).pauseRequests()).wait();
 await(await ctrl.connect(a).cancel(2)).wait();
 assert.equal(await ctrl.lockedShares(),0n);
 assert.equal(await share.balanceOf(address[1]),50_000_000_000n);
});
await reject('request while paused',()=>ctrl.connect(b).request(1_000_000_000n,{gasLimit:400000}));
await pass('resumption',async()=>{await(await ctrl.connect(executor).resumeRequests()).wait();});
await pass('term maturity waits for rolling open time plus seven days',async()=>{
 assert.equal(await ctrl.claimSettled(await ctrl.TERM_CLAIM()),false);
});
let m=await maturity(ctrl,share,cash,await ctrl.TERM_CLAIM(),5_500_000n,3_000n);
[h,g]=await signed(ctrl,'MaturityIntent',m);
await reject('term maturity before eligibility',()=>ctrl.connect(executor).recordMaturity(m,h,g,{gasLimit:600000}));
await eth.send('evm_increaseTime',[7*24*3600+1]);await eth.send('evm_mine',[]);
m=await maturity(ctrl,share,cash,await ctrl.TERM_CLAIM(),5_500_000n,3_000n);
[h,g]=await signed(ctrl,'MaturityIntent',m);
await pass('term 55,000 principal + 30 accrued becomes 55,030 cash without NAV gain',async()=>{
 const before=await ctrl.netAssetsCents();
 const receipt=await(await ctrl.connect(executor).recordMaturity(m,h,g)).wait();
 console.log('RECEIPT maturity',JSON.stringify({hash:receipt.hash,gasUsed:receipt.gasUsed.toString(),status:receipt.status}));
 assert.equal(await ctrl.cashBookCents(),7_002_700n);
 assert.equal(await ctrl.termPrincipalCents(),0n);
 assert.equal(await ctrl.accruedTermInterestCents(),0n);
 assert.equal(await ctrl.overnightPrincipalCents(),2_000_000n);
 assert.equal(await ctrl.netAssetsCents(),before);
 assert.equal(await share.totalSupply(),90_000_000_000n);
 assert.equal(await cash.balanceOf(await ctrl.getAddress()),7_002_700n);
});
await reject('repeat same term claim',()=>ctrl.connect(executor).recordMaturity(m,h,g,{gasLimit:600000}));
await reject('renamed claim ID cannot duplicate deposit',()=>ctrl.connect(executor).recordMaturity({...m,claimId:ev('NEW_ID')},h,g,{gasLimit:600000}));
await pass('post-maturity fresh NAV evidence required',async()=>{
 assert.equal((await ctrl.currentValuation()).active,false);
 const fresh=await valuation(ctrl,0,'post-maturity portfolio evidence');
 assert.equal(fresh.navE8,100_030_000n);
});

// Independent fixture tests competing approvals and cash budget.
const co=await fixture();await(await co.ctrl.connect(executor).open()).wait();
const coVal=await valuation(co.ctrl,3000,'concurrent approvals');
await(await co.ctrl.connect(a).request(30_000_000_000n)).wait();
await(await co.ctrl.connect(b).request(10_000_000_000n)).wait();
for(const id of [1,2]){const i=await settlement(co.ctrl,co.share,co.cash,id,coVal);const sig=await signed(co.ctrl,'SettlementIntent',i);await(await co.ctrl.approve(i,...sig)).wait();}
await pass('two approvals coexist without reserving spend twice',async()=>{
 assert.equal((await co.ctrl.redemptionRequests(1)).status,1n);
 assert.equal((await co.ctrl.redemptionRequests(2)).status,1n);
 assert.equal(await co.ctrl.cashBookCents(),2_500_000n);
});
await reject('first oversized approval cannot overspend',()=>co.ctrl.connect(executor).settle(1,{gasLimit:600000}));
await pass('smaller approved redemption pays once',async()=>{
 await(await co.ctrl.connect(executor).settle(2)).wait();
 assert.equal(await co.ctrl.cashBookCents(),1_499_700n);
 assert.equal(await co.share.totalSupply(),90_000_000_000n);
});
await reject('other approved request still cannot overspend',()=>co.ctrl.connect(executor).settle(1,{gasLimit:600000}));
await pass('revoke requires human role',async()=>{await(await co.ctrl.connect(human).revoke(1)).wait();assert.equal((await co.ctrl.redemptionRequests(1)).approvedDigest,'0x'+'00'.repeat(32));});
await reject('revoked approval cannot settle',()=>co.ctrl.connect(executor).settle(1,{gasLimit:600000}));
await reject('outsider cannot revoke',()=>co.ctrl.connect(outsider).revoke(1,{gasLimit:250000}));
let expiring=await settlement(co.ctrl,co.share,co.cash,1,coVal,(await now())+60n);
let expiredSigs=await signed(co.ctrl,'SettlementIntent',expiring);
await reject('wrong EIP-712 verifying contract',async()=>{
 const bad=await signed(co.ctrl,'SettlementIntent',expiring,false,{...(await domain(co.ctrl)),verifyingContract:address[8]});
 return co.ctrl.approve(expiring,...bad,{gasLimit:500000});
});
await reject('cash token address tampered',()=>co.ctrl.approve({...expiring,cashToken:address[8]},...expiredSigs,{gasLimit:500000}));
await pass('short-lived exact approval recorded',async()=>{await(await co.ctrl.approve(expiring,...expiredSigs)).wait();});
await eth.send('evm_increaseTime',[61]);await eth.send('evm_mine',[]);
await reject('expired authorization cannot settle',()=>co.ctrl.connect(executor).settle(1,{gasLimit:600000}));
await pass('expired request can still be cancelled',async()=>{await(await co.ctrl.connect(a).cancel(1)).wait();assert.equal(await co.ctrl.lockedShares(),0n);});

// Funded but unopened recovery is separate and irrevocable after opening.
const aborted=await fixture();
await pass('original funder schedules recovery',async()=>{await(await aborted.ctrl.connect(funder).schedulePrelaunchAbort()).wait();});
const abortIntent=async ctrl=>({chainId:1337n,target:await ctrl.getAddress(),action:await ctrl.ABORT_ACTION(),cashToken:await aborted.cash.getAddress(),funder:address[0],cashCents:2_500_000n,readyAt:await ctrl.abortReadyAt(),expiry:(await now())+172800n,nonce:0n,configVersion:1n});
let abort=await abortIntent(aborted.ctrl),guardianSig=await offline(7).signTypedData(await domain(aborted.ctrl),{AbortIntent:types.AbortIntent},abort);
await reject('abort before one-day delay',()=>aborted.ctrl.connect(funder).prelaunchAbort(abort,guardianSig,{gasLimit:600000}));
await eth.send('evm_increaseTime',[24*3600+1]);await eth.send('evm_mine',[]);
abort=await abortIntent(aborted.ctrl);guardianSig=await offline(7).signTypedData(await domain(aborted.ctrl),{AbortIntent:types.AbortIntent},abort);
await reject('malicious recovery recipient',()=>aborted.ctrl.connect(funder).prelaunchAbort({...abort,funder:address[8]},guardianSig,{gasLimit:600000}));
await pass('dual-authorized refund returns only original RMB 25,000 to funder',async()=>{
 const receipt=await(await aborted.ctrl.connect(funder).prelaunchAbort(abort,guardianSig)).wait();
 console.log('RECEIPT prelaunchAbort',JSON.stringify({hash:receipt.hash,gasUsed:receipt.gasUsed.toString(),status:receipt.status}));
 assert.equal(await aborted.cash.balanceOf(address[0]),2_500_000n);
 assert.equal(await aborted.cash.balanceOf(await aborted.ctrl.getAddress()),0n);
 assert.equal(await aborted.ctrl.lifecycle(),3n);
 assert.equal(await aborted.share.totalSupply(),0n);
});
await reject('repeat refund',()=>aborted.ctrl.connect(funder).prelaunchAbort(abort,guardianSig,{gasLimit:600000}));

// Cent-level rounding and nonzero payment on a fresh independent fund.
const small=await fixture();await(await small.ctrl.connect(executor).open()).wait();
const smallVal=await valuation(small.ctrl,3000,'small payment NAV');
await pass('non-divisible NAV quote floors to one cent',async()=>{
 assert.equal(await small.ctrl.quoteCashCents(10_001n,smallVal.navE8),1n);
 assert.equal(await small.ctrl.quoteCashCents(9_997n,smallVal.navE8),0n);
});
await reject('sub-cent request cannot lock and later burn for zero',()=>small.ctrl.connect(a).request(9_997n,{gasLimit:400000}));
await pass('minimum cent-level redemption settles without zero payout',async()=>{
 await(await small.ctrl.connect(a).request(10_001n)).wait();
 const i=await settlement(small.ctrl,small.share,small.cash,1,smallVal);
 const sig=await signed(small.ctrl,'SettlementIntent',i);
 await(await small.ctrl.approve(i,...sig)).wait();
 await(await small.ctrl.connect(executor).settle(1)).wait();
 assert.equal(await small.cash.balanceOf(address[1]),1n);
 assert.equal(await small.share.totalSupply(),100_000_000_000n-10_001n);
 assert.equal(await small.ctrl.netAssetsCents(),10_002_999n);
});

// Even when every share is redeemed, a previously opened fund is never prelaunch.
const exhausted=await fixture();await(await exhausted.ctrl.connect(executor).open()).wait();
await valuation(exhausted.ctrl,3000,'full lifecycle interest');
await eth.send('evm_increaseTime',[7*24*3600+1]);await eth.send('evm_mine',[]);
for(const [claim,principal,interest,nonce] of [
 [await exhausted.ctrl.TERM_CLAIM(),5_500_000n,3_000n,0n],
 [await exhausted.ctrl.OVERNIGHT_CLAIM(),2_000_000n,0n,1n]
]){
 const i=await maturity(exhausted.ctrl,exhausted.share,exhausted.cash,claim,principal,interest,nonce);
 const sig=await signed(exhausted.ctrl,'MaturityIntent',i);
 await(await exhausted.ctrl.connect(executor).recordMaturity(i,...sig)).wait();
}
const lastVal=await valuation(exhausted.ctrl,0,'all deposits paid portfolio');
for(const [investor,shares] of [[a,60_000_000_000n],[b,40_000_000_000n]]){
 await(await exhausted.ctrl.connect(investor).request(shares)).wait();
 const id=(await exhausted.ctrl.nextRequestId())-1n;
 const i=await settlement(exhausted.ctrl,exhausted.share,exhausted.cash,id,lastVal);
 const sig=await signed(exhausted.ctrl,'SettlementIntent',i);
 await(await exhausted.ctrl.approve(i,...sig)).wait();
 await(await exhausted.ctrl.connect(executor).settle(id)).wait();
}
await pass('complete redemption leaves zero supply and zero assets',async()=>{
 assert.equal(await exhausted.share.totalSupply(),0n);
 assert.equal(await exhausted.ctrl.netAssetsCents(),0n);
 assert.equal(await exhausted.ctrl.cashBookCents(),0n);
 assert.equal(await exhausted.ctrl.lifecycle(),2n);
 assert(await exhausted.share.everIssued());
});
await reject('zero supply cannot reopen prelaunch refund',()=>exhausted.ctrl.connect(funder).schedulePrelaunchAbort({gasLimit:250000}));
console.log('RESULT',JSON.stringify({checks,failed:0,chainId:(await eth.getNetwork()).chainId.toString(),normal:{cashCents:(await ctrl.cashBookCents()).toString(),overnightCents:(await ctrl.overnightPrincipalCents()).toString(),termCents:(await ctrl.termPrincipalCents()).toString(),accruedCents:(await ctrl.accruedTermInterestCents()).toString(),netAssetsCents:(await ctrl.netAssetsCents()).toString(),sharesUnits:(await share.totalSupply()).toString(),navE8:(await ctrl.navFromBookE8()).toString()},note:'All signing keys are deterministic local Ganache fixtures; no user wallet or real Agent/Gate was used.'}));
