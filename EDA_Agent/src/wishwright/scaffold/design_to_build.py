"""P5 转换层：design.json（H4 锁定）→ easyeda-eprj3-skill build recipe。

规则（可复现、可评审）：
- 有 lib_id(Cxxxx) 的器件走 ic+lcsc（客户端解析官方符号/封装），pins 原样透传，autoNC 补未用脚。
- 无源器件符号用预置 RES/CAP/IND/TEST_POINT；开关/连接器/排针用 inline 符号（脚位按 design pins）。
- 预置封装缺口（C0805/C1206/C1210/R2512/L1008/铝电解/排针/轻触/测试点/端子）以 inline 封装补齐，
  数值为 IPC-7351B 名义 land pattern（转换器声明），实物以客户端/厂商推荐复核。
- 分页：1 POWER / 2 CONTROL / 3 SENSE / 4 AUX（blocks[].sheet）。
- 几何（sch/pcb）不由本脚本生成：先 --geometry 取真实引脚坐标，再由 author_geometry.py 编写。
用法：python design_to_build.py <design.json> <out recipe.json>
"""
import json
import sys
from pathlib import Path

SHEETS = {
    1: ["U1", "Q1", "Q2", "Q3", "Q4", "L1", "RS1", "RS2",
        "CI1", "CI2", "CI3", "CI4", "CI5", "CI6",
        "CO1", "CO2", "CO3", "CO4", "CO5", "CO6", "CO7", "CO8",
        "CB1", "CB2", "CB3", "CVBAT", "CVBUS", "CVCC", "CVDRV", "CBT1", "CBT2",
        "RC1", "CC1", "CDITH", "CACIN", "RG1", "RG2", "RG3", "RG4",
        "RSN1", "RSN2", "CSN1", "CSN2", "CIN3", "CIN4",
        "CIN_HF1", "CIN_HF2", "COUT_HF1", "COUT_HF2",
        "J1", "J2", "TP1", "TP2", "TP3", "TP4", "TP5"],
    2: ["U2", "CU2A", "CU2B", "CU2C", "CU2D", "CU2E", "CVDDA1", "CVDDA2",
        "CNRST", "RNRST", "RBOOT", "RNTC", "CNTC", "RT1", "RA3", "RA4",
        "RP1", "RP2", "RCE", "RPSTOP", "RINT", "RINDET",
        "SW1", "SW2", "SW3", "SW4", "J3", "J4"],
    3: ["U3", "U4", "CU3", "CU4", "RS1P", "RS1N", "RS2P", "RS2N", "CSNS1", "CSNS2"],
    4: ["U5", "L2", "CAUX_IN1", "CAUX_IN2", "CAUX_O1", "CAUX_O2", "CBOOT",
        "RAUX_T", "RAUX_B", "REN"],
}
SHEET_TITLES = {1: "POWER", 2: "CONTROL", 3: "SENSE", 4: "AUXPWR"}
# F-15：Windows 保留设备名（AUX/CON/PRN/NUL/COMn/LPTn）做页名会生成 aux.esch2 这类
# Win32 无法打开的文件（git/资源管理器报 ENOENT，客户端 libuv 因 \\?\ 前缀侥幸可写）。
WIN_RESERVED = {"aux", "con", "prn", "nul"} | {f"com{i}" for i in range(1, 10)} \
    | {f"lpt{i}" for i in range(1, 10)}
for _t in SHEET_TITLES.values():
    if _t.lower() in WIN_RESERVED:
        raise SystemExit(f"页名撞 Windows 保留设备名: {_t}")

