"""ID 链引用完整性：需求→决策→预期网络→器件证据。首版用文件内 ID 实现。"""


def check_id_chain(design: dict, requirement_ids: set[str], decision_ids: set[str],
                   evidence_ids: set[str] | None = None) -> list[str]:
    errors = []
    for r in design.get("requirement_refs", []):
        if r not in requirement_ids:
            errors.append(f"需求引用不存在: {r}")
    for d in design.get("decision_refs", []):
        if d not in decision_ids:
            errors.append(f"决策引用不存在: {d}")
    for net in design.get("expected_netlist", []):
        for d in net.get("decision_refs", []):
            if d not in decision_ids:
                errors.append(f"网络 {net.get('net')} 决策引用不存在: {d}")
    if evidence_ids is not None:
        for dev in design.get("devices", []):
            er = dev.get("evidence_ref")
            if er and er not in evidence_ids:
                errors.append(f"器件 {dev.get('refdes')} 证据引用不存在: {er}")
    return errors