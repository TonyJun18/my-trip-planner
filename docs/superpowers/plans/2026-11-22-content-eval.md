# 内容与评估实施计划（content-* 4 + visa-rules-eval）

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 交付三篇发布就绪文章（17 收购季第二波 / 18 地图就是规划器 / 19 收件箱就是行程 + 19 小红书收编——两篇 19 号按 publish-list 实际顺延编号）+ 一份签证规则评估记录（大概率降级关单）。纯 docs / 评估，无 pytest/build 需求，但代码引用必须逐条核验与仓库一致。

**Architecture:** 内容文沿用仓库既有模式（15/16/17/18 文先例）：`docs/articles/<NN>-<slug>.md` 全文 + `docs/articles/publish-list.md` 补卡片 + 速查表 + 文末代码引用核验清单；评估记录写 `docs/nightly/evaluations/task-visa-rules-eval-2026-11-22.md`（数据源矩阵 + 误报风险 + 维护成本 + 结论）。

**Tech Stack:** Markdown / 无代码。

**Spec:** 五个 change 的 spec.md + tasks.md 为 binding authority：
- `openspec/changes/2026-11-22-content-acquisition-season-2/{spec,tasks}.md`（17 文）
- `openspec/changes/2026-11-22-content-maps-is-the-planner/{spec,tasks}.md`（18 文）
- `openspec/changes/2026-11-22-content-inbox-is-the-trip/{spec,tasks}.md`（19 文 收件箱）
- `openspec/changes/2026-11-22-content-xiaohongshu-acquisition/{spec,tasks}.md`（19 文 小红书——编号协调）
- `openspec/changes/2026-11-22-visa-rules-eval/{spec,tasks}.md`（评估）

## Global Constraints

- 来源逐条标注（竞品分析文档为 primary evidence；外部事实必须有出处）。
- 不写不可验证断言（11-09 教训：无出处的「utm 外链」未写入 15 文）。
- 代码引用逐条 grep 核验与仓库一致（含行号级别），列在文末核验清单。
- 文章编号协调：17/18/19 候选池明文；**两篇 19 号（content-xiaohongshu-acquisition 与 content-inbox-is-the-trip）以 publish-list 实际续号为准**，不得重复编号。
- 纯 docs / 评估：无 pytest / build 需求；评估 change 若结论为降级关单 → todo §3 登记（决策/理由/重开条件）。
- 文章承接关系：15《收购季》→ 16《生成之后》→ 17《第二波》→ 18《地图》→ 19《收件箱》/《小红书收编》（收官视角）。

## Review Focus

1. **编号不冲突**：两篇 19 号候选都完成后 publish-list 无重复编号（Task 2/3/4 协调）。
2. **代码引用真实性**：文中每个仓库路径 grep 在案（不引用不存在文件/函数）（每篇 Task 1.3）。
3. **来源可追溯**：每篇外部事实（Odessia / Ask Maps / Vayo / 天眼查股权变更）有出处（每篇 Task 1.2）。
4. **评估结论一致性**：visa-rules 与 open-hours-real-eval（10-28 关单）同构困境表述一致，不推翻（Task 5）。
5. **速查表完整性**：publish-list 速查表扩到 15-19，卡片含标题/日期/一句话（每篇 Task 2）。

---

### Task 1: 17 文《收购季第二波》（content-acquisition-season-2）

**Files:**
- Create: `docs/articles/17-acquisition-season-2.md`
- Modify: `docs/articles/publish-list.md`（⑰ 卡片 + 速查表 15-17）
- Modify: `docs/night-build-todo.md`（候选池标注完成）

- [ ] **Step 1: 撰写全文**——收购「品牌→能力」两阶段主线（Odessia 关停并入 GPT / Expedia $676M 三并购 B2B）+ 11-18 证据升级（Layla 两转向 + 市场三分层 Plan-only/Partial booking/Booked with human + 营销口径 5M vs 1.1M+）+ 五支柱对应仓库代码（质检 gate / revise_service / live_service / 导入通道 / quota）+ 承接 15/16 文
- [ ] **Step 2: 来源与代码核验**——Odessia（11-10）/ Expedia（11-17）/ Layla（11-18）逐条有出处；引用仓库路径逐条 grep 在案
- [ ] **Step 3: 发布清单**——publish-list 补 ⑰ 卡片 + 速查表 15-17；todo 候选池 `content-acquisition-season-2` 标注完成
- [ ] **Step 4: 归档**——`openspec archive content-acquisition-season-2`

### Task 2: 18 文《地图就是规划器？》（content-maps-is-the-planner）

**Files:**
- Create: `docs/articles/18-maps-is-the-planner.md`
- Modify: `docs/articles/publish-list.md`（⑱ 卡片 + 速查表 15-18）
- Modify: `docs/night-build-todo.md`

