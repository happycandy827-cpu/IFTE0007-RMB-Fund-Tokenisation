import tools from './tools.json' with {type:'json'};
import {check,exact,fingerprint} from './controls.mjs';

export const kind='SUPERVISED_CODEX_STDIO';
export function disclosure(mandate) {
  return {
    kind,recipient:'OpenAI service behind the current supervised Codex conversation',
    transport:'Current foreground PTY tool calls, no separate model API. Existing conversation context applies.',
    limits:'Endpoint, routing, retention, infrastructure and hidden context transitions are not attested.',
    lifetime:'One foreground run only. Stop on interruption, handover, resumption or scope change.',
    progress:'One-way local window notices to this conversation, including D before data consent. Only stage, fixed status and UTC time. Never a tool ticket or approval.',
    protocol:['stage','status','time','ticket','message','name','arguments','result','phase','WAITING','STOPPED','ESCALATED','CONFIRMED'],
    content:'Task text, complete tool definitions, selected calls, two English notes and projected results.',
    excluded:'No raw logs, local paths from the experiment, addresses, transaction or document hashes, signatures, approval codes, private keys or calldata.',
    mandateHash:fingerprint(mandate),toolsHash:fingerprint(tools),
    inventory:tools.map(d=>({name:d.name,arguments:d.inputSchema.required,result:d.outputSchema.required}))
  };
}
export function requireConsent(consent,sessionId,mandate) {
  exact(consent,['sessionTag','scopeHash','approved']);
  check(consent.approved===true && consent.sessionTag===fingerprint({session:sessionId}) &&
    consent.scopeHash===fingerprint(disclosure(mandate)),'CONSENT_REQUIRED');
}
