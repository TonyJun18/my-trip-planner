# 竞品分析收束：可执行任务清单与规格索引（2026-11-27）

> 输入：`docs/nightly/competitive-analysis/` 下 34 份每日分析（2026-09-21 ~ 2026-11-27）+
> `2026-11-23.md`（该份只在分支 `nightly/2026-11-23/0-competitive-analysis` 的 commit `dabfb37` 里，
> **未合入 main**，本清单从 git 历史读出）。
> 交叉核验：`openspec/specs/`（8 个 capability）、`openspec/changes/`（19 个在办 change + archive 8 个）、
> `docs/night-build-todo.md`（§1 队列 / §2 候选池 / §3 关闭记录 / §4 历史归档）、
> `docs/nightly/evaluations/`（评估记录）、`.hermes/plans/2026-11-09_095213-competitive-gap-proposals.md`、
> `docs/nightly/competitive-needs-to-verify-2026-11-20.md`，并对每条「已实现 / 已立项」重新落到
> 真实文件路径或 change 目录（核验结果见 §5）。
> 口径：本文件**只新增结论**，不改写任何历史分析报告；优先级 P0/P1/P2/P3 与规模 S/M/L 为本清单判定。

---

## §0 一页结论

| 指标 | 数值 | 说明 |
|---|---|---|
| 扫描报告 | **35 份** | 34 份在库 + 1 份（11-23）在未合并分支 |
| 抽出差距条目 | **187 条** | 脚本口径：各报告 §三 的「编号条目 / `G` 条目 / `差距 N` 小节」逐份取最大后相加（含复核备注与素材类，口径细节见 §2.1） |
| 去重后独立能力项 | **86 条** | 按能力主题归并（同一能力在多次报告反复出现只留一条，来源列全部列出） |
| 其中：仍开放候选 | **12 条** | 未立项、未实现；其中 P0 5 条 |
| 其中：已立项（OpenSpec change 在案） | **19 条** | 5 条已实现待归档（L-01/02/04/05/06）+ 1 条代码完成待部署（L-03）+ 8 条待实现（L-07~L-14）+ 5 条纯评估/纯文档未交付（L-15~L-19） |
| 其中：已实现并入 main | **41 条** | 每条给出真实代码路径 |
| 其中：关闭 / 不排期 | **14 条** | 每条给理由与重开条件（§4） |
| 本次新建 OpenSpec change | **5 个** | `openspec/changes/2026-11-27-*`，`openspec validate --strict` 全过 |

**一句话**：竞品补齐的主线已经收敛成三条——①**输入/起点自由**（六通道导入 → 内容级收集箱 →
弹性日期 → 一句话预填）；②**规划后链路深度**（质检七门 → 修订/重排 → 行前整理 → 行中 → 行后）；
③**中立 + 数据自由**（不碰库存佣金、导出/导出日历、可自托管）。缺口不再是「生成一份行程」，
而是**入口摩擦**（P0-2/3/4）、**死能力接线**（P0-1）和**形态收口**（P0-5）。

---

## §1 汇总表

> 证据列全部为真实存在的路径 / change 目录（核验见 §5）。「§4」指 `docs/night-build-todo.md` 第 4 节历史归档。

### 1.1 仍开放候选（C 组，12 条）

| 编号 | 来源（报告日期 §三 + 编号） | 差距一句话 | 现状判定 | 证据（真实路径 / change） | 优先级 | 规模 | 依赖 |
|---|---|---|---|---|---|---|---|
| C-01 | 10-28 白天立项 / 11-20 §五「差距集中在前端接线」 | 人工兜底评审队列后端在案（三信号派生 + 队列端点 + 15 例测试），**前端零接线** | 候选 → **P0 已立项** | `backend/app/services/escalation_service.py`、`backend/app/api/v1/trips_escalations.py`、`backend/tests/test_escalation.py`；`frontend/src` grep `escalat` = 0 | P0 | S | 无 |
| C-02 | 11-27 G1（Mindtrip 灵感捕获标配） | 只有**地点级**收集箱（FavoriteSpot），缺**内容级**收集箱（链接/正文 + 分类标签） | 候选 → **P0 已立项** | `backend/app/models/trip.py:256`（FavoriteSpot 字段无 url/body/tags）、`backend/app/api/v1/trips_favorite_spots.py` | P0 | M | 无 |
| C-03 | 11-23 G1（KAYAK 30% 对话含弹性日期）/ 11-26 G6 | `PlanRequest` 日期必填、表单强制双日期，「知道去哪但没定哪天走」无出口 | 候选 → **P0 已立项（补登记，原条目未进 §2）** | `backend/app/schemas/agent.py:48`（`start_date: date` 无默认值） | P0 | M | 无 |
| C-04 | 11-23 G2（Expedia 三品牌 NL Search + Highlights 一句话） | 缺「一句话描述 → 表单预填」的规则解析层（六通道导入是「贴已有内容」） | 候选 → **P0 已立项（补登记）** | `backend/app/services/note_import.py:53`（`_INJECTION_RE` 可复用）、`frontend/src/views/PlanWizard.vue` | P0 | M | 无 |
| C-05 | 11-26 G3（TREK 5.2.0 per-trip addons） | 功能全量暴露，无「按行程关掉费用/预订/协作/行后」的开关 | 候选 → **P0 已立项** | `backend/app/models/trip.py`（无 settings 列）、`backend/app/services/feature_flags.py`（仅全站 kill switch） | P0 | M | 无 |
| C-06 | 11-26 G1（TREK 邮件转发自动落行程） | `email_import` 只有粘贴文本版，无「转发到个人地址自动归集」通道 | 候选·评估（大概率维持粘贴版） | `backend/app/services/email_import.py`、`backend/app/api/v1/email_import.py` | P2 | M | 邮件基础设施（需用户决策） |
| C-07 | 11-26 G2（Waiz Scratch Map 3D 地球） | 行后记忆只有 2D 徽章墙 + 故事卡，无地图形态 | 候选·评估（非主线） | `backend/app/services/passport_service.py`、`frontend/src/components/PassportPanel.vue` | P2 | M | 无 |
| C-08 | 11-27 G3（Ask Maps 代打电话） | 无「电话/官网直达」入口（零凭证下的执行层替代物） | 候选·**待核实**（POI `phone` 字段是否在采集产物里未核验） | `backend/app/api/v1/trips_bookings.py`、`backend/app/agent/tools.py`（grep `phone` 无命中所属字段） | P2 | S | 先核 phone 字段 |
| C-09 | 11-22 G6（G8Trip 会反驳）+ 11-27 G4（执行力评分）+ §2 既有 | 日卡 overflow 只有 tooltip，缺「让 AI 压缩该日 / pushback」动作 | 候选 | `docs/night-build-todo.md` §2、`backend/app/services/plan_b.py`（Relaxed 变体在案） | P2 | S | 真实过载样本 |
| C-10 | 11-23 G3（Highlights 免登录 3 次/天） | 只有登录用户 quota 软提示，无分级免费配额 / guest 试用档 | 候选·**需用户决策**（guest-trial 重开条件） | `backend/app/services/quota_service.py`、`backend/app/api/v1/planner.py` | P2 | M | 用户立项（IP 限流 + 配额表） |
| C-11 | 11-13 G1 遗留 / §2 | `share_target` 已实现，Android 真机 e2e 未跑 | 候选·用户动作（非夜间任务） | `frontend/public/manifest.webmanifest`、`frontend/src/views/ShareTargetView.vue` | P2 | S | Android 设备 |
| C-12 | 11-07 / §2（画廊 v3 前置） | 画廊社区化（榜单/评论/举报/城市页）内容量不足 | 候选·观察（真实发布 ≥20 条再启） | `backend/app/services/gallery_service.py`、`frontend/src/views/GalleryView.vue` | P3 | L | 内容量 |