# inline 封装：IPC-7351B 名义 land pattern（mil）。pads=[num,x,y,w,h,drill?]
FP = {
    "C0805": {"pads": [[1, -35, 0, 51, 57], [2, 35, 0, 51, 57]], "outline": [-40, -30, 40, 30]},
    "C1206": {"pads": [[1, -55, 0, 63, 71], [2, 55, 0, 63, 71]], "outline": [-63, -32, 63, 32]},
    "C1210": {"pads": [[1, -55, 0, 63, 106], [2, 55, 0, 63, 106]], "outline": [-63, -50, 63, 50]},
    "R2512": {"pads": [[1, -110, 0, 71, 134], [2, 110, 0, 71, 134]], "outline": [-124, -63, 124, 63]},
    "L1008": {"pads": [[1, -43, 0, 55, 87], [2, 43, 0, 55, 87]], "outline": [-50, -40, 50, 40]},
    "CAP-SMD_BD6.3": {"pads": [[1, -146, 0, 80, 70], [2, 146, 0, 80, 70]], "outline": [-130, -130, 130, 130]},
    "HDR-TH_4P": {"pads": [[1, -150, 0, 66, 66, 39.4], [2, -50, 0, 66, 66, 39.4],
                          [3, 50, 0, 66, 66, 39.4], [4, 150, 0, 66, 66, 39.4]],
                  "outline": [-175, -50, 175, 50]},
    "SW-SMD_6x6": {"pads": [[1, -118, -69, 60, 50], [2, -118, 69, 60, 50],
                           [3, 118, -69, 60, 50], [4, 118, 69, 60, 50]],
                   "outline": [-118, -118, 118, 118]},
    "TP-1.0": {"pads": [[1, 0, 0, 40, 40]], "outline": [-20, -20, 20, 20]},
    "CONN-TH_2P": {"pads": [[1, -100, 0, 118, 118, 51.2], [2, 100, 0, 118, 118, 51.2]],
                   "outline": [-150, -100, 150, 100]},
}
PRESET_FP = {"C0603", "R0603", "C0402", "R0402", "L0603", "L0402", "LED0603"}


def geometry_guard(design: dict, recipe: dict) -> list:
    """F-26：复用既有几何前必须校验器件集一致，否则拒用。

    几何是按"某一套器件"评审过的，器件集合一变，旧坐标会静默错位——比直接报错更危险。
    返回软告警（无源件引脚数不符）；位号集合不一致是硬错，直接 SystemExit。
    """
    devs = {d["refdes"]: d for d in design.get("devices", []) if isinstance(d, dict)}
    parts = {p.get("id"): p for p in recipe.get("parts", []) if isinstance(p, dict)}
    missing = sorted(set(devs) - set(parts))
    extra = sorted(set(parts) - set(devs))
    if missing or extra:
        raise SystemExit(f"几何复用不成立：设计↔配方器件集不一致 missing={missing} extra={extra}")
    problems = []
    for ref, d in devs.items():
        lib = str(d.get("lib_id", ""))
        if lib.startswith("C") and lib[1:].isdigit():
            continue  # 系统库器件由 autoNC 补脚，脚数天然不等
        want, got = len(d.get("pins") or {}), len(parts[ref].get("pins") or {})
        if want and got and want != got:
            problems.append(f"{ref}: 设计 {want} 脚 vs 配方 {got} 脚")
    return problems


def fp_key(package: str) -> str:
    for k in FP:
        if package.startswith(k):
            return k
    return package


