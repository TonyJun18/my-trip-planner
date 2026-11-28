"""一句话描述 → 规划表单字段预填（nl-plan-parse）：确定性规则解析，零 LLM。

定位（竞品缺口，openspec/changes/2026-11-27-nl-description-search/）：
Expedia Natural Language Search / Highlights「一句话出逐日行程」把起点摩擦降到一句话，
我们只有结构化长表单 + 六通道「贴已有内容」。本模块补的是「**用一句话说需求**」这一层：
把口语化描述解析成 PlanRequest 可预填的字段，交给前端写进表单，**由用户确认后自己提交**。

设计决策（与 note_import / plan_b / time_validation 同风格）：
- 纯规则、零外部调用：一句话里的字段都是封闭集合（目的地 ∈ 知识库 + 地名后缀、
  天数 ∈ 数字 + 中文数字、预算 ∈ 金额 + 单位、人数 ∈ 数字 + 量词 + 3 条固定短语、
  节奏/兴趣/性质 ∈ 词表），规则可覆盖且**可断言**；LLM 解析会编造用户没说的字段；
- 只填能确定的：识别不到的字段一律进 ``missing``，越界数值丢弃进 ``warnings``
  （「100 天」既不填 14 也不悄悄截断），绝不猜「他大概想去南方」；
- 外部文本按敌意源处理：复用 ``note_import._INJECTION_RE`` 按行剔除注入特征行，
  输入截断 1000 字，返回值只含白名单字段，绝不回显被剔除的内容；
- 诚实标注：``basis`` 恒为 ``rule_based``；日期不在识别范围（交给 flexible-date
  与用户手填，故恒进 ``missing``）。
"""
from __future__ import annotations

import re
from typing import Any

from app.services.inspiration_service import DESTINATIONS
from app.services.note_import import _INJECTION_RE

# 输入上限（字符）：一句话场景足够；超长由 API 层 422 拦截。
MAX_TEXT_LENGTH = 1000

# 数值边界（与 PlanRequest 校验同口径；越界丢弃而非截断）。
MIN_DAYS, MAX_DAYS = 1, 14
MIN_TRAVELERS, MAX_TRAVELERS = 1, 20
MIN_BUDGET, MAX_BUDGET = 0, 200_000
MAX_INTERESTS = 6

# 中文数字（含「两」，口语高频）。
_CN_NUM = {
    "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5,
    "六": 6, "七": 7, "八": 8, "九": 9, "十": 10,
}
_CN_UNIT = {"十": 10, "百": 100, "千": 1000, "万": 10000}

# 数字 token：阿拉伯（可带小数）或中文数字串。
_NUM = r"(?:\d+(?:\.\d+)?|[一二两三四五六七八九十百千万]+)"
# 金额倍率单位。
_AMOUNT_UNIT = r"(?:[kK]|千|万)"

# 兴趣词表（key 与 PlanWizard 偏好 chips / inspiration_service.INTEREST_TAGS 对齐）。
_INTEREST_WORDS: dict[str, str] = {
    "美食": "food",
    "博物馆": "museum",
    "自然": "nature",
    "夜景": "nightlife",
    "亲子": "family",
    "购物": "shopping",
    "古镇": "history",
    "徒步": "hiking",
}
# 节奏词表：relaxed 优先判定（「别太赶」含「赶」但语义相反）。
_PACE_WORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("relaxed", ("别太累", "别太赶", "不要太赶", "不赶", "轻松", "悠闲", "放松",
                 "慢慢玩", "慢悠悠", "慢节奏", "节奏慢")),
    ("compact", ("紧凑", "赶一点", "赶行程", "行程紧", "特种兵", "节奏快", "赶时间")),
)
# 出行性质五选一（「休闲旅游」是缺省，不靠词表识别）。
_TRIP_TYPE_WORDS: tuple[tuple[str, str], ...] = (
    ("亲子", "family"),
    ("蜜月", "honeymoon"),
    ("商务", "business"),
    ("探亲", "visiting"),
)

_DAYS_RE = re.compile(rf"(?P<n>{_NUM})\s*(?:天|日)")
_WEEK_RE = re.compile(rf"(?P<n>{_NUM})\s*(?:周|星期|礼拜)")
_TRAVELERS_PHRASES: tuple[tuple[str, int], ...] = (
    ("一家三口", 3), ("一家四口", 4), ("一家五口", 5),
    ("情侣", 2), ("独自", 1), ("一个人", 1),
)
_TRAVELERS_RE = re.compile(rf"(?P<n>{_NUM})\s*(?:个)?\s*(?:人|位)(?![均])")