### 1.2 已立项（L 组，19 条 —— OpenSpec change 在案）

> 判定依据：`openspec/changes/<dir>/` 存在且 `openspec validate` 通过；「已实现」额外要求代码 + 测试在库。

| 编号 | 来源 | 差距一句话 | 现状判定 | 证据（change 目录 / 代码） | 优先级 | 规模 | 依赖 |
|---|---|---|---|---|---|---|---|
| L-01 | 11-20 G2 | 多封确认单批量归集 | 已立项·**已实现**（change 未归档） | `openspec/changes/2026-11-20-confirmation-batch-import/`、`backend/tests/test_email_import_batch.py` | P1 | S | 无 |
| L-02 | 11-20 G1 | 免费取消截止字段 + 倒计时 + 提醒 | 已立项·**已实现**（change 未归档） | `openspec/changes/2026-11-20-free-cancel-deadline/`、`backend/tests/test_free_cancel_deadline.py` | P1 | S | 无 |
| L-03 | 11-14 决裁（to-C 主线） | 香港轻量上线 + 判定线取数 | 已立项·**代码完成、待部署**（4/13 tasks） | `openspec/changes/2026-11-20-launch-deploy/`、`backend/tests/test_analytics_funnel.py` | P0（外部） | L | 服务器 / 域名 / HTTPS |
| L-04 | 11-15 G1 | 开放时段占位（不硬塞站点） | 已立项·**已实现**（change 未归档） | `openspec/changes/2026-11-22-open-slot/`、`backend/app/services/open_slot_validation.py`、`backend/tests/test_open_slot.py` | P1 | M | 无 |
| L-05 | 11-17 G3 | 同日换宿冲突检查 | 已立项·**已实现**（change 未归档） | `openspec/changes/2026-11-22-hotel-switch-conflict/`、`backend/app/services/hotel_switch_service.py`、`backend/tests/test_hotel_switch.py` | P1 | S | 无 |
| L-06 | 11-21 G2 | 四类结构缺口审计（空白天/缺夜/缺返程/段间） | 已立项·**已实现**（change 未归档） | `openspec/changes/2026-11-22-trip-gap-audit/`、`backend/app/services/trip_gap_service.py`、`backend/tests/test_trip_gap_service.py` | P1 | M | 无 |
| L-07 | 11-21 G1 | 免费取消提醒补 24h 第二时点（3 天 + 24h） | 已立项·未实现 | `openspec/changes/2026-11-22-cancel-reminder-24h/` | P1（上调） | S | L-02（已实现） |
| L-08 | 11-22 G1 | 预算内重排（Set a limit → reshuffle） | 已立项·未实现 | `openspec/changes/2026-11-22-budget-reshuffle/` | P1 | M | 无 |
| L-09 | 11-22 G2 | 偏好画像行程后写回闭环 | 已立项·未实现 | `openspec/changes/2026-11-22-preference-feedback/` | P1 | M | 无 |
| L-10 | 11-22 G3 | 每站 ≤3 家酒店并排对比卡 | 已立项·未实现 | `openspec/changes/2026-11-22-hotel-shortlist-compare/` | P1 | M | 无 |
| L-11 | 11-15 G2 | 多城市级重排 / 交通组合优化 | 已立项·未实现 | `openspec/changes/2026-11-22-multicity-optimizer/` | P2 | M | 无 |
| L-12 | 11-15 G3 | 用户录入台账盯价（不接实时价） | 已立项·未实现 | `openspec/changes/2026-11-22-price-watch-mini/` | P2 | M | 无 |
| L-13 | 11-15 G4 | 粘贴任意已有计划 → 结构化 | 已立项·未实现 | `openspec/changes/2026-11-22-paste-any-plan/` | P2 | M | 无 |
| L-14 | 11-20 G4 + 11-21 G3 | MCP 只读薄壳（对外 agent 接口） | 已立项·未实现 | `openspec/changes/2026-11-22-mcp-export/` | P2 | M | 无 |
| L-15 | 11-20 G3 | 签证/护照规则（纯评估，大概率关单） | 已立项·未实现 | `openspec/changes/2026-11-22-visa-rules-eval/` | P3 | S | 无 |
| L-16 | 11-17 G4 + 11-18 G2 | 17 文《收购季第二波》 | 已立项·未写（纯 docs） | `openspec/changes/2026-11-22-content-acquisition-season-2/` | P2 | S | 无 |
| L-17 | 11-20 G5 + 11-21 G4 | 18 文《地图就是规划器？》 | 已立项·未写（纯 docs） | `openspec/changes/2026-11-22-content-maps-is-the-planner/` | P2 | S | 无 |
| L-18 | 11-21 G4 | 19 文《收件箱就是行程？》 | 已立项·未写（纯 docs） | `openspec/changes/2026-11-22-content-inbox-is-the-trip/` | P2 | S | 无 |
| L-19 | 11-22 G4 | 文章《攻略工具的终局：内容平台收编中间层》 | 已立项·未写（纯 docs，**编号与 L-18 争「19 文」**，见 §6） | `openspec/changes/2026-11-22-content-xiaohongshu-acquisition/` | P2 | S | 无 |

