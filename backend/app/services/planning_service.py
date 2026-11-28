"""规划任务服务：异步 Agent 执行 + 结果持久化回写。

职责：
1. 创建规划任务（pending）
2. 后台执行 Agent（T-A-O 循环），实时更新任务状态/trace
3. 成功后将 plan 回写成 Trip / TripDay / Stop 骨架（并保存 TripPlan 快照）
4. 失败时记录错误，可被轮询接口查询

设计说明：
- 任务执行使用 asyncio 队列 + 单 worker，避免并发打爆 LLM / Tavily / Nominatim
- 所有 DB 写入用独立 session（避免跨请求/协程共享 session）
- 幂等：每个 task 只处理一次；失败可重试（新任务）
"""
from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.agent.agents import run_planning_agents, set_plan_event_callback
from app.common.config import settings
from app.core.logging import get_logger
from app.core.timeutil import business_today
from app.i18n import normalize_locale
from app.i18n.translations import t
from app.models import PlanTask, Stop, Trip, TripDay, TripPlan
from app.schemas import PlanRequest, PlanTaskOut
from app.services._common import normalize_trace as _normalize_trace
from app.services.ws_broadcast import hub

logger = get_logger(__name__)


# ── WebSocket 实时推送：把 task_id 注入 agent 事件，转发到广播中枢 ──
async def _plan_event_bridge(task_id: str, event: dict[str, Any]) -> None:
    """把 agents 层事件加上 task_id,发布到 ``planner:{task_id}`` 频道,并持久化。"""
    message = {"task_id": task_id, **event}
    await hub.publish(f"planner:{task_id}", message)
    # 持久化:轮询/断线重连也拿得到阶段与制品(独立 session,失败静默)
    factory = _archive_session_factory
    if factory is None:
        return
    try:
        async with factory() as db:
            task = await db.get(PlanTask, task_id)
            if task is None:
                return
            event_copy = {k: v for k, v in event.items() if k != "task_id"}
            task.events = [*(task.events or []), event_copy]
            # 阶段事件同步推进状态机
            if event.get("type") == "phase":
                task.state = event.get("phase")
            await db.commit()
    except Exception:  # noqa: BLE001 — 事件持久化失败绝不阻断 Agent 执行
        logger.debug("规划事件持久化失败 task_id=%s event=%s", task_id, event.get("type"))


# 事件归档器使用独立的 session 工厂(在 executor 初始化时注入,
# 避免与 worker 的执行 session 共用连接/事务边界)
_archive_session_factory: async_sessionmaker[AsyncSession] | None = None


def set_archive_session_factory(factory: async_sessionmaker[AsyncSession]) -> None:
    global _archive_session_factory
    _archive_session_factory = factory


def _publish_status(task: PlanTask) -> None:
    """任务状态变更推送给正在观看的 WS 订阅者（无订阅者为 no-op）。"""
    asyncio.create_task(
        hub.publish(f"planner:{task.id}", {
            "type": "status",
            "task_id": task.id,
            "status": task.status,
            "trip_id": task.trip_id,
            "error": task.error_message,
            "plan": task.plan,
        })
    )


