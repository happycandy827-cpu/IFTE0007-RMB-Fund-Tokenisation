// Terminal notices are not tickets. Rebuild every public value from closed lists and the terminal clock.
const pages=Object.freeze({
  D:'已打开，等待本人核对数据接收范围',
  H0a:'已打开，等待本人核对隔离实例',
  'H0b-1':'已打开，等待本人核对本地第 1–9 笔计划',
  'H0b-2':'已打开，等待本人核对估值资料',
  H1:'已打开，等待本人核对锁定申请',
  H2:'已打开，等待本人核对链下拒绝消息'
});
const stop=Object.freeze({
  TIMEOUT:'已超时，停止运行',CANCEL:'本人取消，停止运行',CLOSED:'窗口关闭，停止运行',
  CLOCK:'时钟异常，停止运行',EXIT:'进程或会话中断，停止运行',ERROR:'校验或通信异常，停止运行'
});
export function stopEvent(reason){
  if(['STAGE_TIMEOUT','PREP_TIMEOUT','AGENT_TIMEOUT','ANCHOR_LIMIT','VALUATION_LIMIT','REVIEW_EXPIRED'].includes(reason))return 'TIMEOUT';
  if(reason==='USER_CANCEL')return 'CANCEL';
  if(reason==='WINDOW_CLOSED')return 'CLOSED';
  if(reason==='CLOCK_ANOMALY')return 'CLOCK';
  if(['PANEL_EXIT','OPERATOR_EXIT','PROCESS_EXIT','SESSION_LOST'].includes(reason))return 'EXIT';
  return 'ERROR';
}
export function notice(frame){
  if(!frame||Object.keys(frame).sort().join(',')!=='event,stage')throw Error('NOTICE');
  const {stage,event}=frame;
  if(typeof stage!=='string'||typeof event!=='string'||(!Object.hasOwn(pages,stage)&&stage!=='AGENT'))throw Error('NOTICE');
  let status;
  if(Object.hasOwn(stop,event))status=stop[event];
  else if(event==='OPEN'&&stage!=='AGENT')status=pages[stage];
  else if(event==='ACCEPTED'&&stage!=='AGENT')status=stage==='H2'?'已收到最终确认，等待核验':'本人已确认，本机正在处理';
  else if(event==='FINAL_PAGE'&&stage==='H2')status='最终核对页已打开，等待本人决定';
  else if(event==='WAITING'&&stage==='AGENT')status='正在审阅，请保留原窗口';
  else throw Error('NOTICE');
  return {stage,status,time:new Date().toISOString().slice(0,19)+'Z'};
}
export function sendNotice(tty,msg){
  if(!msg||!Object.hasOwn(msg,'progress'))return false;
  if(Object.keys(msg).length!==1)throw Error('NOTICE_FIELDS');
  tty.send(notice(msg.progress));
  return true;
}
