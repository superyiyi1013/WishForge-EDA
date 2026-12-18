// RISK-01 导出探针：真调 getGerberFile，签名未知则以错误信息取证，不猜参数。
try {
  const r = await eda.pcb_ManufactureData.getGerberFile();
  return { ok: true, result: r };
} catch (e) {
  return { ok: false, error: String(e && e.message ? e.message : e) };
}