import fs from 'node:fs'
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import solc from 'solc'
import { keccak256 } from 'ethers'

const pins = {
  HKRMBFundShare:'310a0098dc06e0392485f4a0fd1e1d717c48d17b9bec0606d7f0811a116ecc43',
  MockRMBCash:'3667fd4ae101867612542ad653f6e4eb028587d4fe9d9c639e51b28bb7f7ab73',
  HKRMBRedemptionController:'dfb5ec4386c47e0a3029447127f10411412b3a44bb01657bd9cb9e0e78b591a8'
}
export const names=Object.keys(pins)
export const read=file=>fs.readFileSync(new URL('../'+file,import.meta.url),'utf8')
const sha=x=>createHash('sha256').update(x).digest('hex')
export function build(){
  const sources=Object.fromEntries(names.map(n=>[n+'.sol',{content:read('contracts/'+n+'.sol')}]))
  const settings={optimizer:{enabled:true,runs:200},evmVersion:'paris',
    outputSelection:{'*':{'*':['abi','evm.bytecode.object','evm.deployedBytecode.object',
      'evm.deployedBytecode.immutableReferences','storageLayout','metadata']}}}
  const version=solc.version()
  assert.equal(version,'0.8.26+commit.8a97fa7a.Emscripten.clang')
  const oz=JSON.parse(read('node_modules/@openzeppelin/contracts/package.json')).version
  assert.equal(oz,'5.0.2')
  const out=JSON.parse(solc.compile(JSON.stringify({language:'Solidity',sources,settings}),{
    import:name=>{
      assert.match(name,/^@openzeppelin\/contracts@5\.0\.2\/[a-zA-Z0-9_/-]+\.sol$/)
      return {contents:read('node_modules/'+name.replace('@5.0.2',''))}
    }}))
  assert.deepEqual((out.errors||[]).filter(e=>e.severity==='error'),[])
  const report={version,oz,settings,diagnostics:out.errors||[],contracts:{}}
  const contracts=names.map(name=>{
    const file=read('artifacts/'+name+'.json')
    assert.equal(sha(file),pins[name])
    const old=JSON.parse(file)
    const c=out.contracts[name+'.sol'][name]
    assert.deepEqual(c.abi,old.abi)
    assert.equal(c.metadata,old.metadata)
    const bytecode={}
    for(const k of ['bytecode','deployedBytecode']){
      const hex=c.evm[k].object
      assert.equal(hex,old.evm[k].object)
      bytecode[k]={bytes:hex.length/2,keccak:keccak256('0x'+hex)}
    }
    report.contracts[name]={sourceSHA256:sha(sources[name+'.sol'].content),artifactSHA256:sha(file),
      abiSHA256:sha(JSON.stringify(c.abi)),constructorInputs:c.abi.find(i=>i.type==='constructor').inputs,
      ...bytecode,immutableReferences:c.evm.deployedBytecode.immutableReferences,
      pinnedABIBytecodeMetadataMatch:true}
    return c
  })
  return {contracts,report}
}
if(import.meta.main)console.log(JSON.stringify(build().report,null,2))
