"""F-18 固化回归：离线布线器输出的 clearance 与连通不变量（离线、不碰客户端）。

连通判据镜像本地 DRC（lib/drc.js connected）：
- track-track：同层且线段相交/端点相接；
- track-pad：同层且 track 端点落在 pad 矩形内；
- track-via：过孔心精确落在 track 线段上（<0.001mil），层不限（过孔穿层）；
- pad-via：过孔心落在 pad 矩形内。
clearance：同层异网铜（track 半宽外延矩形 / via 半径）间隙 >= CLR。
"""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

MOD = Path(__file__).resolve().parents[1] / "src" / "wishwright" / "scaffold" / "route_pcb.py"
spec = importlib.util.spec_from_file_location("route_pcb", MOD)
rp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rp)


def seg_rect_dist(s, r):
    (x1, y1), (x2, y2) = s
    rx1, ry1, rx2, ry2 = r
    dx = max(rx1 - max(x1, x2), min(x1, x2) - rx2, 0)
    dy = max(ry1 - max(y1, y2), min(y1, y2) - ry2, 0)
    return (dx * dx + dy * dy) ** 0.5


def point_seg_dist(p, s):
    (x, y), ((x1, y1), (x2, y2)) = p, s
    vx, vy = x2 - x1, y2 - y1
    L = vx * vx + vy * vy
    t = 0 if L == 0 else max(0, min(1, ((x - x1) * vx + (y - y1) * vy) / L))
    return ((x - x1 - t * vx) ** 2 + (y - y1 - t * vy) ** 2) ** 0.5


def segs_touch(a, b):
    for p in (a[0], a[1]):
        if point_seg_dist(p, b) < 1e-6:
            return True
    for p in (b[0], b[1]):
        if point_seg_dist(p, a) < 1e-6:
            return True
    return False


class TestRouterInvariants(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory(prefix="wf-route-")
        self.addCleanup(self.td.cleanup)
        pads = [
            ("R1", "1", "A", 100, 100), ("R1", "2", "B", 140, 100),
            ("R2", "1", "A", 300, 200), ("R2", "2", "B", 340, 200),
        ]
        geom = {"units": "mil", "parts": [], "footprints": [
            {"ref": r, "bbox": {"x1": -30, "y1": -15, "x2": 50, "y2": 15},
             "pads": [{"num": n, "net": net, "at": [0, 0], "width": 20, "height": 20,
                       "layer": 1, "boardAt": [x, y]}
                      for (rr, n, net, x, y) in pads if rr == r]}
            for r in ("R1", "R2")]}
        recipe = {"board": {"width": 440, "height": 300},
                  "pcb": {"place": {"R1": [100, 100, 0], "R2": [300, 200, 0]}}}
        self.gp = Path(self.td.name) / "g.json"
        self.rp_ = Path(self.td.name) / "r.json"
        self.op = Path(self.td.name) / "o.json"
        self.gp.write_text(json.dumps(geom), encoding="utf-8")
        self.rp_.write_text(json.dumps(recipe), encoding="utf-8")
        rp.main(str(self.rp_), str(self.gp), str(self.op))
        self.out = json.loads(self.op.read_text(encoding="utf-8"))
        self.pads = pads

    def test_no_unrouted_and_clearance(self):
        tracks = self.out["pcb"]["tracks"]
        vias = self.out["pcb"]["vias"]
        self.assertTrue(tracks, "fixture 应产出铜")
        segs = []
        for t in tracks:
            for a, b in zip(t["points"], t["points"][1:]):
                segs.append((t["net"], t["layer"], t["width"], (a, b)))
        for i in range(len(segs)):
            for j in range(i + 1, len(segs)):
                n1, l1, w1, s1 = segs[i]
                n2, l2, w2, s2 = segs[j]
                if n1 == n2 or l1 != l2:
                    continue
                r1 = (min(s1[0][0], s1[1][0]) - w1 / 2, min(s1[0][1], s1[1][1]) - w1 / 2,
                      max(s1[0][0], s1[1][0]) + w1 / 2, max(s1[0][1], s1[1][1]) + w1 / 2)
                r2 = (min(s2[0][0], s2[1][0]) - w2 / 2, min(s2[0][1], s2[1][1]) - w2 / 2,
                      max(s2[0][0], s2[1][0]) + w2 / 2, max(s2[0][1], s2[1][1]) + w2 / 2)
                gap = seg_rect_dist(((r1[0], r1[1]), (r1[2], r1[3])), r2) if False else \
                    max(r2[0] - r1[2], r1[0] - r2[2], r2[1] - r1[3], r1[1] - r2[3], 0)
                self.assertGreaterEqual(gap, rp.CLR - 1e-6, f"{n1}/{n2} clearance {gap}")
        for v in vias:
            for n, l, w, s in segs:
                if n == v["net"]:
                    continue
                d = point_seg_dist(v["at"], s) - v["diameter"] / 2 - w / 2
                self.assertGreaterEqual(d, rp.CLR - 1e-6, f"via/{n} clearance {d}")

    def test_connectivity_mirrors_local_drc(self):
        tracks = self.out["pcb"]["tracks"]
        vias = self.out["pcb"]["vias"]
        for net in ("A", "B"):
            items = [("pad", 1, (x, y), 20, 20) for (r, n, nt, x, y) in self.pads if nt == net]
            items += [("via", 12, tuple(v["at"]), v["diameter"], 0) for v in vias if v["net"] == net]
            tsegs = []
            for t in tracks:
                if t["net"] != net:
                    continue
                for a, b in zip(t["points"], t["points"][1:]):
                    tsegs.append((t["layer"], (tuple(a), tuple(b))))
            items += [("track", l, s, 0, 0) for l, s in tsegs]
            parent = list(range(len(items)))

            def find(i):
                while parent[i] != i:
                    parent[i] = parent[parent[i]]
                    i = parent[i]
                return i

            def conn(a, b):
                ka, la, ga, wa, ha = a
                kb, lb, gb, wb, hb = b
                if not (la == lb or la == 12 or lb == 12):
                    return False
                if ka == "track" and kb == "track":
                    return segs_touch(ga, gb)
                if ka == "track" or kb == "track":
                    t, o = (a, b) if ka == "track" else (b, a)
                    if o[0] == "pad":
                        x, y = o[2]
                        return any(abs(px - x) <= o[3] / 2 and abs(py - y) <= o[4] / 2
                                   for px, py in t[2])
                    return point_seg_dist(o[2], t[2]) < 1e-3
                if ka == "pad" and kb == "pad":
                    return False
                p, o = (a, b) if ka == "pad" else (b, a)
                return abs(o[2][0] - p[2][0]) <= p[3] / 2 and abs(o[2][1] - p[2][1]) <= p[4] / 2
            for i in range(len(items)):
                for j in range(i + 1, len(items)):
                    if conn(items[i], items[j]):
                        parent[find(i)] = find(j)
            groups = {find(i) for i in range(len(items))}
            self.assertEqual(len(groups), 1, f"net {net} 未全连通: {len(groups)} groups")


if __name__ == "__main__":
    unittest.main()