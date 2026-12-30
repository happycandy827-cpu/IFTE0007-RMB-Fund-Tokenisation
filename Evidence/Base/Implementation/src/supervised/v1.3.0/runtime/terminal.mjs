// A single raw PTY. Never echo submitted bytes or reflect malformed data.
import {randomUUID} from 'node:crypto';
import {check,exact,Stop} from '../adapter/controls.mjs';
import {checkArgs,validate} from '../adapter/session.mjs';
import tools from '../adapter/tools.json' with {type:'json'};
import {isDeepStrictEqual as equal} from 'node:util';

export function parseLine(line,ticket) {
  check(line.length<=1536 && /^[ -~]+$/.test(line),'FRAME');
  const frame=JSON.parse(line);
  exact(frame,['ticket','name','arguments']);
  check(JSON.stringify(frame)===line && frame.ticket===ticket,'TICKET_OR_ENCODING');
  const call={name:frame.name,arguments:frame.arguments};
  checkArgs(call);
  return call;
}
export function projection(message,previous,mandate) {
  if(previous===null){
    check(equal(message,{mandate,tools}),'INTRO');
  } else {
    exact(message,['name','result']);
    check(message.name===previous,'RETURN');
    validate(tools.find(t=>t.name===previous).outputSchema,message.result);
  }
  return message;
}
export function terminal(onLoss,input=process.stdin,output=process.stdout) {
  check(input.isTTY && output.isTTY && typeof input.setRawMode==='function','TTY_REQUIRED');
  let slot=null,buffer='',alive=true;
  function close(){
    if(!alive)return;
    alive=false;
    input.off('data',receive);
    input.pause();
    try{input.setRawMode(false);}catch{}
    if(slot)slot.reject(new Stop('SESSION_LOST'));
    slot=null;
  }
  function lost(){if(alive){close();onLoss();}}
  function send(value){
    check(alive,'SESSION_LOST');
    output.write(JSON.stringify(value)+'\n');
  }
  function receive(chunk){
    try{
      check(slot && chunk.every(c=>c===10||c===13||(c>=32&&c<=126)),'FRAME');
      buffer+=chunk.toString('ascii');
      check(buffer.length<=1538,'FRAME');
      if(!/[\n\r]/.test(buffer))return;
      check(/^[ -~]+\r?\n$|^[ -~]+\r$/.test(buffer),'PIPELINE');
      const call=slot.parse(buffer.replace(/[\r\n]+$/,''),slot.ticket);
      const done=slot.resolve;
      slot=null;buffer='';done(call);
    }catch{lost();}
  }
  input.setRawMode(true);
  input.on('data',receive);
  for(const event of ['end','close','error']) input.once(event,lost);
  output.once('error',lost);
  input.resume();
  function ask(message,parse=parseLine){
    check(alive && !slot,'BUSY');
    return new Promise((resolve,reject)=>{
      const ticket=randomUUID();
      slot={resolve,reject,ticket,parse};
      send({ticket,message});
    });
  }
  return Object.freeze({ask,send,close,lost,get alive(){return alive;}});
}
