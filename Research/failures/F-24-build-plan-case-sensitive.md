# F-24 build_plan 校验区分大小写，与 recipe/读回的统一大写归一冲突

## 现象
P5 第一次 accept 被判 `return_upstream`：
`批次引用未声明网络: ['INTN', 'NCE']`。
批次计划是按 F-10 的"客户端网表大写化"口径写的（INTN/NCE），设计网表原文是 `INTn` / `nCE`。

## 复现命令
```
python EDA_Agent/wf.py accept --slug _engine --wp <P5 wp> --result <pass> --design <plan 用大写网络名>
# → {"status":"return_upstream","design_check":{"gap":{"field":"expected_nets","reason":"批次引用未声明网络: ['INTN', 'NCE']"}}}
```

## 根因
`dispatch._check_build_plan()` 里是 `bad = [n for b in batches for n in b.expected_nets if n not in nets]`，
`nets` 取自 design.expected_netlist 的**原样字符串**，没有 upper()。
而同一条链路的其它环节都做了归一：`design_to_build` 把网络名 `.upper()` 写进 recipe，
零差比对也按 upper 比。于是"按客户端口径写计划"反而过不了计划校验。

## 影响面
只要设计里有混合大小写网络（nCE/INTn 这种低有效信号命名很常见），P5 批次计划就永远过不了门；
更坏的是修法有两种（改设计命名 / 改计划拼写），人容易选错方向，把设计真相改坏。

## 本轮处置
保留 design 原拼写重写批次计划（绕法），重新派工 P5-06 后通过；
并在 failures 里记明"归一只应发生在转换/比对层，校验层必须容忍两种拼写"。
第二轮落点：`_check_build_plan` 改 upper 集合比对 + 回归用例（nCE/INTn 混合命名先红）。