### 1.3 已实现（I 组，31 条 —— 代码 + 测试在库）

| 编号 | 来源 | 差距一句话 | 现状判定 | 证据（真实路径） | 优先级 | 规模 | 依赖 |
|---|---|---|---|---|---|---|---|
| I-01 | 09-25 G1 / 09-26 G3 / 09-29 G1 / 10-05 / 11-10 G2 / 11-13 G1 | 六通道导入（笔记/截图/邮件/链接/社交/被动分享） | 已实现 | `backend/app/api/v1/note_import.py`、`screenshot_import.py`、`email_import.py`、`link_import.py`、`social_import.py`、`frontend/public/manifest.webmanifest` | — | — | — |
| I-02 | 10-23 G3 / 10-27 评估 | 中文攻略链接深度抽取（马蜂窝/穷游/携程/去哪儿/点评；小红书降级收藏） | 已实现（评估记录 10-22） | `backend/app/services/link_import.py`（`_DEEP_EXTRACT_PLATFORMS`）、`docs/nightly/evaluations/task-link-import-zh-eval-2026-10-22.md` | — | — | — |
| I-03 | 11-10 G3 | 导入召回率基准（中英文攻略/社交/邮件样本） | 已实现 | `backend/tests/test_import_recall.py`、`backend/tests/import_recall_samples.py` | — | — | — |
| I-04 | 10-23 G3 / 11-10 G1 | 地点级收集箱 + 一键成路线（收藏地点 → 新草稿行程） | 已实现 | `backend/app/api/v1/trips_favorite_spots.py`、`backend/app/services/favorite_spots_route_service.py`、`frontend/src/views/FavoritesView.vue` | — | — | — |
| I-05 | 09-21 G2 / 09-23 G1 / 09-24 G1 / 10-23 G4 | 分享 + 受邀编辑 + 投票 consensus + 访问密码 + TTL/吊销 | 已实现 | `backend/app/services/collab_service.py`、`share_lifecycle.py`、`backend/app/api/v1/trips_share.py`、`backend/tests/test_share_gate.py` | — | — | — |
| I-06 | 10-21 G1（评估 10-22） | 协作民主化：**采纳参与率透出**；四档投票与 vote-only 降级 | 已实现（部分） | `backend/app/services/collab_service.py:254`（`participation`）、`docs/nightly/evaluations/task-collab-democracy-eval-2026-10-22.md` | — | — | — |
| I-07 | 09-22 G1 | 主动提问（人群/节奏/避峰/备选） | 已实现 | `backend/tests/test_active_questions.py` | — | — | — |
| I-08 | 09-22 G2 / 10-27 | 画像 + 行为记忆 + 偏好条目注入 | 已实现 | `backend/app/services/profile_service.py`、`preference_service.py`、`backend/tests/test_preference_inference.py` | — | — | — |
| I-09 | 09-21 G3 / 09-25 G3 / 10-03 | 自驾 DrivingGate + 高德真实路径 + 经停建议 | 已实现 | `backend/app/services/driving_service.py`、`amap_driving.py`、`backend/tests/test_amap_driving.py` | — | — | — |
| I-10 | 09-22 G4 / 09-25 G2 | Plan B 备选方案 | 已实现 | `backend/app/services/plan_b.py`、`backend/app/api/v1/plan_b.py`、`backend/tests/test_plan_b.py` | — | — | — |
| I-11 | 09-23 G4 / 10-02 G1 | 行内手动编辑 + 地图拖拽修订（统一 diff 内核） | 已实现 | `backend/app/services/map_edit_service.py`、`backend/app/api/v1/map_edit.py`、`frontend/src/components/TripMap.vue` | — | — | — |
| I-12 | 09-21 G1 / 09-26 G1 / 10-27 | 预算估算口径 + 人均分摊 + 多币种汇率台账 | 已实现 | `backend/app/services/budget_service.py`、`expense_service.py`、`backend/app/api/v1/expenses.py` | — | — | — |
| I-13 | 10-27 price-realism（评估 10-28） | 价格真实性：高德 POI 人均消费/评分入估算（无则 0 不编造） | 已实现 | `backend/tests/test_price_realism.py` | — | — | — |
| I-14 | 09-26 G5 / 11-09 离线降级 | PWA 离线壳 + 离线降级按日列表 + 安装引导 | 已实现 | `frontend/public/sw.js`、`frontend/src/utils/pwa.js` | — | — | — |
| I-15 | 10-09 灵感入口 / 10-17 G4 | 灵感入口 + 23 目的地知识库 + 城市模板 | 已实现 | `backend/app/services/inspiration_service.py`、`backend/app/api/v1/inspiration.py`、`backend/tests/test_inspiration_service.py` | — | — | — |
| I-16 | 10-09 G2 / 10-21 G2 / 10-30 G2 | TimeGate：营业时间与时长 + 餐饮锚定 + 体力系数（站间步行降级关单） | 已实现 | `backend/app/services/time_validation.py`、`backend/tests/test_time_validation.py` | — | — | — |
| I-17 | 10-09 G3 | 地图 pin 信息卡 + 按日连线 | 已实现 | `frontend/src/components/TripMap.vue` | — | — | — |
| I-18 | 10-11 G1 | 行中今日视图 + 打卡 / 跳过 / 顺延 | 已实现 | `backend/app/services/live_service.py`、`frontend/src/components/trip-detail/TripDetailLiveToday.vue`、`backend/tests/test_live_service.py` | — | — | — |
| I-19 | 10-11 G2 / 10-23 G2 | 打包清单 + 费用记录与人均结余 | 已实现 | `frontend/src/components/PackingList.vue`、`backend/app/services/expense_service.py`、`backend/tests/test_expense_split.py` | — | — | — |
| I-20 | 10-15 G1 | 多城市段排程 + 段间交通占位 + 衔接校验 | 已实现 | `backend/app/services/multi_city.py`、`backend/tests/test_multi_city.py` | — | — | — |
| I-21 | 10-15 G2 | 行程事件主动通知 + WS 事件流 | 已实现 | `backend/app/services/event_service.py`、`frontend/src/components/TripEventFeed.vue` | — | — | — |
| I-22 | 10-17 G1 / 11-14 G1+G2 | 灵感画廊 v2 + 首页推荐动态化 + 点赞 | 已实现 | `backend/app/services/gallery_service.py`、`frontend/src/views/GalleryView.vue`、`frontend/src/views/LandingPage.vue`、`backend/tests/test_gallery_likes.py` | — | — | — |
| I-23 | 10-19 G1 / 11-13 G2 | 动态事实特例表（周一闭馆/免费周日）+ 闭馆类目覆盖度审计 | 已实现 | `backend/app/services/dynamic_facts.py`、`backend/tests/test_dynamic_facts.py`、`docs/nightly/evaluations/task-monday-closure-coverage-2026-11-13.md` | — | — | — |
| I-24 | 10-23 G1 / 11-08 G4 | 导出自由：JSON + ICS 日历 + 打印（双路径 owner/share） | 已实现 | `backend/app/services/export_service.py`、`backend/app/api/v1/export.py`、`backend/tests/test_ics_export.py` | — | — | — |
| I-25 | 10-28 / 10-30 G1 / 11-10 台账 | 预订 outlink 台账 + 状态机 + 前瞻扫描 + 预订节奏 | 已实现 | `backend/app/services/booking_service.py`、`booking_rhythm.py`、`backend/app/api/v1/trips_bookings.py`、`backend/tests/test_booking_scan.py` | — | — | — |
| I-26 | 11-07 G3 / 11-08 | 登录用户额度软提示（零表零迁移投影） | 已实现 | `backend/app/services/quota_service.py`、`backend/tests/test_quota_service.py` | — | — | — |
| I-27 | 11-08 G5 / 10-29 solver | 一键「优化顺序」（首站锚定 + 最近邻 + 省 ≥1% 才改） | 已实现 | `backend/app/services/day_optimizer.py`、`backend/app/api/v1/reorder_commit.py`、`backend/tests/test_day_optimizer.py` | — | — | — |
| I-28 | 11-09 G1 / 11-11 概率评估 | 天气感知排程 + 行中天气卡 + 降雨概率（无字段不渲染） | 已实现 | `backend/app/services/weather_validation.py`、`backend/tests/test_weather_probability_card.py` | — | — | — |
| I-29 | 11-10 G4 | 行程内结构化问答（零 LLM 防编造，`available=false` 明说查不到） | 已实现 | `backend/app/services/property_qa_service.py`、`backend/app/api/v1/trips_property_qa.py`、`backend/tests/test_property_qa.py` | — | — | — |
| I-30 | 11-13 G3 | 重复站点确定性查重（RepeatGate，同日/相邻天始终查） | 已实现 | `backend/app/services/repeat_detector.py`、`backend/tests/test_repeat_detector.py` | — | — | — |
| I-31 | 11-17 G1 | 目的地地理锚定 + 80km 离群检测（GeoGate） | 已实现 | `backend/app/services/geo_sanity.py`、`backend/tests/test_geo_sanity.py` | — | — | — |
| I-32 | 11-17 G2 | 候选淘汰理由透出（`drop_reason`，rule_based） | 已实现 | `backend/app/services/drop_reason_service.py`、`backend/tests/test_drop_reason.py` | — | — | — |
| I-33 | 11-18 G1 | 结构化饮食 chips（素食/清真/海鲜忌口…） | 已实现 | `backend/tests/test_dietary_chips.py` | — | — | — |
| I-34 | 11-10 G3 派生 / 11-14 | 质检报告五→六类聚合 + 导出/分享 | 已实现 | `backend/app/services/quality_report_service.py`、`backend/app/api/v1/trips_quality_report.py`、`frontend/src/components/QualityReportPanel.vue`、`backend/tests/test_quality_report.py` | — | — | — |
| I-35 | 11-14 白天 | 单日多点导航深链（Google waypoints ≤9 / Apple·高德单点） | 已实现 | `frontend/src/utils/mapLinks.js`、`frontend/src/components/trip-detail/DayNavButton.vue` | — | — | — |
| I-36 | 10-28 / 11-09 竞品 | 行后：评分 + 护照徽章 + 故事卡 + 旅程时间轴 | 已实现 | `backend/app/services/passport_service.py`、`story_service.py`、`journey_service.py`、`rating_service.py` | — | — | — |
| I-37 | 11-09 机票特价 | 全网机票特价 → 2–3 方案 → 工作台确认（`price_kind=from` 诚实口径） | 已实现 | `backend/app/services/flight_deals_service.py`、`backend/tests/test_flight_deals.py` | — | — | — |
| I-38 | 11-09 小红书通道 | 小红书发布三通道（manual / agent 扩展 / rpa 驱动） | 已实现 | `backend/app/services/publishers/registry.py`、`backend/tests/test_xhs_publishers.py` | — | — | — |
| I-39 | 11-07 G2 / 11-08 G1 | 预订中立性显性化（README 中立声明 + 落地页价值卡 + `_deeplink` 零联盟参数） | 已实现 | `backend/app/services/booking_service.py`（`_deeplink`）、`docs/nightly/evaluations/task-booking-neutrality-eval-2026-11-08.md` | — | — | — |
| I-40 | 09-22 G5 / 10-11 移动 / 11-08 flag | 前端工程底座：i18n zh/en、移动端 shell 与断点、feature flag 回滚口 | 已实现 | `frontend/src/locales/zh-CN.js`、`frontend/src/App.vue`、`backend/app/services/feature_flags.py`、`backend/tests/test_feature_flags.py` | — | — | — |
| I-41 | 11-13 G3（内容派生） | 43% 缺陷研究实证补 12 文（六类模式 + 周一 53% + 修复率 79.6%） | 已实现（docs） | `docs/articles/12-ai-travel-crashes.md`（三更段） | — | — | — |

