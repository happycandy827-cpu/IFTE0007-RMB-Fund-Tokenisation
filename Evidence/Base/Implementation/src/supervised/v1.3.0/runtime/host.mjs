// Private worker. stdout, stderr and stdin are detached. No raw evidence on the model pipe.
import {randomUUID} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {mkdtempSync,readFileSync,writeFileSync} from 'node:fs';
import {bindIsolatedReview,pinnedInputs} from '../adapter/adapter.mjs';
import {check,exact,fingerprint,Stop,sha,hex32} from '../adapter/controls.mjs';
import {exclusiveJournal,checkJournal} from '../adapter/journal.mjs';
import {kind,disclosure} from '../adapter/scope.mjs';
import {nextStage,permit} from './rules.mjs';
import {prepMs,agentMs,statusAt,windowFor,diagnostic,faultFor} from './timing.mjs';
import {stopEvent} from './notices.mjs';
import {privateChild} from './private.mjs';

if(!process.send || process.argv.length!==2)process.exit(2);
process.umask(0o077);
const sessionId=randomUUID(),sessionTag=fingerprint({session:sessionId});
const {input,mandate}=pinnedInputs(),scope=disclosure(mandate),scopeHash=fingerprint(scope);
const release=sha(readFileSync(new URL('../SHA256SUMS.txt',import.meta.url)));
const started=Date.now(),tick=performance.now();
let seq=0,index=0,prior='GENESIS',log,dir,human,closeChain,review,waiting,request,dying=false;
let deadlineMs=started+prepMs;
let total={expires:deadlineMs,limit:'PREP_TIMEOUT'};
let active,stageName='D',failure;
const timingFault=()=>statusAt(active||total,Date.now(),started,performance.now()-tick);
function remember(reason,source='SUPERVISOR'){
  if(!failure)failure=diagnostic(stageName,reason,source,index);
  return failure;
}
const alive=()=>process.connected && !dying && human?.connected;
function guard(){
  const reason=timingFault()||(!alive()?'PROCESS_EXIT':null);
  if(reason)remember(reason);
  if(failure)throw new Stop(failure.reason);
}
function audit(kind,details){
  const row={seq:++seq,utc:new Date().toISOString(),sessionTag,release,kind,details,previous:prior};
  prior=fingerprint(row);
  log.record({...row,hash:prior});
}
function cleanup(){
  dying=true;
  human?.kill();
  log?.close();
  clearInterval(monitor);
}
function notify(stage,event){
  if(process.connected)process.send({progress:{stage,event}});
}
let recorded=false;
function recordStop(){
  if(recorded)return;
  if(log)audit('INTERRUPTED',failure);
  else {
    // A D interruption has no consent. Keep only an enumerated local cause and time.
    const local=mkdtempSync(fileURLToPath(new URL('../../.private-stop-',import.meta.url)));
    writeFileSync(local+'/interrupted.json',JSON.stringify({utc:new Date().toISOString(),...failure})+'\n',
      {flag:'wx',mode:0o600});
  }
  recorded=true;
  notify(failure.stage,stopEvent(failure.reason));
}
function fatal(reason='INTERNAL_ERROR',source='SUPERVISOR'){
  if(dying)return;
  const time=timingFault();
  remember(time||reason,time?'SUPERVISOR':source);
  try{recordStop();}catch{}
  try{review?.cancel();}catch{}
  cleanup();
  // Flush the terminal-only status before the worker exits.
  if(process.connected){
    setTimeout(()=>process.exit(2),300);
    process.send({phase:'STOPPED'},()=>process.exit(2));
  }else process.exit(2);
}
const monitor=setInterval(()=>{
  const reason=timingFault();
  if(reason)fatal(reason);
},100);
for(const event of ['disconnect','SIGTERM','SIGHUP','SIGINT'])
  process.once(event,()=>fatal('PROCESS_EXIT','CHANNEL'));
for(const event of ['uncaughtException','unhandledRejection'])
  process.once(event,()=>fatal('INTERNAL_ERROR'));

