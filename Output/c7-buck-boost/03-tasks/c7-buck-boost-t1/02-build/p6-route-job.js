// p6-route-job.js — F-16 修复路径：startAutoRouting job 模型 + getAutoJobStatus 轮询
// （autoRouting 阻塞式有 900s 硬上限且曾致 SERVER_SHUTTING_DOWN；job 模型可轮询可观测）
const started = await eda.pcb_Document.startAutoRouting();
const t0 = Date.now();
let st = null;
const trail = [];
for (;;) {
  st = await eda.pcb_Document.getAutoJobStatus();
  const s = JSON.stringify(st || {});
  trail.push({ t: Date.now() - t0, s: s.slice(0, 200) });
  const state = String((st && (st.state ?? st.status ?? st.jobState)) ?? '');
  const prog = st && (st.progress ?? st.percent);
  if (/done|finish|complete|failed|cancel/i.test(state) || prog === 100 || prog === 1) break;
  if (Date.now() - t0 > 840000) break;
  await new Promise((r) => setTimeout(r, 5000));
}
return { started, final: st, elapsedMs: Date.now() - t0, trail: trail.slice(-6) };