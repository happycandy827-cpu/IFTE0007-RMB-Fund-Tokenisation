import {kind,requireConsent} from './scope.mjs';
import { readFileSync } from 'node:fs';
import { check, sha, bindInstance } from './controls.mjs';
import { makeReader } from './ledger.mjs';
import { singleReviewPort } from './review-port.mjs';
import { supervisedSession } from './session.mjs';
import { checkJournal, exclusiveJournal } from './journal.mjs';

const pins={
  HKRMBFundShare:'310a0098dc06e0392485f4a0fd1e1d717c48d17b9bec0606d7f0811a116ecc43',
  HKRMBRedemptionController:'dfb5ec4386c47e0a3029447127f10411412b3a44bb01657bd9cb9e0e78b591a8',
  MockRMBCash:'3667fd4ae101867612542ad653f6e4eb028587d4fe9d9c639e51b28bb7f7ab73'
};
function pinnedFile(url,digest) {
  const bytes=readFileSync(new URL(url,import.meta.url));
  check(sha(bytes)===digest,'MATERIAL_DRIFT');
  return bytes.toString('utf8');
}
export function pinnedInputs() {
  const input={};
  for (const [name,digest] of Object.entries(pins)) {
    input[name]=JSON.parse(pinnedFile('../../../artifacts/'+name+'.json',digest));
  }
  pinnedFile('./tools.json','35de2520407f096c7d4e62b753c433e84e3f6813f8dc54baa7488f43483ab6b8');
  const mandate=pinnedFile('./mandate.md','14c306b1ee41705467e111832cd7f1351d935b36cedd327b845185d88183c20c');
  return {input,mandate};
}
// Only the supervised host supplies capabilities after consent and H1. A flag alone cannot establish isolation.
export function bindIsolatedReview(host) {
  check(host?.channel?.kind===kind && host.channel.alive===true &&
    typeof host.channel.nextTool==='function' &&
    host.writesDetached===true && host.providerKind==='IN_PROCESS_GANACHE' &&
    typeof host.readOnlyProvider?.request==='function' &&
    typeof host.showPrivatePanel==='function' && typeof host.readIssuances==='function',
    'PORTS_NOT_READY');
  const instance=bindInstance(structuredClone(host.instance));
  const {input,mandate}=pinnedInputs();
  requireConsent(host.consent,host.channel.sessionId,mandate);
  const reader=makeReader(host.readOnlyProvider,instance,host.documents,input);
  const operator=singleReviewPort(host.showPrivatePanel);
  const records=[];
  let file;
  const session=supervisedSession({channel:host.channel,reader,operator,
    readIssuances:host.readIssuances,mode:'ISOLATED_REVIEW',mandate,connection:{kind,consent:structuredClone(host.consent)},
    record(row) {
      if(!file)return false;
      file.record(row);
      records.push(row);
      return true;
    }
  });
  let started=false;
  return Object.freeze({
    cancel:session.cancel,
    async run(filename) {
      check(!started,'NO_RESUME');
      started=true;
      file=exclusiveJournal(filename);
      try {
        const report=await session.run();
        const checked=checkJournal(records);
        check(checked.head===report.head && checked.result===report.phase,'JOURNAL_DISAGREES');
        return report;
      } finally {file.close();}
    }
  });
}
