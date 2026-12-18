# F-13-stale-propagation-design-lock

- 现象：H4 设计修订后 P5-07（design:1）仍 pending 未标 stale
- 根因：_mark_stale_downstream 只比较 scheme 锁；h4 根本不调用它
- 修复：泛化为双锁传播 versions{scheme,design}；h4 合并后调用；活板实证 P5-07 标 stale
- 证据：selftest 100 绿含新回归 test_h4_revision_bumps_lock_and_marks_stale
- 日期：2026-12-18
- 状态：fixed（回归/真机实证见证据）
