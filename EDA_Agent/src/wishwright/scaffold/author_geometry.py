"""P5 几何编写：recipe + --geometry 真实引脚坐标 → sch/pcb 几何（AI 布局决策落代码）。

原理图口径：IC/器件引脚→命名短截线；电源轨每页电源 flag；跨页信号每页端口（契约要求）；
页内同名短截线按名连接（契约允许）。密集 IC 引脚标号化是工程惯例，连通性由 build 预检证明。
PCB 口径：P5 为 placed-only（原理图施工工作包口径）；P6 工作包再写铜/铺铜/自动布线并跑 routed DRC。
用法：python author_geometry.py <recipe.json> <geometry.json> <out.json>
"""
import json
import sys
from pathlib import Path

# 原理图锚点（sheet 单位，Y 向上）：IC 居中、无源网格在下、接口/按键在右
SCH_IC = {
    1: {"U1": [1500, 1600, 0], "Q1": [700, 2300, 0], "Q2": [700, 1600, 0],
        "Q3": [2300, 1600, 0], "Q4": [2300, 2300, 0], "L1": [1500, 2300, 0],
        "RS2": [400, 2700, 0], "RS1": [2600, 2700, 0],
        "J1": [200, 2700, 0], "J2": [2900, 2700, 0]},
    2: {"U2": [1500, 1600, 0], "SW1": [2700, 2300, 0], "SW2": [2700, 2000, 0],
        "SW3": [2700, 1700, 0], "SW4": [2700, 1400, 0], "J3": [2700, 1000, 0], "J4": [2700, 700, 0]},
    3: {"U3": [800, 1600, 0], "U4": [2100, 1600, 0]},
    4: {"U5": [1200, 1600, 0], "L2": [1900, 1600, 0]},
}
SCH_GRID = {1: (300, 300, 280, 180, 10), 2: (300, 300, 300, 200, 8),
            3: (300, 300, 280, 180, 8), 4: (300, 300, 280, 180, 8)}
SCH_TP = {"TP1": [1200, 2700, 0], "TP2": [1500, 2700, 0], "TP3": [1800, 2700, 0],
          "TP4": [2100, 2700, 0], "TP5": [2400, 2700, 0]}
# PCB 锚点（mil）：功率左半、控制右上、采样右中、辅助右下；连接器靠板边但留边距
PCB_IC = {
    "U1": [1100, 1700, 0], "Q1": [500, 2300, 0], "Q2": [500, 1300, 0],
    "Q3": [1700, 1300, 0], "Q4": [1700, 2300, 0], "L1": [1100, 2300, 0],
    "RS2": [300, 2650, 0], "RS1": [1900, 2650, 0],
    "CB1": [300, 1600, 0], "CB2": [1900, 2000, 0], "CB3": [1900, 1600, 0],
    "J1": [220, 2350, 0], "J2": [3300, 2750, 0],
    "U2": [2800, 2450, 0], "SW1": [3300, 2450, 0], "SW2": [3300, 2150, 0],
    "SW3": [3300, 1850, 0], "SW4": [3300, 1550, 0], "J3": [3300, 1200, 0], "J4": [3300, 900, 0],
    "U3": [2500, 1000, 0], "U4": [3000, 1000, 0],
    "U5": [2500, 480, 0], "L2": [2950, 480, 0],
    "TP1": [500, 2750, 0], "TP2": [2100, 2750, 0], "TP3": [800, 2750, 0],
    "TP4": [1400, 2750, 0], "TP5": [1100, 2750, 0],
}
PCB_GRID = {1: (200, 200, 200, 160, 9), 2: (2250, 1650, 140, 140, 6),
            3: (2250, 650, 140, 110, 8), 4: (2250, 180, 200, 120, 5)}
DIR = {0: (1, 0), 180: (-1, 0), 90: (0, 1), 270: (0, -1)}


