"""ID 链引用完整性：需求→决策→模块/器件→预期网络→控制链。首版用文件内 ID 实现。

结构先于语义：引用不存在、引脚挂空、控制链网络未声明，都在合并前拦截。
"""


def check_id_chain(design: dict, requirement_ids: set[str], decision_ids: set[str],
                   evidence_ids: set[str] | None = None, decisions: list | None = None) -> list[str]:
    errors = []
    for r in design.get("requirement_refs", []):
        if r not in requirement_ids:
            errors.append(f"需求引用不存在: {r}")
    for d in design.get("decision_refs", []):
        if d not in decision_ids:
            errors.append(f"决策引用不存在: {d}")
    if decisions:
        for dec in decisions:
            for r in dec.get("requirement_refs", []):
                if r not in requirement_ids:
                    errors.append(f"决策 {dec.get('decision_id')} 需求引用不存在: {r}")
    for net in design.get("expected_netlist", []):
        if not isinstance(net, dict):
            continue
        for d in net.get("decision_refs", []):
            if d not in decision_ids:
                errors.append(f"网络 {net.get('net')} 决策引用不存在: {d}")
    if evidence_ids is not None:
        for dev in design.get("devices", []):
            if not isinstance(dev, dict):
                continue
            er = dev.get("evidence_ref")
            if er and er not in evidence_ids:
                errors.append(f"器件 {dev.get('refdes')} 证据引用不存在: {er}")

    devices = {d.get("refdes"): d for d in design.get("devices", []) if isinstance(d, dict)}
    nets = {n.get("net") for n in design.get("expected_netlist", []) if isinstance(n, dict)}
    for net in design.get("expected_netlist", []):
        if not isinstance(net, dict):
            continue
        for pin in net.get("pins", []):
            if not isinstance(pin, dict):
                continue
            dev = pin.get("device")
            if dev not in devices:
                errors.append(f"网络 {net.get('net')} 引用不存在器件: {dev}")
            elif pin.get("pin") not in (devices[dev].get("pins") or {}):
                errors.append(f"网络 {net.get('net')} 器件 {dev} 引脚不存在: {pin.get('pin')}")
    for ln in (design.get("control_chain") or {}).get("links", []):
        if not isinstance(ln, dict):
            continue
        n = ln.get("net")
        if n and n != "INTERNAL" and n not in nets:
            errors.append(f"控制链网络未在预期网表声明: {n}")
        dr = ln.get("device_ref")
        if dr and dr not in devices:
            errors.append(f"控制链引用不存在器件: {dr}")
    return errors