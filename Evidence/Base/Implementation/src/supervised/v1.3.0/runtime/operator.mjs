// Exclusive owner of the temporary reviewer key. This process never handles transaction signing.
import {spawn} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {Wallet,hexlify,randomBytes} from 'ethers';
import {check,exact,fingerprint,hex32} from '../adapter/controls.mjs';
import {disclosure} from '../adapter/scope.mjs';
import {pinnedInputs} from '../adapter/adapter.mjs';
import {now,approveView,verifyPanel,nextStage,permit} from './rules.mjs';
import {diagnostic, statusAt, faultFor, windowFor} from './timing.mjs';
import {linkPanel} from './panel-link.mjs';
import {cleanEnv} from './private.mjs';

if(!process.send || process.argv.length!==2)process.exit(2);
const {input,mandate}=pinnedInputs();
let busy=false,index=0,wallet,pins,gui,sessionTag,scopeHash;
function stop(){gui?.close();wallet=null;process.exit(2);}
process.once('disconnect',stop);
process.once('SIGTERM',stop);
process.on('uncaughtException',stop);
process.on('unhandledRejection',stop);

function sendPrivate(frame){
  if(!process.connected)return stop();
  process.send(frame,err=>{if(err)stop();});
}
function show(stage,display,window,clock) {
  check(process.connected,'CLOSED');
  if(!gui){
    check(stage==='D','NO_RESUME');
    const p=spawn('/Library/Frameworks/Python.framework/Versions/3.13/bin/python3',
      ['-I','-B',fileURLToPath(new URL('panel.py',import.meta.url))],
      {env:cleanEnv(),stdio:['pipe','pipe','ignore']});
    gui=linkPanel(p,
      (stage,event)=>sendPrivate({progress:{stage,event}}),
      (stage,why)=>{
        wallet=null;
        const {reason}=diagnostic(stage,why,'PANEL',index);
        sendPrivate({interrupted:{stage,reason}});
      });
  }
  return gui.show(stage,display,window,clock);
}
async function handle({stage,view,window}) {
  nextStage(index,stage);
  const started=Date.now(),tick=performance.now();
  const clock=()=>statusAt(window,Date.now(),started,performance.now()-tick);
  const deadlineMs=window.expires;
  {const reason=clock();if(reason)return {stage,failed:reason};}
  const cap=windowFor(stage,started,window.total,view);
  check(Number.isSafeInteger(deadlineMs) && deadlineMs>started && deadlineMs<=cap.expires &&
    window.total<=started+900000,'DEADLINE');
  const grant=permit(stage,view);
  let next,display,extra={};
  if(stage==='D'){
    exact(view,['sessionTag','scope','scopeHash']);
    sessionTag=view.sessionTag;
    scopeHash=fingerprint(disclosure(mandate));
    check(hex32(sessionTag) && view.scopeHash===scopeHash && fingerprint(view.scope)===scopeHash,'SCOPE');
    display={notice:'确认已另行批准接收方及整个会话上下文风险。若要求仅合成上下文或逐域许可，请取消。',...view};
  } else if(stage==='H0a'){
    check(view.sessionTag===sessionTag && view.scopeHash===scopeHash,'SCOPE');
    display={notice:'尚无签名或交易。独立审批身份只驻留本进程。',...view};
  } else if(stage==='H2'){
    const review=verifyPanel(view,pins,wallet.address,now());
    check(deadlineMs<=review.message.expiry*1000,'EXPIRY');
    display={notice:'仅签 HKRMBHumanReview 的 ReviewDecision。提案摘要仅供核对。签后链上仍为 Pending，不支付、不解锁。费用 0。',sessionTag,
      fields:Object.fromEntries(view.fields),signedObject:review};
  } else {
    next=approveView(stage,view,pins,wallet.address,input,now());
    display={notice:'仅本地链 1337。逐笔核对签名人、To、调用、费用和输入摘要。无委托或额外授权。',sessionTag,
      approvalAccount:wallet.address,planDigest:grant,...view};
  }
  const issue=await show(stage,display,window,clock);
  const failure=clock()||issue;
  if(failure)return {stage,failed:failure};
  check(process.connected,'SESSION_LOST');
  if(stage==='H0a'){
    wallet=new Wallet(hexlify(randomBytes(32)));
    extra={address:wallet.address};
  } else if(stage==='H2'){
    const {domain,types,message}=verifyPanel(view,pins,wallet.address,now());
    const once=wallet;
    wallet=null;
    {const reason=clock();if(reason)return {stage,failed:reason};}
    check(process.connected && Date.now()<deadlineMs,'REVIEW_EXPIRED');
    const signature=await once.signTypedData(domain,types,message);
    {const reason=clock();if(reason)return {stage,failed:reason};}
    check(Date.now()<deadlineMs,'REVIEW_EXPIRED');
    extra={envelope:{runId:view.runId,challenge:view.challenge,reviewDigest:view.reviewDigest,signature}};
  } else if(next){
    pins=approveView(stage,view,pins,wallet.address,input,now());
  }
  {const reason=clock();if(reason)return {stage,failed:reason};}
  index++;
  return {stage,grant,...extra};
}
process.on('message',async msg=>{
  if(busy)stop();
  if(Object.hasOwn(msg,'agentTime')){
    exact(msg,['agentTime']);
    exact(msg.agentTime,['expires','total']);
    check(index===5&&!!gui,'AGENT_STAGE');
    gui.agentTime(msg.agentTime.expires,msg.agentTime.total);
    return;
  }
  exact(msg,['stage','view','window']);
  busy=true;
  let reply;
  try {reply=await handle(msg);}
  catch(error){reply={stage:msg.stage,failed:faultFor(error)};}
  if('failed' in reply){
    const safe=diagnostic(msg.stage,reply.failed,'OPERATOR',index);
    wallet=null;
    process.send({stage:safe.stage,failed:safe.reason},err=>{if(err)stop();});
    return; // Never accept a second attempt after an interruption.
  }
  busy=false;
  process.send(reply,err=>{if(err)stop();});
});
