# 红→绿证据（ITER-01 防线回归）

## 1. 红：能力不存在（F-20 / F-21 / F-25 及 netdiff、export_contract）

修前在 `e2f3c94` 上跑新回归文件：

```text
> python -X utf8 EDA_Agent/wf.py selftest
ImportError: cannot import name 'netdiff' from 'wishwright.checks'
Ran 107 tests in 0.4s
FAILED (errors=1)
```

新模块不存在 → 17 条一次性无法加载。这类红证只能证明"能力为零"，不能证明断言抓得住行为错误，
所以下面再补行为级红证。

## 2. 红：有对象但行为错（F-22 / F-23 / F-24 / F-26）

方法：`git worktree add --detach %TEMP%\wf_old_e2f3c94 e2f3c94`，把只依赖旧对象的 4 条用例拷进去跑
（文件 `test_iter01_red.py`，内容等价于 `test_iter01_defenses.py` 的 TC-08/09/10/13）。

```text
> python -X utf8 -m unittest discover -s EDA_Agent\tests -p "test_iter01_red.py" -v
...
RuntimeError: build.js 无 JSON 输出: created x
ERROR: test_missing_part_rejected  -> AttributeError: module 'wishwright.scaffold.design_to_build'
       has no attribute 'geometry_guard'
FAIL:  test_case_insensitive      -> AssertionError: 'return_upstream' != 'pass'
       {'status': 'return_upstream', 'gap': {'field': 'expected_nets',
        'reason': "批次引用未声明网络: ['NCE']"}}
Ran 4 tests in 0.030s
FAILED (failures=1, errors=3)
```

4/4 红，失败原因与 F-22/F-23/F-24/F-26 的根因一一对应：
- preflight 不存在 → `AttributeError`（ClientNotFound 前移到入口）
- build 的 `_node` 把文本 stdout 当 JSON → `RuntimeError`（应读 `--report`）
- `_check_build_plan` 原样比网名 → `return_upstream`（应 upper 归一）
- `geometry_guard` 不存在 → `AttributeError`

## 3. 绿：同一批断言在新引擎上通过

```text
> python -X utf8 EDA_Agent/wf.py selftest
Ran 123 tests in 5.9s
OK (skipped=1)
```

17 条新回归全绿，总数 106 → 123，skipped 1 是 `WF_REAL`（需要真客户端的集成用例，默认跳过）。

## 4. 绿：端到端复验（r2 热跑，非单测）

`wf.py netdiff` 判 `match=true`，pins 298 / NC 38；P5 accept pass（说明 `netdiff.json` 证据链真被消费）；
`export_contract` 导出 6 目录、05-eda 单 `.eprj3`（说明 F-25 的交付层在工作）。