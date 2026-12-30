import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';
import solc from 'solc';
import ganache from 'ganache';
import { BrowserProvider, ContractFactory } from 'ethers';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const fixture = `// SPDX-License-Identifier: MIT
pragma solidity 0.8.26;
interface IShare { function issue(address,uint256) external; function lock(address,uint256) external; function release(address,uint256) external; function burnEscrow(uint256) external; }
contract ShareControllerFixture {
 address public immutable fundShare;
 bool public bindingsReady;
 constructor(address share) { fundShare=share; }
 function setReady(bool value) external { bindingsReady=value; }
 function issue(address holder,uint256 shares) external { IShare(fundShare).issue(holder,shares); }
 function lock(address holder,uint256 shares) external { IShare(fundShare).lock(holder,shares); }
 function release(address holder,uint256 shares) external { IShare(fundShare).release(holder,shares); }
 function burn(uint256 shares) external { IShare(fundShare).burnEscrow(shares); }
}`;
const input = { language: 'Solidity', sources: {
  'HKRMBFundShare.sol': { content: fs.readFileSync(path.join(root,'contracts','HKRMBFundShare.sol'),'utf8') },
  'ShareControllerFixture.sol': { content: fixture }
}, settings: { optimizer: { enabled: true, runs: 200 }, evmVersion: 'paris', outputSelection: { '*': { '*': ['abi','evm.bytecode.object','evm.deployedBytecode.object'] } } } };
const out = JSON.parse(solc.compile(JSON.stringify(input), { import: name => {
  const file = path.join(root,'node_modules',name.replace('@openzeppelin/contracts@5.0.2','@openzeppelin/contracts'));
  return fs.existsSync(file) ? { contents: fs.readFileSync(file,'utf8') } : { error: `Missing import ${name}` };
} }));
for (const error of out.errors || []) console.log(`${error.severity.toUpperCase()}: ${error.formattedMessage.trim()}`);
assert(!(out.errors || []).some(x=>x.severity==='error'));
const artifact = out.contracts['HKRMBFundShare.sol'].HKRMBFundShare;
const controllerArtifact = out.contracts['ShareControllerFixture.sol'].ShareControllerFixture;
fs.mkdirSync(path.join(root,'artifacts'),{recursive:true});
fs.writeFileSync(path.join(root,'artifacts','HKRMBFundShare.json'),JSON.stringify(artifact,null,2));
console.log('COMPILE PASS',JSON.stringify({ solc:solc.version(),optimizer:input.settings.optimizer,evmVersion:'paris',creationBytes:artifact.evm.bytecode.object.length/2,runtimeBytes:artifact.evm.deployedBytecode.object.length/2,warnings:(out.errors||[]).length }));
const eth = new BrowserProvider(ganache.provider({logging:{quiet:true},chain:{chainId:1337,hardfork:'shanghai'},wallet:{deterministic:true}}));
const executor=await eth.getSigner(0), investorA=await eth.getSigner(1), investorB=await eth.getSigner(2);
const share=await new ContractFactory(artifact.abi,artifact.evm.bytecode.object,executor).deploy(await executor.getAddress());
const deployReceipt=await share.deploymentTransaction().wait();
const controller=await new ContractFactory(controllerArtifact.abi,controllerArtifact.evm.bytecode.object,executor).deploy(await share.getAddress());
await controller.waitForDeployment();
let checks=0;
async function pass(label,fn){await fn();console.log(`PASS ${++checks}: ${label}`);}
async function reject(label,fn){let rejected=false;try{const tx=await fn();await tx.wait();}catch{rejected=true;}assert(rejected,`${label} unexpectedly accepted`);console.log(`PASS ${++checks}: ${label} rejected`);}
const a=await investorA.getAddress(),b=await investorB.getAddress(),c=await controller.getAddress();
await reject('issue before binding',()=>controller.issue(a,1,{gasLimit:250000}));
await reject('invalid controller binding',()=>share.bindController(a,{gasLimit:250000}));
await pass('controller bound once',async()=>{await(await share.bindController(c)).wait();assert.equal(await share.controller(),c);});
await reject('controller rebinding',()=>share.bindController(c,{gasLimit:250000}));
await reject('issue before complete bindings',()=>controller.issue(a,1,{gasLimit:250000}));
await pass('binding readiness',async()=>{await(await controller.setReady(true)).wait();assert(await controller.bindingsReady());});
await reject('direct unauthorized issuance',()=>share.connect(investorA).issue(a,1,{gasLimit:250000}));
await pass('initial 60,000 and 40,000 shares',async()=>{
  await(await controller.issue(a,60_000_000_000n)).wait();
  await(await controller.issue(b,40_000_000_000n)).wait();
  assert.equal(await share.decimals(),6n);
  assert.equal(await share.totalSupply(),100_000_000_000n);
  assert.equal(await share.balanceOf(a),60_000_000_000n);
  assert.equal(await share.balanceOf(b),40_000_000_000n);
  assert(await share.everIssued());
});
await reject('direct transfer',()=>share.connect(investorA).transfer(b,100,{gasLimit:250000}));
await reject('transferFrom bypass',()=>share.connect(investorA).transferFrom(a,b,100,{gasLimit:250000}));
await reject('approve bypass',()=>share.connect(investorA).approve(b,100,{gasLimit:250000}));
await reject('direct unauthorized lock',()=>share.connect(investorA).lock(a,1,{gasLimit:250000}));
await pass('10,000 shares locked without reducing supply',async()=>{
  await(await controller.lock(a,10_000_000_000n)).wait();
  assert.equal(await share.balanceOf(a),50_000_000_000n);
  assert.equal(await share.balanceOf(c),10_000_000_000n);
  assert.equal(await share.totalSupply(),100_000_000_000n);
});
await reject('direct unauthorized burn',()=>share.connect(investorA).burnEscrow(1,{gasLimit:250000}));
await reject('burn beyond locked balance',()=>controller.burn(10_000_000_001n,{gasLimit:250000}));
await pass('cancel releases escrow',async()=>{
  await(await controller.release(a,10_000_000_000n)).wait();
  assert.equal(await share.balanceOf(a),60_000_000_000n);
  assert.equal(await share.balanceOf(c),0n);
  assert.equal(await share.totalSupply(),100_000_000_000n);
});
await pass('settlement burns only controller escrow',async()=>{
  await(await controller.lock(a,10_000_000_000n)).wait();
  const receipt=await(await controller.burn(10_000_000_000n)).wait();
  console.log('RECEIPT escrow burn',JSON.stringify({hash:receipt.hash,status:receipt.status,gasUsed:receipt.gasUsed.toString()}));
  assert.equal(await share.totalSupply(),90_000_000_000n);
  assert.equal(await share.balanceOf(c),0n);
  assert.equal(await share.balanceOf(a),50_000_000_000n);
});
await reject('zero share issuance',()=>controller.issue(a,0,{gasLimit:250000}));
await reject('zero share lock',()=>controller.lock(a,0,{gasLimit:250000}));
await pass('failed calls preserved final supply',async()=>assert.equal(await share.totalSupply(),90_000_000_000n));
console.log('RESULT',JSON.stringify({checks,failed:0,chainId:(await eth.getNetwork()).chainId.toString(),deployGas:deployReceipt.gasUsed.toString(),totalSupplyUnits:(await share.totalSupply()).toString(),note:'Local fixture Controller has open methods; production access control belongs to HKRMBRedemptionController integration.'}));
