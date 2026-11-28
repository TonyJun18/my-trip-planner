# preference-feedback Specification

## Purpose

给偏好画像加「行程后沉淀闭环」：行中/行后信号（rating+visited / check / skip / delay）规则式
写回偏好增量（零 LLM、防污染、可清除），并注入下次规划请求。声明（手动 PUT）与观察
（行为信号）分离，增量永不覆盖声明字段。

## ADDED Requirements

### Requirement: 信号消化

系统 SHALL 把行中/行后信号（`rating` ≥4 且 visited / `check` / `skip` / `delay`）按
站点类型与目的地主题规则式映射为偏好增量：`check` 与高分 visited → 该类 weight+；
`skip` → 该类 weight−；`delay` → 节奏信号（需松弛）。单次信号权重上限
`SIGNAL_WEIGHT_CAP=0.1`，同信号（trip_id+stop_id+kind+date 指纹）幂等只计一次。

#### Scenario: 美食打卡沉淀

- **WHEN** 用户行中 check 了 2 个美食站
- **THEN** 推断偏好 food type weight +0.2（单次 0.1 上限），下次规划请求注入含该增量

#### Scenario: 重复信号幂等

- **WHEN** 同一信号（同 trip_id+stop_id+kind+date）被重复记录
- **THEN** 只计一次增量，权重不重复累加

### Requirement: 防污染

反馈增量 SHALL 有界（单次权重上限、累计不越界），且提供清除入口（`DELETE` 重置推断段）。
声明字段（手动 PUT）SHALL 永不因反馈被覆盖（声明与观察分离）。

#### Scenario: 一键清除

- **WHEN** 用户清除反馈偏好
- **THEN** 推断段恢复为无反馈增量状态，声明字段不变

### Requirement: 钩子失败静默

`rating_service.upsert_rating` 与 `live_service` 的 check/skip/delay 核心函数挂接
反馈记录钩子 SHALL 以 try/except 包裹、失败静默降级，绝不阻断行中操作与评分。

#### Scenario: 钩子异常不阻断

- **WHEN** 反馈记录钩子抛异常
- **THEN** 行中 check/skip/delay 与评分仍成功（与 `_record_event` 同款降级）