async function ask(stage,view,signal){
  stageName=stage;
  guard();
  nextStage(index,stage);
  check(!waiting && !signal?.aborted,'HUMAN_BUSY');
  const window=windowFor(stage,Date.now(),deadlineMs,view);
  active=window;
  guard();
  const {expires,limit}=window;
  const grant=permit(stage,view);
  if(log)audit('PANEL_REQUESTED',{stage,grant,expires,limit,total:window.total});
  const onCancel=()=>{
    remember(timingFault()||'SESSION_LOST','ADAPTER');
    human.kill();
  };
  signal?.addEventListener('abort',onCancel,{once:true});
  try{
    const reply=await new Promise((resolve,reject)=>{
      waiting={resolve,reject,stage,grant,window,shown:false,final:false};
      human.send({stage,view,window},err=>{if(err)fatal('OPERATOR_EXIT','OPERATOR');});
    });
    guard();
    if('failed' in reply){
      exact(reply,['stage','failed']);
      check(stage===reply.stage,'CONSENT_LINK');
      const fromPanel=['USER_CANCEL','WINDOW_CLOSED','PANEL_EXIT','PANEL_ERROR','PANEL_PROTOCOL'].includes(reply.failed);
      remember(reply.failed,fromPanel?'PANEL':'OPERATOR');
      throw new Stop(failure.reason);
    }
    exact(reply,['stage','grant',...(stage==='H0a'?['address']:stage==='H2'?['envelope']:[])]);
    check(reply.stage===stage && reply.grant===grant && Date.now()<expires && !signal?.aborted,'CONSENT_LINK');
    if(log)audit('PANEL_ACCEPTED',{stage,grant});
    index++;
    notify(stage,'ACCEPTED');
    return reply;
  } finally {
    active=null;
    waiting=null;
    signal?.removeEventListener('abort',onCancel);
  }
}
async function main(threadTag){
  human=privateChild('operator.mjs');
  human.on('message',reply=>{
    if(dying)return;
    if(Object.hasOwn(reply,'interrupted')){
      exact(reply,['interrupted']);
      exact(reply.interrupted,['stage','reason']);
      stageName=reply.interrupted.stage;
      return fatal(reply.interrupted.reason,'PANEL');
    }
    if(!waiting)return fatal('PANEL_PROTOCOL');
    if(Object.hasOwn(reply,'progress')){
      exact(reply,['progress']);
      exact(reply.progress,['stage','event']);
      const {stage,event}=reply.progress;
      const {grant,window}=waiting;
      guard();
      check(stage===waiting.stage,'PANEL_ORDER');
      if(event==='OPEN'&&!waiting.shown){
        waiting.shown=true;
        if(log)audit('PANEL_OPEN',{stage,grant,expires:window.expires,limit:window.limit,total:window.total});
      }else if(event==='FINAL_PAGE'&&stage==='H2'&&waiting.shown&&!waiting.final){
        waiting.final=true;
        if(log)audit('PANEL_FINAL',{stage,expires:window.expires});
      }else return fatal('PANEL_PROTOCOL');
      notify(stage,event);
      return;
    }
    if(!Object.hasOwn(reply,'failed') && (!waiting.shown || (waiting.stage==='H2'&&!waiting.final)))
      return fatal('PANEL_PROTOCOL');
    const {resolve}=waiting;
    waiting=null;resolve(reply);
  });
  human.once('exit',()=>{if(!dying)fatal('OPERATOR_EXIT','OPERATOR');});
  human.once('error',()=>fatal('OPERATOR_EXIT','OPERATOR'));
  const d=await ask('D',{sessionTag,scope,scopeHash});
  const consent={approved:true,sessionTag,scopeHash};
  dir=mkdtempSync(fileURLToPath(new URL('../../.private-agent-',import.meta.url)));
  log=exclusiveJournal(dir+'/supervisor.jsonl');
  audit('CONSENT',{consent,grant:d.grant,threadTag,scope});
  const h=await ask('H0a',{sessionTag,threadTag,scopeHash,release,
    artifacts:Object.fromEntries(Object.keys(input).map(k=>[k,sha(readFileSync(new URL('../../../artifacts/'+k+'.json',import.meta.url)))])),engine:'Ganache 7.9.2, 1337, isolated provider, no endpoint or fork',
    keys:'Four locked local senders. One separate human process. No Gate key or issuance service.',
    limit:'No transactions until H0b. No human signature until H2. No external RPC. Sepolia HOLD.'});
  audit('ACCOUNT',{humanApprover:h.address});
  const {initialise}=await import('./sender.mjs');
  const host=await initialise(h.address,input,ask,audit,guard,close=>{closeChain=close;});
  const journal=dir+'/agent.jsonl',gate=dir+'/gate-issuances.jsonl';
  writeFileSync(gate,'',{mode:0o600,flag:'wx'});
  function readIssuances(){
    guard();
    check(readFileSync(gate).length===0,'ISSUANCE_PRESENT');
    audit('GATE_INVENTORY',{bytes:0,enabled:false});
    return [];
  }
  const channel={kind,sessionId,get alive(){return alive();},
    nextTool(message,signal){
      stageName='AGENT';
      if(message.name==='candidate_proposal'){
        const expiry=message.result.expiryUTC*1000;
        check(Number.isSafeInteger(expiry) && expiry>0,'EXPIRY');
        if(expiry<=total.expires)total={expires:expiry,limit:'REVIEW_EXPIRED'};
        guard();
        human.send({agentTime:{expires:total.expires,total:deadlineMs}});
      }
      guard();
      check(!request && !signal.aborted,'MODEL_BUSY');
      return new Promise((resolve,reject)=>{
        const abort=()=>{request=null;reject(new Stop('SESSION_LOST'));};
        signal.addEventListener('abort',abort,{once:true});
        request=call=>{signal.removeEventListener('abort',abort);request=null;resolve(call);};
        process.send({message});
      });
    }};
  async function showPrivatePanel(panel,actions,signal){
    guard();
    process.send({phase:'WAITING'});
    try {
      const {envelope}=await ask('H2',panel,signal);
      check(actions.deliver(envelope),'LATE');
      stageName='AGENT';
    } catch(error) {
      remember(timingFault()||faultFor(error),'ADAPTER');
      actions.cancel();
    }
  }
  guard();
  stageName='AGENT';
  deadlineMs=Date.now()+agentMs;
  total={expires:deadlineMs,limit:'AGENT_TIMEOUT'};
  human.send({agentTime:{expires:deadlineMs,total:deadlineMs}});
  notify('AGENT','WAITING');
  review=bindIsolatedReview({...host,consent,channel,readIssuances,showPrivatePanel});
  const report=await review.run(journal);
  if(report.phase==='STOPPED'){
    remember(timingFault()||faultFor({message:report.reason}),'ADAPTER');
    recordStop();
  }
  const rows=readFileSync(journal,'utf8').trimEnd().split('\n').map(s=>JSON.parse(s));
  const checked=checkJournal(rows);
  check(checked.head===report.head && checked.result===report.phase,'ARCHIVE');
  if(report.phase==='CONFIRMED'){
    guard();
    check(index===6 && checked.returned===10 && !readIssuances().length,'INCOMPLETE');
    const candidate=rows.find(r=>r.kind==='CANDIDATE').details;
    const result=rows.find(r=>r.kind==='RESULT_EXPLANATION').details;
    const notes={runId:report.runId,sessionTag,head:report.head,digest:result.digest,
      businessReason:candidate.businessReason,resultExplanation:result.resultExplanation,
      semanticReview:'REQUIRED',continuityReview:'REQUIRED'};
    writeFileSync(dir+'/actual-notes.json',JSON.stringify(notes,null,2)+'\n',{flag:'wx',mode:0o600});
  }
  await closeChain();
  if(report.phase==='CONFIRMED')guard();
  audit('END',{report,checked,signingScope:'isolated only'});
  cleanup();
  process.send({phase:report.phase},err=>process.exit(err?2:0));
}
let launched=false;
process.on('message',msg=>{
  if(dying)return;
  if(!launched){
    exact(msg,['scopeHash','release','threadTag']);
    check(hex32(msg.threadTag) && scopeHash===msg.scopeHash && release===msg.release,'MANIFEST');
    launched=true;main(msg.threadTag).catch(err=>fatal(err instanceof Stop?faultFor(err):'INTERNAL_ERROR'));
  }else{
    if(!request)fatal();
    request(msg);
  }
});
