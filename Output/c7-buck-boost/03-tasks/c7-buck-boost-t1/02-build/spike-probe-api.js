// RISK-01 探针：列出客户端制造数据/编辑器 API 的真实方法面（不猜接口名）。
const proto = (o) => (o ? [...new Set([...Object.keys(o), ...Object.getOwnPropertyNames(Object.getPrototypeOf(o))])] : null);
return {
  sch_ManufactureData: proto(eda.sch_ManufactureData),
  pcb_ManufactureData: proto(eda.pcb_ManufactureData),
  dmt_EditorControl: proto(eda.dmt_EditorControl),
  pcb_Document: proto(eda.pcb_Document),
};