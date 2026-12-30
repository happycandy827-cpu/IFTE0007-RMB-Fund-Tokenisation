import {fork} from 'node:child_process';
// No PATH search, inherited credentials, debug options or terminal for either worker.
export const cleanEnv=()=>({PATH:'/usr/bin:/bin',LANG:'en_US.UTF-8',TZ:'UTC',NO_COLOR:'1'});
export function privateChild(localName){
  if(!['host.mjs','operator.mjs'].includes(localName))throw Error('CHILD');
  return fork(new URL(localName,import.meta.url),[],{stdio:['ignore','ignore','ignore','ipc'],
    execArgv:[],env:cleanEnv(),serialization:'json'});
}