# 外币/非人民币符号：只认 ¥/￥/元，其它一律进 warnings 且不填预算（不换算、不猜汇率）。
_FOREIGN_CURRENCY_RE = re.compile(r"[$€£]|美元|美金|欧元|英镑|日元|港币")
_BUDGET_RES: tuple[re.Pattern[str], ...] = (
    # ¥3000 / ￥2,000（不处理千分位，简单场景够用）
    re.compile(rf"[¥￥]\s*(?P<amt>{_NUM})\s*(?P<unit>{_AMOUNT_UNIT})?"),
    # 预算 / 人均 / 花费 [+ 可选连接词] + 金额 [+ k/千/万]
    re.compile(
        rf"(?:预算|人均|花费|总预算|总花费)\s*(?:是|为|大概|大约|约|在)?\s*"
        rf"(?P<amt>{_NUM})\s*(?P<unit>{_AMOUNT_UNIT})?"
    ),
    # 3000 元 / 2000 块
    re.compile(rf"(?P<amt>{_NUM})\s*(?:元|块钱|块)"),
    # 3 千 / 2k / 1.5 万：必须带倍率单位，裸数字不算预算（「五千年」除外）
    re.compile(rf"(?P<amt>{_NUM})\s*(?P<unit>{_AMOUNT_UNIT})(?!年)"),
)

# 地名后缀兜底（知识库之外）：X 市/县/岛/山/古镇/镇。
# 「镇」单独成项是为了「景德镇」这类不叫「古镇」的地名（tasks.md 1.1⑦）。
_SUFFIX_RE = re.compile(r"(?P<name>[\u4e00-\u9fa5]{2,6}(?:古镇|市|县|岛|山|镇))")
_HANZI_ONLY_RE = re.compile(r"^[\u4e00-\u9fa5]{2,6}$")
# 后缀匹配串的前缀动词/助词（「去景德镇」→「景德镇」）；命中即剥离后重新校验。
_LEADING_STOP_RE = re.compile(r"^(?:想去|想|要去|去|到|在|从|来|回|飞|坐|玩|逛|游)+")
# 剥离后仍含动词/虚词的「地名」不是地名（「去爬山」→「爬」过短已挡，双保险）。
_VERB_CHARS_RE = re.compile(r"[去想到在从回的玩逛游吃住看飞坐找]")

# 字段白名单与展示顺序（recognized / missing 均按此顺序，保证前端渲染稳定）。
_PREFILL_FIELDS = ("destination", "days", "travelers", "budget", "pace", "interests", "trip_type")
_DATE_FIELDS = ("start_date", "end_date")


def _strip_injection(text: str) -> str:
    """按行剔除注入特征行（复用 note_import 的敌意特征表），保留其余行。"""
    kept = [line for line in text.splitlines() if not _INJECTION_RE.search(line)]
    return "\n".join(kept)


def _to_number(raw: str) -> float | None:
    """数字 token → 数值：阿拉伯直接转；中文数字按十/百/千/万位权累加。"""
    if not raw:
        return None
    if re.fullmatch(r"\d+(?:\.\d+)?", raw):
        return float(raw)
    total = 0.0
    section = 0.0
    num = 0.0
    seen = False
    for ch in raw:
        if ch in _CN_NUM:
            num = float(_CN_NUM[ch])
            seen = True
        elif ch in _CN_UNIT:
            unit = _CN_UNIT[ch]
            if unit == 10000:  # 万：结算当前段并放大
                section = (section + num) * unit if (section or num) else unit
                total += section
                section = 0.0
            else:
                section += (num or 1.0) * unit
            num = 0.0
            seen = True
        else:
            return None
    if not seen:
        return None
    return total + section + num


def _amount_value(raw: str, unit: str | None) -> int | None:
    """金额 token（+ 倍率单位）→ 整数元；中文数值自带「千/万」时不重复放大。"""
    base = _to_number(raw)
    if base is None:
        return None
    if unit in ("k", "K"):
        base *= 1000
    elif unit == "千" and "千" not in raw:
        base *= 1000
    elif unit == "万" and "万" not in raw:
        base *= 10000
    return int(round(base))


def _match_knowledge_destination(text: str) -> str | None:
    """闸门一：锚定知识库目的地名（复合名「京都 · 大阪」按分隔符拆分，取命中部分）。"""
    best: str | None = None
    for dest in DESTINATIONS:
        name = str(dest.get("name") or "")
        if not name:
            continue
        for candidate in [name, *[p.strip() for p in re.split(r"[·・/]", name) if p.strip()]]:
            if candidate and candidate in text and (best is None or len(candidate) > len(best)):
                best = candidate
    return best


def _match_suffix_destination(text: str) -> str | None:
    """闸门二：X 市/县/岛/山/古镇/镇 后缀匹配，取匹配串原文；不命中即不填（绝不猜）。"""
    for m in _SUFFIX_RE.finditer(text):
        raw = m.group("name")
        name = _LEADING_STOP_RE.sub("", raw)
        if not _HANZI_ONLY_RE.fullmatch(name):
            continue
        if _VERB_CHARS_RE.search(name):
            continue
        return name
    return None


