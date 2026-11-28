# Proposal

## Why

Google Ask Maps（11-16 官宣，欧洲 30 国，行程生成/实时/导出 Docs）+ 豆包找店地图闭环（11-16）+ 携程 Trip.Planner/TripGenie（11-19 峰会，规划→预订转化 +400%）=「规划被嵌入地图/对话/OTA 主流程」的最强实证（11-20 竞品分析 G5）。11-21 G4 再升级：Booking Vayo（$100M 读收件箱）+ Google AI Mode Canvas 全面化 + **Expedia Layla Creator Studio**（创作者模板→社媒→粉丝跟订→佣金）——平台挤压从「地图/对话/OTA」扩到「创作者内容 + 收件箱数据」双新通道。

本 change 是 11-20 G5（`content-google-maps-ask-maps`）+ 11-21 G4 素材升级的立项落地：写 18 文《地图就是规划器？》，接 15/16/17 文，是「平台挤压第三波」的收官视角。

## What Changes

- 新文章 `docs/articles/18-maps-is-the-planner.md`《地图就是规划器？》：
  - 主线：规划被嵌入地图/对话/OTA 主流程三波实证（Ask Maps / 豆包 / 携程 + 11-21 新增：AI Mode Canvas / Vayo 收件箱 / Creator Studio 创作者经济）——规划不再以独立 App 形态存在；
  - 独立层剩「规划后链路深度（质检/修订/行中）+ 中立 + 免费」+ Everway 行前整理新缝隙；
  - 代码引用逐条核验（四维质检 / live today / 六通道导入 / 导出 / 中立声明）；
  - 承接 15/16/17 文。
- `docs/articles/publish-list.md` 补 ⑱ 卡片 + 速查表 15-18。
- **不做**：改代码；与 17 文重复铺陈（17 文聚焦收购，18 文聚焦入口挤压）。

## Capabilities

### New Capabilities

- `content-maps-is-the-planner`: 内容资产——18 文《地图就是规划器？》+ 发布清单卡片，代码引用逐条核验。

## Impact

- **文档**：`docs/articles/18-maps-is-the-planner.md` + `publish-list.md` ⑱ 卡片。纯 docs 无 pytest/build 需求。