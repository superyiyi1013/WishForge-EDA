# F-20 仿真↔计算交叉验证口径不可比（上界 vs 全损）

## 现象
P3 按 RK-SIM 做交叉验证，直接拿 `simulate_steady().eta_sim` 与 `loss_breakdown().eta` 比，
三点差 4.05 / 4.09 / 5.91 个百分点，越过 <3% 判据 → 初判"仿真与计算不符"，险判 RK-SIM 红。

## 复现命令
```
python -c "import sys;sys.path.insert(0,r'...\EDA_Agent\src');from wishwright.scaffold import buck_boost as bb;print(bb.simulate_steady(11.1,24,1.0)['eta_sim'], bb.loss_breakdown(11.1,24,1.0)['eta'])"
```
（默认寄生参数，任意 buck/boost 点均复现 4–6pp 差）

## 根因
`eta_sim` 是**导通路径子集效率（上界）**，模型里不含开关/栅驱/死区/磁芯/静态损耗；
`eta` 是八分项全损效率。两者不是同一口径。改按子集口径 ρ=Pout/(Pout+cond+dcr+sense) 对比，
同三点差 −0.32 / −0.13 / −0.42pp，全部 <3pp。引擎只暴露 `eta_sim`，没有子集效率函数，
也没有把"对比基准"写进输出字段，只能靠人记得。

## 影响面
P3 交叉验证结论完全取决于口径选择，写错会把绿的判成红（本轮实际发生），
也会把"上界"当成"实测效率"往报告里搬。P3 验收、后续任何 boost/buck 计算复核都受影响。

## 本轮处置
不修引擎，改口径重算，并在 VER-IT01-R1-P3-01 的 RK-SIM conditions 里写明"子集口径 <3pp；全损口径差属上界差异不作判据"。
第二轮落点：`buck_boost.py` 增 `conduction_subset_eta()` 并把 `basis` 字段写进仿真输出 + 回归用例锁口径。