'use strict';
let preparation, connected;
const $ = id => document.getElementById(id);
const show = value => { $('status').textContent=value; };
const api = async (url, method='GET', body) => {
  const response=await fetch(url,{method,headers:body?{'Content-Type':'application/json'}:{},
    body:body?JSON.stringify(body):undefined,cache:'no-store'});
  const data=await response.json();
  if(!response.ok) throw new Error(data.code || `HTTP ${response.status}`);
  return data;
};
function add(label,value) {
  const dt=document.createElement('dt'),dd=document.createElement('dd');
  dt.textContent=label;dd.textContent=String(value);$('details').append(dt,dd);
}
async function load() {
  const digest=new URLSearchParams(location.search).get('digest');
  if(!/^0x[0-9a-fA-F]{64}$/.test(digest||'')) throw new Error('URL 缺少有效审批摘要');
  preparation=await api(`/v1/approvals/revoke/prepare/${digest}`);
  for(const [label,value] of [
    ['Request ID',preparation.requestId],['审批摘要',preparation.digest],
    ['Chain ID',preparation.chainId],['Controller',preparation.controller],
    ['人工审批钱包',preparation.humanApprover],['收款人',preparation.recipient],
    ['份额单位（6 位小数）',preparation.shares],['模拟现金分（RMB cents）',preparation.cashCents],
    ['估值版本',preparation.valuationVersion],['证据 SHA-256',preparation.evidenceHash]]) add(label,value);
  $('connect').disabled=false;
  show('链上批准仍有效；请逐项核对并连接本人钱包。');
}
async function connect() {
  if(!window.ethereum) throw new Error('此页面未检测到 MetaMask');
  const chain=await window.ethereum.request({method:'eth_chainId'});
  const accounts=await window.ethereum.request({method:'eth_requestAccounts'});
  if(chain.toLowerCase()!=='0x539' || preparation.chainId!==1337) throw new Error('必须使用本地 Ganache Chain ID 1337');
  if(!accounts.length || accounts[0].toLowerCase()!==preparation.humanApprover.toLowerCase())
    throw new Error('当前钱包不是合约指定的人工审批人');
  connected=accounts[0];$('revoke').disabled=false;
  show(`MetaMask Chain ID 1337、账户 ${connected} 已核对；请亲自确认撤销交易。`);
}
async function revoke() {
  $('revoke').disabled=true;
  try {
    if(!connected) throw new Error('钱包未连接');
    const live=await api(`/v1/approvals/revoke/prepare/${preparation.digest}`);
    if(JSON.stringify(live)!==JSON.stringify(preparation)) throw new Error('链上批准状态发生变化，请刷新');
    const chain=await window.ethereum.request({method:'eth_chainId'});
    const accounts=await window.ethereum.request({method:'eth_accounts'});
    if(chain.toLowerCase()!=='0x539' || accounts[0]?.toLowerCase()!==connected.toLowerCase())
      throw new Error('钱包网络或账户发生变化');
    show('请在 MetaMask 中核对 Controller 地址及撤销交易，并由你本人确认。');
    const hash=await window.ethereum.request({method:'eth_sendTransaction',params:[{
      from:connected,to:preparation.controller,data:preparation.callData,value:'0x0'}]});
    show(`本地链交易已提交：${hash}。正在核对链上回执与审批人身份…`);
    for(let attempt=0;attempt<20;attempt++) {
      try {
        const result=await api('/v1/approvals/revoke/confirm','POST',
          {digest:preparation.digest,transactionHash:hash});
        show(`链上撤销经回执核验：${result.status}。交易 ${hash}`);return;
      } catch(error) {
        if(error.message!=='ONCHAIN_REVOKE_NOT_CONFIRMED') throw error;
        await new Promise(resolve=>setTimeout(resolve,1000));
      }
    }
    throw new Error(`交易已提交但尚未核对回执；请保留交易哈希 ${hash}`);
  } catch(error) { show(`撤销未完成：${error.message}`);$('revoke').disabled=false; }
}
$('connect').addEventListener('click',()=>connect().catch(error=>show(error.message)));
$('revoke').addEventListener('click',revoke);
load().catch(error=>show(`无法撤销：${error.message}`));