### 1.4 关闭 / 不排期（X 组，14 条 —— 详见 §4 理由）

| 编号 | 来源 | 差距一句话 | 现状判定 | 证据 | 优先级 | 规模 | 依赖 |
|---|---|---|---|---|---|---|---|
| X-01 | 10-11 / 11-13 G5 | Reels/视频内容解析（视频理解 + 平台反爬） | 关闭（零凭证边界外） | `docs/night-build-todo.md` §3 `task-video-parse` | — | — | 视频模型预算/平台 API |
| X-02 | 11-09 G3 | 相册照片 EXIF → 地点候补 | 关闭（Web 拿不到可靠 GPS） | `docs/nightly/evaluations/task-photo-import-eval-2026-11-09.md` | — | — | 原生壳 |
| X-03 | 10-17 G3 / 11-23 G5 | 行中锁屏 / 常驻条（Live Activities 等价物） | 关闭（PWA 无等价能力） | `docs/nightly/evaluations/task-live-lockscreen-eval-2026-10-22.md` | — | — | 原生壳 |
| X-04 | 11-14 G3 | 目的地独立内容页 | 关闭（画廊筛选 + 城市模板已覆盖） | `docs/night-build-todo.md` §3 `task-destination-page-eval` | — | — | 目的地深度供给 |
| X-05 | 11-07 佐证 / 09 系列 | 画廊社区化 v3（榜单/评论/举报/城市页） | 不排期（内容量 <20 条） | `docs/night-build-todo.md` §3 `task-gallery-community-v3` | — | — | 真实发布 ≥20 条 |
| X-06 | 11-14 G4 | 管理后台 + ADMIN 角色 | 关闭（无交易/库存，无需 CRUD 后台） | `docs/nightly/competitive-analysis/2026-11-14-travora-ota.md` | — | — | 运营侧干预需求 |
| X-07 | 11-14 G5 | 订单 / 支付闭环 | 关闭（中立定位，11-08 已决裁） | `docs/nightly/evaluations/task-booking-neutrality-eval-2026-11-08.md` | — | — | 资质/合规/资金 |
| X-08 | 11-14 G6 | 微信小程序独立端 | 关闭（PWA 等价，与零凭证冲突） | `docs/nightly/competitive-analysis/2026-11-14-travora-ota.md` | — | — | 腾讯账号体系 |
| X-09 | 10-15 G4 / 11-18 G3 / 11-23 G3 | 免登录 guest 建行程 | 关闭（LLM 成本敞口，无 IP 限流） | `docs/nightly/evaluations/task-guest-trial-2026-10-15.md` | — | — | IP 限流 + 配额表（用户立项） |
| X-10 | 10-10 / 11-15 / 11-23 G4 | 盯价接外部实时价 / 对话内实时价 | 关闭（无免费实时价源） | `docs/nightly/evaluations/task-price-alert-eval-2026-10-22.md` | — | — | 付费数据源凭证 |
| X-11 | 11-15 备注 | 一键结清 / 资金动作 | 关闭（零资金边界） | `docs/nightly/competitive-analysis/2026-11-15.md` §3 备注 | — | — | 支付资质 |
| X-12 | 11-13 G4 | 行后照片归位 / 自动日记 | 关闭（需原生壳 + 系统媒体权限） | `docs/nightly/evaluations/task-photo-import-eval-2026-11-09.md` | — | — | 原生壳 |
| X-13 | 11-20 G7 | IM 通道（WhatsApp / IG） | 关闭（第三方合规与凭证） | `docs/nightly/competitive-analysis/2026-11-20.md` §三 G7 | — | — | 平台开放接口 |
| X-14 | 10-30 G2 分支 | 站间步行时长估算 | 关闭（规则估算不可靠 / API 需凭证） | `docs/nightly/evaluations/task-meal-walk-anchors-eval-2026-10-30.md` | — | — | 付费路径 API |

