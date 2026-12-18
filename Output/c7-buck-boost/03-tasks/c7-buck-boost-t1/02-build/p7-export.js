// p7-export.js — 制造文件导出：Gerber/BOM/坐标，File→base64 回传由 Node 落盘 release 目录
// （sys_FileSystem.saveFile 只允许写项目根内；本工程在根外，故走 base64 回传，与 netlist 同路径）
async function b64(f) {
  return await new Promise((resolve, reject) => {
    const r = new FileReader();
    r.onload = () => resolve(String(r.result).split(',')[1] || '');
    r.onerror = () => reject(new Error('FileReader failed'));
    r.readAsDataURL(f);
  });
}
const out = {};
const g = await eda.pcb_ManufactureData.getGerberFile(
  'wishforge-buck-boost_Gerber', false, 'mm',
  { integerNumber: 4, decimalNumber: 5 },
  { metallicDrillingInformation: true, nonMetallicDrillingInformation: true,
    drillTable: true, flyingProbeTestingFile: false });
if (!g) throw new Error('getGerberFile returned undefined');
out.gerber = { name: g.name, size: g.size, b64: await b64(g) };
const b = await eda.pcb_ManufactureData.getBomFile('wishforge-buck-boost_BOM', 'xlsx');
if (!b) throw new Error('getBomFile returned undefined');
out.bom = { name: b.name, size: b.size, b64: await b64(b) };
try {
  const p = await eda.pcb_ManufactureData.getPickAndPlaceFile('wishforge-buck-boost_PnP');
  if (p) out.pnp = { name: p.name, size: p.size, b64: await b64(p) };
  else out.pnp = null;
} catch (e) { out.pnpErr = String(e && e.message || e); }
return out;