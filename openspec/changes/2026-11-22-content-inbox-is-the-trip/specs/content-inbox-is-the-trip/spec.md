# content-inbox-is-the-trip Specification

## Purpose

产出发布就绪文章《收件箱就是行程？》——确认单归集战场三档数据主权光谱（全量读 / 转发 /
零凭证粘贴），巨头入场证明场景真实但合规成本高，零凭证路线是隐私友好且够用的中间档，
对照我们 email_import 批量通道。纯 docs，代码引用逐条核验与仓库一致。

## ADDED Requirements

### Requirement: 文章完整性

系统 SHALL 交付 `docs/articles/19-inbox-is-the-trip.md`，包含：①三档数据主权光谱
（Vayo 全量读收件箱 / Everway 转发私有地址 / 我们零凭证粘贴+批量）；②巨头入场与合规
成本分析；③对照我们邮件通道（email_import 批量归集 + 确认单解析 + 台账 +
free-cancel-deadline）代码引用；④承接 15-18 文。

#### Scenario: 三档光谱

- **WHEN** 读者阅读文章
- **THEN** 能看到全量读 / 转发 / 粘贴三档的数据主权与合规取舍

### Requirement: 编号协调与清单登记

文章编号 SHALL 与 `content-xiaohongshu-acquisition`（同 19 号候选）协调，以
publish-list 实际续号为准；`publish-list.md` 补卡片 + 速查表 15-19；todo 候选池
`content-platform-takeover-3` 标注完成。

#### Scenario: 编号不冲突

- **WHEN** 两篇 19 号候选都完成
- **THEN** publish-list 以发文顺序实际顺延编号，无重复编号