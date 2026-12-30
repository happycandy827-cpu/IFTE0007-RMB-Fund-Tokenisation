// Default command never starts a worker. A scope digest selects a reviewed disclosure, not consent.
import {readFileSync} from 'node:fs';
import {check,fingerprint,sha,exact} from '../adapter/controls.mjs';
import {pinnedInputs} from '../adapter/adapter.mjs';
import {disclosure} from '../adapter/scope.mjs';
import {privateChild} from './private.mjs';
import {sendNotice} from './notices.mjs';
import {terminal,projection} from './terminal.mjs';

const {mandate}=pinnedInputs(),scope=disclosure(mandate),scopeHash=fingerprint(scope);
const args=process.argv.slice(2);
function verifyRelease(){
  const path=new URL('../SHA256SUMS.txt',import.meta.url);
  const bytes=readFileSync(path);
  for(const line of bytes.toString().trimEnd().split('\n')){
    const [digest,name]=line.split('  ');
    check(/^[a-zA-Z0-9_./-]+$/.test(name) && !name.includes('..') && !name.startsWith('/') &&
      sha(readFileSync(new URL(name,path)))===digest,'RELEASE_DRIFT');
  }
  return sha(bytes);
}
if(args.length===0 || (args.length===1 && args[0]==='--scope')){
  console.log(JSON.stringify({mode:'PREP_ONLY',scopeHash,...(args.length?{scope}:{})},null,2));
} else if(args.length===2 && args[0]==='--supervised-review' && args[1]===scopeHash &&
    process.env.CODEX_THREAD_ID && process.stdin.isTTY && process.stdout.isTTY && process.version==='v24.13.0' && !process.execArgv.length){
  const release=verifyRelease();
  let host,previous=null,waiting=false,ended=false,active=false;
  const tty=terminal(()=>{host?.kill();process.exitCode=2;});
  function stop(){
    if(ended)return;
    ended=true;
    if(tty.alive)tty.send({phase:'STOPPED'});
    tty.lost();
  }
  for(const e of ['SIGHUP','SIGTERM','SIGINT','uncaughtException','unhandledRejection'])process.once(e,stop);
  host=privateChild('host.mjs');
  host.on('exit',stop);
  host.on('error',stop);
  host.on('message',async msg=>{
    try{
      check(!ended,'UNEXPECTED');
      // One-way informational frames may arrive while the original tool ticket is outstanding.
      if(sendNotice(tty,msg))return;
      check(!active || msg.phase==='STOPPED','UNEXPECTED');
      if('phase' in msg){
        exact(msg,['phase']);
        if(msg.phase==='WAITING'){
          check(previous==='wait_for_review' && !waiting,'WAIT');
          waiting=true;
        }else{
          check(msg.phase==='STOPPED' || (msg.phase==='ESCALATED' && previous==='stop_escalate') ||
            (msg.phase==='CONFIRMED' && previous==='conclude'),'INVALID_END');
          ended=true;
        }
        tty.send({phase:msg.phase});
        if(ended){tty.close();process.exitCode=msg.phase==='STOPPED'?2:0;}
        return;
      }
      exact(msg,['message']);
      if(previous==='wait_for_review')check(waiting,'NO_WAIT');
      const publicMessage=projection(msg.message,previous,mandate);
      waiting=false;active=true;
      const call=await tty.ask(publicMessage);
      previous=call.name;active=false;
      host.send(call);
    }catch{stop();}
  });
  host.send({scopeHash,release,threadTag:fingerprint({thread:process.env.CODEX_THREAD_ID})});
}else{
  console.error('HOLD. A reviewed scope, explicit permissions, private panels and a foreground TTY are required.');
  process.exitCode=2;
}
