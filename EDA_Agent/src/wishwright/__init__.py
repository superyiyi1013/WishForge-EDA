"""WishForge-EDA 工程组织运行时（静态施工版，零第三方依赖）。

边界：只做组织、契约、状态、离线检查与样例回归。
禁止运行真机 EDA（CLI/客户端）与仿真验证；eda.adapter 真机入口硬禁用。
"""
__version__ = "0.1.0-static"