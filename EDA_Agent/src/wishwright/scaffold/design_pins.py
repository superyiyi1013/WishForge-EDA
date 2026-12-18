"""设计契约引脚补全工具（F-05 进化资产）。

design.schema.json 中 devices[].pins 为可选，但 id_chain 校验要求网表引用的
每个引脚必须在器件 pins 表内存在——契约不一致曾导致整板网表被判"引脚不存在"。
本工具按官方引脚表（IC）与封装规则（通用件）补全 pins，并修正四脚轻触按键
同侧引脚陷阱（1/2 同端、3/4 同端，网表须用 1+3 而非 1+2）。

用法：python design_pins.py <design.json> <pin-tables.json>
"""
import json
import sys
from pathlib import Path

TWO_PIN = ("R0603", "R2512", "C0603", "C0805", "C1206", "C1210",
           "L1008", "IND-SMD", "CAP-SMD_BD")


def generic_pins(dev: dict) -> dict:
    pkg = dev.get("package", "")
    ref = dev.get("refdes", "")
    if ref.startswith("SW"):
        return {"1": "A", "2": "A", "3": "B", "4": "B"}
    if ref.startswith("TP"):
        return {"1": "T"}
    if pkg.startswith("HDR-TH_4P"):
        return {str(i): str(i) for i in range(1, 5)}
    if pkg.startswith("CONN-TH_2P"):
        return {"1": "1", "2": "2"}
    if any(pkg.startswith(p) for p in TWO_PIN):
        return {"1": "1", "2": "2"}
    raise ValueError(f"无法推断引脚: {ref} {pkg}")


def fill(design_path: Path, tables_path: Path) -> dict:
    design = json.loads(design_path.read_text(encoding="utf-8"))
    tables = json.loads(tables_path.read_text(encoding="utf-8"))
    ic_map = {}
    for key, pins in tables.items():
        if isinstance(pins, dict):
            mpn = key.rsplit("_C", 1)[0]
            ic_map[mpn] = pins
    filled = 0
    for dev in design.get("devices", []):
        if dev.get("pins"):
            continue
        mpn = dev.get("mpn", "")
        if mpn in ic_map:
            dev["pins"] = ic_map[mpn]
        else:
            dev["pins"] = generic_pins(dev)
        filled += 1
    fixed = 0
    for net in design.get("expected_netlist", []):
        for p in net.get("pins", []):
            if p["device"].startswith("SW") and p["pin"] == "2":
                p["pin"] = "3"  # 轻触按键异侧端子
                fixed += 1
    design_path.write_text(json.dumps(design, ensure_ascii=False, indent=2),
                           encoding="utf-8")
    return {"devices_filled": filled, "switch_pins_fixed": fixed}


if __name__ == "__main__":
    print(json.dumps(fill(Path(sys.argv[1]), Path(sys.argv[2])), ensure_ascii=False))