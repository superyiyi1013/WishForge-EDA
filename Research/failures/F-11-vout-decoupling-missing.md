# F-11-vout-decoupling-missing

- 现象：I002：VOUT（RS1 后端子轨）无对地电容
- 根因：COUT_HF1/2 都接 VOUT_PWR、CIN4 跨 VOUT_PWR/VOUT 非对地——真设计缺陷而非施工缺陷
- 修复：走正式修订链：design v2（COUT_HF2 pin1 改 VOUT）+ revisions 留痕；P4-08 提案+gate H4 带信封合并；P5-09 重施工
- 证据：intent 0 err；客户端网表零差 298/298
- 日期：2026-12-18
- 状态：fixed（回归/真机实证见证据）
