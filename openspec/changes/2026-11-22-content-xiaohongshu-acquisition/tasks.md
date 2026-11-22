# Tasks — content-xiaohongshu-acquisition

> 纯内容交付物（docs），按仓库惯例无 pytest/build 需求；代码引用必须逐条核验与仓库一致。

## 1. 文章撰写（19-xiaohongshu-acquisition.md）

- [ ] 1.1 **验证（内容完整性）**：`docs/articles/19-xiaohongshu-acquisition.md` 存在且完整——三例整合时间线（Tripnotes 关停→重生 / Layla 被 Expedia 收编 / 圆周旅迹被小红书收编）、平台收编逻辑（种草与下单之间最薄弱一环 + 平台数据 26 万创作者/2100 万篇/八成检索，来源标注）、独立层四支柱（深度质检/修订闭环/中立/数据自由）、文末代码引用核验清单
- [ ] 1.2 **验证（来源标注）**：小红书收购（天眼查股权变更 + 钛媒体 tmtpost.com/8186386.html）+ 圆周旅迹数据（pitravel.cn FAQ / App Store Top5）逐条有出处；不写不可验证断言（11-09 教训：无出处的「utm 外链」未写入 15 文）
- [ ] 1.3 **验证（代码引用核验）**：文中引用的仓库路径逐条 grep 在案——五通道导入（note/screenshot/email/link/social + share_target）、质检（time_validation/weather_validation/repeat_detector/dynamic_facts/geo_sanity/quality_report）、修订（revise_service/solver/day_optimizer/reorder_commit）、导出（export_service JSON+ICS）、中立（booking_service outlink + `_deeplink` 零联盟参数）

## 2. 发布清单

- [ ] 2.1 `docs/articles/publish-list.md` 补 ⑲ 卡片（标题/日期/一句话）+ 速查表扩 15-19
- [ ] 2.2 与 15/16/17/18 文承接关系标注（本文是 15 文《收购季》系列收官视角，非替代）

## 3. 登记与归档

- [ ] 3.1 `docs/night-build-todo.md` §2 候选池 `content-xiaohongshu-acquisition` 标注「已完成」（或移入 §3，与 content-planning-after-generation 同款）
- [ ] 3.2 全部 tracked 完成后 `openspec archive content-xiaohongshu-acquisition`