def _parse_days(cleaned: str, fields: dict[str, Any], warnings: list[str]) -> None:
    m = _DAYS_RE.search(cleaned)
    weeks = False
    if m is None:
        m = _WEEK_RE.search(cleaned)
        weeks = m is not None
    if m is None:
        return
    value = _to_number(m.group("n"))
    if value is None:
        return
    if weeks:
        value *= 7
    days = int(round(value))
    if days < MIN_DAYS or days > MAX_DAYS:
        warnings.append(f"天数 {days} 超出 {MIN_DAYS}–{MAX_DAYS} 天范围，已忽略")
        return
    fields["days"] = days


def _parse_budget(cleaned: str, fields: dict[str, Any], warnings: list[str]) -> None:
    if _FOREIGN_CURRENCY_RE.search(cleaned):
        warnings.append("仅支持人民币预算（¥/￥/元），外币金额已忽略")
        return
    for pattern in _BUDGET_RES:
        m = pattern.search(cleaned)
        if m is None:
            continue
        value = _amount_value(m.group("amt"), m.groupdict().get("unit"))
        if value is None:
            continue
        if value < MIN_BUDGET or value > MAX_BUDGET:
            warnings.append(f"预算 {value} 超出 0–{MAX_BUDGET} 元范围，已忽略")
        else:
            fields["budget"] = value
        return


def _parse_travelers(cleaned: str, fields: dict[str, Any], warnings: list[str]) -> None:
    count: int | None = None
    for phrase, value in _TRAVELERS_PHRASES:
        if phrase in cleaned:
            count = value
            break
    if count is None:
        m = _TRAVELERS_RE.search(cleaned)
        if m is None:
            return
        number = _to_number(m.group("n"))
        if number is None:
            return
        count = int(round(number))
    if count < MIN_TRAVELERS or count > MAX_TRAVELERS:
        warnings.append(f"人数 {count} 超出 {MIN_TRAVELERS}–{MAX_TRAVELERS} 人范围，已忽略")
        return
    fields["travelers"] = count


def _parse_pace(cleaned: str, fields: dict[str, Any]) -> None:
    for pace, words in _PACE_WORDS:
        if any(word in cleaned for word in words):
            fields["pace"] = pace
            return


def _parse_interests(cleaned: str, fields: dict[str, Any]) -> None:
    hits = [key for word, key in _INTEREST_WORDS.items() if word in cleaned]
    if hits:
        fields["interests"] = hits[:MAX_INTERESTS]


def _parse_trip_type(cleaned: str, fields: dict[str, Any]) -> None:
    for word, key in _TRIP_TYPE_WORDS:
        if word in cleaned:
            fields["trip_type"] = key
            return


def parse_plan_description(text: str) -> dict[str, Any]:
    """把一句话旅行需求解析成表单预填建议（纯函数，确定性，零外部调用）。

    返回 ``{fields, recognized, missing, warnings, basis}``：
    - ``fields``：识别到的字段值（白名单，可直接写进 PlanWizard 表单）；
    - ``recognized``：识别到的字段名（按固定顺序）；
    - ``missing``：未识别字段名（恒含 ``start_date`` / ``end_date``，因为日期不解析）；
    - ``warnings``：越界/外币等被丢弃的说明（诚实告知，不静默）；
    - ``basis``：恒为 ``rule_based``。
    """
    fields: dict[str, Any] = {}
    warnings: list[str] = []

    if not text or not text.strip():
        return _build_result(fields, warnings)

    cleaned = _strip_injection(text[:MAX_TEXT_LENGTH])
    if not cleaned.strip():
        return _build_result(fields, warnings)

    destination = _match_knowledge_destination(cleaned) or _match_suffix_destination(cleaned)
    if destination:
        fields["destination"] = destination

    _parse_days(cleaned, fields, warnings)
    _parse_travelers(cleaned, fields, warnings)
    _parse_budget(cleaned, fields, warnings)
    _parse_pace(cleaned, fields)
    _parse_interests(cleaned, fields)
    _parse_trip_type(cleaned, fields)

    return _build_result(fields, warnings)


def _build_result(fields: dict[str, Any], warnings: list[str]) -> dict[str, Any]:
    """按字段白名单顺序组装返回值（不夹带任何输入原文）。"""
    recognized = [key for key in _PREFILL_FIELDS if key in fields]
    ordered = {key: fields[key] for key in _PREFILL_FIELDS if key in fields}
    missing = [key for key in _PREFILL_FIELDS if key not in ordered] + list(_DATE_FIELDS)
    return {
        "fields": ordered,
        "recognized": recognized,
        "missing": missing,
        "warnings": list(warnings),
        "basis": "rule_based",
    }
