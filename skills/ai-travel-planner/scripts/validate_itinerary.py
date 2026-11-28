#!/usr/bin/env python3
"""validate_itinerary.py — AI Travel Planner 产物强校验（语言无关的最小实现）。

用法:
    python validate_itinerary.py plan.json            # 校验文件
    python validate_itinerary.py -                    # 从 stdin 读 JSON

对应契约: references/itinerary-json-schema.json（与 my-trip-planner PlanSchema 同口径）。
设计原则: 校验失败返回非零退出 + 逐条错误；extra 字段忽略不报错（与 Pydantic extra="ignore" 一致）。

标准库实现, 无第三方依赖。也可作为库导入:
    from validate_itinerary import validate_itinerary
    errors = validate_itinerary(plan_dict)
"""
from __future__ import annotations

import json
import sys
from typing import Any

STOP_TYPES = {"attraction", "food", "hotel"}
MAX_DAYS = 31
MAX_STOPS_PER_DAY = 5  # 硬规则: 每日最大站点数 (对齐 TimeGate MAX_STOPS_PER_DAY)
MAX_PLAY_MINUTES = 480  # 硬规则: 每日景点游玩总时长上限 (对齐 MAX_PLAY_MINUTES_PER_DAY)


def _err(path: str, msg: str) -> str:
    return f"{path}: {msg}"


def _check_number(v: Any, path: str, *, ge: float | None = None, le: float | None = None) -> list[str]:
    if not isinstance(v, (int, float)) or isinstance(v, bool):
        return [_err(path, f"应为数字, 实际 {type(v).__name__}")]
    if ge is not None and v < ge:
        return [_err(path, f"应 >= {ge}, 实际 {v}")]
    if le is not None and v > le:
        return [_err(path, f"应 <= {le}, 实际 {v}")]
    return []


def _check_stop(stop: Any, path: str) -> list[str]:
    errors: list[str] = []
    if not isinstance(stop, dict):
        return [_err(path, "站点应为对象")]
    if not isinstance(stop.get("name"), str) or not stop["name"].strip():
        errors.append(_err(f"{path}.name", "站点必须有非空 name"))
    elif len(stop["name"]) > 200:
        errors.append(_err(f"{path}.name", "name 超长 (>200)"))
    stype = stop.get("type", "attraction")
    if stype not in STOP_TYPES:
        errors.append(_err(f"{path}.type", f"type 必须 ∈ {sorted(STOP_TYPES)}, 实际 {stype!r}"))
    errors += _check_number(stop["lat"], f"{path}.lat", ge=-90, le=90) if stop.get("lat") is not None else []
    errors += _check_number(stop["lng"], f"{path}.lng", ge=-180, le=180) if stop.get("lng") is not None else []
    errors += _check_number(stop.get("estimated_cost", 0), f"{path}.estimated_cost", ge=0)
    if stop.get("duration_minutes") is not None:
        errors += _check_number(stop["duration_minutes"], f"{path}.duration_minutes", ge=0)
    if stop.get("description") is not None and len(str(stop["description"])) > 1000:
        errors.append(_err(f"{path}.description", "description 超长 (>1000)"))
    return errors


def _check_day(day: Any, path: str) -> list[str]:
    errors: list[str] = []
    if not isinstance(day, dict):
        return [_err(path, "day 应为对象")]
    errors += _check_number(day.get("day_number"), f"{path}.day_number", ge=1)
    if day.get("theme") is not None and len(str(day["theme"])) > 200:
        errors.append(_err(f"{path}.theme", "theme 超长 (>200)"))
    stops = day.get("stops") or []
    if not isinstance(stops, list):
        errors.append(_err(f"{path}.stops", "stops 应为数组"))
    else:
        if len(stops) > MAX_STOPS_PER_DAY:
            errors.append(_err(f"{path}.stops", f"站点数 {len(stops)} 超过每日上限 {MAX_STOPS_PER_DAY}"))
        play_total = 0
        for i, stop in enumerate(stops):
            errors += _check_stop(stop, f"{path}.stops[{i}]")
            if isinstance(stop, dict) and stop.get("type") == "attraction" and stop.get("duration_minutes"):
                play_total += int(stop["duration_minutes"])
        if play_total > MAX_PLAY_MINUTES:
            errors.append(_err(f"{path}", f"景点游玩总时长 {play_total}min 超过上限 {MAX_PLAY_MINUTES}min"))
    return errors


def validate_itinerary(plan: Any) -> list[str]:
    """校验完整行程对象, 返回错误列表（空 = 通过）。"""
    if not isinstance(plan, dict):
        return [_err("$", "行程应为对象")]
    errors: list[str] = []
    if not isinstance(plan.get("destination"), str) or not plan["destination"].strip():
        errors.append(_err("$.destination", "必须有非空 destination"))
    days = plan.get("days")
    if not isinstance(days, list) or not days:
        errors.append(_err("$.days", "必须有 1..31 天的 days 数组"))
    else:
        if len(days) > MAX_DAYS:
            errors.append(_err("$.days", f"天数 {len(days)} 超过上限 {MAX_DAYS}"))
        seen: set[int] = set()
        for i, day in enumerate(days):
            errors += _check_day(day, f"$.days[{i}]")
            if isinstance(day, dict) and isinstance(day.get("day_number"), int):
                if day["day_number"] in seen:
                    errors.append(_err(f"$.days[{i}].day_number", f"day_number {day['day_number']} 重复"))
                seen.add(day["day_number"])
    budget = plan.get("budget")
    if not isinstance(budget, dict):
        errors.append(_err("$.budget", "必须有 budget 对象"))
    else:
        errors += _check_number(budget.get("total_estimated"), "$.budget.total_estimated", ge=0)
        if budget.get("by_type") is not None and not isinstance(budget["by_type"], dict):
            errors.append(_err("$.budget.by_type", "by_type 应为对象"))
    return errors


def main(argv: list[str]) -> int:
    if len(argv) != 2 or (argv[1] != "-" and not argv[1].endswith(".json")):
        print("用法: python validate_itinerary.py plan.json | - (stdin)", file=sys.stderr)
        return 2
    try:
        if argv[1] == "-":
            plan = json.load(sys.stdin)
        else:
            with open(argv[1], encoding="utf-8") as f:
                plan = json.load(f)
    except json.JSONDecodeError as e:
        print(f"JSON 解析失败: {e}", file=sys.stderr)
        return 2
    errors = validate_itinerary(plan)
    if errors:
        print(f"❌ {len(errors)} 个校验错误:")
        for e in errors:
            print(f"  - {e}")
        return 1
    print("✅ 行程契约校验通过")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))