// Pure bounds and fixed diagnostic vocabulary. Never log a thrown value, a panel payload or typed input.
import limits from './limits.json' with {type:'json'};
const prep=Object.keys(limits.stages);
const stages=[...prep,'H2','AGENT','START'];
const reasons=['STAGE_TIMEOUT','PREP_TIMEOUT','AGENT_TIMEOUT','REVIEW_EXPIRED','VALUATION_LIMIT',
  'ANCHOR_LIMIT','CLOCK_ANOMALY','USER_CANCEL','WINDOW_CLOSED','PANEL_EXIT','OPERATOR_EXIT',
  'PROCESS_EXIT','SESSION_LOST','PANEL_PROTOCOL','PANEL_ERROR','VALIDATION_FAILED','INTERNAL_ERROR'];
const sources=['SUPERVISOR','OPERATOR','PANEL','ADAPTER','CHANNEL'];
export const prepMs=limits.preparation*1000, agentMs=limits.agent*1000;
function positive(n){
  if(!Number.isSafeInteger(n)||n<=0)throw new Error('TIME_BOUND');
  return n;
}
export function windowFor(stage,now,total,view){
  positive(now);positive(total);
  let bounds;
  if(stage==='H2'){
    bounds=[['REVIEW_EXPIRED',positive(view.packet.intent.expiry*1000)],
      ['VALUATION_LIMIT',positive(view.snapshot.documents.valuation.validUntil*1000)],['AGENT_TIMEOUT',total]];
  }else{
    if(!prep.includes(stage))throw new Error('STAGE');
    bounds=[['PREP_TIMEOUT',total],['STAGE_TIMEOUT',positive(now+limits.stages[stage]*1000)]];
    if(stage==='H0b-2'||stage==='H1'){
      bounds.push(['ANCHOR_LIMIT',positive((view.anchor.timestamp+900)*1000)],
        ['VALUATION_LIMIT',positive((view.docs.valuation.validUntil-900)*1000)]);
    }
  }
  const [limit,expires]=bounds.reduce((x,y)=>x[1]<=y[1]?x:y);
  return {expires,total,limit};
}
export function statusAt(window,wall,start,elapsed){
  if(!Number.isFinite(elapsed)||elapsed<0||Math.abs((wall-start)-elapsed)>=2000)return 'CLOCK_ANOMALY';
  if(wall>=window.expires || elapsed>=window.expires-start)return window.limit;
  return null;
}
export function diagnostic(stage,reason,source,index){
  return {stage:stages.includes(stage)?stage:'START',
    reason:reasons.includes(reason)?reason:'INTERNAL_ERROR',
    source:sources.includes(source)?source:'SUPERVISOR',
    index:Number.isInteger(index)&&index>=0&&index<=6?index:0};
}
export function panelResult(stage,code,text,expired){
  if(expired)return expired;
  if(code!==0)return 'PANEL_EXIT';
  if(text===(stage==='H2'?'FINAL_CONFIRMED\n':'CONFIRMED\n'))return null;
  const allowed=['USER_CANCEL','WINDOW_CLOSED','CLOCK_ANOMALY','PROCESS_EXIT','PANEL_ERROR'];
  return allowed.find(x=>text===x+'\n')??(text==='TIMEOUT\n'?'TIMEOUT':'PANEL_PROTOCOL');
}
export function faultFor(err){
  switch(err?.message){
    case 'TIMEOUT': case 'CLOCK_OR_SESSION_LIMIT': return 'AGENT_TIMEOUT';
    case 'REVIEW_EXPIRED': case 'TOO_LATE': return 'REVIEW_EXPIRED';
    case 'STALE_SETUP': case 'STALE_OR_WRONG_HEAD': return 'VALIDATION_FAILED';
    case 'SESSION_LOST': case 'INTERRUPTED': return 'SESSION_LOST';
    default:return 'VALIDATION_FAILED';
  }
}
