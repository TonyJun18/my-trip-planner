# content-acquisition-season-2 Specification

## Purpose

产出发布就绪文章《收购季第二波：OpenAI 下场之后，独立工具还剩什么》——收购从「收编品牌」
演进到「收编能力」，独立工具生存位收窄为「深度 + 中立 + 免费」。纯 docs，代码引用逐条
核验与仓库一致。

## ADDED Requirements

### Requirement: 文章完整性

系统 SHALL 交付 `docs/articles/17-acquisition-season-2.md`，包含：①收购「品牌→能力」
两阶段主线（Odessia 关停并入 GPT / Expedia $676M 三并购 B2B）；②11-18 证据升级
（Layla 两转向 + 市场三分层 Plan-only/Partial/Booked with human + 营销口径对照）；
③五支柱（四维质检/修订闭环/行中/导入自由/零付费墙）对应仓库代码；④承接 15/16 文。

#### Scenario: 五支柱对应代码

- **WHEN** 文章声称「独立工具剩深度/中立/免费」
- **THEN** 每支柱有仓库路径引用（质检 gate / revise_service / live_service / 导入通道 / quota）

### Requirement: 来源与清单登记

所有外部事实 SHALL 有出处（Odessia 11-10 / Expedia 11-17 / Layla 11-18）；`publish-list.md`
补 ⑰ 卡片 + 速查表 15-17；todo 候选池该项标注完成。

#### Scenario: 清单登记

- **WHEN** 文章完成
- **THEN** publish-list 有 ⑰ 卡片，todo 该项标注完成