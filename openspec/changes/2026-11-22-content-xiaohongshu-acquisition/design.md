# Design

## Context

- 既有资产（文章代码引用候选）：
  - 五通道导入：`backend/app/api/v1/note_import.py` / `screenshot_import.py` / `email_import.py` / `link_import.py` / `social_import.py` + 前端 share_target（`frontend/public/manifest.webmanifest` + `ShareTargetView.vue`）；
  - 四维质检 + trace：`time_validation.py`（TimeGate）/ `weather_validation.py` / `repeat_detector.py` / `dynamic_facts.py` / `geo_sanity.py` / `quality_report_service.py`；
  - 修订闭环：`revise_service.py`（`_apply_diff` / `_recompute_budget`）+ `solver_service.py` + `day_optimizer.py` + `reorder_commit.py`；
  - 中立跳转：`booking_service` outlink 方案 A（`_deeplink` 纯函数零联盟参数）；
  - 数据自由：`export_service.build_trip_export` / `build_trip_ics` + 前端导出入口。
- 素材来源：docs/nightly/competitive-analysis/2026-11-22.md §一.1（小红书收购圆周旅迹）+ §四（定位含义）。
- 约束：来源逐条标注；代码引用逐条核验与仓库一致；不写不可验证断言（11-09 教训：todo 曾记「TripPlanner AI utm 外链」无出处，未写入正文）。

## Goals / Non-Goals

- **Goals**：发布就绪文章（三例整合叙事 + 平台收编逻辑 + 独立层四支柱 + 代码引用核验）+ 发布清单卡片。
- **Non-Goals**：改代码；18 文素材替代（18 文《地图就是规划器？》是独立候选，本文是并列收官视角）；收购预测。

## Decisions

### D1. 文章编号 19（顺延机制）
候选池明文「接 15-18 文」，编号取发布清单当前最大 16 之后第 3 个位置（17=收购季第二波、18=地图就是规划器、19=本文）。若 17/18 未落地导致编号错位，以发文时 publish-list 实际顺延为准，change 内不写死绝对编号。

### D2. 三例整合叙事，收编逻辑做主线
Tripnotes（关停→重生）/ Layla（Expedia 收编）/ 圆周旅迹（小红书收编）三例的共因 = 「长在平台/大厂生态里的工具被生态收编」。圆周旅迹一例展开最多（平台数据 + 收购动机 + 我们对照）。

### D3. 文章结构
1. 引：小红书收购圆周旅迹（一手证据：天眼查股权变更 + 钛媒体 + pitravel.cn）
2. 三例整合时间线（对照 15 文《收购季》承接）
3. 平台收编逻辑：种草与下单之间最薄弱一环（平台数据 26 万创作者/2100 万篇/八成检索）
4. 独立层剩什么：深度质检 / 修订闭环 / 中立 / 数据自由（四支柱各自对应仓库代码，逐条核验）
5. 对照我们：五通道导入不依赖平台生态（输入自由安全边际）
6. 收尾：独立工具判断清单 + 承接 15-18 文
7. 代码引用核验清单（文末附，路径 + 行号级别）

### D4. 发布清单
`publish-list.md` 补 ⑲ 卡片（标题/日期/一句话）+ 速查表扩 15-19。