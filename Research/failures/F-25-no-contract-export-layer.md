# F-25 输出契约六目录无导出层，交付靠人工搬运

## 现象
迭代契约要求每轮项目目录为
`Output\it<NN>-rN-buck-boost\{01-requirements,02-system,03-verify,04-design,05-eda,06-review}`，
而引擎 `layout.py` 只会建 `00-board.json / 01-baseline{01-requirement,02-decisions,03-scheme,04-design}
/ 02-evidence / 03-tasks / 04-eda / 05-delivery / 06-revision`。
两套编号不重合（引擎 04-eda vs 契约 05-eda；引擎 01-baseline/01-requirement vs 契约 01-requirements），
`wf.py init` 跑完，契约六目录一个都没生成。

## 复现命令
```
python EDA_Agent/wf.py init --slug _engine --root Output\it01-r1-buck-boost --mode new --auto --envelope ...
# → 生成 01-baseline/02-evidence/03-tasks/04-eda/05-delivery/06-revision；01-requirements 等六目录不存在
```

## 根因
引擎的目录真相源是 `layout.py`（板内流水线顺序），迭代交付契约是另一套对外编号；
两者之间没有映射层，也没有"交付面只允许一个 .eprj3"的收敛动作。上一轮（c7）靠手工整理 05-delivery，
本轮同样是手工：先建六目录，最后人工把 01-baseline→01-requirements、03-scheme→02-system 等复制过去。

## 影响面
每次迭代都要人工对表，容易漏搬（尤其 03-verify / 06-review 这类引擎没有对应槽位的目录）；
"05-eda 内只允许一个 .eprj3"也没有任何检查，过程板一旦误入交付目录不会被拦。

## 本轮处置
手工建目录 + 轮末人工导出，并在 round1 验收表里注明"导出为人工步骤"。
第二轮落点：`scaffold/export_contract.py`（engine 板目录 → 六编号目录的确定性映射 +
05-eda 单工程断言 + 过程板拒入），回归用例锁映射表与拒入规则。