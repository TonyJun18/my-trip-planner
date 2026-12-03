# frontend/src — 前端模块索引

Vue 3 单页应用源码根。按职责分层，本文件只拥有**目录地图与边界**；各目录的当前行为由代码本身与用例承载。

## 模块地图

| 目录 | 职责 |
|---|---|
| [views/](views/) | 路由级页面（规划向导、行程详情、分享、画廊、收藏、登录注册） |
| [components/](components/) | 可复用组件；`trip-detail/` 下是行程详情页的工作台与面板 |
| [api/](api/) | HTTP 封装：`http.js` 拦截器 + `modules/*` 按资源分组（不直接引 axios） |
| [stores/](stores/) | Pinia 状态（会话等跨页状态） |
| [composables/](composables/) | 组合式函数（复用的交互与数据逻辑） |
| [utils/](utils/) | 纯函数工具：阶段判定、行程设置、导出、日期、地图链接等 |
| [router/](router/) | 路由表与守卫 |
| [locales/](locales/) | `zh-CN.js` / `en-US.js` 文案 |
| [i18n/](i18n/) | vue-i18n 初始化与语言切换 |
| [styles/](styles/) | 全局样式与主题变量 |
| [frames/](frames/) | 相框市场渲染器 |

## 接口与依赖

- **后端契约**：所有请求走 `api/modules/*`；`api/http.js` 统一处理 token（localStorage key `trip_planner_token`）、401 清理会话、`silent: true` 跳过全局错误 toast。
- **WebSocket**：`WS_BASE` 指向 `/ws/*` 根路径，与后端路由、vite proxy、nginx `location /ws/` 三处必须一致。
- **依赖方向**：`views → components → composables/utils/api`；`utils` 保持纯函数、不引 store 与组件。
- **i18n**：新增用户可见文案必须同时改 `zh-CN.js` 与 `en-US.js`。

## 验证

```sh
cd frontend && npm test            # vitest
cd frontend && npm run build       # vite 构建
cd frontend && npm run check:i18n  # 重复 key / zh-en 对齐 / 代码引用缺失 key
```

`check:i18n` 是「页面显示原始 key」类故障的第一道检查，改文案后必跑。
