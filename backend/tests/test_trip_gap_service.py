"""行程结构缺口审计（trip-gap-audit）——Task 1 TDD 测试。

覆盖四条确定性判定规则：空白天 empty_day / 未覆盖的夜 uncovered_night /
缺返程 no_return / 段间无衔接 missing_transfer，以及 gate 包装形状。
"""
import pytest

from app.services.trip_gap_service import audit_trip_gaps, check_plan_trip_gap


def _day(day_number, stops):
    return {"day_number": day_number, "stops": stops}


def _stop(name, stop_type=None, is_transfer=None):
    stop = {"name": name, "stop_type": stop_type}
    if is_transfer is not None:
        stop["is_transfer"] = is_transfer
    return stop


def _issues(plan):
    return audit_trip_gaps(plan)


# ---------- ① 空白天 ----------

def test_empty_day_reported_when_day_has_no_stops():
    plan = {
        "days": [
            _day(1, [_stop("西湖", "attraction"), _stop("杭州酒店", "hotel")]),
            _day(2, []),
        ]
    }
    issues = _issues(plan)
    matches = [i for i in issues if i["issue"].startswith("empty_day")]
    assert len(matches) == 1
    assert matches[0]["day_number"] == 2


# ---------- ② 未覆盖的夜 ----------

def test_uncovered_night_reported_for_penultimate_non_hotel_night():
    plan = {
        "days": [
            _day(1, [_stop("西湖", "attraction"), _stop("灵隐寺", "attraction")]),
            _day(2, [_stop("杭州酒店", "hotel")]),
            _day(3, [_stop("杭州→上海", "transfer", is_transfer=True)]),
        ]
    }
    issues = _issues(plan)
    matches = [i for i in issues if i["issue"].startswith("uncovered_night")]
    assert len(matches) == 1
    assert matches[0]["day_number"] == 1


# ---------- ③ 缺返程 ----------

def test_no_return_reported_for_single_city_when_last_day_not_transfer():
    plan = {
        "days": [
            _day(1, [_stop("西湖", "attraction"), _stop("杭州酒店", "hotel")]),
            _day(2, [_stop("灵隐寺", "attraction"), _stop("杭州酒店", "hotel")]),
            _day(3, [_stop("河坊街", "attraction")]),
        ]
    }
    issues = _issues(plan)
    matches = [i for i in issues if i["issue"].startswith("no_return")]
    assert len(matches) == 1
    assert matches[0]["day_number"] == 3


def test_no_return_reported_for_multi_city_when_last_segment_last_stop_not_transfer():
    plan = {
        "multi_city": {
            "segments": [
                {"city": "杭州", "day_numbers": [1, 2]},
                {"city": "上海", "day_numbers": [3]},
            ]
        },
        "days": [
            _day(1, [_stop("西湖", "attraction"), _stop("杭州酒店", "hotel")]),
            _day(2, [_stop("杭州→上海", "transfer", is_transfer=True), _stop("上海酒店", "hotel")]),
            _day(3, [_stop("外滩", "attraction")]),
        ]
    }
    issues = _issues(plan)
    matches = [i for i in issues if i["issue"].startswith("no_return")]
    assert len(matches) == 1
    assert matches[0]["day_number"] == 3


# ---------- ④ 段间无衔接 ----------

def test_missing_transfer_reported_between_multi_city_segments_without_transfer():
    plan = {
        "multi_city": {
            "segments": [
                {"city": "杭州", "day_numbers": [1]},
                {"city": "上海", "day_numbers": [2]},
            ]
        },
        "days": [
            _day(1, [_stop("西湖", "attraction"), _stop("杭州酒店", "hotel")]),
            _day(2, [_stop("外滩", "attraction"), _stop("上海酒店", "hotel")]),
        ]
    }
    issues = _issues(plan)
    matches = [i for i in issues if i["issue"].startswith("missing_transfer")]
    assert len(matches) == 1


# ---------- ⑤ 单日行程 ----------

def test_single_day_trip_without_hotel_produces_no_uncovered_night():
    plan = {
        "days": [
            _day(1, [_stop("西湖", "attraction"), _stop("杭州→上海", "transfer", is_transfer=True)]),
        ]
    }
    issues = _issues(plan)
    assert not [i for i in issues if i["issue"].startswith("uncovered_night")]


# ---------- ⑥ 交通占位豁免 ----------

@pytest.mark.parametrize(
    "transfer_stop",
    [
        _stop("杭州→上海", "transfer", is_transfer=True),
        _stop("杭州→上海 交通占位", "transfer"),
    ],
)
def test_transfer_stop_exempts_empty_day(transfer_stop):
    plan = {
        "days": [
            _day(1, [_stop("西湖", "attraction"), _stop("杭州酒店", "hotel")]),
            _day(2, [transfer_stop]),
        ]
    }
    issues = _issues(plan)
    assert not [i for i in issues if i["issue"].startswith("empty_day")]


# ---------- ⑦ 无缺口行程 ----------

def test_complete_trip_produces_no_issues():
    plan = {
        "multi_city": {
            "segments": [
                {"city": "杭州", "day_numbers": [1]},
                {"city": "上海", "day_numbers": [2, 3]},
            ]
        },
        "days": [
            _day(1, [_stop("西湖", "attraction"), _stop("杭州酒店", "hotel")]),
            _day(2, [_stop("杭州→上海", "transfer", is_transfer=True), _stop("外滩", "attraction"), _stop("上海酒店", "hotel")]),
            _day(3, [_stop("上海→杭州", "transfer", is_transfer=True)]),
        ]
    }
    assert _issues(plan) == []


# ---------- gate 包装形状 ----------

def test_check_plan_trip_gap_gate_shape():
    plan = {"days": [_day(1, [_stop("西湖", "attraction"), _stop("杭州酒店", "hotel")])]}
    result = check_plan_trip_gap(plan)
    assert set(result.keys()) == {"passed", "issues", "warning_count", "summary", "basis"}
    assert result["basis"] == "rule_based"
    assert result["passed"] == (len(result["issues"]) == 0)
    assert result["warning_count"] == len(result["issues"])


def test_check_plan_trip_gap_reports_failures_and_keeps_passed_consistent():
    plan = {
        "days": [
            _day(1, [_stop("西湖", "attraction"), _stop("杭州酒店", "hotel")]),
            _day(2, [_stop("灵隐寺", "attraction")]),
            _day(3, [_stop("河坊街", "attraction")]),
        ]
    }
    result = check_plan_trip_gap(plan)
    assert not result["passed"]
    assert result["passed"] == (len(result["issues"]) == 0)
    assert result["summary"]
    assert all(i["basis"] == "rule_based" for i in result["issues"])