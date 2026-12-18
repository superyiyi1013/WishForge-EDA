// p6-probe-job.js — 探针：自动布线 job 模型 API 面（F-16 后改用 startAutoRouting+getAutoJobStatus）
const d = eda.pcb_Document;
return {
  docKeys: Object.keys(d),
  startType: typeof d.startAutoRouting,
  statusType: typeof d.getAutoJobStatus,
  autoType: typeof d.autoRouting,
  lineKeys: Object.keys(eda.pcb_PrimitiveLine || {}),
  padKeys: Object.keys(eda.pcb_PrimitivePad || {}),
  pourKeys: Object.keys(eda.pcb_PrimitivePour || {}),
  drcKeys: Object.keys(eda.pcb_Drc || {})
};