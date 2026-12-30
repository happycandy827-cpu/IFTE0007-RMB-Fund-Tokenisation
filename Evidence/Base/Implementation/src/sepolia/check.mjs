// Offline comparison of ABI-encoded creation inputs and the recorded binding event.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {ContractFactory, Interface, keccak256, getCreateAddress} from 'ethers'
const load=n=>JSON.parse(readFileSync(new URL(n,import.meta.url),'utf8'))
const names=['HKRMBFundShare','MockRMBCash','HKRMBRedemptionController']
const reports=['01','02','03'].map(n=>load('../../sepolia/'+n+'.json'))
const address=k=>'0x'+reports[2].records[0].getters[k].raw.slice(-40)
const roles=['setupFunder','investorA','investorB','valuationPublisher','humanApprover','gateSigner','executor','abortGuardian'].map(address)
const args=[[roles[6]],[roles[0],roles[6]],[address('fundShare'),address('mockCash'),roles]]
assert.equal(new Set(roles).size,8)
for(const [i,name] of names.entries()){
 const a=load('../artifacts/'+name+'.json')
 const factory=new ContractFactory(a.abi,'0x'+a.evm.bytecode.object)
 const {data}=await factory.getDeployTransaction(...args[i])
 for(const r of reports[i].records){
   assert.equal(keccak256(data),r.transaction.inputHash)
   assert.equal(r.transaction.from.toLowerCase(),roles[6])
   assert.equal(getCreateAddress({from:roles[6],nonce:i}).toLowerCase(),r.receipt.contractAddress.toLowerCase())
   if(i<2)assert.equal(r.receipt.contractAddress.toLowerCase(),args[2][i])
 }
 console.log(name,'constructor input and creation address match')
}
const iface=new Interface(load('../artifacts/HKRMBFundShare.json').abi)
const planned=load('../../sepolia/v2-step4.json')
const step4=load('../../sepolia/04.json')
const calldata=iface.encodeFunctionData('bindController',[step4.summary.inner.candidate])
assert.equal(calldata,planned.tx.data)
assert.equal(keccak256(calldata),step4.summary.inner.inputHash)
for(const n of step4.nodes){
 const event=iface.parseLog({topics:n.log101.topics,data:'0x'})
 assert.equal(event.name,'ControllerBound')
 assert.equal(event.args[0].toLowerCase(),reports[2].records[0].receipt.contractAddress.toLowerCase())
}
console.log('ControllerBound and inner input match. Outer TX_MISMATCH preserved.')