def convert(design: dict) -> dict:
    # F-08：devices[].pins 是脚名/角色表；真 pin→net 唯一真相源是 expected_netlist。
    netmap = {}
    for n in design["expected_netlist"]:
        for pin in n["pins"]:
            # F-10：客户端 PCB 侧网络名大写化；recipe 统一大写，验收比对按大写映射
            netmap.setdefault(pin["device"], {})[pin["pin"]] = n["net"].upper()
    sheet_of = {ref: s for s, refs in SHEETS.items() for ref in refs}
    parts, blocks = [], []
    for s in sorted(SHEETS):
        blocks.append({"title": SHEET_TITLES[s], "sheet": s, "parts": list(SHEETS[s])})
    for dev in design["devices"]:
        ref = dev["refdes"]
        pins = dict(netmap.get(ref, {}))
        if not dev.get("lib_id", "").startswith("C"):
            for num in dev["pins"]:
                pins.setdefault(num, "NC")
        p = {"id": ref, "pins": pins}
        if dev.get("value"):
            p["value"] = dev["value"]
        if dev.get("lib_id", "").startswith("C") and dev["lib_id"][1:].isdigit():
            p["ic"] = dev["mpn"]
            p["lcsc"] = dev["lib_id"]
            p["autoNC"] = True
        else:
            pkg = dev["package"]
            if ref.startswith(("R", "RT")):
                p["symbol"] = "RES"
            elif ref.startswith("C"):
                p["symbol"] = "CAP"
            elif ref.startswith("L"):
                p["symbol"] = "IND"
            elif ref.startswith("TP"):
                p["symbol"] = "TEST_POINT"
            elif ref.startswith("SW"):
                p["symbol"] = {"name": "SW_4P", "designator": "SW",
                               "pins": [f"{n}:{n}" for n in sorted(dev["pins"], key=int)]}
            elif ref.startswith("J"):
                n = len(dev["pins"])
                p["symbol"] = {"name": f"HDR_{n}P", "designator": "J",
                               "pins": [f"{i}:{i}" for i in sorted(dev["pins"], key=int)]}
            else:
                raise SystemExit(f"未知符号类别: {ref}")
            preset = dev.get("lib_id", "")
            if preset.startswith("preset:") and preset[7:] in PRESET_FP:
                p["footprint"] = preset[7:]
            else:
                k = {"SW": "SW-SMD_6x6", "TP": "TP-1.0", "CB": "CAP-SMD_BD6.3"}.get(ref[:2])
                if ref.startswith("J"):
                    k = "CONN-TH_2P" if len(dev["pins"]) == 2 else "HDR-TH_4P"
                k = k or fp_key(pkg)
                if k in PRESET_FP:
                    p["footprint"] = k
                elif k in FP:
                    p["footprint"] = {"name": k, "designator": ref.rstrip("0123456789") or "U",
                                      "pads": FP[k]["pads"], "outline": FP[k]["outline"]}
                else:
                    raise SystemExit(f"封装缺口未覆盖: {ref} {pkg}")
        if ref.startswith("C") and not ref.startswith("CBOOT"):
            p["polarity"] = {"1": "+", "2": "-"}
        parts.append(p)
    missing = set(sheet_of) ^ {d["refdes"] for d in design["devices"]}
    if missing:
        raise SystemExit(f"分页与器件表不一致: {sorted(missing)}")
    return {
        "name": "wishforge-buck-boost",
        "sheetNames": [SHEET_TITLES[s] for s in sorted(SHEETS)],
        "sheets": len(SHEETS),
        "notes": [
            "愿望探针交付板：SC8815 四开关升降压 + STM32 监督 + INA226 双侧采样 + TPS54202 辅助 3.3V。",
            "来源：01-baseline/04-design/design.json（H4 merged v2）经 design_to_build.py 转换；网表以 expected_netlist 为验收基准。",
            "inline 封装为 IPC-7351B 名义 land pattern（转换器声明），实物以客户端/厂商推荐复核。",
            "轻触按键开关对为 1+3（1/2 同端陷阱，F-05b）；DNP 器件 pins 保留 NC 不连线。",
        ],
        "board": {"width": 3543, "height": 2953, "layers": 4},
        "powers": {"GND": "down", "VIN": "up", "VOUT": "up", "3V3": "up", "VCC": "up"},
        "blocks": blocks,
        "parts": parts,
        "expect": {
            "decoupling": True,
            "divider": [{"input": "3V3", "output": "FB_AUX", "top": "RAUX_T", "bottom": "RAUX_B",
                         "ratio": 45.3 / 55.3, "tol": 0.02, "vref": 0.596, "vtol": 0.02}],
        },
    }


if __name__ == "__main__":
    argv = sys.argv[1:]
    recipe_in = None
    if "--recipe" in argv:
        i = argv.index("--recipe")
        recipe_in = Path(argv[i + 1])
        del argv[i:i + 2]
    src, dst = Path(argv[0]), Path(argv[1])
    design = json.loads(src.read_text(encoding="utf-8"))
    if recipe_in:
        warns = geometry_guard(design, json.loads(recipe_in.read_text(encoding="utf-8")))
        if warns:
            print("geometry 告警:", warns)
    recipe = convert(design)
    dst.write_text(json.dumps(recipe, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"recipe: {len(recipe['parts'])} parts, {len(recipe['blocks'])} sheets -> {dst}")