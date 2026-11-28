"""hotel-switch-conflict 测试（task-hotel-switch-conflict-eval / openspec 2026-11-22-hotel-switch-conflict）。

覆盖（对齐 openspec/changes/2026-11-22-hotel-switch-conflict/spec.md）：
1. 每晚一酒店（多日每天 1 个）→ 不识别换宿日，零输出（不误报）
2. 同天双酒店顺序颠倒（先入住后退房）→ 顺序 warning
3. 顺序正确 → 无顺序 warning
4. 两酒店间距 >40km 且均有坐标 → 距离 warning；≤40 → 无
5. 两酒店无坐标 → 跳过距离/衔接（诚实沉默）
6. 换宿日白天 ≥3 非酒店站且间距 >40km → 衔接 warning；<3 站 → 无
7. check_hotel_switch 返回 list，每项含 message/suggestion/basis=rule_based
"""

from __future__ import annotations

from app.services.hotel_switch_service import check_hotel_switch, detect_same_day_hotels


def _day(day_number: int, stops: list[dict]) -> dict:
    return {"day_number": day_number, "stops": stops}


def _hotel(name: str, *, lat: float | None = None, lng: float | None = None,
           stop_type: str | None = "hotel") -> dict:
    d: dict = {"name": name, "stop_type": stop_type}
    if lat is not None:
        d["lat"] = lat
    if lng is not None:
        d["lng"] = lng
    return d


def _spot(name: str) -> dict:
    return {"name": name, "stop_type": "attraction"}


# 杭州西湖周边 / 上海外滩周边（经纬度假数据，供距离计算）
HZ_CENTER = (30.2590, 120.1388)
SH_BUND = (31.2397, 121.4900)


def test_no_switch_day_when_one_hotel_per_night():
    """每晚一酒店（3 日每天 1 个）→ 不识别换宿日，零输出（不误报）。"""
    days = [
        _day(1, [_spot("西湖"), _hotel("杭州酒店A", lat=HZ_CENTER[0], lng=HZ_CENTER[1])]),
        _day(2, [_spot("灵隐寺"), _hotel("杭州酒店B", lat=HZ_CENTER[0], lng=HZ_CENTER[1])]),
        _day(3, [_spot("断桥"), _hotel("杭州酒店C", lat=HZ_CENTER[0], lng=HZ_CENTER[1])]),
    ]
    assert detect_same_day_hotels(days) == []
    assert check_hotel_switch({"days": days}) == []


def test_switch_day_detected_when_two_hotels_same_day():
    """同一天 ≥2 个酒店站点 → 识别为换宿日。"""
    days = [
        _day(1, [_hotel("杭州酒店A（退房）"), _hotel("杭州酒店B（入住）")]),
    ]
    switches = detect_same_day_hotels(days)
    assert len(switches) == 1
    assert switches[0]["day_number"] == 1
    assert len(switches[0]["hotels"]) == 2


def test_order_reversed_warning():
    """同天先排「入住」后排「退房」→ 顺序颠倒 warning。"""
    days = [
        _day(1, [_hotel("杭州酒店B（入住）"), _hotel("杭州酒店A（退房）")]),
    ]
    issues = check_hotel_switch({"days": days})
    messages = [i["message"] for i in issues]
    assert any("顺序颠倒" in m for m in messages)


def test_order_correct_no_warning():
    """同天先「退房」后「入住」→ 无顺序 warning。"""
    days = [
        _day(1, [_hotel("杭州酒店A（退房）"), _hotel("杭州酒店B（入住）")]),
    ]
    issues = check_hotel_switch({"days": days})
    assert not any("顺序颠倒" in i["message"] for i in issues)


def test_distance_warning_when_far_apart():
    """两酒店间距 >40km 且均有坐标 → 距离 warning。"""
    days = [
        _day(1, [_hotel("杭州酒店A", lat=HZ_CENTER[0], lng=HZ_CENTER[1]),
                 _hotel("上海酒店B", lat=SH_BUND[0], lng=SH_BUND[1])]),
    ]
    issues = check_hotel_switch({"days": days})
    assert any("距离约" in i["message"] for i in issues)


def test_no_distance_warning_when_close():
    """两酒店间距 ≤40km → 无距离 warning。"""
    days = [
        _day(1, [_hotel("A酒店", lat=HZ_CENTER[0], lng=HZ_CENTER[1]),
                 _hotel("B酒店", lat=HZ_CENTER[0] + 0.1, lng=HZ_CENTER[1])]),
    ]
    issues = check_hotel_switch({"days": days})
    assert not any("距离约" in i["message"] for i in issues)


def test_no_coords_skip_distance():
    """两酒店无坐标 → 跳过距离/衔接（诚实沉默）。"""
    days = [
        _day(1, [_hotel("A酒店"), _hotel("B酒店")]),
    ]
    assert check_hotel_switch({"days": days}) == []


def test_connection_warning_when_many_daytime_stops():
    """换宿日白天 ≥3 非酒店站且间距 >40km → 衔接 warning。"""
    days = [
        _day(1, [_spot("景点1"), _spot("景点2"), _spot("景点3"),
                 _hotel("杭州酒店A", lat=HZ_CENTER[0], lng=HZ_CENTER[1]),
                 _hotel("上海酒店B", lat=SH_BUND[0], lng=SH_BUND[1])]),
    ]
    issues = check_hotel_switch({"days": days})
    assert any("行李/衔接可能过紧" in i["message"] for i in issues)


def test_no_connection_warning_when_few_stops():
    """换宿日白天 <3 站且间距远 → 无衔接 warning（但仍有距离 warning）。"""
    days = [
        _day(1, [_spot("景点1"), _spot("景点2"),
                 _hotel("杭州酒店A", lat=HZ_CENTER[0], lng=HZ_CENTER[1]),
                 _hotel("上海酒店B", lat=SH_BUND[0], lng=SH_BUND[1])]),
    ]
    issues = check_hotel_switch({"days": days})
    assert not any("行李/衔接可能过紧" in i["message"] for i in issues)
    assert any("距离约" in i["message"] for i in issues)


def test_gate_shape():
    """check_hotel_switch 返回 list，每项含 message/suggestion/basis=rule_based。"""
    days = [
        _day(1, [_hotel("A酒店（入住）"), _hotel("B酒店（退房）"),
                 _spot("景点1"), _spot("景点2"), _spot("景点3"),
                 _spot("景点4")]),
    ]
    issues = check_hotel_switch({"days": days})
    assert isinstance(issues, list)
    for issue in issues:
        assert "message" in issue
        assert "suggestion" in issue
        assert issue.get("basis") == "rule_based"
        assert "day_number" in issue


def test_empty_days_no_crash():
    """空 days → 零输出不崩溃（诚实沉默）。"""
    assert check_hotel_switch({"days": []}) == []
    assert check_hotel_switch({}) == []