# ── 任务执行器（单 worker + 队列） ────────────────────────────
class PlanningExecutor:
    """后台执行规划任务的单 worker 队列。"""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._queue: asyncio.Queue[str] = asyncio.Queue()
        self._worker_task: asyncio.Task | None = None
        self._recovery_task: asyncio.Task | None = None

    def start(self) -> None:
        if self._worker_task is None or self._worker_task.done():
            self._worker_task = asyncio.create_task(self._worker_loop())
        # 事件归档器使用同一 session 工厂(独立连接,避免与执行 session 共享事务)
        set_archive_session_factory(self._session_factory)
        # 启动恢复扫描：进程重启后把崩溃遗留的 running 任务标记为失败
        # （此前 running 任务会永远卡住，轮询接口无法收敛）
        if self._recovery_task is None or self._recovery_task.done():
            self._recovery_task = asyncio.create_task(self._recover_stale_tasks())

    async def stop(self) -> None:
        for t in (self._worker_task, self._recovery_task):
            if t is not None:
                t.cancel()
                try:
                    await t
                except asyncio.CancelledError:
                    pass
        self._worker_task = None
        self._recovery_task = None

    def submit(self, task_id: str) -> None:
        self._queue.put_nowait(task_id)

    async def _worker_loop(self) -> None:
        """串行消费队列，逐个执行规划任务。"""
        from app.core.tracing import trace_context

        while True:
            task_id = await self._queue.get()
            try:
                # 任务级 trace 作用域：agent 层所有 logger 输出自动携带 task-{id}，
                # 与 HTTP 请求的 X-Trace-ID 维度互补（后台任务无请求上下文）。
                with trace_context(f"task-{task_id}"):
                    await self._execute_task(task_id)
            except Exception:
                logger.exception("规划任务执行异常 task_id=%s", task_id)
            finally:
                self._queue.task_done()

    async def _recover_stale_tasks(self) -> None:
        """启动恢复：把崩溃遗留的 running / pending 任务标记为失败。

        进程重启后，内存队列清空——上次未完成的任务永远处于 running/pending、
        轮询接口无法收敛；这里给它们一个确定的失败终态。

        - ``running`` 超过 ``TASK_STALE_RUNNING_SECONDS`` → 进程崩溃遗留（执行中丢失）
        - ``pending`` 超过 ``TASK_PENDING_STALE_SECONDS`` → 队列未消费 / 提交后进程崩溃
          （提交发生在 db.commit() 之后，两者之间崩溃会让任务永远停在 pending）
        """
        try:
            now = datetime.now(UTC)
            async with self._session_factory() as db:
                stale = (
                    await db.execute(
                        select(PlanTask).where(
                            or_(
                                and_(
                                    PlanTask.status == "running",
                                    PlanTask.started_at.is_not(None),
                                    PlanTask.started_at
                                    < now - timedelta(seconds=settings.TASK_STALE_RUNNING_SECONDS),
                                ),
                                and_(
                                    PlanTask.status == "pending",
                                    PlanTask.created_at.is_not(None),
                                    PlanTask.created_at
                                    < now - timedelta(seconds=settings.TASK_PENDING_STALE_SECONDS),
                                ),
                            )
                        )
                    )
                ).scalars().all()
                for task in stale:
                    state = task.status
                    task.status = "failed"
                    task.error_message = t(
                        normalize_locale((task.request_data or {}).get("language")),
                        "plan.task.error_stale",
                    )
                    task.finished_at = now
                    logger.warning("恢复扫描：任务 %s 标记为失败（状态=%s 超时遗留）", task.id, state)
                if stale:
                    await db.commit()
        except Exception:
            logger.exception("启动恢复扫描失败（不影响服务启动）")

    async def _execute_task(self, task_id: str) -> None:
        """执行单个任务：更新状态 → 跑 Agent → 回写库 → 完成/失败。

        通过 ``asyncio.wait_for`` 施加总超时（``TASK_EXECUTION_TIMEOUT``），
        超时标记 ``failed_timeout``，避免单个任务卡死 worker 队列。
        """
        async with self._session_factory() as db:
            task = await db.get(PlanTask, task_id)
            if task is None:
                logger.warning("规划任务不存在 task_id=%s", task_id)
                return
            if task.status == "running":
                return  # 已在跑（幂等）
            task.status = "running"
            task.started_at = datetime.now(UTC)
            await db.commit()
            _publish_status(task)

            request_data = task.request_data or {}
            provider = request_data.get("provider", "auto")
            locale = normalize_locale(request_data.get("language"))

            # 注入事件桥：agent 层每次 trace 回调，带上本任务 id
            set_plan_event_callback(lambda evt, tid=task_id: _plan_event_bridge(tid, evt))

            try:
                result = await asyncio.wait_for(
                    run_planning_agents(
                        request_data,
                        provider=provider,
                        max_corrections=settings.AGENT_MAX_CORRECTIONS,
                        max_review_rounds=settings.AGENT_MAX_REVIEW_ROUNDS,
                    ),
                    timeout=settings.TASK_EXECUTION_TIMEOUT,
                )
            except TimeoutError:
                logger.warning("规划任务超时 task_id=%s timeout=%s", task_id, settings.TASK_EXECUTION_TIMEOUT)
                task.status = "failed"
                task.error_message = t(locale, "plan.task.error_timeout")
                task.finished_at = datetime.now(UTC)
                await db.commit()
                _publish_status(task)
                return
            except Exception as exc:
                logger.exception("Agent 执行失败 task_id=%s", task_id)
                task.status = "failed"
                task.error_message = str(exc)
                task.finished_at = datetime.now(UTC)
                await db.commit()
                _publish_status(task)
                return

            if result.get("status") != "completed" or result.get("plan") is None:
                task.status = "failed"
                task.error_message = result.get("error") or t(locale, "plan.task.error_generic")
                task.finished_at = datetime.now(UTC)
                await db.commit()
                _publish_status(task)
                return

            # 成功：回写行程骨架 + TripPlan 快照（原子）
            plan = result["plan"]
            try:
                trip_id = await _persist_trip(db, request_data, plan, result)
            except Exception as exc:
                logger.exception("行程回写失败 task_id=%s", task_id)
                task.status = "failed"
                task.error_message = f"{t(locale, 'plan.task.error_persist')}: {exc}"
                task.finished_at = datetime.now(UTC)
                await db.commit()
                _publish_status(task)
                return

            task.status = "completed"
            task.provider = result.get("provider")
            task.model = result.get("model")
            task.trace = _normalize_trace(result.get("trace") or [])
            task.plan = plan
            task.trip_id = trip_id
            task.finished_at = datetime.now(UTC)
            await db.commit()
            _publish_status(task)

            logger.info("规划任务完成 task_id=%s trip_id=%s provider=%s days=%d agents=%s",
                        task_id, trip_id, result.get("provider"), len(plan.get("days", [])),
                        result.get("agents"))


