"""EDA 适配层 · 静态契约。

真机入口（CLI/客户端/离线工程脚本）在静态施工期**硬禁用**：调用即抛 StaticConstructionError。
OfflineDouble 是组织回归用的测试替身，只回读 fixture 回执，**不是真机 EDA，不写 .eprj3，不跑 DRC/仿真**。
二期接入 easyeda-cli / easyeda-eprj3 时，在此实现真机适配并解除禁用（需 H4 + 工程身份门）。
"""
from pathlib import Path


class StaticConstructionError(RuntimeError):
    """静态施工期禁止真机 EDA / 仿真。"""


REAL_ENABLED = False


def _guard(op: str):
    if not REAL_ENABLED:
        raise StaticConstructionError(
            f"静态施工期禁止执行真机 EDA 操作 '{op}'。二期接入官方技能并过 H4/身份门后启用。")


def project_create_verify(*a, **k):
    _guard("project_create_verify")


def page_info(*a, **k):
    _guard("page_info")


def library_resolve(*a, **k):
    _guard("library_resolve")


def schematic_batch_write(*a, **k):
    _guard("schematic_batch_write")


def netlist_readback(*a, **k):
    _guard("netlist_readback")


def drc_export(*a, **k):
    _guard("drc_export")


def run_simulation(*a, **k):
    _guard("run_simulation")


class OfflineDouble:
    """组织回归测试替身：按 fixture 返回回执，验证批次/恢复逻辑，不触碰真实工程。"""

    def __init__(self, receipts: dict | None = None):
        self.receipts = receipts or {}
        self.calls: list[str] = []

    def apply_batch(self, plan: dict, batch_id: str) -> dict:
        self.calls.append(batch_id)
        r = self.receipts.get(batch_id, {"outcome": "applied", "readback": {}, "diff": {}})
        return {"plan_id": plan.get("plan_id"), "batch_id": batch_id, **r}

    def readback(self, plan: dict) -> dict:
        self.calls.append("readback")
        return {"project_identity": plan.get("project_identity"), "nets": []}