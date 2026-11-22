"""行程结构缺口审计（trip-gap-audit）——Task 1 TDD 测试。

覆盖四条确定性判定规则：空白天 empty_day / 未覆盖的夜 uncovered_night /
缺返程 no_return / 段间无衔接 missing_transfer，Task 2 追加：质检链路接线（pipeline / quality_report / revise / property_qa）。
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


# ══════════════════ Task 2：质检链路接线 ══════════════════
# （pipeline FinalizePlanStep / quality_report GATE_KEYS / revise 重算 /
#   property_qa 预警汇总 —— 仿 test_geo_sanity_pipeline.py 的断言形状）

from app.services.property_qa_service import _warnings_answer
from app.services.quality_report_service import GATE_KEYS, build_quality_report
from app.services.revise_service import build_recompute_gates


def _gap_plan():
    """带结构缺口的 plan：day1 无酒店收尾（uncovered_night）+ 末天无交通收尾（no_return）。"""
    return {
        "days": [
            {"day_number": 1, "stops": [{"name": "西湖", "stop_type": "attraction"}]},
            {"day_number": 2, "stops": [{"name": "灵隐寺", "stop_type": "attraction"}]},
        ]
    }


def _clean_plan():
    """无缺口 plan：day1 酒店收尾，末天交通占位收尾。"""
    return {
        "days": [
            {
                "day_number": 1,
                "stops": [
                    {"name": "西湖", "stop_type": "attraction"},
                    {"name": "杭州酒店", "stop_type": "hotel"},
                ],
            },
            {
                "day_number": 2,
                "stops": [{"name": "杭州→上海", "stop_type": "transfer", "is_transfer": True}],
            },
        ]
    }


# ── 1. pipeline FinalizePlanStep 注入 trip_gap gate ─────────

async def test_finalize_injects_trip_gap_gate():
    """run_finalize_stage 后 plan 含 trip_gap gate（七类，rule_based）。"""
    from app.agent.pipeline import run_finalize_stage

    plan = _gap_plan()
    await run_finalize_stage(plan, {"destination": "杭州", "language": "zh-CN"})
    gate = plan.get("trip_gap")
    assert gate is not None, "FinalizePlanStep 必须注入 plan.trip_gap"
    assert gate["basis"] == "rule_based"
    assert gate["passed"] is False
    assert gate["warning_count"] == len(gate["issues"]) > 0
    # warnings 注入（诚实标注结构缺口）
    assert any("结构缺口" in w for w in plan.get("warnings", []))


async def test_finalize_trip_gap_clean_silent_warnings():
    """无缺口 plan → trip_gap passed，且 warnings 不注入结构缺口。"""
    from app.agent.pipeline import run_finalize_stage

    plan = _clean_plan()
    await run_finalize_stage(plan, {"destination": "杭州", "language": "zh-CN"})
    gate = plan.get("trip_gap")
    assert gate is not None
    assert gate["passed"] is True
    assert gate["issues"] == []
    assert not any("结构缺口" in w for w in plan.get("warnings", []))


# ── 2. quality_report GATE_KEYS 含 trip_gap 且聚合 warning_count ──

def test_quality_report_includes_trip_gap():
    assert "trip_gap" in GATE_KEYS
    plan = {
        "trip_gap": {
            "passed": False,
            "issues": [
                {"issue": "uncovered_night", "suggestion": "补充酒店", "basis": "rule_based", "day_number": 1},
                {"issue": "no_return", "suggestion": "补交通", "basis": "rule_based", "day_number": 2},
            ],
            "basis": "rule_based",
        }
    }
    r = build_quality_report(plan)
    keys = [g["key"] for g in r["gates"]]
    assert "trip_gap" in keys
    gap = r["gates"][keys.index("trip_gap")]
    assert gap["checked"] is True
    assert gap["passed"] is False
    assert gap["warning_count"] == 2
    assert gap["title_key"] == "qualityReport.gate.trip_gap"
    assert r["total_issues"] == 2


def test_quality_report_missing_trip_gap_checked_false():
    """trip_gap 缺失 → checked=false（诚实：从未检查，绝不假装通过）。"""
    r = build_quality_report({"days": []})
    gap = next(g for g in r["gates"] if g["key"] == "trip_gap")
    assert gap["checked"] is False
    assert gap["passed"] is None
    assert gap["warning_count"] == 0


# ── 3. revise 重算（build_recompute_gates）返回含 trip_gap ──

def test_recompute_gates_includes_trip_gap():
    gates = build_recompute_gates(_gap_plan()["days"])
    assert "trip_gap" in gates
    assert gates["trip_gap"]["basis"] == "rule_based"


def test_recompute_gates_trip_gap_fix_clears_warning():
    """缺口 plan 重算 → warning；补齐酒店/交通后重算 → 缺口消失。"""
    g1 = build_recompute_gates(_gap_plan()["days"])
    assert g1["trip_gap"]["passed"] is False
    assert len(g1["trip_gap"]["issues"]) >= 1

    g2 = build_recompute_gates(_clean_plan()["days"])
    assert g2["trip_gap"]["passed"] is True
    assert g2["trip_gap"]["issues"] == []


# ── 4. property_qa 预警汇总纳入 trip_gap issues ─────────────

def test_property_qa_warnings_includes_trip_gap():
    plan_data = {
        "days": _gap_plan()["days"],
        "trip_gap": {
            "passed": False,
            "issues": [
                {"issue": "uncovered_night", "suggestion": "补充酒店/民宿等过夜占位", "basis": "rule_based", "day_number": 1},
            ],
            "basis": "rule_based",
        },
    }
    r = _warnings_answer(plan_data, "zh-CN")
    assert r["available"] is True
    sources = [w["source"] for w in r["detail"]["warnings"]]
    assert "trip_gap" in sources
    gap = next(w for w in r["detail"]["warnings"] if w["source"] == "trip_gap")
    assert gap["message"] is not None


def test_property_qa_no_trip_gap_no_warning():
    """无 trip_gap → 不编造预警（诚实沉默）。"""
    r = _warnings_answer({"days": _gap_plan()["days"]}, "zh-CN")
    assert r["available"] is True
    assert all(w["source"] != "trip_gap" for w in r["detail"]["warnings"])