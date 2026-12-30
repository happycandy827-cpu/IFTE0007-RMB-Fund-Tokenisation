import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';
import solc from 'solc';
import ganache from 'ganache';
import { BrowserProvider, ContractFactory } from 'ethers';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const source = fs.readFileSync(path.join(root,'contracts','MockRMBCash.sol'), 'utf8');
const fixture = `// SPDX-License-Identifier: MIT
pragma solidity 0.8.26;
interface ITestCash { function mintForMaturity(bytes32,uint256) external; }
contract CashControllerFixture {
 address public immutable mockCash;
 bool public bindingsReady;
 constructor(address cash) { mockCash=cash; }
 function setReady(bool ready) external { bindingsReady=ready; }
 function mint(bytes32 id,uint256 amount) external { ITestCash(mockCash).mintForMaturity(id,amount); }
}`;
const input = {
  language: 'Solidity',
  sources: { 'MockRMBCash.sol': { content: source }, 'CashControllerFixture.sol': { content: fixture } },
  settings: {
    optimizer: { enabled: true, runs: 200 }, evmVersion: 'paris',
    outputSelection: { '*': { '*': ['abi', 'evm.bytecode.object', 'evm.deployedBytecode.object'] } }
  }
};
const compiled = JSON.parse(solc.compile(JSON.stringify(input), { import: name => {
  const file = path.join(root, 'node_modules', name.replace('@openzeppelin/contracts@5.0.2', '@openzeppelin/contracts'));
  return fs.existsSync(file) ? { contents: fs.readFileSync(file, 'utf8') } : { error: `Missing import ${name}` };
} }));
const diagnostics = compiled.errors || [];
for (const entry of diagnostics) console.log(`${entry.severity.toUpperCase()}: ${entry.formattedMessage.trim()}`);
assert(!diagnostics.some(x => x.severity === 'error'), 'Solidity compilation failed');
assert.equal(solc.version().slice(0, 6), '0.8.26');
const cashArtifact = compiled.contracts['MockRMBCash.sol'].MockRMBCash;
const fixtureArtifact = compiled.contracts['CashControllerFixture.sol'].CashControllerFixture;
const artifactsDir = path.join(root, 'artifacts');
fs.mkdirSync(artifactsDir, { recursive: true });
fs.writeFileSync(path.join(artifactsDir, 'MockRMBCash.json'), JSON.stringify(cashArtifact, null, 2));
console.log('COMPILE PASS', JSON.stringify({ solc: solc.version(), optimizer: input.settings.optimizer, evmVersion: 'paris', creationBytes: cashArtifact.evm.bytecode.object.length / 2, runtimeBytes: cashArtifact.evm.deployedBytecode.object.length / 2, warnings: diagnostics.length }));