---

## §2 判重说明

### 2.1 计数口径（可复现）

- 「抽出差距条目 187 条」= 逐份扫 `docs/nightly/competitive-analysis/*.md` 的 §三 区段，
  对每份取「`G` 开头加粗条目数 / `### 差距 N` 小节数 / 编号列表条目数」三者最大值，再逐份相加。
  该口径**包含**复核备注（`（复核备注·不进队列）`）与素材类条目——它们不是行动项，但它们是
  判重时必须解释的输入，故计入分子。
- 「去重后 86 条」= 本文件四张表的行数（12 + 19 + 41 + 14）。同一能力在多次报告出现只留 1 行，
  来源列把全部出处列出（这正是本清单的价值：同一个能力会被多份报告反复提出——例如
  「输入侧导入」横跨 09-25 / 09-26 / 09-29 / 10-05 / 10-11 / 10-23 / 11-10 / 11-13 / 11-26 共 9 份，
  不归并就会在候选池里长出 9 个重复条目）。

### 2.2 去重规则（按能力主题，不按 slug）

1. **同一能力不同措辞 → 合并**：「营业时间校验」「闭馆翻车」「周一闭馆」「TimeGate」是同一能力
   （I-16 / I-23）；「笔记导入」「截图导入」「邮件导入」「链接导入」「社交导入」「share_target」
   同属「输入侧自由」（I-01，六通道各留路径）。
