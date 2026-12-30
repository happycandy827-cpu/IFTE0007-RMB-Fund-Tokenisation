/* The user's wallet signs only after an explicit click. No Gate key is exposed here. */
'use strict';
let review, connected;
const $ = id => document.getElementById(id);
const rejectOnly = new URLSearchParams(location.search).get('mode') === 'reject';
const approveOnly = new URLSearchParams(location.search).get('mode') === 'approve';
const revokeOnly = new URLSearchParams(location.search).get('mode') === 'revoke';
let revokeDigest;
const approvalSession = new URLSearchParams((location.hash || '').slice(1)).get('approval');
const show = value => { $('status').textContent = value; };
const networkShow = value => { $('network-status').textContent = value; };
const LOCAL_RPC = 'http://127.0.0.1:8545';
const LOCAL_CHAIN = '0x539';
async function checkRpc() {
  const response = await fetch(LOCAL_RPC, {
    method:'POST', headers:{'Content-Type':'application/json'},
    body:JSON.stringify({jsonrpc:'2.0',id:1,method:'eth_chainId',params:[]}),
    cache:'no-store'
  });
  if (!response.ok) throw new Error(`本地 RPC HTTP ${response.status}`);
  const result = await response.json();
  if (result.result !== LOCAL_CHAIN) throw new Error(`RPC 链 ID 不符：${result.result || result.error?.message || '无返回值'}`);
  networkShow('Chrome 直接读取到本地 RPC Chain ID 1337；还需在 MetaMask 确认网络。');
  return result.result;
}
async function rpc(method, params) {
  const response=await fetch(LOCAL_RPC,{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({jsonrpc:'2.0',id:1,method,params}),cache:'no-store'});
  if(!response.ok) throw new Error(`本地 RPC HTTP ${response.status}`);
  const value=await response.json();
  if(value.error || value.result===undefined) throw new Error(value.error?.message || '本地 RPC 无结果');
  return value.result;
}
async function checkRevokeState() {
  if(await rpc('eth_chainId',[])!=='0x539') throw new Error('本地 RPC 网络不是 Chain ID 1337');
  const status=await json(`/v1/approvals/${revokeDigest}`);
  if(status.status!=='Approved') throw new Error(`审批状态已变化：${status.status}`);
  const id=review.intent.requestId;
  const result=await rpc('eth_call',[{to:review.intent.target,
    data:'0xe1a0cc6f'+BigInt(id).toString(16).padStart(64,'0')},'latest']);
  if(!/^0x[0-9a-fA-F]{576}$/.test(result)) throw new Error('链上请求返回值无效');
  const words=result.slice(2).match(/.{64}/g);
  const chainStatus=BigInt('0x'+words[3]),nonce=BigInt('0x'+words[4]);
  const digest='0x'+words[5].toLowerCase();
  if(chainStatus!==1n || nonce!==1n || digest!==revokeDigest.toLowerCase() ||
     BigInt('0x'+words[6])!==100030n) throw new Error('链上批准摘要或状态已变化');
  return {chainStatus:Number(chainStatus),nonce:Number(nonce),digest};
}
async function addNetwork() {
  await checkRpc();
  if (!window.ethereum) throw new Error('此页面未检测到 MetaMask；请检查扩展对此网站的访问权限');
  networkShow('请亲自在 MetaMask 弹窗核对本地网络与 RPC，并确认添加或切换。');
  // Request the exact RPC even if a stale Chain ID 1337 entry already exists.
  // MetaMask decides whether to add/update it and the owner confirms the prompt.
  await window.ethereum.request({method:'wallet_addEthereumChain',params:[{
    chainId:LOCAL_CHAIN, chainName:'HKRMB V2 Ganache (local academic test)',
    nativeCurrency:{name:'Test Ether',symbol:'ETH',decimals:18}, rpcUrls:[LOCAL_RPC]
  }]});
  await window.ethereum.request({method:'wallet_switchEthereumChain',params:[{chainId:LOCAL_CHAIN}]});
  const chain = await window.ethereum.request({method:'eth_chainId'});
  if (chain.toLowerCase() !== LOCAL_CHAIN) throw new Error(`MetaMask 当前 Chain ID 不是 1337：${chain}`);
  networkShow('MetaMask 已返回 Chain ID 1337。请核对扩展显示的当前网络后再连接审批钱包。');
}
async function json(url, method='GET', body) {
  const headers=body?{'Content-Type':'application/json'}:{};
  if (approvalSession && method==='POST' && ['/v1/approvals/prepare','/v1/approvals/submit'].includes(url))
    headers['X-Request5-Approval-Session']=approvalSession;
  const response=await fetch(url,{method,headers,body:body?JSON.stringify(body):undefined,cache:'no-store'});
  const data=await response.json();
  if(!response.ok) throw new Error(data.code || `HTTP ${response.status}`);
  return data;
}
function add(label, value) {
  const dt=document.createElement('dt'), dd=document.createElement('dd');
  dt.textContent=label; dd.textContent=String(value); $('details').append(dt,dd);
}
function units(value,scale) {
  const amount=BigInt(value), divisor=10n**BigInt(scale);
  return `${amount/divisor}.${(amount%divisor).toString().padStart(scale,'0')}`;
}
function exactReview(data) {
  const i=data.intent;
  add('环境 / 区块',`${data.environment} / ${data.blockNumber} (${data.blockHash})`);
  if (i.requestId===5 && i.valuationVersion===3) {
    if (data.candidateSource==='DETERMINISTIC_REVIEW') {
      add('候选来源','程序重新核验，未重跑 Agent');
      add('复核观察 UTC',new Date(data.observedEpoch*1000).toISOString());
      add('复核记录 SHA-256',data.observationSHA256);
      add('原 Agent Run ID',data.originalRunId);
    }
    add('页面重算摘要',ethers.TypedDataEncoder.hash(data.typedData.domain,
      {SettlementIntent:data.typedData.types.SettlementIntent},data.typedData.message));
    add('EIP-712 域名 / 版本',data.typedData.domain.name+' / '+data.typedData.domain.version);
    add('Action bytes32',i.action);
    add('估值截止 UTC',new Date(data.validUntil*1000).toISOString());
    add('份额单位 / 现金分',i.shares+' / '+i.cashCents);
  }
  add('操作类型','SETTLE_REDEMPTION_V2'); add('Request ID',i.requestId);
  add('投资者',i.holder); add('收款人',i.recipient);
  add('基金份额',units(i.shares,6)); add('NAV',units(data.navE8,8));
  add('应付模拟人民币',`RMB ${units(i.cashCents,2)}`);
  add('估值版本',i.valuationVersion); add('原始证据 SHA-256',i.evidenceHash);
  add('授权到期 UTC',new Date(i.expiry*1000).toISOString());
  add('Chain ID / Controller',`${i.chainId} / ${i.target}`);
  add('基金份额合约 / 模拟现金合约',`${i.shareToken} / ${i.cashToken}`);
  add('Nonce / Config Version',`${i.nonce} / ${i.configVersion}`);
  add('精确意图摘要',data.digest); add('即时现金条件',data.liquidity);
  add('人工审批角色',data.humanRole);
}
async function connect() {
  if(!window.ethereum) throw new Error('请先在此浏览器启用 MetaMask');
  const accounts=await window.ethereum.request({method:'eth_requestAccounts'});
  const chain=await window.ethereum.request({method:'eth_chainId'});
  if(chain.toLowerCase()!=='0x539') throw new Error('请切换到独立 Ganache 本地链 Chain ID 1337');
  if(!accounts.length || accounts[0].toLowerCase()!==review.humanRole.toLowerCase())
    throw new Error('当前钱包不是该合约指定的人工审批地址');
  connected=accounts[0]; $('approve').disabled=rejectOnly||revokeOnly; $('reject').disabled=approveOnly;
  networkShow(`MetaMask 实际返回 Chain ID ${parseInt(chain,16)} (${chain})；完整账户地址 ${connected}；与 Controller 人工审批角色一致。`);
  show(revokeOnly?'地址和网络已核验；请核对链上批准后亲自确认撤销交易。':rejectOnly?'地址和网络已核验；此页面只签署业务拒绝，请先审阅交易。':'地址和网络已核验；请先逐项审阅交易，再选择批准或拒绝。');
}
async function revoke() {
  $('reject').disabled=true;
  try {
    if(!revokeOnly || !connected) throw new Error('撤销钱包未连接');
    await checkRevokeState();
    const chain=await window.ethereum.request({method:'eth_chainId'});
    const accounts=await window.ethereum.request({method:'eth_accounts'});
    if(chain.toLowerCase()!=='0x539' || accounts[0]?.toLowerCase()!==connected.toLowerCase())
      throw new Error('MetaMask 网络或账户已变化');
    if(!window.confirm('即将由你本人提交本地链 revoke(4) 交易。目标为 Controller；这笔交易不执行赎回、不支付模拟现金。继续吗？'))
      throw new Error('本人取消撤销交易');
    const data='0x20c5429b'+BigInt(review.intent.requestId).toString(16).padStart(64,'0');
    show('请在 MetaMask 核对 Controller 地址、网络 Chain ID 1337 和本地测试 Gas，再亲自确认 revoke(4)。');
    const hash=await window.ethereum.request({method:'eth_sendTransaction',params:[{
      from:connected,to:review.intent.target,data,value:'0x0'}]});
    show(`撤销交易已提交：${hash}；正在核对回执及人工审批角色。`);
    for(let attempt=0;attempt<20;attempt++) {
      try {
        const result=await json('/v1/approvals/revoke/confirm','POST',{digest:revokeDigest,transactionHash:hash});
        if(result.status!=='Revoked') throw new Error('后端撤销状态异常');
        show(`已核验链上人工撤销：Revoked。交易哈希 ${hash}`);return;
      } catch(error) {
        if(error.message!=='ONCHAIN_REVOKE_NOT_CONFIRMED') throw error;
        await new Promise(resolve=>setTimeout(resolve,1000));
      }
    }
    throw new Error(`交易已提交但回执尚未核对；请保留哈希 ${hash}`);
  } catch(error) {show(`撤销未完成：${error.message}`);$('reject').disabled=false;}
}
function checkFive(data) {
  const i=data.intent,t=data.typedData,d=t.domain;
  const second=data.candidateSource==='DETERMINISTIC_REVIEW';
  if(second && (data.observationSHA256!=='c6efe4e2e34979f2faff87528d202aab3c9dffe48b0f4e0a15452c6e701749e1' ||
     data.observedEpoch!==1797624332 || Date.now()<data.observedEpoch*1000 ||
     data.originalRunId!=='44b0e99539b944f1a56bbb0ff8dd8c95'))
    throw new Error('复核记录不匹配');
  const expectedExpiry=second ? 1797627932 : 1797624330;
  const local=ethers.TypedDataEncoder.hash(d,{SettlementIntent:t.types.SettlementIntent},t.message);
  if (local!==data.digest || i.requestId!==5 || i.chainId!==1337 || i.valuationVersion!==3 ||
      data.blockNumber!==48 || data.blockHash!=='0xf7f1039491301a3bafdd270c9e30e3b3551534aa4326a4f75123a95fa1c5439e' ||
      data.digest!==(second?'0x167783545a7a9a23e0a1e053afe512df1482678ef4994a822184243c7691d0ce':'0x89df02b2aead83d7efcca504bc05be971470b47594363a88ea30e2ef4847fe34') ||
      t.primaryType!=='SettlementIntent' || d.name!=='HKRMBRedemptionController' || d.version!=='1' ||
      d.chainId!==i.chainId || d.verifyingContract!==i.target || JSON.stringify(t.message)!==JSON.stringify(i) ||
      i.expiry!==expectedExpiry || data.validUntil!==1797638400 || Date.now()>=1000*i.expiry)
    throw new Error('Request 5 意图不匹配或已到期。停止审批。');
}
async function prepare() {
  if(review.intent.requestId===5 && review.intent.valuationVersion===3) {
    const p=await json('/v1/approvals/prepare','POST',{requestId:5,digest:review.digest});
    if(p.status!=='Pending'||p.digest!==review.digest||p.executionAuthorized!==false)
      throw new Error('准备记录不匹配，停止审批');
    return;
  }
  try { await json('/v1/approvals/prepare','POST',{requestId:review.intent.requestId}); }
  catch(error) { if(error.message!=='REQUEST_NONCE_ALREADY_PREPARED') throw error; }
}
async function decide(action) {
  $('approve').disabled=true; $('reject').disabled=true;
  try {
    if(rejectOnly && action!=='REJECT') throw new Error('此页面仅允许业务拒绝');
    if(approveOnly && action!=='APPROVE') throw new Error('此页面仅允许业务批准');
    if(!connected) throw new Error('钱包未连接');
    const live=await json(`/v1/proposals/redemption/${review.intent.requestId}`);
    if(live.digest!==review.digest || live.humanRole.toLowerCase()!==connected.toLowerCase() ||
       JSON.stringify(live.intent)!==JSON.stringify(review.intent)) throw new Error('交易状态或意图已变化，请刷新页面');
    if(review.intent.requestId===5 && review.intent.valuationVersion===3) {
      checkFive(live);
      if(action!=='APPROVE'||!approveOnly||review.reviewOnly!==false||live.reviewOnly!==false||
         JSON.stringify(live.typedData)!==JSON.stringify(review.typedData))
        throw new Error('此轮仅限审阅');
    }
    await prepare();
    let data=review.typedData, endpoint='/v1/approvals/submit', fields={digest:review.digest};
    if(action==='REJECT') {
      const prepared=await json('/v1/approvals/rejection/prepare','POST',{digest:review.digest});
      data=prepared.typedData; endpoint='/v1/approvals/reject'; fields.expiry=data.message.expiry;
      if(data.primaryType!=='ReviewDecision' || data.message.intentDigest!==review.digest ||
         data.message.action===review.intent.action) throw new Error('拒绝消息类型或 Action 不正确，已停止签名');
      if(!window.confirm('即将签署 Request '+review.intent.requestId+' 的业务拒绝。MetaMask 的主要类型必须是 ReviewDecision；若显示 SettlementIntent，请取消弹窗。继续吗？'))
        throw new Error('本人取消拒绝签名');
    } else {
      if(data.primaryType!=='SettlementIntent') throw new Error('批准消息类型不正确，已停止签名');
      if(!window.confirm('即将签署 Request '+review.intent.requestId+' 的精确赎回批准。准备记录仍是 Pending。请核对 SettlementIntent 并在钱包确认前保存截图。继续吗？'))
        throw new Error('本人取消批准签名');
    }
    show(action==='REJECT'?'请在 MetaMask 核对主要类型 ReviewDecision 后，亲自签署拒绝消息。若显示 SettlementIntent，请取消。':'请在钱包中核对并签署批准消息。');
    if(review.intent.requestId===5 && review.intent.valuationVersion===3) {
      const wallet=window.ethereum;
      const chain=await wallet.request({method:'eth_chainId'});
      const accounts=await wallet.request({method:'eth_accounts'});
      const head=await wallet.request({method:'eth_getBlockByNumber',params:['latest',false]});
      if(chain!=='0x539'||accounts[0]?.toLowerCase()!==review.humanRole.toLowerCase()||
         head?.hash!==review.blockHash) throw new Error('钱包账户或链头已变化');
      checkFive(review);
    }
    fields.humanSignature=await window.ethereum.request({method:'eth_signTypedData_v4',params:[connected,JSON.stringify(data)]});
    if(review.intent.requestId===5 && review.intent.valuationVersion===3) checkFive(review);
    const result=await json(endpoint,'POST',fields);
    show(`Backend 已核验本人签名：${result.status}；Gate 仍独立检查，签名不会自动执行赎回。`);
  } catch(error) { if(review.intent.requestId===5 && review.intent.valuationVersion===3){show('审批未完成，请核对状态，勿重复签名。'+error.message);return;} show(`操作未完成：${error.message}`); $('approve').disabled=rejectOnly; $('reject').disabled=approveOnly; }
}
async function init() {
  try {
    if(Number(rejectOnly)+Number(approveOnly)+Number(revokeOnly)>1) throw new Error('页面模式冲突');
    if(rejectOnly) {
      $('approve').hidden=true;
      $('reject').textContent='仅签署业务拒绝（ReviewDecision）';
      document.querySelector('h1').textContent='模拟基金赎回：仅业务拒绝';
    }
    if(approveOnly) {
      $('reject').hidden=true;
      $('approve').textContent='仅签署业务批准（SettlementIntent）';
      document.querySelector('h1').textContent='模拟基金赎回：仅业务批准';
    }
    if(revokeOnly) {
      const digest=new URLSearchParams(location.search).get('digest');
      if(!/^0x[0-9a-fA-F]{64}$/.test(digest||'')) throw new Error('撤销页面缺少有效批准摘要');
      revokeDigest=digest;
      $('approve').hidden=true;
      $('reject').textContent='由本人提交链上 revoke(4)';
      document.querySelector('h1').textContent='模拟基金：链上人工撤销';
      document.querySelector('main > p').textContent='仅限本机 Ganache 学术测试。此操作由你的 MetaMask 提交一笔链上撤销交易，消耗少量本地模拟 Gas，不执行赎回，也不支付模拟人民币。';
      document.querySelector('main > p:last-of-type').textContent='请核对 Controller 地址、Request 4 和当前批准摘要。交易必须由人工审批钱包亲自确认。';
    }
    const id=new URLSearchParams(location.search).get('requestId');
    if(!id || !/^[1-9]\d*$/.test(id)) throw new Error('URL 缺少有效 requestId');
    review=await json(`/v1/proposals/redemption/${id}`);
    if(revokeOnly) {
      if(review.intent.requestId!==4 || review.intent.chainId!==1337) throw new Error('撤销请求或网络不符');
      const state=await checkRevokeState();
      add('操作','revoke(4)，仅撤销当前链上批准，不执行赎回');
      add('原批准摘要',revokeDigest);
      add('请求 ID / 状态',`${review.intent.requestId} / Pending`);
      add('Chain ID / Controller',`${review.intent.chainId} / ${review.intent.target}`);
      add('人工审批钱包',review.humanRole);
      add('链上批准 nonce',state.nonce);
      add('赎回份额 / 批准金额','1,000 份 / 模拟 RMB 1,000.30');
      $('connect').disabled=false;
      show('已核对真实链上批准。请先审阅上方信息，再连接本人钱包。');
      return;
    }
    if(id==='5' && review.intent.valuationVersion===3) {
      checkFive(review);
      exactReview(review);
      $('reject').hidden=true;
      if(review.reviewOnly!==false || !approveOnly || (review.approvalSessionRequired && !approvalSession)) {
        $('connect').disabled=true; $('approve').disabled=true;
        show('HOLD · 只读核对。未创建审批记录，禁止签名和 Gate 签发。');
        return;
      }
    } else exactReview(review);
    if(review.liquidity!=='SUFFICIENT') throw new Error('模拟现金流动性不足，不能签署批准');
    $('connect').disabled=false; show(rejectOnly?'请核对交易与证据，连接钱包后仅可签署 ReviewDecision 拒绝。':'请先核对交易与证据，再连接审批钱包。');
  } catch(error) { show(`不可审批：${error.message}`); }
}
$('connect').addEventListener('click',()=>connect().catch(error=>show(error.message)));
$('check-rpc').addEventListener('click',()=>checkRpc().catch(error=>networkShow(`浏览器连接失败：${error.message}`)));
$('add-network').addEventListener('click',()=>addNetwork().catch(error=>networkShow(`未完成钱包网络连接：${error.message}`)));
$('approve').addEventListener('click',()=>decide('APPROVE'));
$('reject').addEventListener('click',()=>revokeOnly?revoke():decide('REJECT'));
init();