- [ ] **Step 1: 撰写全文**——三波入口挤压主线（Ask Maps 欧洲 30 国 / 豆包地图闭环 / 携程 +400%）+ 11-21 升级（AI Mode Canvas / Vayo 收件箱 / Creator Studio 创作者经济）+ 独立层剩「规划后链路深度 + 中立 + 免费」+ Everway 行前整理缝隙 + 承接 15/16/17 文
- [ ] **Step 2: 来源与代码核验**——Ask Maps（11-16）/ 豆包（11-16）/ 携程（11-19）/ Vayo / Canvas / Creator Studio 逐条源标注；仓库路径 grep 核验
- [ ] **Step 3: 发布清单**——⑱ 卡片 + 速查表 15-18；todo 候选池 `content-google-maps-ask-maps` 标注完成
- [ ] **Step 4: 归档**——`openspec archive content-maps-is-the-planner`

### Task 3: 19 文《收件箱就是行程？》（content-inbox-is-the-trip）

**Files:**
- Create: `docs/articles/19-inbox-is-the-trip.md`
- Modify: `docs/articles/publish-list.md`（⑲ 卡片，或与小红书文协商顺延 ⑳）
- Modify: `docs/night-build-todo.md`

- [ ] **Step 1: 撰写全文**——三档数据主权光谱（Vayo 全量读 / Everway 转发 / 我们零凭证粘贴+批量）+ 巨头入场证明场景真实但合规成本高 + 零凭证路线是隐私友好中间档 + 对照 email_import 批量/台账/free-cancel-deadline + 承接 15-18 文
- [ ] **Step 2: 来源与代码核验**——Vayo（observer.com 11 月）/ Everway / Creator Studio 逐条源标注；email_import 批量 / parse_email_batch / free_cancel_deadline / 六通道 grep 核验
- [ ] **Step 3: 编号协调 + 发布清单**——与 Task 4（小红书文）协商编号（实际续号为准）；publish-list 补卡片 + 速查表 15-19；todo 候选池 `content-platform-takeover-3` 标注完成
- [ ] **Step 4: 归档**——`openspec archive content-inbox-is-the-trip`

### Task 4: 19 文《攻略工具的终局》（content-xiaohongshu-acquisition）

**Files:**
- Create: `docs/articles/19-xiaohongshu-acquisition.md`（与 Task 3 编号协调，可能 ⑳）
- Modify: `docs/articles/publish-list.md` + `docs/night-build-todo.md`

- [ ] **Step 1: 撰写全文**——三例整合时间线（Tripnotes 关停→重生 / Layla 被 Expedia 收编 / 圆周旅迹被小红书收编）+ 平台收编逻辑（种草与下单之间最薄弱一环 + 26 万创作者/2100 万篇/八成检索）+ 独立层四支柱（质检/修订/中立/数据自由）+ 对接 15-18 文
- [ ] **Step 2: 来源与代码核验**——天眼查股权变更 + 钛媒体 tmtpost.com/8186386.html + pitravel.cn 逐条源标注；五通道导入 / 质检 / 修订 / 导出 / 中立 `_deeplink` grep 核验
- [ ] **Step 3: 编号协调 + 发布清单**——与 Task 3 协商（发文的实际续号）；publish-list 补卡片 + 速查表 15-19；todo 候选池 `content-xiaohongshu-acquisition` 标注完成
- [ ] **Step 4: 归档**——`openspec archive content-xiaohongshu-acquisition`

### Task 5: visa-rules 评估记录（visa-rules-eval）

**Files:**
- Create: `docs/nightly/evaluations/task-visa-rules-eval-2026-11-22.md`
- Modify: `docs/night-build-todo.md`（§2 标注 + 若关单则 §3 登记）

- [ ] **Step 1: 撰写评估记录**——数据源矩阵（静态规则库 / 官方 API / 政府官网人工维护 / Everway 同行）+ 误报风险分析（签证政策变更 vs 营业时间误报后果量级）+ 维护成本估算 + 结论（大概率降级关单 或 限定小范围最小版待立项）+ 诚实口径要求（若做必带「以官方为准」，复用 `_OFFICIAL_HINT` 模式）
- [ ] **Step 2: 一致性核验**——与 11-20 G3 证据一致（grep visa 仅文案命中在案）；与 open-hours-real-eval（10-28 关单）同构表述一致
- [ ] **Step 3: 登记**——todo §2 标注「评估完成 → 降级关单（或最小版待立项）」+ 若关单则 §3 登记（决策/理由/重开条件）
- [ ] **Step 4: 归档**——`openspec archive visa-rules-eval`（若结论转立项则改走功能 change，不归档）

### Task 6: 收尾核验（全部 5 change）

- [ ] **Step 1: 校验**——`openspec list` 五个 change 全 0/N 或已 archive；`docs/articles/` 17/18/19 文 + publish-list 无重复编号；`docs/nightly/evaluations/` 评估记录在案
- [ ] **Step 2: 代码引用终审**——每篇文末核验清单与仓库实际一致（抽查 2-3 个路径 grep）
- [ ] **Step 3: 汇报**——todo 五项标注完成 + 最终交付清单（文章清单 + 编号表 + 评估结论）