// Imported only after D + H0a. No user-supplied RPC, account, calldata or chain.
import {Wallet,getAddress,getCreateAddress,hexlify,randomBytes,toQuantity} from 'ethers';
import {isDeepStrictEqual as equal} from 'node:util';
import {assets,check,bindInstance,makeEvidence,expected,hex32,fingerprint} from '../adapter/controls.mjs';
import {abiSet,makeReader,matchTransaction,planRows} from '../adapter/ledger.mjs';
import {now,unsigned,verifyWire,packageRows,readCapability} from './rules.mjs';

export async function initialise(humanApprover,input,ask,audit,guard,attach){
  guard();
  const {readFileSync}=await import('node:fs');
  check(JSON.parse(readFileSync(new URL('../../../node_modules/ganache/package.json',import.meta.url),'utf8')).version==='7.9.2','ENGINE');
  const {default:ganache}=await import('ganache');
  guard();
  const chain=ganache.provider({logging:{quiet:true},chain:{chainId:1337,networkId:1337,hardfork:'shanghai'},
    miner:{instamine:'eager',blockTime:0},wallet:{deterministic:false,totalAccounts:4,lock:true,defaultBalance:1}});
  attach(()=>chain.disconnect());
  const query=(method,params=[])=>{guard();return chain.request({method,params});};
  const block=n=>query('eth_getBlockByNumber',[toQuantity(n),false]);
  const wallets=new Map();
  const role={humanApprover};
  const list=Object.entries(chain.getInitialAccounts());
  check(list.length===4,'ACCOUNT_COUNT');
  for(const [j,name] of ['funder','valuationPublisher','executor','investorA'].entries()){
    const [address,account]=list[j],wallet=new Wallet(account.secretKey);
    check(wallet.address===getAddress(address) && account.unlocked===false,'ACCOUNT_DRIFT');
    wallets.set(name,wallet);
    role[name]=wallet.address;
  }
  for(const name of ['gateSigner','investorB','abortGuardian'])role[name]=getAddress(hexlify(randomBytes(20)));
  const genesis=await block(0);
  check(genesis.transactions.length===0 && Number(await query('eth_blockNumber'))===0,'NOT_FRESH');
  const i={chainId:1337,genesis:genesis.hash,role};
  assets.forEach((name,nonce)=>i[name]=getCreateAddress({from:role.executor,nonce}));
  bindInstance(i);
  const abi=abiSet(input);
  const readOnlyProvider=readCapability(query);
  const receipts=[];
  let docs=null,anchor=null,tip=i.genesis,detached=false;
  async function getter(asset,name){
    const iface=abi[asset];
    check(['pure','view'].includes(iface.getFunction(name).stateMutability),'GETTER_ONLY');
    const data=iface.encodeFunctionData(name,[]);
    const result=await query('eth_call',[{to:i[asset],data},toQuantity(receipts.length)]);
    return iface.decodeFunctionResult(name,result)[0];
  }
  async function runBatch(stage,start,end,extra){
    const rows=packageRows(i,docs,input,start,end);
    const view={instance:i,rows,...extra};
    await ask(stage,view);
    for(let step=start;step<=end;step++){
      const row=planRows(i,docs,input)[step-1];
      const wallet=wallets.get(row.role);
      check(!detached && wallet?.address===row.from && receipts.length===step-1 &&
        equal(packageRows(i,docs,input,step,step)[0],rows[step-start]),'PLAN_DRIFT');
      check(Number(await query('eth_chainId'))===1337 && (await block(0)).hash===i.genesis &&
        Number(await query('eth_blockNumber'))===step-1 && (await block(step-1)).hash===tip,'CHAIN_DRIFT');
      for(const tag of ['latest','pending']){
        check(Number(await query('eth_getTransactionCount',[row.from,tag]))===row.nonce,'NONCE_DRIFT');
      }
      const balance=BigInt(await query('eth_getBalance',[row.from,'latest']));
      check(balance>=BigInt(row.gas)*BigInt(row.maxFeePerGas),'FEE_COVER');
      const verifyTime=()=>{guard();if(docs)check(now()+900<docs.valuation.validUntil &&
        now()>=anchor.timestamp-2 && now()-anchor.timestamp<900,'STALE_SETUP');};
      const tx=verifyWire(row,unsigned(row));
      audit('TX_INTENT',{stage,step,plan:rows[step-start]});
      verifyTime();
      const raw=await wallet.signTransaction(tx);
      const signed=verifyWire(row,raw,true);
      audit('TX_SIGNED',{step,hash:signed.hash});
      verifyTime();
      const hash=await query('eth_sendRawTransaction',[raw]);
      check(hash===signed.hash,'TX_HASH');
      const b=await block(step),rc=await query('eth_getTransactionReceipt',[hash]);
      const mined=await query('eth_getTransactionByHash',[hash]);
      check(b.parentHash===tip && hex32(b.hash) && Number(b.number)===step &&
        equal(b.transactions,[hash]) && mined.hash===hash,'BLOCK_DRIFT');
      matchTransaction(row,mined,rc,b);
      tip=b.hash;
      const receipt={step,block:tip,hash,status:Number(rc.status),gas:Number(rc.gasUsed),
        price:Number(rc.effectiveGasPrice),inputHash:row.inputHash,created:row.created};
      receipts.push(receipt);
      audit('MINED',receipt);
      if(step===5) check(await getter('share','controller')===i.controller &&
        await getter('cash','controller')===i.controller && await getter('controller','bindingsReady'),'BINDINGS');
      if(step===9)check(await getter('share','totalSupply')===100000000000n,'SUPPLY');
    }
  }
  try {
    await runBatch('H0b-1',1,9,{});
    const b=await block(9);
    anchor={number:9,hash:b.hash,timestamp:Number(b.timestamp)};
    docs=makeEvidence(i,anchor);
    await runBatch('H0b-2',10,10,{anchor,docs,receipts:receipts.slice()});
    const opening=await makeReader(readOnlyProvider,i,docs,input).opening();
    check(equal(opening,expected(i,docs,false)),'OPENING_DRIFT');
    await runBatch('H1',11,11,{anchor,docs,opening,receipts:receipts.slice()});
  } finally {
    detached=true;
    wallets.clear();
  }
  audit('WRITES_DETACHED',{instance:fingerprint(i),tip,count:receipts.length});
  return {instance:i,documents:docs,readOnlyProvider,writesDetached:detached,providerKind:'IN_PROCESS_GANACHE'};
}
