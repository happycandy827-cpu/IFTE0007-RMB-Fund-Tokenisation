// The supervisor supplies an in-process EIP-1193 capability. No URL or provider constructor.
import { Interface, concat, getAddress, id, keccak256, toQuantity } from 'ethers';
import { bindInstance, check, fingerprint, roles, assets, inspect, checkPair, hex32 } from './controls.mjs';
export const artifacts=['HKRMBFundShare','MockRMBCash','HKRMBRedemptionController'];
export function abiSet(input) {
  return Object.fromEntries(assets.map((key,n)=>[key,new Interface(input[artifacts[n]].abi)]));
}
export const schedule=[
  ['executor','share','CREATE',1400000],['executor','cash','CREATE',1400000],
  ['executor','controller','CREATE',5500000],['executor','share','bindController',260000],
  ['executor','cash','bindController',260000],['funder','cash','mintSetup',160000],
  ['funder','cash','approve',100000],['funder','controller','fundSetup',350000],
  ['executor','controller','open',500000],['valuationPublisher','controller','publishValuation',400000],
  ['investorA','controller','request',350000]
];
export const fees={type:2,value:0,maxFeePerGas:2000000000,maxPriorityFeePerGas:100000000};
export function manifest(i,docs,input) {
  return planRows(i,docs,input).map(({data,...row})=>row);
}
export function planRows(i,docs,input) {
  bindInstance(i);
  const abi=abiSet(input),r=i.role;
  const args=[[r.executor],[r.funder,r.executor],[i.share,i.cash,roles.map(k=>r[k])],
    [i.controller],[i.controller],[],[i.controller,2500000],[],[],
    docs?[docs.valuation.pricingDateUTC,docs.valuation.validUntil,3000,fingerprint(docs)]:null,[1000000000]];
  const next={};
  return schedule.slice(0,docs?11:9).map(([role,asset,method,gas],n)=>{
    const nonce=next[role]??0;
    next[role]=nonce+1;
    const creation=n<3;
    const data=creation?concat(['0x'+input[artifacts[n]].evm.bytecode.object.replace(/^0x/,''),
      abi[asset].encodeDeploy(args[n])]):abi[asset].encodeFunctionData(method,args[n]);
    return {step:n+1,role,asset,method,nonce,chainId:1337,from:r[role],to:creation?null:i[asset],
      created:creation?i[asset]:null,...fees,gas,data,inputHash:keccak256(data),bytes:(data.length-2)/2};
  });
}
function n(v) {
  check(typeof v==='number' || typeof v==='bigint' ||
        (typeof v==='string' && /^0x[0-9a-f]+$/i.test(v)),'BAD_INTEGER');
  const x=Number(v);
  check(Number.isSafeInteger(x) && x>=0,'BAD_INTEGER');
  return x;
}
function addr(x) {return x===null?null:getAddress(x);}
export function matchTransaction(row,tx,receipt,block) {
  check(n(tx.chainId)===1337 && n(tx.type)===2 && tx.authorizationList==null &&
    (tx.accessList==null || (Array.isArray(tx.accessList) && tx.accessList.length===0)) && addr(tx.from)===row.from && addr(tx.to)===row.to &&
    n(tx.value)===0 && n(tx.nonce)===row.nonce && keccak256(tx.input)===row.inputHash &&
    n(tx.gas)===row.gas && n(tx.maxFeePerGas)===row.maxFeePerGas &&
    n(tx.maxPriorityFeePerGas)===row.maxPriorityFeePerGas,'TX_MISMATCH');
  check(tx.hash===receipt.transactionHash && tx.blockHash===block.hash && receipt.blockHash===block.hash &&
    n(receipt.blockNumber)===row.step && n(receipt.status)===1 && n(receipt.gasUsed)>0 && n(receipt.gasUsed)<=row.gas &&
    n(receipt.effectiveGasPrice)<=row.maxFeePerGas && addr(receipt.contractAddress)===row.created,'BAD_RECEIPT');
}
// Keep only selected receipt metadata. Raw transactions and RPC responses never enter the agent stream.
export function makeReader(provider,instance,documents,input) {
  const i=bindInstance(structuredClone(instance)),docs=structuredClone(documents),abi=abiSet(input);
  const plan=manifest(i,docs,input);
  const expectedGenesis=i.genesis;
  const block=num=>provider.request({method:'eth_getBlockByNumber',params:[toQuantity(num),false]});
  async function pin(){
    check(n(await provider.request({method:'eth_chainId',params:[]}))===1337,'WRONG_CHAIN');
    check(n(await provider.request({method:'eth_blockNumber',params:[]}))===11,'HEIGHT_DRIFT');
    const g=await block(0), tip=await block(11);
    check(g.hash===expectedGenesis,'GENESIS_DRIFT');
    return tip.hash;
  }
  async function getter(tag,asset,key,args=[]) {
    const iface=abi[asset],method=iface.getFunction(key);
    check(['view','pure'].includes(method.stateMutability),'GETTER_ONLY');
    const data=iface.encodeFunctionData(key,args);
    const raw=await provider.request({method:'eth_call',params:[{to:i[asset],data},toQuantity(tag)]});
    const result=iface.decodeFunctionResult(key,raw);
    return result.length===1?result[0]:result;
  }
  async function state(tag) {
    const c=(key,...args)=>getter(tag,'controller',key,args);
    for(const name of roles) check(await c(name==='funder'?'setupFunder':name)===i.role[name],'ROLE_DRIFT');
    check(await c('fundShare')===i.share && await c('mockCash')===i.cash &&
      await getter(tag,'share','controller')===i.controller && await getter(tag,'cash','controller')===i.controller &&
      await c('SETTLE_ACTION')===id('SETTLE_REDEMPTION_V2') && n(await c('CONFIG_VERSION'))===1,'BAD_BINDING');
    const v=await c('currentValuation'),q=await c('redemptionRequests',1);
    const balance=async (asset,owner)=>n(await getter(tag,asset,'balanceOf',[owner]));
    const u=async key=>n(await c(key));
    return {binding:await c('bindingsReady'),stage:await u('lifecycle'),paused:await c('requestsPaused'),
      version:n(v.version),validUntil:n(v.validUntil),pricingDate:n(v.pricingDateUTC),evidenceHash:v.evidenceHash,
      active:v.active,navE8:n(v.navE8),cashBook:await u('cashBookCents'),balance:await balance('cash',i.controller),
      totalCash:n(await getter(tag,'cash','totalSupply')),investorCash:await balance('cash',i.role.investorA),
      term:await u('termPrincipalCents'),overnight:await u('overnightPrincipalCents'),
      interest:await u('accruedTermInterestCents'),net:await u('netAssetsCents'),
      supply:n(await getter(tag,'share','totalSupply')),freeA:await balance('share',i.role.investorA),
      freeB:await balance('share',i.role.investorB),locked:await u('lockedShares'),escrow:await balance('share',i.controller),
      next:await u('nextRequestId'),holder:q.holder,recipient:q.recipient,shares:n(q.shares),status:n(q.status),
      nonce:n(q.nextNonce),approvedDigest:q.approvedDigest,approvedCash:n(q.approvedCashCents),
      approvedVersion:n(q.approvedVersion),approvalExpiry:n(q.approvalExpiry)};
  }
  async function capture(now) {
    const tip=await pin(),receipts=[];
    let prev=expectedGenesis,anchor,head;
    for(const row of plan) {
      const b=await block(row.step);
      check(hex32(b.hash) && b.parentHash===prev && n(b.number)===row.step && b.transactions.length===1,'CHAIN_DISCONTINUITY');
      const hash=b.transactions[0];
      check(hex32(hash),'BAD_TX_HASH');
      const tx=await provider.request({method:'eth_getTransactionByHash',params:[hash]});
      const rc=await provider.request({method:'eth_getTransactionReceipt',params:[hash]});
      check(tx.hash===hash,'BAD_TX_HASH');
      matchTransaction(row,tx,rc,b);
      receipts.push({step:row.step,block:b.hash,hash,status:n(rc.status),gas:n(rc.gasUsed),price:n(rc.effectiveGasPrice),
        inputHash:row.inputHash,created:row.created});
      if(row.step===9) anchor={hash:b.hash,number:9,timestamp:n(b.timestamp)};
      if(row.step===11) {
        const events=rc.logs.filter(l=>addr(l.address)===i.controller && l.topics[0]===abi.controller.getEvent('RedemptionRequested').topicHash);
        check(events.length===1 && !events[0].removed,'BAD_REQUEST_EVENT');
        const e=abi.controller.parseLog(events[0]).args;
        check(n(e[0])===1 && e[1]===i.role.investorA && n(e[2])===1000000000,'BAD_REQUEST_EVENT');
        head={number:11,hash:b.hash,parent:prev,timestamp:n(b.timestamp)};
      }
      prev=b.hash;
    }
    checkPair(i,anchor,docs);
    const p={instance:i,anchor,documents:docs,head,receipts,before:await state(10),locked:await state(11)};
    check(tip===prev && await pin()===tip,'HEAD_DRIFT');
    inspect(p,now);
    return structuredClone(p);
  }
  async function verifyPacket(packet) {
    const tip=await pin();
    check(tip===packet.head && packet.instance===fingerprint(i) &&
      await getter(11,'controller','hashSettlementIntent',[packet.intent])===packet.digest &&
      n(await getter(11,'controller','quoteCashCents',[packet.intent.shares,100030000]))===packet.intent.cashCents &&
      await pin()===tip,'ONCHAIN_INTENT_MISMATCH');
  }
  return Object.freeze({capture,verifyPacket,opening:()=>state(10)});
}
