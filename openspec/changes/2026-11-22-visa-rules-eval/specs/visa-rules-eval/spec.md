# visa-rules-eval Specification

## Purpose

为「签证/护照规则检查」产出一份正式评估记录：数据源矩阵 + 误报风险 + 维护成本 + 结论
（大概率降级关单；若意外发现低成本路线则记录可行最小版待用户立项）。纯评估 change，
无功能产出。

## ADDED Requirements

### Requirement: 评估记录完整性

系统 SHALL 交付 `docs/nightly/evaluations/task-visa-rules-eval-2026-11-22.md`，包含：
①数据源矩阵（静态规则库 / 官方 API / 政府官网人工维护 / 同行参考）；②误报风险分析
（签证政策变更的后果量级 vs 营业时间误报）；③维护成本估算；④结论（降级关单或
限定小范围最小版）；⑤诚实口径要求（若做必带「以官方为准」，复用 `_OFFICIAL_HINT` 模式）。

#### Scenario: 评估记录存在

- **WHEN** 评估完成
- **THEN** 评估记录在案，四要素（矩阵/风险/成本/结论）齐全

### Requirement: 与既有结论一致

评估 SHALL 与 11-20 G3 证据一致（grep visa 仅文案命中）、与 open-hours-real-eval
（10-28 关单）同构结论一致（静态表 vs 真实源困境）；todo 候选池 SHALL 标注评估完成
（降级关单或转立项）。

#### Scenario: 关单登记

- **WHEN** 结论为降级关单
- **THEN** todo §2 标注 + §3 登记（决策/理由/重开条件）