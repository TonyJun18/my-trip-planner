# open-slot Specification

## Purpose

提供「开放时段占位」：用户显式声明某天某时段为留白（含自由度与偏好类别），排程不硬塞站点、
质检对占用留白时段的站点产出 warning（`basis=rule_based`）。零 LLM、不打破
DrivingGate/TimeGate 确定性约束、占位是 warning 不是硬拒绝。

## ADDED Requirements

### Requirement: 开放时段占位输入

系统 SHALL 支持 `PlanRequest.open_slots`（可选列表，每项 `OpenSlot{day_offset, start,
end, flexibility: fixed|flexible, preferred_tags}`）；缺省为空列表（既有行为零变化）。
`day_offset` 相对行程首日（0 起）；越界（超出行程天数）SHALL 忽略不报错（诚实沉默）。

#### Scenario: 缺省零变化

- **WHEN** 规划请求未传 open_slots
- **THEN** 默认空列表，排程与质检行为与既有完全一致

### Requirement: 排程结构化留白

open_slot 时段 SHALL 不参与站点调度（该 day 站点序列不含留白时段内的站点），
不新增 stop 类型（避免破坏 DaySchema/StopSchema 既有契约）。

#### Scenario: 留白不塞站

- **WHEN** 某天声明 14:00-16:00 留白
- **THEN** 该时段不出现任何站点

### Requirement: 占用检测

某天站点时间与 open_slot 重叠 SHALL 产出 warning（`basis=rule_based`，suggestion
建议移出留白时段），进 `plan.warnings` + 质检 trace；`flexibility=fixed` 重叠即 warning，
`flexibility=flexible` 站点靠近留白边缘（±30min）不误报。修订后重算（revise_service
钩子，与 time_gate 同位置）。

#### Scenario: 固定留白被占用

- **WHEN** fixed 留白 14:00-16:00 内被排入 15:00 站点
- **THEN** 产出 1 条占用 warning（basis=rule_based）

#### Scenario: 弹性留白边缘

- **WHEN** flexible 留白 14:00-16:00，站点 13:45 开始
- **THEN** 不误报（±30min 边缘豁免）