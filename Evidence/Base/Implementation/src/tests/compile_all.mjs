import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import solc from 'solc';
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const names=['MockRMBCash','HKRMBFundShare','HKRMBRedemptionController'];
const input={language:'Solidity',sources:Object.fromEntries(names.map(n=>[`${n}.sol`,{content:fs.readFileSync(path.join(root,'contracts',`${n}.sol`),'utf8')}])),settings:{optimizer:{enabled:true,runs:200},evmVersion:'paris',outputSelection:{'*':{'*':['abi','evm.bytecode.object','evm.deployedBytecode.object','metadata']}}}};
const out=JSON.parse(solc.compile(JSON.stringify(input),{import:name=>{
  const file=path.join(root,'node_modules',name.replace('@openzeppelin/contracts@5.0.2','@openzeppelin/contracts'));
  return fs.existsSync(file)?{contents:fs.readFileSync(file,'utf8')}:{error:`Missing import ${name}`};
}}));
for(const e of out.errors||[])console.log(`${e.severity.toUpperCase()}: ${e.formattedMessage.trim()}`);
if((out.errors||[]).some(e=>e.severity==='error'))process.exit(1);
fs.mkdirSync(path.join(root,'artifacts'),{recursive:true});
for(const name of names){
  const artifact=out.contracts[`${name}.sol`][name];
  fs.writeFileSync(path.join(root,'artifacts',`${name}.json`),JSON.stringify(artifact,null,2));
  console.log('COMPILED',name,JSON.stringify({creationBytes:artifact.evm.bytecode.object.length/2,runtimeBytes:artifact.evm.deployedBytecode.object.length/2}));
}
console.log('RESULT',JSON.stringify({solc:solc.version(),optimizer:input.settings.optimizer,evmVersion:'paris',openzeppelin:'5.0.2',warnings:(out.errors||[]).filter(e=>e.severity==='warning').length}));
