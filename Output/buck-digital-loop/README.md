# Buck 数字闭环演示板（静态 fixture）

本板由 `EDA_Agent/build/populate_demo_board.py` 用离线 fixture 填充，演示总规划 §9 新目录结构：
baseline（真相，过门合并）/ tasks（提案过程）/ evidence（板级证据）/ releases（不可变发布）/ eda（唯一工作工程）。

**这不是真实工程**：器件证据为 fixture 占位，未跑 EDA/仿真，eda/ 为空，releases/ 为空。
已过 H1（需求锁）→ H2S（方案锁）→ P4 设计 pass → H4（设计锁+写入授权）。P5 真机施工留待二期。
