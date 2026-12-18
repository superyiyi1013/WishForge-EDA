// p6-job-log.js — F-17 根因取证：job 日志 + 飞线状态
const log = await eda.pcb_Document.getAutoJobLog();
const rat = await eda.pcb_Document.getRatlines();
const st = await eda.pcb_Document.getCalculatingRatlineStatus();
return {
  log: JSON.stringify(log).slice(0, 3000),
  ratCount: Array.isArray(rat) ? rat.length : (rat && rat.length) || typeof rat,
  ratSample: Array.isArray(rat) ? rat.slice(0, 3) : rat,
  ratStatus: st
};