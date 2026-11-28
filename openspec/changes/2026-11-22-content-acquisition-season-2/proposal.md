# Proposal

## Why

11-10 OpenAI acqui-hire Odessia（$6M pre-seed/Sequoia、$60M+ 规划额、**产品关停**——巨头不再「买了继续运营」，而是并入自家通用 agent）+ Expedia $676M 三并购（Tiqets/CarTrawler/Layla，B2B one-stop-shop 逻辑）是 15 文《收购季》（11-07）的强增量（11-17 竞品分析 §3.4）：收购从「收编品牌」演进到「收编能力」→ 独立工具生存位收窄为「深度 + 中立 + 免费」。

本 change 是 11-17 §3.4（`content-acquisition-season-2`）+ 11-18 证据升级（Layla 收购后产品两转向 + 官方对比文市场三分层 Plan-only/Partial booking/Booked with human + 营销口径打架 5M 用户 vs 1.1M+ trips）的立项落地：写 17 文，接 15/16 文。

## What Changes

- 新文章 `docs/articles/17-acquisition-season-2.md`《收购季第二波：OpenAI 下场之后，独立工具还剩什么》：
  - 主线：收购从「收编品牌」→「收编能力」（Odessia 关停并入 GPT、Expedia 三并购 B2B 逻辑）；
  - 11-18 证据升级：Layla 收购后产品两转向 + 市场三分层（Plan-only / Partial booking / Booked with human）+ 营销口径对照（5M 用户 vs 1.1M+ trips）；
  - 落到我们五支柱（四维质检 / 修订闭环 / 行中 / 导入自由 / 零付费墙），代码引用逐条核验与仓库一致；
  - 承接 15 文《收购季》、16 文《生成之后》。
- `docs/articles/publish-list.md` 补 ⑰ 卡片 + 速查表 15-17。
- **不做**：改代码；收购预测；与 15 文重复铺陈。

## Capabilities

### New Capabilities

- `content-acquisition-season-2`: 内容资产——17 文《收购季第二波》+ 发布清单卡片，代码引用逐条核验。

## Impact

- **文档**：`docs/articles/17-acquisition-season-2.md` + `publish-list.md` ⑰ 卡片。纯 docs 无 pytest/build 需求。