2. **「评估型」与「实现型」不合并**：例如 X-10（盯价接实时价，已关单）与 L-12
   （用户录入台账盯价，已立项）是同一竞品信号的两个不同方案，二者**分列**，避免「关单」掩盖
   「降级版仍在办」。
3. **已实现 vs 已立项不合并**：`open-slot` / `hotel-switch` / `trip-gap` 三个 change 已实现但
   tasks.md 未勾选、change 未归档，仍列在 L 组并标「已实现」——归档动作未完成是治理缺口（§6），
   不因「代码在」就从待办里抹掉。
4. **派生条目挂靠主条**：11-13 G3（43% 缺陷研究）同时派生了「重复查重」（I-30）、
   「周一闭馆覆盖」（I-23）、「内容文章」（I-41）三条行动项，研究本身只作来源标注。
5. **内容类（`content-*`）按「文章」合并**：同一篇文章的多轮素材升级（17/18/19 文）合并为一条
   change，素材升级不再单列行。

### 2.3 判不准、按「待核实」处理（不臆断）

| 条目 | 为什么判不准 | 已核实到的部分 | 需要谁定 |
|---|---|---|---|
| C-08 电话/官网直达 | 零凭证替代物依赖 POI 是否带 `phone` 字段，本卡未核验（11-27 §五 原报告也标注「留待评估时核实」） | `backend/app/api/v1/trips_bookings.py` 存在 outlink 通路；`backend/app/agent/tools.py` grep `phone` 无字段归属 | 评估时先 grep 高德返回值/`StopSchema` |
| L-19 vs L-18 文章编号 | 两个 change 都自称「19 文」 | 两者 `proposal.md` 分别写「编号 19 以发布清单续号为准」与「裂 19 文」 | 写文时按 `docs/articles/publish-list.md` 实际续号裁定 |
| L-03 上线主线 | 代码完成但 4/13 tasks、外部动作未做 | `openspec/changes/2026-11-20-launch-deploy/` + `tests/test_analytics_funnel.py` | 用户（服务器/域名） |

### 2.4 本次新增的 5 个 P0 change 与既有 change 的关系

- 5 个 P0 **全部是此前没有 change 目录的项**（C-01~C-05），因此不存在与既有 change 重复立项。
- 未交付的 13 条（L-07~L-19：8 条代码 + 5 条内容/评估）**不重复建 change**，只在本清单排优先级与在 §2 候选池登记。
- 已实现但 change 未归档的 5 条（L-01/02/04/05/06）**建议补勾 tasks.md 并归档**，不在本清单新建任何东西；
  L-03（上线主线）代码完成但要等服务器/域名等外部动作完成后才能归档。

---

## §3 P0 清单（5 条，每条已建 OpenSpec change）

> P0 判定线：**不做会立刻掉用户或掉信任**，且单条 ≤ M 规模、零凭证、可在一到两夜内交付。

### P0-1 人工兜底评审队列前端接线（`task-escalation-review-frontend`）

- **change**：`openspec/changes/2026-11-27-escalation-review-frontend/`（capability `escalation-review`）
- **现在做的理由**：后端 10-28 就已落地（三信号派生 + `/trips/escalations` + 15 例测试），
  前端 `grep escalat frontend/src` = 0 —— 这是**已经付过成本的死能力**，接线成本 S（3 个入口 +
  1 个纯函数 + i18n），是全仓库「投入产出比最高」的一条。
- **不做的后果**：低置信行程被系统标了「需人工复核」，但用户和自托管者永远看不到这个信号 →
  质检闭环在最后一步断掉，`escalation_service` 与 `TripOut.escalated` 成为只存在于测试里的代码。
- 依赖：无。规模 S。

### P0-2 内容级灵感收集箱（`task-inspiration-capture-eval` → `2026-11-27-inspiration-capture`）

- **change**：`openspec/changes/2026-11-27-inspiration-capture/`（capability `inspiration-capture`）
- **现在做的理由**：Mindtrip 11-12 把「文章/IG/TikTok/YouTube/Pin 一键收集分类」做成头部标配；
  我们六通道导入全是 trip-first（解析完必须立刻并入某条行程），地点级收集箱
  （`models/trip.py:256`）装不下「一篇攻略」——用户看到素材只能「立刻用完或丢掉」。
  实现复用 favorite-spots 全套模式（幂等键/批量/owner 隔离），成本可控（M）。
- **不做的后果**：「先收集、后规划」这条真实用户流在第一步就断，输入自由主线缺一段；
  越往后（capture 表设计、ImportDialog 入口）改动面越大。
- 依赖：无（复用 `note_import` / `social_import` 纯解析）。规模 M。

### P0-3 弹性 / 开放式日期起点（`task-flexible-date-eval` → `2026-11-27-flexible-date`）

