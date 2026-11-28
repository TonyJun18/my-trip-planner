"""行程规划：异步任务 + 轮询查询。

POST /planner/plan → 创建任务立即返回 task_id（202）
GET  /planner/tasks/{task_id} → 轮询任务状态（pending/running/completed/failed）
任务完成后返回 trip_id / plan / trace。

优势：真实 LLM 规划可能耗时 30s+，同步接口会占满 worker；异步化后
前端可轮询展示实时 T-A-O 轨迹。
"""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_user
from app.core.database import get_session
from app.core.exceptions import NotFoundError
from app.i18n import normalize_locale
from app.models import User
from app.schemas import PlanQuotaOut, PlanRequest, PlanTaskOut
from app.schemas.plan_parse import PlanParseIn, PlanParseOut
from app.services import date_window_service, nl_plan_parse, planning_service, quota_service

router = APIRouter()


class DateWindowOut(BaseModel):
    """单个建议出行窗口（确定性规则产物）。"""

    start: date = Field(description="出发日（周六）")
    end: date = Field(description="返程日 = start + duration_days - 1")
    label: str = Field(description="可直接展示的起止日文案")
    reason: str = Field(description="推荐理由（含季节说明；未命中知识库时明说建议自行核实）")
    season: str = Field(description="出发日所在季节（spring/summer/autumn/winter）")
    basis: str = Field(
        default="rule_based",
        description="口径标注（诚实：规则推断，非价格/节日/天气预测）",
    )
    confidence: str = Field(
        description="high=命中目的地季节知识库；low=未命中，按通用季节给出",
    )


class DateWindowListOut(BaseModel):
    """GET /planner/date-windows 响应。"""

    items: list[DateWindowOut] = Field(default_factory=list, description="建议窗口（按 start 升序）")
    total: int = Field(default=0, description="返回窗口数（等于 items 长度）")



@router.get(
    "/quota",
    response_model=PlanQuotaOut,
    summary="查询我的规划额度快照（24h 软阈值，只提示不拦截）",
)
async def get_plan_quota(
    db: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> PlanQuotaOut:
    """最近 24h 规划次数 + 参考阈值。

    本接口只返回数据，**不做拦截**：硬配额/限流需要产品决策（见
    ``docs/nightly/evaluations/task-quota-governance-eval-2026-11-08.md``），
    当前版本由前端据此给软提示，提交永远放行。
    """
    data = await quota_service.snapshot(db, user.id)
    return PlanQuotaOut(**data)


@router.get(
    "/date-windows",
    response_model=DateWindowListOut,
    summary="还没定日期？给出确定性建议出行窗口（只读）",
)
async def get_date_windows(
    destination: str = Query(min_length=1, max_length=200, description="目的地名"),
    duration_days: int | None = Query(
        default=None, ge=1, le=14,
        description="行程天数 1–14；缺省取目的地 suggested_days（未知目的地 3 天）",
    ),
    month: str | None = Query(
        default=None,
        pattern=r"^\d{4}-(0[1-9]|1[0-2])$",
        description="限定月份 YYYY-MM（如 2027-02）",
    ),
    limit: int = Query(default=3, ge=1, le=3, description="返回条数上限 1–3"),
    user: User = Depends(get_current_user),
) -> DateWindowListOut:
    """「知道去哪、还没定哪天走」的出口：给 ≤3 个建议窗口，用户点选后自己填日期。

    纯读取：**不写库、不改任何表、不发起外部请求**；`basis` 恒为 `rule_based`
    —— 只做季节 × 周末对齐的规则推断，不猜价格、不猜节日、不查天气。
    日期仍由用户在表单确认（`PlanRequest.start_date` 契约不变）。
    """
    items = date_window_service.suggest_date_windows(
        destination=destination,
        duration_days=duration_days,
        month_hint=month,
        limit=limit,
    )
    return DateWindowListOut(
        items=[DateWindowOut(**item) for item in items],
        total=len(items),
    )


@router.post(
    "/parse-description",
    response_model=PlanParseOut,
    summary="一句话描述 → 规划表单字段预填建议（只读）",
)
async def parse_description(
    data: PlanParseIn,
    user: User = Depends(get_current_user),
) -> PlanParseOut:
    """把一句话需求解析成表单预填建议。

    纯读取：**不写库、不建行程、不调 LLM 或任何外部服务**，只回字段建议，
    由前端写进表单并由用户确认后自行提交（预填 ≠ 替你决定）。
    日期不在识别范围（交给 flexible-date 与用户手填），故恒出现在 ``missing``。
    """
    return PlanParseOut(**nl_plan_parse.parse_plan_description(data.text))


@router.post(
    "/plan",
    response_model=PlanTaskOut,
    status_code=status.HTTP_202_ACCEPTED,
    summary="提交 AI 行程规划任务（异步）",
)
async def plan_trip(
    data: PlanRequest,
    request: Request,
    db: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> PlanTaskOut:
    """创建规划任务并立即返回 task_id；结果通过 GET /planner/tasks/{id} 查询。

    语言契约：请求显式传 ``language`` 优先生效；未传时从
    ``Accept-Language`` 头解析（normalize_locale 宽松归一，未知回退 zh-CN）。
    """
    if not data.language:
        # 显式字段优先；否则按请求头解析（前端语言切换信号在此落到后端契约）
        data.language = normalize_locale(request.headers.get("accept-language"))
    task = await planning_service.create_task(db, data, owner=user.id)
    return planning_service.task_to_out(task)


@router.get("/tasks/{task_id}", response_model=PlanTaskOut, summary="查询规划任务状态")
async def get_plan_task(
    task_id: str,
    db: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> PlanTaskOut:
    """轮询任务状态。完成时返回 plan / trip_id / trace。"""
    task = await planning_service.get_task(db, task_id, owner=user.id)
    if task is None:
        raise NotFoundError("规划任务不存在", code="plan_task_not_found")
    return planning_service.task_to_out(task)