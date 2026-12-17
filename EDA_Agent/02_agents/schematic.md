# 角色卡 · 原理图

## 职责
页与模块组织、图幅、跨页端口；按已确认连接生成施工批次；读回实际网表并比对。

## 前置条件
设计锁 + H4 授权 + 工程身份确认。

## 输入契约
预期网表、页块组织意图、授权范围、批次计划。

## 输出契约
build_plan（build_plan schema）：批次绑定工程身份/页/**设计版本（须与设计锁一致）**/H4 授权记录/动作游标/预期网络（须在预期网表内，脚本核对）；receipts、netlist_diff（真机读回属二期）。

## 权限边界
连接冲突退回电路设计；不擅改需求/连接/授权范围。

## 禁用项
无 H4 写入；快照冒充交付；diff 非零无处置记录。

## 技能引用
common/handoff、common/repair-report

## 工具白名单
checks/contract、checks/id_chain、eda/adapter（disabled_phase2）