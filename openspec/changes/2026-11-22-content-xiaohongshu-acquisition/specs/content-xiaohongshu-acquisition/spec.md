# content-xiaohongshu-acquisition Specification

## Purpose

产出发布就绪文章《攻略工具的终局：内容平台收编中间层》——以小红书全资收购圆周旅迹为引，
梳理三条「内容×工具」整合案例，论证独立工具只剩「平台拿不走的东西」（深度质检/修订闭环/
中立/数据自由），并对照我们五通道导入的非平台依赖安全边际。纯内容交付物（docs），
代码引用逐条核验与仓库一致。

## ADDED Requirements

### Requirement: 文章完整性

系统 SHALL 交付 `docs/articles/19-xiaohongshu-acquisition.md`（编号以发布清单实际续号为准），
内容包含：①三例整合时间线（Tripnotes 关停→重生 / Layla 被 Expedia 收编 / 圆周旅迹被
小红书收编）；②平台收编逻辑（种草与下单之间最薄弱一环 + 平台数据）；③独立层四支柱
（深度质检/修订闭环/中立/数据自由）各自对应仓库代码；④文末代码引用核验清单。

#### Scenario: 三例时间线

- **WHEN** 读者阅读文章
- **THEN** 能看到三个「内容×工具」整合案例的时间顺序与各自结局（关停/收编）

#### Scenario: 四支柱对应代码

- **WHEN** 文章声称「独立层剩深度质检/修订闭环/中立/数据自由」
- **THEN** 四项各自有仓库路径引用（time_validation 等 / revise_service / booking outlink / export_service）

### Requirement: 来源与断言纪律

所有外部事实 SHALL 有出处（天眼查股权变更 + 钛媒体 + pitravel.cn 等）；无出处的断言
SHALL 不写入正文（11-09 教训：todo 曾记无出处的「utm 外链」未写入 15 文）。

#### Scenario: 来源追溯

- **WHEN** 文章提到「小红书全资收购圆周旅迹」
- **THEN** 有来源引用（天眼查 + 钛媒体 tmtpost.com/8186386.html）

### Requirement: 发布清单登记

`docs/articles/publish-list.md` SHALL 补 ⑲ 卡片（标题/日期/一句话）+ 速查表扩 15-19；
`docs/night-build-todo.md` §2 候选池该项 SHALL 标注完成。

#### Scenario: 清单登记

- **WHEN** 文章完成
- **THEN** publish-list 有 ⑲ 卡片，todo 候选池该项标注完成