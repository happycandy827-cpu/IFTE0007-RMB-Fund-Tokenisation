// One private transport per operator. A painted page is never an authorisation.
import {panelResult} from './timing.mjs';
const order=['D','H0a','H0b-1','H0b-2','H1','H2'];
const failures=['TIMEOUT','USER_CANCEL','WINDOW_CLOSED','CLOCK_ANOMALY','PROCESS_EXIT','PANEL_ERROR'];
export function linkPanel(child,progress,interrupted){
  let current='D',slot=null,buffer='',index=0,ended=false,agent=false,agentAcks=0;
  function close(){
    ended=true;
    if(slot)clearTimeout(slot.alarm);
    if(child.exitCode===null && !child.killed)child.kill();
  }
  function fail(reason){
    if(ended)return;
    close();
    if(slot){
      const s=slot;
      slot=null;
      s.resolve(s.clock()||reason);
    }else interrupted(current,reason);
  }
  function write(value){
    if(ended)throw Error('CLOSED');
    child.stdin.write(JSON.stringify(value)+'\n',err=>{if(err)fail('PANEL_EXIT');});
  }
  function receive(line){
    const fields=line.split(' ');
    if(fields.length!==2) return fail('PANEL_PROTOCOL');
    const [stage,event]=fields;
    if(stage==='AGENT'&&event==='WAITING'&&agentAcks>0){
      agentAcks--;
      return;
    }
    if(stage!==current)return fail('PANEL_PROTOCOL');
    if(failures.includes(event))return fail(event==='TIMEOUT'?(slot?.window.limit||(agent?'AGENT_TIMEOUT':'PREP_TIMEOUT')):event);
    if(!slot||agentAcks!==0)return fail('PANEL_PROTOCOL');
    const stale=slot.clock();
    if(stale)return fail(stale);
    if(event==='OPEN' && !slot.shown){
      slot.shown=true;
      progress(stage,event);
      return;
    }
    if(event==='FINAL_PAGE'&&stage==='H2'&&slot.shown&&!slot.final){
      slot.final=true;
      progress(stage,event);
      return;
    }
    if(!slot.shown || (stage==='H2'&&!slot.final))return fail('PANEL_PROTOCOL');
    const error=panelResult(stage,0,event+'\n',null);
    if(error)return fail(error);
    const s=slot;
    clearTimeout(s.alarm);
    slot=null;
    index++;
    s.resolve(null);
  }
  child.once('error',()=>fail('PANEL_EXIT'));
  child.stdin.once('error',()=>fail('PANEL_EXIT'));
  child.stdout.once('error',()=>fail('PANEL_EXIT'));
  child.once('close',()=>fail('PANEL_EXIT'));
  child.stdout.setEncoding('utf8');
  child.stdout.on('data',chunk=>{
    if(ended)return;
    if(chunk.length+buffer.length>512||/[^A-Z0-9a-b_ \n-]/.test(chunk))return fail('PANEL_PROTOCOL');
    buffer+=chunk;
    while(!ended&&buffer.includes('\n')){
      const p=buffer.indexOf('\n'),line=buffer.slice(0,p);
      buffer=buffer.slice(p+1);
      receive(line);
    }
    if(buffer.length>48)fail('PANEL_PROTOCOL');
  });
  return Object.freeze({
    close,
    agentTime(expires,total){
      if(ended||slot||index!==5||!Number.isSafeInteger(total)||!Number.isSafeInteger(expires)||
          expires>total||expires<=Date.now())throw Error('AGENT_WINDOW');
      current='AGENT';
      agent=true;
      agentAcks++;
      write({stage:current,deadlineMs:expires,totalMs:total});
    },
    show(stage,display,window,clock){
      if(ended||slot||order[index]!==stage||agent!==(stage==='H2'))throw Error('PANEL_ORDER');
      current=stage;
      return new Promise(resolve=>{
        slot={window,resolve,clock,shown:false,final:false};
        slot.alarm=setTimeout(()=>fail(clock()||window.limit),Math.max(1,window.expires-Date.now()));
        write({stage,display,deadlineMs:window.expires,totalMs:window.total,limit:window.limit});
      });
    }
  });
}