- **change**：`openspec/changes/2026-11-27-flexible-date/`（capability `flexible-date`）
- **现在做的理由**：KAYAK 官方量化「**30% 的采样对话含弹性/开放式日期请求**」，而我们
  `PlanRequest.start_date` 必填（`schemas/agent.py:48`）、表单强制双日期——「知道去哪但没定哪天」
  这个最高频起点我们没有出口。只做「建议窗口 + 一键预填」，不动排程链路，M→S 之间。
- **不做的后果**：起点摩擦继续高于竞品，用户在第一步流失；且这条与 P0-4 是同一个漏斗
  （描述需求 → 定日期 → 生成），缺一段会让另一段的收益打折。
- 依赖：无（复用 `inspiration_service.DESTINATIONS.best_season`）。规模 M。

### P0-4 一句话描述 → 表单预填（`task-nl-description-search-eval` → `2026-11-27-nl-description-search`）

- **change**：`openspec/changes/2026-11-27-nl-description-search/`（capability `nl-plan-parse`）
- **现在做的理由**：Expedia 三品牌（Vrbo / Hotels.com）铺开 Natural Language Search
  （10-28 官方）+ Highlights「一句话 → 40 秒出稿」——「描述需求而非填筛选框」是 2026 下半年
  输入范式共识；我们只有结构化长表单 + 六通道导入（贴内容，非说需求）。规则解析可覆盖
  目的地/天数/预算/人数/节奏/兴趣，且**可参数化单测**，成本 M。
- **不做的后果**：长表单继续是转化漏斗最宽的一处漏点；同时 `note_import._INJECTION_RE` 的
  敌意剥离能力闲置在导入侧，无法服务起点。
- 依赖：无。规模 M。

### P0-5 按行程的模块开关（`task-trip-feature-toggle-eval` → `2026-11-27-trip-feature-toggle`）

- **change**：`openspec/changes/2026-11-27-trip-feature-toggle/`（capability `trip-feature-toggle`）
- **现在做的理由**：TREK 5.2.0（11-23，开源自托管标杆）把 per-trip addons 做成标配；
  我们模块数量正在膨胀（费用/预订/协作/行后 + frames 市集 + servicing），却没有任何收口手段。
  老行程 `settings=NULL` → 全开，零迁移回填；`collab=false` 时后端拒绝**签发**新令牌（409），
  让开关有真实语义而不是装饰。
- **不做的后果**：隐私敏感 / 自托管用户无法「只要行程」；模块越多越只能靠「别用」，
  与「数据自由 + 可自托管」的定位自相矛盾。
- 依赖：无。规模 M。

---

## §4 关闭 / 不排期建议（附理由与重开条件，风格对齐 `docs/night-build-todo.md` §3）

| 条目 | 决策 | 理由 | 重开条件 |
|---|---|---|---|
| X-01 视频内容解析 | 关闭 | 需视频理解模型 + 平台反爬，违反零凭证边界；share_target 已覆盖「被动接收」漏斗 | 有视频模型预算或平台开放 API |
| X-02 相册 EXIF 导入 | 关闭 | Android 浏览器剥离 `ACCESS_MEDIA_LOCATION`、iOS 不可靠；反向地理编码需凭证 | 引入原生壳（Capacitor 等） |
| X-03 行中锁屏 / 常驻条 | 关闭 | PWA 无 Live Activities 等价能力；今日视图 + 事件流已覆盖核心需求 | 原生壳 + 锁屏 API |
| X-04 目的地独立内容页 | 关闭 | 画廊目的地筛选 + 23 城市模板已覆盖「目的地 → 规划」链条，增量不值得 | 有目的地深度内容供给（攻略/百科） |
| X-05 画廊社区化 v3 | 不排期 | 内容量前置：当前真实发布远低于 20 条，社区化会空转 | 真实发布 ≥20 条 |
| X-06 管理后台 + ADMIN | 关闭 | 无交易/库存/订单，五类内容无 CRUD 需求；画廊精选是 owner 自助 publish | 出现运营侧干预需求（只加 `is_staff` 单字段） |
| X-07 订单 / 支付闭环 | 关闭 | 11-08 已决裁「免费规划 + 中立跳转、不碰库存佣金」，且需资质/合规 | 有分销资质与合规方案 |
| X-08 微信小程序独立端 | 关闭 | PWA 已覆盖安装/离线/移动 Tab；小程序需腾讯账号体系 + 独立审核，与零凭证冲突 | 明确的小程序渠道需求 |
| X-09 免登录 guest 建行程 | 关闭 | 规划是多 agent LLM 多轮调用，匿名创建 = 免费算力敞口；无 IP 限流设施 | 先立「IP 限流 + 配额表 + 过期清理 + claim token」 |
| X-10 盯价接外部实时价 | 关闭 | 免费实时价 API 不存在（Amadeus 关停、Google 需生态登录）；降级版 L-12 已立项 | 出现可用且合规的免费/低价价源 |
| X-11 一键结清 / 资金动作 | 关闭 | 零资金边界（不碰支付、不做资金池） | 不重开（立场问题，非能力问题） |
| X-12 行后照片归位 / 自动日记 | 关闭 | 需系统媒体权限 + EXIF（Web 不可靠），与 X-02 同源 | 引入原生壳 |
| X-13 IM 通道（WhatsApp / IG） | 关闭 | 第三方平台合规 + 凭证成本；行中触达已由 PWA 通知覆盖 | 平台开放可用的消息 API |
| X-14 站间步行时长估算 | 关闭 | 规则估算跨城/远郊不可靠，高德步行 API / Google Directions 需凭证 | 有可用路径 API 或自托管 OSRM 方案 |

---

## §5 核验记录（可真跑，可复现）

### 5.1 代码 / change 路径核验

