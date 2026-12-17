"""把 EDA_Agent/src 加入 sys.path，供测试导入 wishwright。"""
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))