# Tasks — visa-rules-eval

> 纯评估 change（P3）：主体是正式评估记录，大概率降级关单。无 pytest/build 需求。

## 1. 评估记录

- [ ] 1.1 撰写 `docs/nightly/evaluations/task-visa-rules-eval-2026-11-22.md`：
  - 数据源矩阵（静态规则库 / 官方 API / 政府官网人工维护 / 同行 Everway 参考）；
  - 误报风险分析（签证政策变更 vs 营业时间误报的后果量级差异）；
  - 维护成本估算（多国政策版本、更新周期、免责声明）；
  - 结论：降级关单（维持现状）或 限定小范围可行最小版（需用户立项）；
  - 若做则必须带「以官方为准」口径（复用 `_OFFICIAL_HINT` 模式）。
- [ ] 1.2 验证：与 11-20 G3 证据一致（grep visa 仅文案命中在案）；与 open-hours-real-eval 10-28 关单记录一致（同构困境）。

## 2. 登记

- [ ] 2.1 `docs/night-build-todo.md` §2 候选池 `task-visa-rules-eval` 标注「评估完成 → 降级关单（或最小版待立项）」+ 指向评估记录
- [ ] 2.2 （若降级关单）`openspec archive visa-rules-eval` + todo §3 登记关单记录（决策/理由/重开条件）；若评估出可行最小版 → 转正式功能立项