本文件中出现的每一条证据路径（以反引号标注的 `backend/` · `frontend/` · `openspec/` · `docs/`
开头路径，去掉 `:行号` 后缀）均以 `os.path.exists` 逐条核验。结果（2026-11-27 实跑）：

```
PATH_CHECK checked=159 missing=1
MISSING: docs/nightly/competitive-analysis/2026-11-23.md
```

唯一缺失项就是 §6.1 的治理发现：该份分析只存在于未合并分支
（`git show dabfb37:docs/nightly/competitive-analysis/2026-11-23.md` 可读，工作区无此文件）。
其余 158 条路径全部真实存在。

### 5.2 `openspec validate --strict`

`openspec validate --changes --strict`（仓库根，2026-11-27 实跑，原样输出）：

```
✓ change/2026-11-20-confirmation-batch-import
✓ change/2026-11-20-free-cancel-deadline
✓ change/2026-11-20-launch-deploy
✓ change/2026-11-22-budget-reshuffle
✓ change/2026-11-22-cancel-reminder-24h
✓ change/2026-11-22-content-acquisition-season-2
✓ change/2026-11-22-content-inbox-is-the-trip
✓ change/2026-11-22-content-maps-is-the-planner
✓ change/2026-11-22-content-xiaohongshu-acquisition
✓ change/2026-11-22-hotel-shortlist-compare
✓ change/2026-11-22-hotel-switch-conflict
✓ change/2026-11-22-mcp-export
✓ change/2026-11-22-multicity-optimizer
✓ change/2026-11-22-open-slot
✓ change/2026-11-22-paste-any-plan
✓ change/2026-11-22-preference-feedback
✓ change/2026-11-22-price-watch-mini
✓ change/2026-11-22-trip-gap-audit
✓ change/2026-11-22-visa-rules-eval
✓ change/2026-11-27-escalation-review-frontend
✓ change/2026-11-27-flexible-date
✓ change/2026-11-27-inspiration-capture
✓ change/2026-11-27-nl-description-search
✓ change/2026-11-27-trip-feature-toggle
Totals: 24 passed, 0 failed (24 items)
```

逐条单验（5 个新建 change）：

```
Change '2026-11-27-escalation-review-frontend' is valid
Change '2026-11-27-inspiration-capture' is valid
Change '2026-11-27-flexible-date' is valid
Change '2026-11-27-nl-description-search' is valid
Change '2026-11-27-trip-feature-toggle' is valid
```

### 5.3 与历史的一致性

- 本轮**未修改** `docs/nightly/competitive-analysis/` 下任何历史分析（`git status` 可证）。
- 本轮**未修改** `docs/night-build-todo.md` 的 §1 / §3 / §4，只在 §2 追加行（见 §6 的 diff 说明）。
- 无业务代码改动（`git status` 中 backend / frontend 无修改）。

---

## §6 治理发现（顺手记录，不在本卡修复）

1. **11-23 的竞品分析从未合入 main**：`docs/nightly/competitive-analysis/2026-11-23.md` 只存在于
   分支 `nightly/2026-11-23/0-competitive-analysis`（commit `dabfb37`），因此它的 3 条行动项
   （`flexible-date` / `nl-description-search` / `tiered-quota`）**从未进入 main 的 §2 候选池**。
   这不是「没有差距」，而是「差距丢了」——本清单把 3 条全部补回（C-03 / C-04 / C-10）。
2. **19 个在办 change 的 `tasks.md` 全部 0 勾选**，但其中 3 个（`open-slot` / `hotel-switch-conflict` /
   `trip-gap-audit`）代码与测试已在 main（`08751f0` merge 说明：「OpenSpec SDD 批次合入——
   trip-gap/hotel-switch/open-slot 三类质检 + 前端徽标」）。`tasks.md` 未勾选 + change 未归档
   会让「在办/已办」失真（`openspec list` 仍显示 0/11）。建议一次性补勾 + `openspec archive`。
3. **两个 change 争「19 文」编号**（`2026-11-22-content-inbox-is-the-trip` 与
   `2026-11-22-content-xiaohongshu-acquisition`），写文时须按 `docs/articles/publish-list.md`
   实际续号裁定，否则发布清单会出现两个⑲。
4. **`§2` 候选池里 6 条「已立项」行的落地状态已过期**（`open-slot` / `hotel-switch` / `trip-gap`
   已实现；`cancel-reminder-24h` 应上调）。本卡按约束不改写既有行，只在追加行里标注新状态。
5. **技能文档与仓库漂移**：`my-trip-planner-dev` 技能记「`PlanRequest` 在 `schemas/__init__.py` ~205」，
   实际在 `backend/app/schemas/agent.py:48`。本卡已顺手修正该技能条目（不影响业务代码）。

---

## 附：本次产出的 OpenSpec change 一览

| change 目录 | capability | 覆盖 | 规模 | 关键不做 |
|---|---|---|---|---|
| `openspec/changes/2026-11-27-escalation-review-frontend/` | `escalation-review` | 列表徽标 + 详情提示条 + 评审队列页（只读） | S | 通知/指派/写状态 |
| `openspec/changes/2026-11-27-inspiration-capture/` | `inspiration-capture` | 内容级收集箱（幂等 + 规则标签 + 只读解析） | M | 抓页面/视频解析/LLM 分类 |
| `openspec/changes/2026-11-27-flexible-date/` | `flexible-date` | 建议窗口 + 一键预填（不改必填契约） | M | 无日期生成/LLM 推日期 |
| `openspec/changes/2026-11-27-nl-description-search/` | `nl-plan-parse` | 一句话 → 表单预填（rule_based） | M | LLM 解析/自动提交 |
| `openspec/changes/2026-11-27-trip-feature-toggle/` | `trip-feature-toggle` | 4 键 per-trip 开关 + 签发前置 409 | M | 删数据/吊销既有链接/bitmask |