def _stop_details(stop: dict[str, Any]) -> dict[str, Any] | None:
    """站点落库 details 白名单（读取路径元数据，非业务核心字段）。

    - is_transfer：多城市交通占位站标记（multi_city），时间轴/渲染据此识别；
    - source/source_url/address/geo/rating：既有来源元数据。
    """
    keys = ("source", "source_url", "address", "geo", "rating", "is_transfer")
    return {
        k: stop.get(k)
        for k in keys
        if stop.get(k) is not None
    } or None


async def _persist_trip(
    db: AsyncSession,
    request: dict[str, Any],
    plan: dict[str, Any],
    result: dict[str, Any],
) -> str:
    """把 Agent 生成的 plan 回写成 Trip / TripDay / Stop 骨架，返回 trip_id。"""
    locale = normalize_locale(request.get("language"))
    trip = Trip(
        owner=request.get("owner"),
        title=t(locale, "plan.trip.title", destination=request.get("destination", "")),
        destination=request.get("destination", ""),
        departure=request.get("departure"),
        trip_type=request.get("trip_type"),
        start_date=_parse_date(request.get("start_date")) or _today(),
        end_date=_parse_date(request.get("end_date")) or _today(),
        travelers=request.get("travelers", 1),
        budget=request.get("budget"),
        status="planning",
    )
    db.add(trip)
    await db.flush()

    for day in plan.get("days", []):
        day_record = TripDay(
            trip_id=trip.id,
            day_number=day.get("day_number", 0),
            date=_parse_date(day.get("date")),
            note=day.get("theme"),
        )
        db.add(day_record)
        await db.flush()
        # 方案 A：落库前给 0 价站点补确定性参考估算（不覆盖真实价），
        # 预算口径统一；同步带 estimate_sources 标注（诚实口径）。
        day_stops = day.get("stops") or []
        from app.services.budget_service import fill_stop_estimated_costs

        fill_stop_estimated_costs(day_stops, city=trip.destination)
        for idx, stop in enumerate(day_stops, start=1):
            details = _stop_details(stop)
            if stop.get("estimate_sources"):
                details = {**(details or {}), "estimate_sources": stop["estimate_sources"]}
            db.add(
                Stop(
                    day_id=day_record.id,
                    order_index=idx,
                    name=stop.get("name", ""),
                    stop_type=stop.get("type", "attraction"),
                    lat=stop.get("lat"),
                    lng=stop.get("lng"),
                    description=stop.get("description"),
                    estimated_cost=stop.get("estimated_cost"),
                    estimated_duration_minutes=stop.get("duration_minutes"),
                    # 保留来源元数据（前端地图/导出可用；将来可扩展富信息）
                    # is_transfer：多城市交通占位站标记（时间轴识别）
                    details=details,
                )
            )

    plan_record = TripPlan(
        trip_id=trip.id,
        plan_data=plan,
        trace=result.get("trace") or [],
        provider=result.get("provider"),
        model=result.get("model"),
        status="completed",
    )
    db.add(plan_record)
    await db.commit()
    return trip.id


