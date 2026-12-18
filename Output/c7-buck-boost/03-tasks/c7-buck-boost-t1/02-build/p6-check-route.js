// p6-check-route.js — 布线结果核验：铜线/过孔计数、按网线宽直方图、飞线面探针
const proto = (o) => Object.getOwnPropertyNames(Object.getPrototypeOf(o));
const lines = await eda.pcb_PrimitiveLine.getAll();
const vias = await eda.pcb_PrimitiveVia.getAll();
const byNet = {};
for (const l of lines) {
  const n = l.net || l.netName || '?';
  const w = l.width || l.lineWidth || 0;
  const e = (byNet[n] = byNet[n] || { count: 0, widths: {} });
  e.count++;
  e.widths[w] = (e.widths[w] || 0) + 1;
}
return {
  lineCount: lines.length,
  viaCount: vias.length,
  sampleLine: lines[0] || null,
  byNet,
  docProto: proto(eda.pcb_Document).filter((k) => /rat|route|job|drc/i.test(k)),
  drcProto: proto(eda.pcb_Drc || {}).slice(0, 40)
};