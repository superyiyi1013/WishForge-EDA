#!/usr/bin/env python3
"""WishForge 启动器（仓库根运行）：python EDA_Agent/wf.py <command> ...

把 EDA_Agent/src 加入 sys.path 后调用 wishwright CLI。零第三方依赖。
"""
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent / "src"
sys.path.insert(0, str(SRC))

from wishwright.__main__ import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())