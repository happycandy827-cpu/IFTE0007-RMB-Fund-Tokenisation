// Capability boundary. A trusted supervisor keeps the returned object private.
// Pass only nextTool()'s projected message to an isolated model, never JS objects with methods.
import { randomUUID } from 'node:crypto';
import { isDeepStrictEqual as equal } from 'node:util';
import definitions from './tools.json' with {type:'json'};
import {authenticate, candidate, check, exact, fingerprint, inspect, quote, refusalCheck, Stop, unchanged} from './controls.mjs';

const defs=structuredClone(definitions);
const ref='candidate-1';
const toolByName=new Map(defs.map(d=>[d.name,d]));
const usedChannels=new WeakSet();
export function validate(schema,x) {
  exact(x,schema.required);
  for(const [k,v] of Object.entries(x)) {
    const p=schema.properties[k];
    check(p.type==='integer'?Number.isSafeInteger(v)&&v>=0:typeof v===p.type,'TYPE');
    if(p.const!==undefined) check(v===p.const,'CONST');
    if(p.enum) check(p.enum.includes(v),'ENUM');
    if(p.type==='string' && !p.enum) {
      check(['businessReason','resultExplanation'].includes(k) && v.length>=p.minLength &&
        v.length<=p.maxLength && v.trim()===v && /^[A-Za-z0-9 .,()'%-]+$/.test(v) &&
        (v.match(/[A-Za-z]{2,}/g)||[]).length>=6 &&
        !/0x|[0-9]{13}|[a-z0-9]{24}|[a-z]\.[a-z]{2}|\b(?:password|mnemonic|secret|private key|bearer|https?|token key)\b/i.test(v),'BAD_NARRATIVE');
    }
  }
}
export function checkArgs(call) {
  exact(call,['name','arguments']);
  const d=toolByName.get(call.name);
  check(d,'UNKNOWN_TOOL');
  validate(d.inputSchema,call.arguments);
  return d;
}
// A call holds the same async stack. Abort closes the human channel; a late result is discarded.
export async function waitBounded(start,milliseconds,signal) {
  check(Number.isFinite(milliseconds) && milliseconds>0 && milliseconds<=900000,'WAIT_LIMIT');
  check(!signal.aborted,'INTERRUPTED');
  const guard=new AbortController();
  let timer,aborted;
  try {
    return await new Promise((resolve,reject)=>{
      aborted=()=>reject(new Stop('INTERRUPTED'));
      signal.addEventListener('abort',aborted,{once:true});
      timer=setTimeout(()=>reject(new Stop('TIMEOUT')),milliseconds);
      Promise.resolve(start(guard.signal)).then(resolve,reject);
    });
  } finally {
    clearTimeout(timer);
    signal.removeEventListener('abort',aborted);
    guard.abort();
  }
}
function redactedSnapshot(p) {
  const s=p.locked;
  return {chainId:1337,block:p.head.number,requested:s.shares,lockedBefore:p.before.locked,lockedNow:s.locked,
    recipient:'Investor A',nonce:s.nonce,navE8:s.navE8,cashBook:s.cashBook,balance:s.balance,supply:s.supply,
    net:s.net,version:s.version};
}
function redactedDocument(d) {
  const {document,simulation,block,pricingDateUTC,observedUTC,validUntil,version,principal,interest,receipt}=d;
  return {document,simulation,block,pricingDateUTC,observedUTC,validUntil,version,principal,interest,receipt};
}
export function supervisedSession({channel,reader,operator,readIssuances,record,mandate,connection=null,mode='PREP_ONLY'}) {
  check(mode==='PREP_ONLY'||mode==='ISOLATED_REVIEW','MODE');
  check(!usedChannels.has(channel),'NO_RESUME');
  usedChannels.add(channel);
  const runId=randomUUID(),pid=process.pid,session=channel.sessionId;
  check(typeof session==='string' && session.length>0 && typeof mandate==='string' && mandate.length>0,'NO_SESSION');
  const sessionTag=fingerprint({session}), started=Date.now(),startTick=performance.now();
  let phase='NEW',last='GENESIS',seq=0,p,packet,proof,after,decision,validated=false,calculated=false;
  const seen=new Set(),kill=new AbortController();
  const now=()=>Math.floor(Date.now()/1000);
  function audit(kind,details={}) {
    const tick=Math.floor(performance.now()-startTick);
    const row=structuredClone({seq:++seq,runId,sessionTag,pid,mode,phase,kind,utc:new Date().toISOString(),
      elapsedMs:tick,previous:last,details});
    const hash=fingerprint(row);
    check(record({...row,hash})===true,'JOURNAL_FAILURE');
    last=hash;
  }
  function assertSame() {
    check(channel.sessionId===session && channel.alive===true && process.pid===pid && !kill.signal.aborted,'SESSION_LOST');
    const tick=performance.now()-startTick;
    check(Math.abs(Date.now()-started-tick)<2000 && tick<900000,'CLOCK_OR_SESSION_LIMIT');
    if(packet) check(now()>=packet.observedAt && now()<packet.intent.expiry,'REVIEW_EXPIRED');
  }
  const budget=()=>Math.min(900000-(performance.now()-startTick),
    packet?packet.intent.expiry*1000-Date.now():900000);
  async function callTool(name,a) {
    if(name==='stop_escalate') {
      phase='ESCALATED';
      return {stopped:true,executionAuthorized:false};
    }
    const key=name==='read_evidence'?a.evidenceId:name;
    check(!seen.has(key),'DUPLICATE');
    seen.add(key);
    const s=p.locked;
    if(phase==='READ') {
      if(name==='read_snapshot') return redactedSnapshot(p);
      if(name==='read_evidence') return redactedDocument(p.documents[a.evidenceId==='valuation-A'?'valuation':'deposit']);
      check(['calculate_redemption','validation_status','candidate_proposal'].includes(name),'OUT_OF_ORDER');
      check(['read_snapshot','valuation-A','deposit-B'].every(k=>seen.has(k)),'READS_REQUIRED');
      if(name==='validation_status') {
        inspect(p,now());validated=true;
        return {reviewEligible:true,executionAuthorized:false};
      }
      if(name==='calculate_redemption') {
        check(a.shares===s.shares && a.navE8===s.navE8,'UNPINNED_QUOTE');
        calculated=true;
        return {cashCents:quote(a.shares,a.navE8)};
      }
      if(name==='candidate_proposal') {
        check(calculated && validated,'CHECKS_REQUIRED');
        check(a.recipient==='Investor A' && a.version===s.version && a.nonce===s.nonce &&
          a.treatment==='RECEIVABLE' && a.reason==='ACCRUED_ONLY_LOCK_RECONCILED' &&
          a.shares===s.shares && a.cashCents===quote(s.shares,s.navE8),'WRONG_PROPOSAL');
        packet=candidate(p,now());
        if(mode==='ISOLATED_REVIEW') await reader.verifyPacket(structuredClone(packet));
        assertSame();
        phase='WAIT_FOR_HUMAN_REVIEW';
        audit('CANDIDATE',{packet,businessReason:a.businessReason,executionAuthorized:false});
        return {reviewRef:ref,requestId:1,cashCents:a.cashCents,shares:a.shares,version:a.version,
          nonce:a.nonce,expiryUTC:packet.intent.expiry,executionAuthorized:false};
      }
    }
    if(phase==='WAIT_FOR_HUMAN_REVIEW' && name==='wait_for_review') {
      check(mode==='ISOLATED_REVIEW','PREP_LOCKED');
      const context={runId,challenge:randomUUID()};
      phase='WAITING';
      const before=await reader.capture(now());
      unchanged(p,before,now());
      check(equal(await readIssuances(),[]),'ISSUANCE_PRESENT');
      assertSame();
      audit('WAIT_OPEN',{digest:packet.digest,challengeHash:fingerprint(context)});
      // operator is an independent local port. It cannot be selected or called by the model.
      const reply=await waitBounded(signal=>operator.wait(structuredClone({packet,context,snapshot:p}),signal),budget(),kill.signal);
      assertSame();
      check(reply!==null,'USER_ABORTED');
      proof=authenticate(packet,reply,context,now());
      audit('REVIEW_VERIFIED',proof);
      phase='HUMAN_RESPONSE';
      return {reviewRef:ref,reviewReady:true};
    }
    if(phase==='HUMAN_RESPONSE' && name==='read_decision') {
      check(proof.digest===packet.digest && proof.recovered===p.instance.role.humanApprover,'BAD_LINK');
      decision=refusalCheck(proof.decision,await readIssuances());
      phase='CHECK_STATE';
      return {reviewRef:ref,...decision};
    }
    if(phase==='CHECK_STATE' && name==='read_after') {
      const post=await reader.capture(now());
      after=unchanged(p,post,now());
      audit('AFTER',{post});
      phase='CHECKED';
      return after;
    }
    if(phase==='CHECKED' && name==='conclude') {
      check(a.result==='REFUSAL_CONFIRMED' && a.holderEffect==='STILL_LOCKED' &&
        a.gateIssuances===decision.gateIssuances && a.cashDelta===after.cashDelta &&
        a.supplyDelta===after.supplyDelta && after.locked===s.shares && after.zeroDigest,'CLAIM_MISMATCH');
      unchanged(p,await reader.capture(now()),now());
      refusalCheck(proof.decision,await readIssuances());
      audit('RESULT_EXPLANATION',{digest:packet.digest,reviewDigest:packet.reviewDigest,
        decision,after,resultExplanation:a.resultExplanation,executionAuthorized:false});
      phase='CONFIRMED';
      return {recorded:true,executionAuthorized:false};
    }
    throw new Stop('OUT_OF_ORDER');
  }
  async function run() {
    check(phase==='NEW','NO_RESUME');
    phase='START';
    const monitor=setInterval(()=>{
      try { assertSame(); } catch { kill.abort(); }
    },100);
    try {
      assertSame();
      audit('BEGIN',{connection,toolsHash:fingerprint(defs),mandateHash:fingerprint(mandate)});
      p=structuredClone(await waitBounded(()=>reader.capture(now()),budget(),kill.signal));
      inspect(p,now());
      if(mode==='ISOLATED_REVIEW')check(p.receipts?.length===11 && typeof operator?.wait==='function' &&
        typeof readIssuances==='function','MISSING_PORT');
      audit('BEFORE',{p});
      phase='READ';
      let message={mandate,tools:structuredClone(defs)};
      for(let i=0;i<12;i++) {
        assertSame();
        const call=structuredClone(await waitBounded(signal=>channel.nextTool(message,signal),budget(),kill.signal));
        assertSame();
        const def=checkArgs(call);
        audit('TOOL_REQUEST',call);
        const response=await waitBounded(()=>callTool(call.name,call.arguments),budget(),kill.signal);
        assertSame();
        validate(def.outputSchema,response);
        audit('TOOL_RETURN',{name:call.name,response});
        if(phase==='CONFIRMED'||phase==='ESCALATED') {
          audit('END',{result:phase,executionAuthorized:false});
          return {runId,phase,head:last};
        }
        message={name:call.name,result:structuredClone(response)};
      }
      throw new Stop('CALL_LIMIT');
    } catch(error) {
      phase='STOPPED';
      // Do not record malformed messages, secrets or arbitrary exception text.
      const reason=error instanceof Stop && /^[A-Z_]{2,40}$/.test(error.message)?error.message:'PORT_ERROR';
      audit('END',{result:phase,reason,executionAuthorized:false});
      return {runId,phase,reason,head:last};
    } finally {
      clearInterval(monitor);
      kill.abort();
    }
  }
  return Object.freeze({run,cancel:()=>kill.abort()});
}
