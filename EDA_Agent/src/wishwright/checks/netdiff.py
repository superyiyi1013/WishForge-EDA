"""读回零差判据（F-21 进化资产）：设计 expected_netlist ↔ 客户端网表逐脚比对。

口径（固化 F-10）：
- 网络名一律 upper 归一：客户端 PCB 侧大写化，设计侧可能保留 nCE/INTn 这类低有效命名。
- 客户端空网络名 = 故意悬空 NC，归入 nc_unconnected，不计差。
- 只有 miss（设计有、读回无）/ wrong（同名脚不同网）/ extra（读回多出的有网脚）算差。
"""
from __future__ import annotations


def _expected(design: dict) -> dict:
    exp = {}
    for net in design.get("expected_netlist", []) or []:
        if not isinstance(net, dict):
            continue
        name = str(net.get("net", "")).upper()
        for pin in net.get("pins", []) or []:
            if not isinstance(pin, dict):
                continue
            exp[(pin.get("device"), str(pin.get("pin")))] = name
    return exp


def _actual(netlist: dict) -> dict:
    act = {}
    for part in netlist.get("parts", []) or []:
        if not isinstance(part, dict):
            continue
        for pin, net in (part.get("pins") or {}).items():
            act[(part.get("ref"), str(pin))] = str(net or "").upper()
    return act


def diff_netlists(design: dict, netlist: dict) -> dict:
    """返回 pins/miss/wrong/extra/nc_unconnected/match。match 只由三类差决定。"""
    exp, act = _expected(design), _actual(netlist)
    miss, wrong, extra = [], [], []
    for key, net in exp.items():
        if key not in act:
            miss.append({"pin": list(key), "expected": net})
        elif act[key] != net:
            wrong.append({"pin": list(key), "expected": net, "actual": act[key]})
    for key, net in act.items():
        if key not in exp and net:
            extra.append({"pin": list(key), "actual": net})
    nc = sorted(k for k, v in act.items() if not v)
    return {
        "pins": len(exp),
        "client_pins": len(act),
        "client_parts": len(netlist.get("parts", []) or []),
        "client_nets": len({v for v in act.values() if v}),
        "miss": miss,
        "wrong": wrong,
        "extra": extra,
        "nc_unconnected": len(nc),
        "nc_pins": [list(k) for k in nc],
        "match": not (miss or wrong or extra),
    }