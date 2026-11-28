# price-watch-mini Specification

## Purpose

提供「轻量价格盯梢」零凭证中间档：对用户已录入的预订金额做价格台账（合计 + 按 kind 汇总）
与变更检测（同 booking_id 金额变化 → `price.changed` 事件）。不接外部实时价
（10-10 price-alert-eval 关单结论保持）、只对用户录入金额做基线、`basis=user_entered`
诚实标注、不编造。

## ADDED Requirements

### Requirement: 价格基线

系统 SHALL 从预订台账提取每条 `{booking_id, title, kind, amount, basis=user_entered}`
基线；金额为 Null / 未录入的条目 SHALL 不进基线（不编造）。

#### Scenario: 空台账

- **WHEN** 台账无任何条目（或全部未录金额）
- **THEN** 价格快照 total=0、items=[]（不编造）

### Requirement: 变更检测与事件

同 booking_id 金额变化（old→new）SHALL 产出 `price.changed` 事件（old/new/delta +
`basis=user_entered`）；无变化 SHALL 零事件；同 booking_id 同 old→new 变化 SHALL
幂等（payload 指纹，只一条）；触点在金额落库处（update_booking_status / upsert_booking），
钩子异常 SHALL 失败静默（与 `_record_event` 同款，不阻断落库）。

#### Scenario: 改价触发

- **WHEN** 用户把某酒店预订金额从 500 改为 600
- **THEN** 产出 1 条 `price.changed` 事件（old=500/new=600/delta=100），重复改同值不重复产出

### Requirement: 快照双路径只读

`GET /trips/{id}/price-watch`（owner JWT）与 `GET /trips/share/{token}/price-watch`
（免登录只读）SHALL 返回快照 `{total, by_kind, items, last_updated}`；share 路径复用
export 脱敏契约（金额保留、无凭证）；越权与无效 token SHALL 404。

#### Scenario: 分享只读

- **WHEN** 访客用有效 share token 访问
- **THEN** 200 返回脱敏价格快照；他人 trip_id / 无效 token → 404