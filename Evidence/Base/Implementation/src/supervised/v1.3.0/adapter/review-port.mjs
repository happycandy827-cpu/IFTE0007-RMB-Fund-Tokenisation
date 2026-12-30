// No listener. Only the trusted host owns this one-use, in-memory handoff.
// The account stays inside the separate human process.
import { check, Stop } from './controls.mjs';

export function reviewFields(packet,context) {
  const {intent:i,review:r}=packet;
  return [
    ['Session',context.runId],['Instance',packet.instance],['Request block',packet.head],
    ['Chain',i.chainId],['Controller',i.target],['FundShare',i.shareToken],['MockRMBCash',i.cashToken],
    ['Human approver',packet.approver],['Request',i.requestId],['Holder',i.holder],['Recipient',i.recipient],
    ['Share base units',i.shares],['Quote in fen',i.cashCents],['Valuation version',i.valuationVersion],
    ['Evidence hash',i.evidenceHash],['Config version',i.configVersion],['Business nonce',i.nonce],
    ['Exclusive expiry UTC',new Date(i.expiry*1000).toISOString()],['Intent digest',packet.digest],
    ['Review domain',r.domain.name],['Domain version',r.domain.version],['Primary type',r.primaryType],
    ['Action','REJECT_REDEMPTION_V2'],['Action hash',r.message.action],['Review digest',packet.reviewDigest]
  ];
}
export function singleReviewPort(showPrivatePanel) {
  let opened=false;
  return Object.freeze({
    wait({packet,context,snapshot},signal) {
      check(!opened && !signal.aborted,'REVIEW_PORT_CLOSED');
      opened=true;
      return new Promise((resolve,reject)=>{
        let closed=false;
        function complete(result) {
          if(closed || signal.aborted) return false;
          closed=true;
          signal.removeEventListener('abort',abort);
          resolve(result);
          return true;
        }
        function abort(){
          closed=true;
          reject(new Stop('REVIEW_PORT_CLOSED'));
        }
        signal.addEventListener('abort',abort,{once:true});
        // Only the refusal typed message goes to the private panel. The intent is display-only.
        const panel={snapshot:structuredClone(snapshot),packet:structuredClone(packet),fields:reviewFields(packet,context),advisoryFields:structuredClone(packet.intent),
          review:structuredClone(packet.review),
          reviewDigest:packet.reviewDigest,runId:context.runId,challenge:context.challenge};
        Promise.resolve().then(()=>{
          if(!signal.aborted) return showPrivatePanel(panel,Object.freeze({
            cancel:()=>complete(null),deliver:reply=>complete(structuredClone(reply))
          }),signal);
        }).catch(()=>{ if(!closed) {closed=true; reject(new Stop('PANEL_FAILURE'));} });
      });
    }
  });
}
