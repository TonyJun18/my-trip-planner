# Proposal

## Why

Booking Vayo（$100M，直接读用户收件箱里的旅行确认单，含其他平台预订，observer.com 11 月）+ Expedia Layla Creator Studio（创作者模板→社媒→粉丝跟订→佣金，travelweekly 11-11）=「确认单归集 + 行前整理」从独立工具差异点升级成巨头主战场（11-21 G4）。我们已有 `email_import` 批量归集（11-20 落地，零凭证粘贴）+ `free_cancel_deadline` + 六通道导入——方向被市场验证，本 19 文把「收件箱/确认单」这条新通道做成叙事，接 15-18 文。

本 change 是 11-21 G4（`content-platform-takeover-3`）的立项落地：18 文素材加厚或裂 19 文的决策——**裂 19 文**《收件箱就是行程？》（18 文聚焦地图/入口，19 文聚焦确认单/数据主权，两文并列不重叠）。

## What Changes

- 新文章 `docs/articles/19-inbox-is-the-trip.md`《收件箱就是行程？》：
  - 主线：确认单归集战场（Vayo 全量读收件箱 + Everway 转发私有地址 + 我们零凭证粘贴/批量）——三档数据主权光谱（全量读 / 转发 / 粘贴）；
  - 巨头入场证明场景真实，但「全自动读邮箱」的数据主权/合规成本高；零凭证路线是隐私友好且够用的中间档；
  - 对照我们的邮件通道（email_import 批量 + 确认单解析 + 台账 + free-cancel-deadline），代码引用逐条核验；
  - 承接 15-18 文。
- `docs/articles/publish-list.md` 补 ⑲ 卡片（若 19-xiaohongshu-acquisition 已占号则顺延）+ 速查表 15-19。
- **不做**：改代码；与 18 文重叠（18 文聚焦入口挤压，本文聚焦数据主权/确认单）。

## Capabilities

### New Capabilities

- `content-inbox-is-the-trip`: 内容资产——19 文《收件箱就是行程？》+ 发布清单卡片，代码引用逐条核验。

## Impact

- **文档**：`docs/articles/19-inbox-is-the-trip.md` + `publish-list.md` 补卡片。纯 docs 无 pytest/build 需求。
- **编号协调**：与 `content-xiaohongshu-acquisition`（同 19 号候选）以 publish-list 实际续号为准（方案 A：19=小红书收编（内容平台），20=收件箱；或按发文顺序顺延）。