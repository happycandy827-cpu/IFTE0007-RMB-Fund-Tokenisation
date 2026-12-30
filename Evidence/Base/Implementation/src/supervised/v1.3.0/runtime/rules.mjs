// Pure pre-sign checks. This module cannot create a wallet or send a transaction.
import {Transaction,keccak256} from 'ethers';
import {isDeepStrictEqual as equal} from 'node:util';
import {check,bindInstance,candidate,checkPair,expected,fingerprint,inspect} from '../adapter/controls.mjs';
import {fees,manifest,planRows} from '../adapter/ledger.mjs';
import {reviewFields} from '../adapter/review-port.mjs';

export const now=()=>Math.floor(Date.now()/1000);
export const stages=['D','H0a','H0b-1','H0b-2','H1','H2'];
export function nextStage(n,s) {check(n<stages.length && stages[n]===s,'WRONG_STAGE');}
export function unsigned(row){
  check(row.chainId===1337 && row.type===2 && row.value===0 &&
    row.maxFeePerGas===fees.maxFeePerGas && row.maxPriorityFeePerGas===fees.maxPriorityFeePerGas &&
    keccak256(row.data)===row.inputHash,'UNSIGNED_FIELDS');
  const tx=Transaction.from({chainId:row.chainId,type:row.type,to:row.to,data:row.data,nonce:row.nonce,
    gasLimit:row.gas,maxFeePerGas:row.maxFeePerGas,maxPriorityFeePerGas:row.maxPriorityFeePerGas,
    value:row.value,accessList:[]});
  return tx.unsignedSerialized;
}
export function verifyWire(row,bytes,signed=false){
  const tx=Transaction.from(bytes);
  check(tx.isSigned()===signed && (!signed || tx.from===row.from) && tx.type===2 &&
    tx.chainId===1337n && tx.to===row.to && tx.nonce===row.nonce && tx.value===0n &&
    tx.gasLimit===BigInt(row.gas) && tx.maxFeePerGas===2000000000n &&
    tx.maxPriorityFeePerGas===100000000n && tx.accessList?.length===0 && tx.authorizationList==null &&
    tx.data===row.data && tx.unsignedSerialized===unsigned(row),'TX_MISMATCH');
  return tx;
}
export function packageRows(i,docs,input,start,end){
  const rows=planRows(i,docs,input).slice(start-1,end);
  check(rows.length===end-start+1,'BAD_PLAN');
  return rows.map(row=>{
    const clean=manifest(i,docs,input)[row.step-1];
    const tx=verifyWire(row,unsigned(row));
    return {...clean, calldata:row.created?'pinned creation bytecode and constructor arguments':row.data,
      unsignedHash:tx.unsignedHash,feeCeilingWei:String(BigInt(row.gas)*BigInt(row.maxFeePerGas))};
  });
}
// The operator process pins the instance and first ten receipts before it ever sees a candidate.
export function approveView(stage,view,pins,account,input,t){
  const {instance:i,rows,docs,anchor}=view;
  bindInstance(i);
  check(i.role.humanApprover===account,'APPROVER');
  if(stage==='H0b-1'){
    check(equal(rows,packageRows(i,null,input,1,9)),'PLAN_DRIFT');
    return {instance:i};
  }
  check(equal(i,pins.instance),'INSTANCE_DRIFT');
  checkPair(i,anchor,docs);
  check(t>=anchor.timestamp-2 && t+900<docs.valuation.validUntil && t-anchor.timestamp<900,'STALE_SETUP');
  const list=view.receipts;
  const n=stage==='H1'?10:9;
  check(list.length===n && list.every((r,j)=>r.step===j+1 && r.status===1 &&
    r.inputHash===manifest(i,docs,input)[j].inputHash) && list[8].block===anchor.hash,'RECEIPTS');
  if(stage==='H0b-2'){
    check(equal(rows,packageRows(i,docs,input,10,10)),'PLAN_DRIFT');
    return {instance:i,docs,anchor,receipts:list};
  }
  check(stage==='H1' && equal(rows,packageRows(i,docs,input,11,11)) &&
    equal(pins.receipts,list.slice(0,9)) && equal(pins.docs,docs) && equal(pins.anchor,anchor) &&
    equal(view.opening,expected(i,docs,false)),'OPENING_DRIFT');
  return {instance:i,docs,anchor,receipts:list,opening:view.opening,requestRow:rows[0]};
}
export function verifyPanel(panel,pins,account,t){
  const {snapshot:p,packet,runId,challenge}=panel;
  inspect(p,t);
  check(equal(p.instance,pins.instance) && equal(p.documents,pins.docs) && equal(p.anchor,pins.anchor) &&
    equal(p.before,pins.opening) && p.receipts.length===11 && equal(p.receipts.slice(0,10),pins.receipts) &&
    p.head.parent===pins.receipts[9].block && p.head.hash===p.receipts[10].block &&
    p.receipts[10].status===1 && p.receipts[10].step===11 &&
    p.receipts[10].inputHash===pins.requestRow.inputHash && p.receipts[10].gas<=pins.requestRow.gas &&
    p.receipts[10].price<=pins.requestRow.maxFeePerGas,'H1_LINK');
  const rebuilt=candidate(p,packet.observedAt);
  check(account===rebuilt.approver && t>=packet.observedAt && t<rebuilt.intent.expiry &&
    equal(packet,rebuilt) && equal(panel.review,rebuilt.review) && panel.reviewDigest===rebuilt.reviewDigest &&
    equal(panel.advisoryFields,rebuilt.intent) && equal(panel.fields,reviewFields(rebuilt,{runId,challenge})) &&
    typeof runId==='string' && typeof challenge==='string' && runId!==challenge &&
    [runId,challenge].every(x=>/^[a-f0-9-]{36}$/.test(x)),'PANEL_DRIFT');
  return rebuilt.review;
}
export function permit(stage,view) {return fingerprint({stage,view});}
export function readCapability(request) {
  const allowed=new Set(['eth_getBlockByNumber','eth_chainId','eth_blockNumber','eth_call',
    'eth_getTransactionByHash','eth_getTransactionReceipt']);
  return Object.freeze({request:({method,params})=>{
    check(allowed.has(method),'READ_ONLY');
    return request(method,params);
  }});
}
