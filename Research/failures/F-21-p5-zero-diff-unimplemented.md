# F-21 P5 出口"读回零差"无引擎实现

## 现象
stages.yaml 给 P5 的退出判据是 `diff_zero_or_expected`，但 `wf.py accept` 对 P5 只校验 build_plan
的结构与批次网络声明，**没有任何代码做 设计↔客户端读回 的逐脚比对**，也没有存放比对结果的板内位置。
本轮零差 298/298 是临时脚本（p5_verify.py）算出来的，落在 06-review/zero-diff-r1.json。

## 复现命令
```
python EDA_Agent/wf.py accept --slug _engine --wp <P5 wp> --result <pass> --design <build_plan>
# → status: pass，即使从没做过读回比对
```
把 netlist-readback.json 删掉再 accept，同样 pass。

## 根因
`_check_build_plan()` 只做 contract + 设计版本 + 批次网络三项校验；
`netlist_diff.json` 在 stages.yaml 里是 P5 输出，但 runtime 里没有对应生成器与校验器（F-10 只固化了
"比对要 upper 归一"这条经验，没落成代码）。

## 影响面
P5 可以把"没读回"当"零差"结案——最危险的一类假绿。第二轮若靠人记着跑脚本，等于没防线。

## 本轮处置
人工脚本取证并如实标注"引擎无实现"。第二轮落点：`checks/netdiff.py`（expected vs readback，
upper 归一、空网名=故意悬空 NC 不计差、输出 pins/miss/wrong/extra/nc/match）+ P5 accept 强制要求
netlist_diff 产物 + 回归用例（构造 miss/wrong/extra 三种反例先红）。