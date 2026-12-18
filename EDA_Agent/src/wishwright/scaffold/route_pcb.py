"""route_pcb.py — P6 离线显式布线（技能路径①：pcb.tracks/vias 进 recipe，可复现可评审）。

F-16/F-17 后取代客户端自动布线（job 空转 0 铜）。A* 网格 10mil、4 邻域、拐弯罚；
障碍=全部焊盘按"当前线宽半宽+clearance"外延（顶层）∪ 已布铜占位；底层无焊盘障碍；
豁免=本网络焊盘/过孔+起终点；层切换仅在过孔处；GND 既布链也留缝合孔供铺铜。
用法：python route_pcb.py <recipe-geom.json> <geometry2.json> <out-routed.json>
"""
import json
import sys
import heapq
from pathlib import Path

STEP = 5
CLR = 6
POWER_W = {"VIN": 100, "VOUT_PWR": 100, "VOUT": 100, "SW1": 60, "SW2": 60,
           "VCC": 10, "3V3": 10, "GND": 10}
VIA_D, VIA_DR = 24, 12


def point_seg_dist(pt, seg):
    (x, y), ((x1, y1), (x2, y2)) = pt, seg
    vx, vy = x2 - x1, y2 - y1
    L = vx * vx + vy * vy
    t = 0 if L == 0 else max(0.0, min(1.0, ((x - x1) * vx + (y - y1) * vy) / L))
    return ((x - x1 - t * vx) ** 2 + (y - y1 - t * vy) ** 2) ** 0.5