def _parse_date(value: Any) -> date | None:
    """宽容解析日期（str / date / datetime）。"""
    if not value:
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, datetime):
        return value.date()
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _today() -> date:
    """当前业务日期（UTC 口径，唯一来源见 ``app.core.timeutil``）。"""
    return business_today()


# ── 全局执行器（在 lifespan 中启动/停止） ─────────────────────
_executor: PlanningExecutor | None = None


def get_executor(session_factory: async_sessionmaker[AsyncSession] | None = None) -> PlanningExecutor:
    """返回全局执行器。测试可传入 session_factory 覆盖（指向测试库）。"""
    global _executor
    if _executor is None:
        if session_factory is None:
            from app.core.database import SessionLocal

            session_factory = SessionLocal
        _executor = PlanningExecutor(session_factory)
    return _executor


# ── 任务 CRUD（供 API 使用） ─────────────────────────────────
async def create_task(db: AsyncSession, data: PlanRequest, *, owner: str | None = None) -> PlanTask:
    """创建规划任务并入队。

    画像注入：任务创建时（而非执行时）从 DB 读取当前用户画像，把画像摘要
    并入 request_data（随任务快照落库）。执行器消费 request_data 时无需再触库，
    且规划上下文与发起时刻的画像一致（可追溯）。
    """
    request_data = data.model_dump(mode="json")  # date → ISO 字符串，可 JSON 序列化
    if owner:
        request_data["owner"] = owner
        # 跨会话画像记忆：注入「历史偏好摘要」给 Agent（同程记忆关联性、Layla 个性化）
        from app.services import profile_service

        profile_ctx = await profile_service.profile_for_request(db, user_id=owner)
        if profile_ctx.get("profile_text"):
            request_data["profile_text"] = profile_ctx["profile_text"]
    task = PlanTask(
        owner=owner,
        request_data=request_data,
        status="pending",
    )
    db.add(task)
    await db.commit()
    await db.refresh(task)
    get_executor().submit(task.id)
    return task


async def get_task(db: AsyncSession, task_id: str, *, owner: str | None = None) -> PlanTask | None:
    """查询任务（校验 owner 权限；None 代表匿名身份，匹配 owner IS NULL）。"""
    stmt = select(PlanTask).where(PlanTask.id == task_id)
    if owner is None:
        stmt = stmt.where(PlanTask.owner.is_(None))
    else:
        stmt = stmt.where(PlanTask.owner == owner)
    return (await db.execute(stmt)).scalar_one_or_none()


def task_to_out(task: PlanTask) -> PlanTaskOut:
    """ORM → API 响应。"""
    return PlanTaskOut(
        task_id=task.id,
        status=task.status,  # type: ignore[arg-type]
        provider=task.provider,
        model=task.model,
        created_at=task.created_at,
        finished_at=task.finished_at,
        trip_id=task.trip_id,
        error=task.error_message,
        trace=task.trace,
        events=task.events,
        state=task.state,
        plan=task.plan,
    )