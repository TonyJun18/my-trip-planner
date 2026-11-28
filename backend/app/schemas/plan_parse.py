"""一句话描述解析 Schemas（nl-plan-parse）：请求 / 响应契约。

口径（specs/nl-plan-parse/spec.md）：
- 请求只含一句自然语言描述（1–1000 字，超长 422）；
- 响应只含预填建议：``fields``（白名单字段值）/ ``recognized``（识别到的字段名）/
  ``missing``（未识别字段名，恒含 start_date / end_date）/ ``warnings``（越界/外币说明）/
  ``basis``（恒 ``rule_based``）；不回显输入原文。
"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

# 与 services/nl_plan_parse.MAX_TEXT_LENGTH 同口径。
MAX_TEXT_LENGTH = 1000


class PlanParseIn(BaseModel):
    """解析请求：一句话描述。"""

    model_config = ConfigDict(extra="ignore")

    text: str = Field(
        ...,
        min_length=1,
        max_length=MAX_TEXT_LENGTH,
        description="一句自然语言旅行需求，如「下个月想去成都吃三天，预算三千，两个人，别太赶」",
    )


class PlanParseOut(BaseModel):
    """解析结果：只含预填建议，不含任何行程/任务实体。"""

    model_config = ConfigDict(extra="ignore")

    fields: dict[str, Any] = Field(default_factory=dict, description="识别到的字段值（可直接写进表单）")
    recognized: list[str] = Field(default_factory=list, description="识别到的字段名（固定顺序）")
    missing: list[str] = Field(default_factory=list, description="未识别字段名（恒含 start_date/end_date）")
    warnings: list[str] = Field(default_factory=list, description="越界/外币等被丢弃说明")
    basis: str = Field(default="rule_based", description="推断来源：恒为 rule_based")