def main(recipe_p, geom_p, out_p):
    recipe = json.loads(Path(recipe_p).read_text(encoding="utf-8"))
    geom = json.loads(Path(geom_p).read_text(encoding="utf-8"))
    bw, bh = recipe["board"]["width"], recipe["board"]["height"]
    W, H = bw // STEP + 1, bh // STEP + 1
    pads = {}
    for fp in geom["footprints"]:
        for p in fp["pads"]:
            if p["net"] == "NC":
                continue
            pads.setdefault(p["net"], []).append(
                {"ref": fp["ref"], "num": p["num"], "x": p["boardAt"][0],
                 "y": p["boardAt"][1], "w": p["width"], "h": p["height"]})
    gate_nets = set()
    for net, ps in pads.items():
        refs = {p["ref"] for p in ps}
        if len(ps) == 2 and "U1" in refs and any(r.startswith("Q") for r in refs):
            gate_nets.add(net)
    width_of = lambda n: POWER_W.get(n, 15 if n in gate_nets else 10)

    all_rects = [(p["x"] - p["w"] / 2, p["y"] - p["h"] / 2,
                  p["x"] + p["w"] / 2, p["y"] + p["h"] / 2)
                 for ps in pads.values() for p in ps]

    def pad_grid(half):
        g = bytearray(W * H)
        # 预留未来 via-in-pad 半径：他网铜须离盘边 half+CLR+VIA_R，
        # 否则后续在该盘打孔必与他网铜 clearance 冲突（fixture 实证）。
        r = half + CLR + VIA_D / 2
        for (x1, y1, x2, y2) in all_rects:
            for gy in range(max(0, int((y1 - r) // STEP)), min(H, int((y2 + r) // STEP) + 1)):
                for gx in range(max(0, int((x1 - r) // STEP)), min(W, int((x2 + r) // STEP) + 1)):
                    g[gy * W + gx] = 1
        return g

    pad_grids = {w / 2: pad_grid(w / 2) for w in set(POWER_W.values()) | {10, 15}}
    #  steering：器件体 bbox+30mil 内加代价，引导走器件间通道而非穿焊盘场
    pen = bytearray(W * H)
    for fp in geom["footprints"]:
        px, py, _ = recipe["pcb"]["place"][fp["ref"]]
        bb = fp["bbox"]
        x1, y1 = px + bb["x1"] - 30, py + bb["y1"] - 30
        x2, y2 = px + bb["x2"] + 30, py + bb["y2"] + 30
        for gy in range(max(0, int(y1 // STEP)), min(H, int(y2 // STEP) + 1)):
            for gx in range(max(0, int(x1 // STEP)), min(W, int(x2 // STEP) + 1)):
                pen[gy * W + gx] = 1
    occ = [bytearray(W * H), bytearray(W * H)]
    area = [bytearray(W * H), bytearray(W * H)]
    marks = {}
    marks_area = {}
    m = 20 // STEP
    for layer in (0, 1):
        for gy in range(H):
            for gx in range(W):
                if gx < m or gy < m or gx > W - 1 - m or gy > H - 1 - m:
                    occ[layer][gy * W + gx] = 1
    vias = []

    def own_for(net, half):
        cells = set()
        r = half + CLR + VIA_D / 2
        for p in pads[net]:
            x1, y1 = p["x"] - p["w"] / 2 - r, p["y"] - p["h"] / 2 - r
            x2, y2 = p["x"] + p["w"] / 2 + r, p["y"] + p["h"] / 2 + r
            for gy in range(max(0, int(y1 // STEP)), min(H, int(y2 // STEP) + 1)):
                for gx in range(max(0, int(x1 // STEP)), min(W, int(x2 // STEP) + 1)):
                    cells.add(gy * W + gx)
        for v in vias:
            if v["net"] == net:
                for gy in range(int((v["at"][1] - VIA_D) // STEP), int((v["at"][1] + VIA_D) // STEP) + 1):
                    for gx in range(int((v["at"][0] - VIA_D) // STEP), int((v["at"][0] + VIA_D) // STEP) + 1):
                        if 0 <= gx < W and 0 <= gy < H:
                            cells.add(gy * W + gx)
        return cells

    def mark_seg(layer, x1, y1, x2, y2, half, net=None):
        ms = marks.setdefault(net, set()) if net else None
        ma = marks_area.setdefault(net, set()) if net else None
        r = half + CLR + (50 if half >= 30 else 5)
        ra = half
        if abs(x1 - x2) < 1e-6:
            gx = int(round(x1 / STEP))
            for gy in range(int(min(y1, y2) // STEP) - 1, int(max(y1, y2) // STEP) + 2):
                for dx in range(-int(r // STEP) - 1, int(r // STEP) + 2):
                    x = gx + dx
                    if 0 <= x < W and 0 <= gy < H:
                        occ[layer][gy * W + x] = 1
                        if ms is not None: ms.add(gy * W + x)
                        if ma is not None and abs(gy * STEP - y1) <= ra + 1 and abs(gy * STEP - y2) <= ra + 1 or (ma is not None and min(y1, y2) - ra <= gy * STEP <= max(y1, y2) + ra and abs(gx * STEP - x1) <= ra):
                            area[layer][gy * W + x] = 1
                            ma.add(gy * W + x)
        else:
            gy = int(round(y1 / STEP))
            for gx in range(int(min(x1, x2) // STEP) - 1, int(max(x1, x2) // STEP) + 2):
                for dy in range(-int(r // STEP) - 1, int(r // STEP) + 2):
                    y = gy + dy
                    if 0 <= gx < W and 0 <= y < H:
                        occ[layer][y * W + gx] = 1
                        if ms is not None: ms.add(y * W + gx)
                        if ma is not None and min(x1, x2) - ra <= gx * STEP <= max(x1, x2) + ra and abs(gy * STEP - y1) <= ra:
                            area[layer][y * W + gx] = 1
                            ma.add(y * W + gx)

    def mark_via(x, y, net=None):
        ms = marks.setdefault(net, set()) if net else None
        ma = marks_area.setdefault(net, set()) if net else None
        r = VIA_D / 2 + CLR + (50 if net in POWER_W and POWER_W[net] >= 60 else 5)
        ra = VIA_D / 2
        for layer in (0, 1):
            for gy in range(int((y - r) // STEP), int((y + r) // STEP) + 1):
                for gx in range(int((x - r) // STEP), int((x + r) // STEP) + 1):
                    if 0 <= gx < W and 0 <= gy < H:
                        occ[layer][gy * W + gx] = 1
                        if ms is not None: ms.add(gy * W + gx)
                        if ma is not None and (gx * STEP - x) ** 2 + (gy * STEP - y) ** 2 <= (ra + STEP) ** 2:
                            area[layer][gy * W + gx] = 1
                            ma.add(gy * W + gx)

    def astar(layer, sx, sy, gx_, gy_, blk, own):
        s, g = sy * W + sx, gy_ * W + gx_
        if s == g:
            return [(sx, sy)]
        open_h = [(abs(sx - gx_) + abs(sy - gy_), 0, s, -1, 0)]
        gscore = {s: 0}
        parent = {}
        exp = 0
        while open_h and exp < 2000000:
            f, cost, cur, par, b = heapq.heappop(open_h)
            if cost > gscore.get(cur, 1e18):
                continue
            exp += 1
            if cur == g:
                path = []
                n = cur
                while n != -1:
                    path.append((n % W, n // W))
                    n = parent.get(n, -1)
                return path[::-1]
            cx, cy = cur % W, cur // W
            pdx, pdy = (cx - par % W, cy - par // W) if par >= 0 else (0, 0)
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = cx + dx, cy + dy
                if not (0 <= nx < W and 0 <= ny < H):
                    continue
                ni = ny * W + nx
                if blk[ni] and ni not in own and ni != g and ni != s:
                    continue
                nb = b + (1 if par >= 0 and (dx, dy) != (pdx, pdy) else 0)
                nc = cost + 1 + (2 if nb > b else 0) + (6 if pen[ni] else 0)
                if nc < gscore.get(ni, 1e18):
                    gscore[ni] = nc
                    parent[ni] = cur
                    heapq.heappush(open_h, (nc + abs(nx - gx_) + abs(ny - gy_), nc, ni, cur, nb))
        return None

    def simplify(path):
        pts = [[x * STEP, y * STEP] for x, y in path]
        out = [pts[0]]
        for i in range(1, len(pts) - 1):
            a, b, c = out[-1], pts[i], pts[i + 1]
            if (a[0] == b[0] == c[0]) or (a[1] == b[1] == c[1]):
                continue
            out.append(b)
        out.append(pts[-1])
        return out

    tracks, fails = [], []
    DENSE = {"U1", "U3", "U4", "U5"}
    order = sorted(pads.keys(), key=lambda n: (0 if n in POWER_W and n != "GND" else
                                               1 if n != "GND" else 2, n))
    for net in order:
        ps = pads[net]
        w = width_of(net)
        # 密集 IC 信号网优先底层（顶层逃逸走廊拥塞），两端 pad 内网格点打孔换层；
        # 功率网顶层-only（底层大面积占位会堵死信号层）；GND 顶层链+缝合孔。
        bottom_first = net not in POWER_W or POWER_W[net] < 60
        rest = ps[1:]
        cur = ps[0]
        while rest:
            nxt = min(rest, key=lambda p: abs(p["x"] - cur["x"]) + abs(p["y"] - cur["y"]))
            rest.remove(nxt)
            w_seg = min(w, 10) if (cur["ref"] in DENSE or nxt["ref"] in DENSE) else w
            half = w_seg / 2
            own = own_for(net, half)
            # 焊盘障碍豁免本网络盘；已布铜占位只豁免本网络铜（同网 junction 合法），
            # 绝不豁免他网铜——否则功率线会在自身盘豁免区压过他网信号线。
            pg = bytearray(pad_grids[half])
            for c in own:
                pg[c] = 0
            mk = marks.get(net, ())
            blk0 = bytearray(pg)
            for i in range(W * H):
                blk0[i] |= occ[0][i]
            blk1 = bytearray(occ[1])
            for c in mk:
                blk0[c] = 0
                blk1[c] = 0
            sx, sy = int(round(cur["x"] / STEP)), int(round(cur["y"] / STEP))
            gx_, gy_ = int(round(nxt["x"] / STEP)), int(round(nxt["y"] / STEP))
            tries = [(1, blk1), (0, blk0)] if bottom_first else [(0, blk0), (1, blk1)]
            path, layer = None, None
            for li, blk in tries:
                path = astar(li, sx, sy, gx_, gy_, blk, own)
                if path is not None:
                    layer = li + 1
                    break
            if path is None:
                fails.append(f"{net}:{cur['ref']}.{cur['num']}->{nxt['ref']}.{nxt['num']}")
                cur = nxt
                continue
            pts = simplify(path)
            # 端点取"盘内最近网格点"：顶层直接落盘连通；底层该点即过孔心，
            # 保证本地 DRC"过孔心精确在铜线上"判据，且无斜 stub。
            snap = []
            for end, p in ((0, cur), (-1, nxt)):
                best = None
                for dx in (0, -STEP, STEP):
                    for dy in (0, -STEP, STEP):
                        x, y = pts[end][0] + dx, pts[end][1] + dy
                        if abs(x - p["x"]) <= p["w"] / 2 and abs(y - p["y"]) <= p["h"] / 2:
                            best = [x, y]
                            break
                    if best:
                        break
                snap.append(best or [p["x"], p["y"]])
            pts[0], pts[-1] = snap[0], snap[1]
            if layer == 2:
                # 精确几何冲突测试（无网格量化）：过孔圆 vs 他网铜段/盘矩形
                ok = True
                for sp in snap:
                    vx, vy = sp
                    for t in tracks:
                        if t["net"] == net:
                            continue
                        for a, b in zip(t["points"], t["points"][1:]):
                            if point_seg_dist((vx, vy), (tuple(a), tuple(b))) < \
                                    VIA_D / 2 + CLR + t["width"] / 2:
                                ok = False
                    if not ok:
                        break
                    for other, ps in pads.items():
                        if other == net:
                            continue
                        for p in ps:
                            dx = max(abs(vx - p["x"]) - p["w"] / 2, 0)
                            dy = max(abs(vy - p["y"]) - p["h"] / 2, 0)
                            if (dx * dx + dy * dy) ** 0.5 < VIA_D / 2 + CLR:
                                ok = False
                        if not ok:
                            break
                    if not ok:
                        break
                if not ok:
                    fails.append(f"{net}:{cur['ref']}.{cur['num']}->{nxt['ref']}.{nxt['num']}(via-conflict)")
                    cur = nxt
                    continue
                for sp in snap:
                    vias.append({"net": net, "at": sp, "diameter": VIA_D, "drill": VIA_DR})
                    mark_via(sp[0], sp[1], net)
                own = own_for(net, half)
            tracks.append({"net": net, "layer": layer, "width": w_seg, "points": pts})
            for a, b in zip(pts, pts[1:]):
                if abs(a[0] - b[0]) < 1e-6 or abs(a[1] - b[1]) < 1e-6:
                    mark_seg(layer - 1, a[0], a[1], b[0], b[1], half, net)
                else:
                    r = half + CLR
                    for gy in range(int((min(a[1], b[1]) - r) // STEP), int((max(a[1], b[1]) + r) // STEP) + 1):
                        for gx in range(int((min(a[0], b[0]) - r) // STEP), int((max(a[0], b[0]) + r) // STEP) + 1):
                            if 0 <= gx < W and 0 <= gy < H:
                                occ[layer - 1][gy * W + gx] = 1
                                marks.setdefault(net, set()).add(gy * W + gx)
            cur = nxt
    stitch = 0
    pg_min = pad_grids[5]
    rw = (VIA_D // 2 + CLR) // STEP + 1
    for y in range(100, bh - 100, 200):
        for x in range(100, bw - 100, 200):
            gi = (y // STEP) * W + (x // STEP)
            bad = False
            for dy in range(-rw, rw + 1):
                for dx in range(-rw, rw + 1):
                    gx, gy = x // STEP + dx, y // STEP + dy
                    if 0 <= gx < W and 0 <= gy < H:
                        j = gy * W + gx
                        if area[0][j] or area[1][j] or pg_min[j]:
                            bad = True
            if bad:
                continue
            vias.append({"net": "GND", "at": [x, y], "diameter": VIA_D, "drill": VIA_DR})
            mark_via(x, y, "GND")
            stitch += 1
    recipe["pcb"] = {"mode": "routed", "place": recipe["pcb"]["place"],
                     "tracks": tracks, "vias": vias,
                     "rules": {"clearance": CLR, "trackWidth": 8, "edgeClearance": 12,
                               "minDrill": 12, "minRing": 4, "minAngle": 45,
                               "nets": {n: {"trackWidth": w} for n, w in POWER_W.items() if w >= 60}}}
    Path(out_p).write_text(json.dumps(recipe, ensure_ascii=False, indent=1) + "\n",
                           encoding="utf-8")
    print(f"ROUTED: {len(tracks)} tracks, {len(vias)} vias (stitch {stitch}), "
          f"{len(fails)} fails: {fails[:12]}")


if __name__ == "__main__":
    main(*sys.argv[1:4])