def main(recipe_p, geom_p, out_p):
    recipe = json.loads(Path(recipe_p).read_text(encoding="utf-8"))
    geom = json.loads(Path(geom_p).read_text(encoding="utf-8"))
    sheet_of = {ref: b["sheet"] for b in recipe["blocks"] for ref in b["parts"]}
    powers = recipe["powers"]
    net_sheets = {}
    for p in recipe["parts"]:
        for net in p["pins"].values():
            if net != "NC":
                net_sheets.setdefault(net, set()).add(sheet_of[p["id"]])
    place, wires, flags, ports = {}, [], [], []
    grid_idx = {s: 0 for s in SCH_GRID}
    gparts = {g["ref"]: g for g in geom["parts"]}
    for p in recipe["parts"]:
        ref = p["id"]
        s = sheet_of[ref]
        if ref in SCH_IC.get(s, {}):
            place[ref] = SCH_IC[s][ref]
        elif ref in SCH_TP:
            place[ref] = SCH_TP[ref]
        else:
            x0, y0, dx, dy, cols = SCH_GRID[s]
            i = grid_idx[s]
            grid_idx[s] += 1
            place[ref] = [x0 + (i % cols) * dx, y0 + (i // cols) * dy, 0]
    has_at = all("sheetAt" in pin for g in geom["parts"] for pin in g["pins"])
    if has_at:
        # 构造性无冲突：逐脚搜索短截线长度，判定规则与 build 预检同源（F-09/F-10）
        def on_seg(px, py, x1, y1, x2, y2):
            if x1 == x2:
                return abs(px - x1) < 1e-6 and min(y1, y2) - 1e-6 <= py <= max(y1, y2) + 1e-6
            if y1 == y2:
                return abs(py - y1) < 1e-6 and min(x1, x2) - 1e-6 <= px <= max(x1, x2) + 1e-6
            return False

        terms = []  # (net, x, y, sheet) 引脚尖端先入表
        for g in geom["parts"]:
            for pin in g["pins"]:
                if pin["net"] != "NC":
                    terms.append((pin["net"], pin["sheetAt"][0], pin["sheetAt"][1], g["sheet"]))
        # F-12：符号体穿越/标签压件（L004/L009）与端子冲突同源拒绝
        bodies = {}
        for g in geom["parts"]:
            bx = g.get("bbox")
            if not bx:
                continue
            px, py = g["place"][0], g["place"][1]
            bodies.setdefault(g["sheet"], []).append(
                (g["ref"], px + bx["x1"], py + bx["y1"], px + bx["x2"], py + bx["y2"]))

        def seg_hits_body(x1, y1, x2, y2, s, own):
            for ref, rx1, ry1, rx2, ry2 in bodies.get(s, []):
                if min(x1, x2) < rx2 - 1e-6 and max(x1, x2) > rx1 + 1e-6 \
                        and min(y1, y2) < ry2 - 1e-6 and max(y1, y2) > ry1 + 1e-6:
                    return f"body{ref}"
            return None

        wires = []
        for g in geom["parts"]:
            s = g["sheet"]
            for pin in g["pins"]:
                net = pin["net"]
                if net == "NC":
                    continue
                x, y = pin["sheetAt"]
                ax, ay = pin["at"]
                dx, dy = (0, 1 if ay > 0 else -1) if abs(ay) > abs(ax) else (1 if ax > 0 else -1, 0)
                chosen = None
                reasons = []
                px, py = -dy, dx  # 垂直方向，用于 L 形折线候选
                cands = [[[x, y], [x + dx * L, y + dy * L]] for L in (30, 40, 50, 60, 70, 80, 90, 100, 120, 140)]
                for perp in (20, -20, 40, -40):
                    for L2 in (30, 50, 70):
                        mx, my = x + px * perp, y + py * perp
                        cands.append([[x, y], [mx, my], [mx + dx * L2, my + dy * L2]])

                def conflicts(pts):
                    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
                        hb = seg_hits_body(x1, y1, x2, y2, s, g["ref"])
                        if hb:
                            return hb
                        for tn, tx, ty, ts in terms:
                            if tn != net and ts == s and on_seg(tx, ty, x1, y1, x2, y2):
                                return f"term{tn}@{tx},{ty}"
                        for w in wires:
                            if w["net"] == net or w["sheet"] != s:
                                continue
                            for (a1, b1), (a2, b2) in zip(w["points"], w["points"][1:]):
                                for ex, ey in ((x1, y1), (x2, y2)):
                                    if on_seg(ex, ey, a1, b1, a2, b2):
                                        return f"wire{w['net']}{w['points']}"
                    ex, ey = pts[-1]
                    for ref, rx1, ry1, rx2, ry2 in bodies.get(s, []):
                        if rx1 + 1e-6 < ex < rx2 - 1e-6 and ry1 + 1e-6 < ey < ry2 - 1e-6:
                            return f"label-on-body{ref}"
                    return None

                for pts in cands:
                    r = conflicts(pts)
                    if r is None:
                        chosen = pts
                        break
                    reasons.append(r)
                if chosen is None:
                    raise SystemExit(f"无冲突短截线不存在: {g['ref']}.{pin['num']} {net} at {x},{y}; {reasons[:6]}")
                ex, ey = chosen[-1]
                wires.append({"net": net, "points": chosen, "sheet": s})
                terms.append((net, ex, ey, s))
                if net in powers:
                    flags.append({"net": net, "at": [ex, ey], "kind": powers[net], "sheet": s})
                elif len(net_sheets[net]) > 1:
                    ports.append({"net": net, "at": [ex, ey], "kind": "BI", "sheet": s})
    pcb_place = {}
    pgrid = {s: 0 for s in PCB_GRID}
    for p in recipe["parts"]:
        ref = p["id"]
        if ref in PCB_IC:
            pcb_place[ref] = PCB_IC[ref]
        else:
            s = sheet_of[ref]
            x0, y0, dx, dy, cols = PCB_GRID[s]
            i = pgrid[s]
            pgrid[s] += 1
            pcb_place[ref] = [x0 + (i % cols) * dx, y0 + (i // cols) * dy, 0]
    recipe["sch"] = {"place": place, "wires": wires, "flags": flags, "ports": ports}
    recipe["pcb"] = {"mode": "placed-only", "place": pcb_place, "tracks": [], "vias": []}
    Path(out_p).write_text(json.dumps(recipe, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    stage = "WIRES" if has_at else "PLACE"
    print(f"{stage}-PASS: {len(place)} placed, {len(wires)} stubs, {len(flags)} flags, {len(ports)} ports")


if __name__ == "__main__":
    main(*sys.argv[1:4])