const eth = new BrowserProvider(ganache.provider({ logging: { quiet: true }, chain: { chainId: 1337, hardfork: 'shanghai' }, wallet: { deterministic: true } }));
const funder = await eth.getSigner(0), executor = await eth.getSigner(1), outsider = await eth.getSigner(2);
const cashFactory = new ContractFactory(cashArtifact.abi, cashArtifact.evm.bytecode.object, executor);
const cash = await cashFactory.deploy(await funder.getAddress(), await executor.getAddress());
const deployment = await cash.deploymentTransaction().wait();
const fixtureFactory = new ContractFactory(fixtureArtifact.abi, fixtureArtifact.evm.bytecode.object, executor);
const controller = await fixtureFactory.deploy(await cash.getAddress());
await controller.waitForDeployment();
let checks = 0;
async function pass(label, action) { await action(); checks++; console.log(`PASS ${checks}: ${label}`); }
async function reject(label, action) {
  let rejected = false;
  try { const tx = await action(); await tx.wait(); } catch { rejected = true; }
  assert(rejected, `${label}: unexpectedly accepted`);
  checks++; console.log(`PASS ${checks}: ${label} rejected`);
}
const id = n => `0x${BigInt(n).toString(16).padStart(64, '0')}`;
await reject('wrong controller interface', async () => cash.bindController(await outsider.getAddress(), { gasLimit: 250000 }));
await pass('one-time controller binding', async () => {
  await (await cash.bindController(await controller.getAddress())).wait();
  assert.equal(await cash.controller(), await controller.getAddress());
});
await reject('controller rebinding', async () => cash.bindController(await controller.getAddress(), { gasLimit: 250000 }));
await reject('setup before complete bindings', () => cash.connect(funder).mintSetup({ gasLimit: 250000 }));
await pass('binding readiness', async () => { await (await controller.setReady(true)).wait(); assert(await controller.bindingsReady()); });
await reject('unauthorized setup', () => cash.connect(outsider).mintSetup({ gasLimit: 250000 }));
await reject('maturity before setup', () => controller.mint(id(1), 1, { gasLimit: 250000 }));
await pass('initial RMB 25,000 issued exactly once', async () => {
  const tx = await cash.connect(funder).mintSetup();
  const receipt = await tx.wait();
  console.log('RECEIPT mintSetup', JSON.stringify({ hash: receipt.hash, status: receipt.status, gasUsed: receipt.gasUsed.toString() }));
  assert.equal(await cash.totalSupply(), 2_500_000n);
  assert.equal(await cash.balanceOf(await funder.getAddress()), 2_500_000n);
  assert.equal(await cash.decimals(), 2n);
});
await reject('repeated setup', () => cash.connect(funder).mintSetup({ gasLimit: 250000 }));
await pass('standard ERC20 transfer', async () => {
  await (await cash.connect(funder).transfer(await outsider.getAddress(), 1_000)).wait();
  assert.equal(await cash.balanceOf(await outsider.getAddress()), 1_000n);
  assert.equal(await cash.totalSupply(), 2_500_000n);
});
await reject('outsider maturity mint', () => cash.connect(outsider).mintForMaturity(id(1), 1, { gasLimit: 250000 }));
await pass('term claim test mint RMB 55,030', async () => {
  const receipt = await (await controller.mint(id(1), 5_503_000)).wait();
  console.log('RECEIPT maturity', JSON.stringify({ hash: receipt.hash, status: receipt.status, gasUsed: receipt.gasUsed.toString() }));
  assert.equal(await cash.balanceOf(await controller.getAddress()), 5_503_000n);
  assert(await cash.usedMaturityRecord(id(1)));
});
await reject('repeat maturity ID', () => controller.mint(id(1), 1, { gasLimit: 250000 }));
await reject('supply cap excess', () => controller.mint(id(2), 2_000_001, { gasLimit: 250000 }));
await pass('failed mint preserves supply and ID', async () => {
  assert.equal(await cash.totalSupply(), 8_003_000n);
  assert.equal(await cash.usedMaturityRecord(id(2)), false);
});
await pass('remaining overnight claim up to exact cap', async () => {
  await (await controller.mint(id(2), 2_000_000)).wait();
  assert.equal(await cash.totalSupply(), 10_003_000n);
  assert.equal(await cash.totalSupply(), await cash.MAX_TEST_SUPPLY());
});
await reject('mint beyond cap with new ID', () => controller.mint(id(3), 1, { gasLimit: 250000 }));
await pass('no ID consumed by cap rejection', async () => assert.equal(await cash.usedMaturityRecord(id(3)), false));
console.log('RESULT', JSON.stringify({ checks, failed: 0, chainId: (await eth.getNetwork()).chainId.toString(), deployGas: deployment.gasUsed.toString(), supplyCents: (await cash.totalSupply()).toString(), controllerCashCents: (await cash.balanceOf(await controller.getAddress())).toString(), note: 'Fixture controller is local test-only; claim identity and evidence approval belong to integration tests.' }));
