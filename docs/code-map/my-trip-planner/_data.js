/* ══════════════ Mermaid 图源 ══════════════ */
const SEQ_SRC = `sequenceDiagram
    autonumber
    participant U as 用户 · PlanWizard
    participant API as planner.py<br/>POST /planner/tasks
    participant EXEC as PlanningExecutor<br/>submit()
    participant PIPE as PlanningPipeline<br/>run()
    participant COL as CollectAgentsStep<br/>七路 gather
    participant AG as agents.py<br/>planner + critic
    participant LLM as LLM Provider<br/>invoke_with_resilience
    participant FIN as FinalizePlanStep<br/>门控定稿
    participant DB as PostgreSQL<br/>trips · days · stops
    participant WS as /ws/planner/tasks<br/>BroadcastHub

    Note over U,API: ① 提交即返回，长活丢后台
    U->>API: POST /planner/tasks，body 是 PlanRequest
    API->>EXEC: create_task 建 PlanTask 并 submit 进队列
    API-->>U: 202 Accepted + task_id
    U->>WS: 建立 WebSocket 订阅 planner 任务
    EXEC->>PIPE: asyncio.create_task 跑 pipeline.run

    Note over COL,LLM: ② 采集：七路并行，单路失败只降级
    PIPE->>COL: run ctx
    COL->>AG: attraction / hotel / food / transport / weather / discount / flight
    AG->>LLM: 工具调用 + 结构化抽取
    AG-->>COL: 各自 dict，failed 也是产物
    COL-->>PIPE: artifacts.collect

    Note over PIPE,LLM: ③ 编排 + 评审循环，最多 2 轮
    PIPE->>AG: planner_agent 拿 materials 整合
    AG->>LLM: 组装上下文 → PlanSchema 强校验
    LLM-->>AG: 候选行程 JSON
    PIPE->>PIPE: compute_budget 用真实 stops 覆盖 LLM 估值
    PIPE->>PIPE: DrivingGate 自驾校验
    PIPE->>AG: critic_agent 评审候选
    AG-->>PIPE: score 达 CRITIC_PASS_SCORE 才算 passed
    Note over PIPE: 未通过则带反馈重排，或直接应用 critic.fix

    Note over FIN,DB: ④ 回收产 + 落库 + 广播
    PIPE->>FIN: 回填 transport / weather / flight_deals
    FIN->>FIN: TimeGate / MultiCity / PlanB 只报告不阻断
    EXEC->>DB: _persist_trip 写 trip + days + stops
    EXEC->>WS: 推 phase / trace / artifact
    WS-->>U: 实时进度，完成后跳详情页`;

const FLOW_SRC = `flowchart TB
    classDef newc fill:#e6f6ec,stroke:#17a45f,stroke-width:2px,color:#0b5c3a
    classDef oldc fill:#f1f3f6,stroke:#9aa3af,stroke-width:1.2px,stroke-dasharray:5 3,color:#5a6068
    classDef warnc fill:#fff4e0,stroke:#e6a23c,stroke-width:1.6px,color:#7a4101
    classDef errc fill:#fdecec,stroke:#e5484d,stroke-width:1.8px,color:#b3232a
    classDef extc fill:#eaf1fe,stroke:#3574f0,stroke-width:1.6px,color:#1c3257

    REQ["PlanRequest<br/>destination · dates · pace · preferences"]
    COL["CollectAgentsStep.run<br/>七路 asyncio.gather · return_exceptions"]
    MAT["materials 聚合<br/>景点 / 酒店 / 餐饮 / 天气 / 大交通 / 折扣 / 机票"]
    ROUND{"轮次未超上限 ?"}
    PLAN["planner_agent<br/>上下文组装 → LLM → PlanSchema 校验<br/>失败重试 max_corrections=3"]
    POK{"planner 成功 ?"}
    BUDGET["compute_budget<br/>真实 stops 覆盖 LLM 估值 + 往返大交通"]
    DRIVE{"DrivingGate 通过 ?"}
    LAST{"已是最后一轮 ?"}
    CRIT["critic_agent<br/>score / issues / fix"]
    PASS{"score 达阈值且无可执行问题 ?"}
    FIX{"critic.fix.actions 存在 ?"}
    APPLY["_apply_critic_fix<br/>按指令原子修订候选项"]
    DEG["degraded 放行<br/>质检 LLM 失败 → _pass_critique"]
    FIN["FinalizePlanStep<br/>回填产物 + TimeGate / MultiCity / DynamicFacts"]
    PLANB["plan_b 确定性备选<br/>零 LLM 生成备选方案"]
    PERSIST["_persist_trip<br/>trips / trip_days / stops / trip_plans"]
    ERR["failed<br/>任务失败，前端可重试"]

    REQ --> COL --> MAT --> ROUND
    ROUND -->|"是"| PLAN
    ROUND -->|"否"| FIN
    PLAN --> POK
    POK -->|"否"| ERR
    POK -->|"是"| BUDGET
    BUDGET --> DRIVE
    DRIVE -->|"不通过，仍有余量"| PLAN
    DRIVE -->|"通过"| LAST
    DRIVE -->|"不通过，已到末轮"| FIN
    LAST -->|"是，强制定稿"| FIN
    LAST -->|"否"| CRIT
    CRIT --> PASS
    PASS -->|"通过"| FIN
    PASS -->|"不通过"| FIX
    FIX -->|"可应用"| APPLY
    APPLY --> FIN
    FIX -->|"不可应用"| PLAN
    CRIT -.-> DEG
    DEG --> FIN
    FIN --> PLANB
    PLANB --> PERSIST

    class REQ,COL,PLAN,BUDGET,CRIT,APPLY,FIN,PLANB,PERSIST newc
    class MAT,DRIVE,LAST,PASS,FIX,DEG warnc
    class ROUND,POK oldc
    class ERR errc`;

/* 全景图：五层模块地图（入口 → 接入 → 编排 → 领域服务 → 基础设施） */
const OVER_SRC = `flowchart LR
    classDef newc fill:#e6f6ec,stroke:#17a45f,stroke-width:2px,color:#0b5c3a
    classDef oldc fill:#f1f3f6,stroke:#9aa3af,stroke-width:1.2px,stroke-dasharray:5 3,color:#5a6068
    classDef warnc fill:#fff4e0,stroke:#e6a23c,stroke-width:1.6px,color:#7a4101
    classDef extc fill:#eaf1fe,stroke:#3574f0,stroke-width:1.6px,color:#1c3257

    subgraph FE["🖥 入口 · Vue3 前端 · 41 个 .vue"]
        direction TB
        WIZ["PlanWizard.vue<br/>表单 → 提交规划 → 跳详情"]
        DETAIL["TripDetailView.vue<br/>phase 四态 + 工作台 tab"]
        SHARE["ShareView.vue<br/>免登录协作 / 分享"]
        HTTP["api/http.js<br/>拦截器 + silent 旁路"]
    end
    subgraph API["🚪 接入 · FastAPI · 32 个路由模块"]
        direction TB
        MAIN["main.py create_app<br/>CORS · RequestId · 路由挂载"]
        PLANNER_API["planner.py<br/>POST /planner/tasks 202"]
        TRIPS_API["trips_crud.py 等 12 个<br/>REST 按域拆模块"]
        WSAPI["ws.py<br/>/ws/planner · /ws/trips"]
    end
    subgraph ORCH["🧠 编排 · Agent Pipeline · 四步"]
        direction TB
        PIPE["PlanningPipeline<br/>collect → assemble → finalize"]
        COLLECT["CollectAgentsStep<br/>七路 gather 含 flight_deal_agent"]
        ASSEMBLE["PlanAssembleStep<br/>planner → DrivingGate → critic"]
        FINAL["FinalizePlanStep<br/>回填 + TimeGate / MultiCity"]
        AGENTS["agents.py 1638 行<br/>run_planning_agents + 提示词组装"]
        PROVIDERS["providers.py<br/>invoke_with_resilience · 熔断"]
        TOOLS["tools.py<br/>search_pois_amap · tavily_extract"]
    end
    subgraph DOM["⚙ 领域服务 · services · 56 个模块"]
        direction TB
        EXEC["PlanningExecutor<br/>后台任务 + 事件桥"]
        REVISE["revise_service<br/>_apply_diff / _renumber"]
        GATES["TimeGate · DrivingGate<br/>MAX_STOPS_PER_DAY=5"]
        PLANB["plan_b<br/>确定性备选方案"]
        FLIGHT["flight_deals_service<br/>collect_flight_deals → rank_options"]
        COLLAB["collab_service<br/>share / edit token"]
        XHS["xhs_agent_service<br/>selector_bundle + claim"]
        HUB["ws_broadcast.BroadcastHub<br/>publish / subscribe"]
    end
    subgraph INF["🗄 基础设施"]
        direction TB
        MODELS["models/trip.py<br/>20 张表"]
        SCHEMA["schemas/plan.py<br/>PlanSchema 强校验"]
        DBCORE["core/database<br/>session_factory"]
        MIG["alembic<br/>28 个迁移"]
        TESTS["tests/<br/>74 个 pytest 文件"]
        FLAGS["feature_flags.py<br/>tripDetail.* 服务端开关"]
    end
    AMAP[("🗺 高德开放平台<br/>POI · 天气 · 路径")]
    TAVILY[("🔎 Tavily<br/>搜索 / 批量抽取")]
    LLM[("🤖 LLM Provider<br/>DeepSeek · Ollama")]
    XHSWEB[("📕 小红书创作服务平台")]
    PG[("🐘 PostgreSQL 17")]

    WIZ --> HTTP
    HTTP --> PLANNER_API
    DETAIL --> TRIPS_API
    DETAIL --> WSAPI
    SHARE --> COLLAB
    MAIN --- PLANNER_API
    MAIN --- TRIPS_API
    MAIN --- WSAPI
    PLANNER_API --> EXEC
    EXEC --> PIPE
    PIPE --> COLLECT
    COLLECT --> AGENTS
    PIPE --> ASSEMBLE
    ASSEMBLE --> AGENTS
    PIPE --> FINAL
    FINAL --> GATES
    FINAL --> FLIGHT
    FINAL --> PLANB
    AGENTS --> PROVIDERS
    PROVIDERS --> LLM
    AGENTS --> TOOLS
    TOOLS --> AMAP
    TOOLS --> TAVILY
    ASSEMBLE --> SCHEMA
    EXEC --> MODELS
    EXEC --> HUB
    HUB --> WSAPI
    COLLAB --> HUB
    XHS --> XHSWEB
    REVISE --> MODELS
    FLIGHT --> MODELS
    MODELS --> DBCORE
    DBCORE --> PG
    MIG -. 演进 .-> MODELS
    TESTS -. 锁定契约 .-> PIPE
    FLAGS -. 回滚开关 .-> DETAIL

    class WIZ,DETAIL,PLANNER_API,EXEC,PIPE,COLLECT,ASSEMBLE,FINAL,AGENTS,FLIGHT newc
    class SHARE,HTTP,MAIN,TRIPS_API,WSAPI,PROVIDERS,TOOLS,REVISE,GATES,PLANB,COLLAB,XHS,HUB,MODELS,SCHEMA,DBCORE,MIG,TESTS,FLAGS oldc
    class AMAP,TAVILY,LLM,XHSWEB,PG extc`;

/* ══════════════ 左侧树数据（嵌套结构，可折叠） ══════════════
   t: module|pkg|class|iface|method  b: new|mod|old  kw: SVG 文本匹配关键词  doc: 右侧说明 id */
const TREE = [
  {t:'module', n:'my-trip-planner', children:[
    {t:'pkg', n:'frontend/src · Vue3 + Vite（41 个 .vue）', b:'mod', children:[
      {t:'class', n:'views/PlanWizard.vue', b:'mod', doc:'wizard', kw:['PlanWizard'], children:[
        {t:'method', n:'submit()：表单校验 → POST /planner/tasks', b:'mod', doc:'wizard', kw:['/planner/tasks']},
        {t:'method', n:'qaDefs / qaAnswers：主动提问模式', b:'mod', doc:'wizard', kw:['PlanWizard']},
      ]},
      {t:'class', n:'views/TripDetailView.vue', b:'mod', doc:'detail', kw:['TripDetailView'], children:[
        {t:'method', n:'phaseTabs：planning / prep / live / finished', b:'mod', doc:'detail', kw:['TripDetailView']},
        {t:'method', n:'wsKeys：工作台 tab 白名单（null = 全开）', b:'mod', doc:'detail', kw:['TripDetailView']},
        {t:'method', n:'planToolsVisible：AI 调整行程常驻', b:'mod', doc:'detail', kw:['TripDetailView']},
      ]},
      {t:'class', n:'views/ShareView.vue', b:'mod', doc:'share', kw:['ShareView']},
      {t:'class', n:'api/http.js · utils/tripPhase.js', b:'mod', doc:'detail', kw:['api/http.js']},
    ]},
    {t:'pkg', n:'backend/app/api/v1 · 32 个路由模块', b:'mod', children:[
      {t:'class', n:'main.py', b:'mod', doc:'main', kw:['create_app']},
      {t:'class', n:'planner.py', b:'mod', doc:'planner-api', kw:['/planner/tasks']},
      {t:'class', n:'trips_crud.py / trips_share.py 等 12 个', b:'mod', doc:'planner-api', kw:['trips_crud.py']},
      {t:'class', n:'ws.py', b:'mod', doc:'ws', kw:['/ws/planner']},
    ]},
    {t:'pkg', n:'backend/app/agent · 编排层', b:'new', children:[
      {t:'class', n:'pipeline.py · PlanningPipeline（918 行）', b:'new', doc:'pipeline', kw:['PlanningPipeline'], children:[
        {t:'method', n:'CollectAgentsStep.run()：七路并行采集', b:'new', doc:'pipeline', kw:['CollectAgentsStep']},
        {t:'method', n:'PlanAssembleStep.run()：评审循环内聚', b:'new', doc:'pipeline', kw:['PlanAssembleStep']},
        {t:'method', n:'FinalizePlanStep.run()：回填 + 门控', b:'new', doc:'pipeline', kw:['FinalizePlanStep']},
        {t:'method', n:'ServicingStep / BookingStep：行中服务与预订', b:'new', doc:'pipeline', kw:['FinalizePlanStep']},
      ]},
      {t:'class', n:'agents.py（1638 行，全仓最大）', b:'new', doc:'agents', kw:['agents.py'], children:[
        {t:'method', n:'run_planning_agents()：采集 → 编排 → 定稿主流程', b:'new', doc:'agents', kw:['run_planning_agents']},
        {t:'method', n:'planner_agent()：上下文组装 + 强校验重试', b:'new', doc:'agents', kw:['planner_agent']},
        {t:'method', n:'critic_agent() / _apply_critic_fix()', b:'new', doc:'agents', kw:['critic_agent']},
        {t:'method', n:'flight_deal_agent()：确定性零 LLM', b:'new', doc:'flight', kw:['flight_deal_agent']},
      ]},
      {t:'class', n:'providers.py', b:'new', doc:'providers', kw:['providers.py'], children:[
        {t:'method', n:'invoke_with_resilience()：退避重试 + 熔断', b:'new', doc:'providers', kw:['invoke_with_resilience']},
      ]},
      {t:'class', n:'tools.py（1034 行）', b:'new', doc:'tools', kw:['tools.py'], children:[
        {t:'method', n:'search_pois_amap() / tavily_extract()', b:'new', doc:'tools', kw:['search_pois_amap']},
      ]},
    ]},
    {t:'pkg', n:'backend/app/services · 56 个领域模块', b:'new', children:[
      {t:'class', n:'planning_service.py（PlanningExecutor）', b:'new', doc:'executor', kw:['PlanningExecutor'], children:[
        {t:'method', n:'submit()：asyncio 后台任务 + 事件桥', b:'new', doc:'executor', kw:['PlanningExecutor']},
        {t:'method', n:'_persist_trip()：行程与任务落库', b:'new', doc:'executor', kw:['_persist_trip']},
      ]},
      {t:'class', n:'revise_service.py（650 行）', b:'new', doc:'revise', kw:['revise_service'], children:[
        {t:'method', n:'_apply_diff()：diff 原子应用', b:'new', doc:'revise', kw:['_apply_diff']},
        {t:'method', n:'_renumber() / _recompute_budget()', b:'new', doc:'revise', kw:['_apply_diff']},
      ]},
      {t:'class', n:'time_validation.py（TimeGate）', b:'new', doc:'gates', kw:['TimeGate'], children:[
        {t:'method', n:'MAX_STOPS_PER_DAY=5 / 480 分钟', b:'new', doc:'gates', kw:['MAX_STOPS_PER_DAY']},
      ]},
      {t:'class', n:'driving_service.py（DrivingGate）', b:'new', doc:'gates', kw:['DrivingGate']},
      {t:'class', n:'plan_b.py', b:'new', doc:'planb', kw:['plan_b']},
      {t:'class', n:'flight_deals_service.py（763 行）', b:'new', doc:'flight', kw:['flight_deals_service'], children:[
        {t:'method', n:'collect_flight_deals()：采集 → 缓存', b:'new', doc:'flight', kw:['collect_flight_deals']},
        {t:'method', n:'rank_options()：cheapest / best_dates / safest', b:'new', doc:'flight', kw:['rank_options']},
      ]},
      {t:'class', n:'collab_service.py', b:'new', doc:'collab', kw:['collab_service']},
      {t:'class', n:'ws_broadcast.py（BroadcastHub）', b:'new', doc:'hub', kw:['BroadcastHub']},
      {t:'class', n:'xhs_agent_service.py', b:'new', doc:'xhs', kw:['xhs_agent_service'], children:[
        {t:'method', n:'selector_bundle()：选择器契约下发', b:'new', doc:'xhs', kw:['selector_bundle']},
      ]},
      {t:'class', n:'feature_flags.py', b:'mod', doc:'flags', kw:['feature_flags']},
    ]},
    {t:'pkg', n:'backend 基础设施 · models / core / alembic', b:'old', children:[
      {t:'class', n:'models/trip.py（421 行 / 20 张表）', b:'old', doc:'models', kw:['models/trip.py']},
      {t:'class', n:'schemas/plan.py', b:'old', doc:'schema', kw:['PlanSchema']},
      {t:'class', n:'core/database.py', b:'old', doc:'db', kw:['session_factory']},
      {t:'class', n:'alembic/versions（28 个迁移）', b:'old', doc:'db', kw:['alembic']},
    ]},
    {t:'pkg', n:'backend/tests · 74 个 pytest 文件', b:'old', children:[
      {t:'class', n:'test_flight_deals.py / test_revise_*.py', b:'old', doc:'tests', kw:['tests/']},
    ]},
    {t:'module', n:'外部依赖（失败即降级，不阻断主流程）', b:'old', doc:'ext', kw:['高德'], children:[
      {t:'class', n:'高德开放平台 · POI / 天气 / 路径', b:'old', doc:'ext', kw:['高德']},
      {t:'class', n:'Tavily · 搜索与批量抽取', b:'old', doc:'ext', kw:['Tavily']},
      {t:'class', n:'LLM Provider（DeepSeek / Ollama）', b:'old', doc:'ext', kw:['LLM Provider']},
      {t:'class', n:'小红书创作服务平台', b:'old', doc:'ext', kw:['小红书']},
      {t:'class', n:'PostgreSQL 17', b:'old', doc:'ext', kw:['PostgreSQL']},
    ]},
  ]},
];

/* ══════════════ 右侧说明数据 ══════════════
   徽标沿用三色体系：新增=核心链路必读 · 调整=支撑模块 · 复用=外部/基线 */
const DOCS = [
  {id:'wizard', b:'新增', t:'PlanWizard — 需求入口，一句想法变结构化请求', f:'frontend/src/views/PlanWizard.vue', body: `
    <ul>
      <li><b>职责</b>：收集目的地 / 日期 / 人数 / 预算 / 节奏 / 偏好 / 出行类型，前端内部存 key，提交时映射成<b>稳定中文契约值</b>（后端与 LLM 都按这套值读）。</li>
      <li><b>主动提问模式</b>：<code>qaDefs</code> + <code>qaAnswers</code>，<code>answeredQuestions()</code> 只把答过的题交给后端，避免空答案污染提示词。</li>
      <li><b>提交即离开</b>：POST <code>/planner/tasks</code> 拿 <code>task_id</code> 后进详情页看实时阶段，不在表单页等 LLM。</li>
      <li><b>坑</b>：v-for 渲染的 chips 每组都要在 <code>locales/zh-CN.js</code> 与 <code>en-US.js</code> 同步加键，否则页面直接暴露原始 key；改完跑 <code>npm run check:i18n</code>。</li>
    </ul>`},
  {id:'detail', b:'新增', t:'TripDetailView — 详情页总编排，按时机收敛动作', f:'frontend/src/views/TripDetailView.vue（1315 行）· utils/tripPhase.js · api/http.js', body: `
    <ul>
      <li><b>phase 四态</b>：<code>planning</code> / <code>prep</code> / <code>live</code> / <code>finished</code> 由 <code>utils/tripPhase.js</code> 从日期推导，驱动页头主操作与工作台 tab。</li>
      <li><b>tab 白名单</b>：<code>wsKeys</code> 为 null 时渲染全部面板；开启 tab 收纳后只渲染当前 tab 的 keys —— <b>flag 关闭时必须返回空 tabs + null keys</b>，否则会出现「点了不生效的死 tab」。</li>
      <li><b>AI 调整行程常驻</b>：<code>planToolsVisible</code> 不再按 phase 隐藏（只导出席隐藏）。行前换酒店、行中顺延都靠它，收进「更多」等于让用户找不到核心动作。</li>
      <li><b>旁路请求</b>：日志类请求走 <code>http.get(url, { silent: true })</code>，拦截器跳过全局错误 toast；但 401 仍会清会话，<b>未登录不要发</b>。</li>
    </ul>`},
  {id:'share', b:'调整', t:'ShareView — 免登录协作与分享落地页', f:'frontend/src/views/ShareView.vue · utils/shareGate.js', body: `
    <ul>
      <li><b>双 token 模型</b>：<code>share_token</code> 只读分享 / <code>edit_token</code> 可协作编辑，都在 URL 里，不需要登录。</li>
      <li><b>访问密码</b>：403 → 密码卡 → <code>POST /trips/share/{token}/verify</code> → 后续请求由拦截器自动带 <code>X-Share-Gate</code>，WebSocket 走 <code>?gate=</code>。</li>
      <li><b>协作一致性</b>：<code>collabStale</code> 白名单 + 8 秒本地写入抑制窗，近似判断「这条变更是同伴改的」——事件流本身不带 actor。</li>
      <li><b>坑</b>：提示条必须挂在导出区 <code>exportEl</code> 之外，否则会进 PDF / 长截图。</li>
    </ul>`},
  {id:'main', b:'调整', t:'main.py — 应用装配与路由挂载顺序', f:'backend/app/main.py（90 行）', body: `
    <ul>
      <li><b>四件事</b>：<code>create_app()</code> 装配 CORS、<code>RequestIdMiddleware</code>、<code>api_router</code>（前缀 <code>/api/v1</code>）、WebSocket 路由。</li>
      <li><b>WebSocket 必须单独挂根路径</b>：<code>app.include_router(ws_router)</code> 自带 <code>prefix="/ws"</code>。若被塞进 api_router，真实路径会变成 <code>/api/v1/ws/*</code> → 全站握手 403 → 实时推送<b>静默退化成轮询</b>。</li>
      <li><b>排查手法</b>：直接给 app 喂一个 <code>type=websocket</code> 的 ASGI scope，看 <code>websocket.close</code> 的 code —— 1000 = 没匹配到路由，4404/4401 = 路由到了但鉴权拒绝。</li>
    </ul>`},
  {id:'planner-api', b:'新增', t:'planner.py + trips_* — REST 契约按域拆模块', f:'backend/app/api/v1/（32 个模块）· planner.py / trips_crud.py / trips_share.py…', body: `
    <ul>
      <li><b>规划入口</b>：<code>POST /planner/tasks</code> 立即返回 202 + <code>task_id</code>；<code>GET /planner/tasks/{id}</code> 查状态（WS 断了也能轮询兜底）。</li>
      <li><b>按域拆分</b>：trips_crud / share / journey / flights / gallery / ratings / expenses / story / passport… 一个文件一件事，避免单文件几千行。</li>
      <li><b>返回 DayOut 的新路径必须 eager-load stops</b>：<code>selectinload</code> 漏了就在 async 上下文外触发懒加载 → <code>MissingGreenlet</code> → 500。照抄 <code>add_day</code> 的写法。</li>
      <li><b>请求模型在 <code>schemas/__init__.py</code></b>（<code>PlanRequest</code>），不在 <code>schemas/plan.py</code> —— 首次勘探最容易找错的地方。</li>
    </ul>`},
  {id:'ws', b:'新增', t:'ws.py — 两条实时通道，hub key 决定扇出', f:'backend/app/api/v1/ws.py · routes /ws/planner/tasks/{id} 与 /ws/trips/{id}/collab', body: `
    <ul>
      <li><b>规划通道</b> <code>/ws/planner/tasks/{task_id}</code>：推送 phase / trace / artifact，让前端看见「正在采集 → 正在编排 → 质检得分」。</li>
      <li><b>协作通道</b> <code>/ws/trips/{trip_id}/collab</code>：评论、投票、编辑事件；hub key = <code>planner:{id}</code> / <code>collab:{id}</code>。</li>
      <li><b>鉴权</b>：query 带 JWT 或 <code>gate</code>；鉴权后要 <code>db.commit()</code> 结束只读事务，否则行锁常驻会把后续 <code>/verify</code> 挂死。</li>
      <li><b>测试</b>：<code>websockets.connect(...)</code> + httpx 触发写入，断言收到 <code>event.edit</code>；离线时前端退化为轮询。</li>
    </ul>`},
  {id:'pipeline', b:'新增', t:'PlanningPipeline — 四步编排，一步一降级策略', f:'backend/app/agent/pipeline.py（918 行）', body: `
    <ul>
      <li><b>步骤协议</b>：<code>name</code> 作 artifacts key、<code>deps</code> 声明上游、<code>on_failure</code> = raise / degrade / ignore。注册表按序执行，异常写 <code>ctx.errors</code>。</li>
      <li><b>collect</b>：七路 <code>asyncio.gather(return_exceptions=True)</code>，单路异常只把该产物标 <code>failed</code>，<b>系统始终产出某种东西</b>。</li>
      <li><b>assemble</b>：planner → 预算校准 → DrivingGate → critic 的评审循环内聚在此，事件 / 制品契约与主流程共享。</li>
      <li><b>finalize</b>：回填 transport / weather / flight_deals，再跑 MultiCity / TimeGate / DynamicFacts 门控，<b>只报告不阻断</b>，失败降级为 warnings。</li>
    </ul>`},
  {id:'agents', b:'新增', t:'agents.py — 提示词、上下文组装与评审循环的真正大脑', f:'backend/app/agent/agents.py（1638 行 · 全仓最大文件）', body: `
    <ul>
      <li><b>上下文组装器</b>：<code>_planner_user_text</code> / <code>_profile_text</code> / <code>_questions_text</code> / <code>_pace_constraint</code> / <code>_trip_type_hint</code> —— 新增「给 LLM 的补充上下文段」就加在这里。</li>
      <li><b>采集 Agent</b>：景点 / 天气 / 酒店 / 美食 / 大交通 / 折扣 / 机票特价，各自「工具调用 → JSON 抽取 → Schema 校验 → 重试」。</li>
      <li><b>Critic 归一化</b>：<code>passed</code> 一律以 <code>score &gt;= CRITIC_PASS_SCORE</code> 为准，不信 LLM 自相矛盾的布尔值。</li>
      <li><b>降级契约</b>：critic 失败返回 <code>_pass_critique()</code>（放行而非阻断），并标 <code>degraded</code> 让前端透出诚实口径。</li>
    </ul>`},
  {id:'providers', b:'新增', t:'providers.py — 多模型注册表 + 重试熔断', f:'backend/app/agent/providers.py（437 行）· PROVIDER_REGISTRY', body: `
    <ul>
      <li><b>注册表</b>：<code>PROVIDER_REGISTRY: dict[str, BaseLLMProvider]</code>，内建 OpenAI 兼容与 Ollama；<code>auto</code> 按可用性挑。</li>
      <li><b>invoke_with_resilience</b>：指数退避重试 + 滑动窗口熔断（<code>LLMCircuitBreaker</code>），错误码归一化成 AUTH / RATE_LIMIT / SERVER。</li>
      <li><b>测试钩子</b>：FakeLLM 模式 = 直接覆写 <code>PROVIDER_REGISTRY["deepseek"]</code> 为 DummyProvider，测试不需要任何网络。</li>
      <li><b>口径</b>：解析出生效 apiKey/baseUrl 时支持请求级覆盖全局，方便同一进程跑多套凭证。</li>
    </ul>`},
  {id:'tools', b:'新增', t:'tools.py — 真实数据工具，绝不硬编码假数据', f:'backend/app/agent/tools.py（1034 行）', body: `
    <ul>
      <li><b>POI</b>：<code>search_pois_amap(city, want_type=attraction|food|hotel)</code>，高德优先、Tavily 兜底，也用于「换一个候选」搜索。</li>
      <li><b>天气</b>：高德天气 → <code>wttr.in</code> 降级；拿不到就返回空，让天气卡诚实缺席。</li>
      <li><b>预算</b>：<code>compute_budget(stops)</code> 是<b>确定性纯函数</b>，规划时覆盖 LLM 估值——预算口径永远以 stops 为准。</li>
      <li><b>大交通</b>：<code>fetch_transport_options</code> 拿真实车次/航班参考价，失败走 <code>fetch_transport_fallback</code> 规则估算并标注来源。</li>
    </ul>`},
  {id:'executor', b:'新增', t:'PlanningExecutor — 把长任务丢后台，把进度推给订阅者', f:'backend/app/services/planning_service.py（424 行）', body: `
    <ul>
      <li><b>submit()</b>：<code>asyncio.create_task</code> 跑 pipeline，任务状态写 <code>plan_tasks</code>；进程重启会丢排队任务（当前单进程 + 内存队列）。</li>
      <li><b>事件桥</b>：<code>_plan_event_bridge</code> 把 agent 发出的事件转 <code>BroadcastHub.publish("planner:{id}")</code>，WS 订阅者实时收。</li>
      <li><b>画像快照</b>：create_task 时把用户画像注入 <code>request_data</code>，规划过程中画像变化不影响本次结果（可复现）。</li>
      <li><b>_persist_trip</b>：一次性写 trip / days / stops / plan，并保留 <code>plan.quality</code> 与 trace 供前端展示「AI 是怎么想的」。</li>
    </ul>`},
  {id:'revise', b:'新增', t:'revise_service — 行程修订的 diff 内核', f:'backend/app/services/revise_service.py（650 行）', body: `
    <ul>
      <li><b>原子应用</b>：<code>_apply_diff</code> 支持 add / update / delete / move 四类操作，任一 op 失败不影响整份行程。</li>
      <li><b>重建序号</b>：<code>_renumber</code> 每次改完重排 <code>order_index</code>，前端按序渲染不会出现空洞。</li>
      <li><b>预算重算</b>：<code>_recompute_budget</code> 走独立 session 立即提交，避免把长事务带进请求路径。</li>
      <li><b>顺带校验</b>：改完补跑 DrivingGate；改出超载行程时给 warning 而不是回滚用户操作。</li>
    </ul>`},
  {id:'gates', b:'新增', t:'TimeGate / DrivingGate — 确定性规则优先于 LLM', f:'backend/app/services/time_validation.py（501 行）· driving_service.py', body: `
    <ul>
      <li><b>TimeGate</b>：解析营业时间、闭馆缓冲 <code>CLOSING_BUFFER_MINUTES=30</code>、每日上限 <code>MAX_STOPS_PER_DAY=5</code> 与 <code>MAX_PLAY_MINUTES_PER_DAY=480</code>。</li>
      <li><b>DrivingGate</b>：自驾按真实路径算里程/时长，超时或超里程给 critical；<b>critical 时不进 Critic，直接带反馈重排</b>，省一次评审 token。</li>
      <li><b>体力模型</b>：<code>MAX_EXERTION_POINTS_PER_DAY=720</code>，爬山类景点按海拔/坡度加权。</li>
      <li><b>口径红线</b>：阈值必须与 LLM 提示词里的节奏约束同口径，否则会出现「LLM 排 6 站 → 规则报警 → PlanB 挪松」的拉锯。</li>
    </ul>`},
  {id:'planb', b:'新增', t:'plan_b — 零 LLM 的确定性备选方案', f:'backend/app/services/plan_b.py', body: `
    <ul>
      <li><b>定位</b>：主方案触发超载 / 质检不通过时，给一份「少一站、换顺序」的备选，成本为零、可单测。</li>
      <li><b>确定性</b>：只做搬移与裁剪，不生成新内容，所以永远不会编造不存在的景点。</li>
      <li><b>前端</b>：作为工作台 <code>planb</code> 面板，按数据条件渲染——后端没产出就不占版面。</li>
    </ul>`},
  {id:'flight', b:'新增', t:'flight_deals_service — 机票特价：采集 → 硬闸门 → 排序', f:'backend/app/services/flight_deals_service.py（763 行）· flight_deals_tavily.py · flight_deal_store.py', body: `
    <ul>
      <li><b>链路</b>：出发地 + 目的地 + 日期 → Tavily 搜索 ×2 → 页面打分挑 ≤3 页 → 一次批量抽取 → 解析报价块 → <code>_gate_offers</code> 硬闸门 → <code>rank_options</code> 出 cheapest / best_dates / safest。</li>
      <li><b>硬闸门</b>：无 <code>source_url</code> / 无价格 / 无币种 / 域名不在 <code>SOURCE_DOMAINS</code> 白名单 → 一律不进 options；促销帖只进 <code>promos</code>，不做价格断言。</li>
      <li><b>口径</b>：<code>price_kind="from"</code> 是航线页最低<b>起价</b>，不是所选日期实价；确认选择 ≠ 已订（<code>TripBooking(kind=flight, status=pending)</code>）。</li>
      <li><b>缓存</b>：完整快照 6h；<b>partial（只有促销）必须 5min</b>，否则一次抽取超时会毒化 6 小时。</li>
      <li><b>坑</b>：前端卡片只在<b>行前 tab</b> 露出（<code>WS_PLAN_KEYS</code> 不含 flights），今天-48h 内的行程看不到属正常。</li>
    </ul>`},
  {id:'collab', b:'新增', t:'collab_service — 免登录协作：双 token + 投票共识', f:'backend/app/services/collab_service.py · share_lifecycle.py', body: `
    <ul>
      <li><b>双 token</b>：share（只读）/ edit（可改），评论、投票、勾选都走 token 鉴权，访客不需要账号。</li>
      <li><b>投票共识</b>：<code>_consensus_threshold(group_size)</code> 按人数算阈值，<code>_voter_key</code> 用 token + IP + UA 去重。</li>
      <li><b>事件广播</b>：任何写入都 <code>publish_collab</code> 到 <code>collab:{trip_id}</code>，前端据此提示「同伴改了行程」。</li>
      <li><b>审计不持锁</b>：<code>touch_token_usage</code> 必须用独立 session 立即提交 —— 跑在请求事务里会让长连接把行锁带住，后续鉴权全部排队。</li>
    </ul>`},
  {id:'hub', b:'新增', t:'BroadcastHub — 进程内 pub/sub，WS 的唯一扇出点', f:'backend/app/services/ws_broadcast.py', body: `
    <ul>
      <li><b>结构</b>：<code>key → set[asyncio.Queue]</code>，<code>subscribe</code> 建队列、<code>publish</code> 广播、<code>subscriber_count</code> 观测。</li>
      <li><b>单进程语义</b>：靠 asyncio 事件循环，不跨进程 —— 多 worker 部署时同一条事件只会送到其中一个 worker 的连接，需要换 Redis pub/sub。</li>
      <li><b>不阻塞</b>：publish 只做 put_nowait 语义，队列满就丢，绝不因为慢客户端拖住规划主流程。</li>
    </ul>`},
  {id:'xhs', b:'新增', t:'xhs_agent_service — 小红书发布：服务器零账号凭证', f:'backend/app/services/xhs_agent_service.py · publishers/ · api/v1/xhs_agent.py', body: `
    <ul>
      <li><b>三通路</b>：<code>manual</code>（复制文案，默认）/ <code>agent</code>（浏览器扩展在用户自己浏览器填表）/ <code>rpa</code>（服务端 Playwright，需代持登录态）。</li>
      <li><b>agent 通道</b>：服务端只建任务（<code>xhs_publish_tasks</code>）+ 下发 <code>selector_bundle()</code>；扩展填完表单，<b>由用户本人点发布</b>。</li>
      <li><b>设计模式</b>：策略（manual/agent/rpa）+ 模板方法（<code>BasePublisher.publish_note</code> 固定编排，子类只填 <code>_submit</code>）+ 工厂（registry 按 <code>XHS_PUBLISH_MODE</code> 取）。</li>
      <li><b>口径红线</b>：<code>ready</code> ≠ <code>published</code>；无回执只给 <code>unknown</code> 且不给 note_url；<code>auto_submit</code> 默认 false；不为多租户托管 cookie。</li>
      <li><b>真机坑</b>：发布页图片 input 在 open shadow DOM，普通 querySelectorAll 命中 0；底部发布栏是 closed shadow，扩展读不到所以不代点。</li>
    </ul>`},
  {id:'models', b:'复用', t:'models/trip.py — 20 张表撑起行程全生命周期', f:'backend/app/models/trip.py（421 行）· base.py / profile.py / flight_deal.py', body: `
    <ul>
      <li><b>主干</b>：trips → trip_days → stops（含 <code>checked</code> 协作勾选列）→ trip_plans（AI 产物快照）。</li>
      <li><b>协作</b>：trip_comments / stop_votes / share_tokens（带 <code>password_hash</code> 与 last_used_at）。</li>
      <li><b>行中与商业化</b>：trip_events / trip_expenses（多币种 amount_base）/ trip_bookings / trip_ratings / trip_favorites / trip_passports。</li>
      <li><b>AI 侧</b>：plan_tasks（任务状态 + 事件）/ flight_deal_snapshots / xhs_publish_tasks。</li>
    </ul>`},
  {id:'schema', b:'复用', t:'schemas/plan.py — 把 LLM 的自由文本钉成结构', f:'backend/app/schemas/plan.py · schemas/__init__.py', body: `
    <ul>
      <li><b>PlanSchema / DaySchema / StopSchema</b>：强校验 LLM 输出；校验失败把错误信息回灌给模型重试（<code>_validation_feedback</code>）。</li>
      <li><b>请求模型不在这里</b>：<code>PlanRequest</code> / <code>PlanQuestion</code> / <code>ReviseDiff</code> 都在 <code>schemas/__init__.py</code>。</li>
      <li><b>已知缺口</b>：<code>StopSchema</code> 是 <code>extra="ignore"</code> 且没声明 <code>rating</code>，LLM 在 stop 里给的评分会被 pydantic 丢掉 —— 要补得同时改 Schema 与提示词。</li>
    </ul>`},
  {id:'db', b:'复用', t:'core/database + alembic — 会话工厂与幂等迁移', f:'backend/app/core/database.py · backend/alembic/versions/（28 个）', body: `
    <ul>
      <li><b>session_factory</b>：独立事务一律用它（<code>get_session</code> 与测试 fixture 都会挂上）。⚠️ <code>AsyncSession.get_bind()</code> 返回同步 Engine，拿它建 async_sessionmaker 会静默失败。</li>
      <li><b>迁移幂等</b>：模板 = <code>has_table</code> 检查 + 查 columns + 才 <code>add_column</code>，因为 <code>create_all</code> 可能先建表。</li>
      <li><b>上线前必查</b>：<code>.venv/bin/python -m alembic current</code> 对比 heads；落后会让新功能「假装 500」（列不存在），分享页曾因此整页 500。</li>
      <li><b>本地</b>：docker-compose 里 PG17 容器内 5432 / 宿主 5433。</li>
    </ul>`},
  {id:'flags', b:'调整', t:'feature_flags — 服务端 kill switch，回滚不用重发前端', f:'backend/app/services/feature_flags.py · api/v1/flags.py · frontend/src/utils/flags.js', body: `
    <ul>
      <li><b>四个键</b>：总闸 <code>tripDetail.ia.v2</code> + <code>.tabs</code> / <code>.hoist</code> / <code>.collapseDays</code>，子开关仅在总闸开时生效。</li>
      <li><b>解析优先级</b>：<code>?flag=</code> &gt; 服务端显式下发 &gt; localStorage &gt; 默认；<code>GET /api/v1/flags</code> 无鉴权、只回布尔、max-age=60。</li>
      <li><b>回滚口</b>：改 env <code>FEATURE_FLAGS_JSON</code> + 重启后端即可全站回滚（nginx 静态发布要 5min 起步，事故窗口等不起）。</li>
      <li><b>坑</b>：前端必须用 <code>useFlag()</code> 的 computed，不要 <code>ref(isFlagOn())</code> —— 那只在 setup 读一次，服务端 kill switch 进不来。</li>
    </ul>`},
  {id:'tests', b:'测试', t:'tests/ — 74 个 pytest 文件守住契约', f:'backend/tests/ · FakeLLM 模式 · conftest 自动建测试库', body: `
    <ul>
      <li><b>跑法</b>：<code>cd backend &amp;&amp; .venv/bin/python -m pytest -q</code>。⚠️ 必须先进 backend 目录，否则 rootdir 认错、48 个 collection error。</li>
      <li><b>FakeLLM</b>：覆写 <code>PROVIDER_REGISTRY["deepseek"]</code> 为 DummyProvider + monkeypatch agent 函数，全链路可测且零网络。</li>
      <li><b>契约测试</b>：<code>test_flight_deals.py</code> 用真实天巡页面 fixture 锁解析口径；<code>test_usage_audit_does_not_hold_row_lock</code> 锁行锁回归。</li>
      <li><b>坑</b>：conftest 的 TRUNCATE 清单要跟着新表同步（漏了 <code>flight_deal_snapshots</code> 会跨测试命中脏快照）。</li>
    </ul>`},
  {id:'ext', b:'复用', t:'外部依赖 — 全部「失败即降级」，绝不阻断主流程', f:'高德 / Tavily / LLM / 小红书 / PostgreSQL', body: `
    <ul>
      <li><b>高德</b>：POI 搜索、天气、自驾路径规划；无 Key 降级到 Tavily 或直接缺数据。</li>
      <li><b>Tavily</b>：搜索 + 批量 extract，是机票特价与无高德覆盖城市的主力；SPA 页面常常抽空，需要兜底重试。</li>
      <li><b>LLM</b>：DeepSeek / OpenAI 兼容 / Ollama；失败经 <code>invoke_with_resilience</code> 重试，仍失败则降级放行。</li>
      <li><b>小红书</b>：只在 <code>agent</code> / <code>rpa</code> 通道被触达；平台改版靠选择器契约与校准脚本维护。</li>
      <li><b>PostgreSQL 17</b>：单库承载行程、协作、事件、账单、快照。</li>
    </ul>`},
];

/* TOUR：导览站点。tab = 站点所在图页；tree = 要联动的树行名称片段（null = 纯总览站）；
   sl = 主线导航条短标题；title/text = 导览卡标题与讲解。 */
const TOUR = [
  {tab:'over', tree:null, sl:'全景鸟瞰', title:'第 1 站 · 全景鸟瞰',
   text:'这张图是 <b>五层结构</b>：前端入口 → FastAPI 接入 → Agent 编排 → 领域服务 → 基础设施，右侧挂着五个外部系统。<b>绿色 = 核心链路必读</b>，灰色 = 支撑与基线，蓝色 = 外部依赖。先记住一条主线：<code>PlanWizard</code> 提交 → <code>PlanningExecutor</code> 后台跑 → <code>PlanningPipeline</code> 四步 → 前端四态展示。'},
  {tab:'over', tree:'PlanWizard', sl:'需求入口', title:'第 2 站 · 一句需求变成结构化请求',
   text:'<code>PlanWizard.vue</code> 把自然语言偏好收敛成 <b>稳定中文契约值</b>（trip_type / pace / preferences），后端与提示词都按这套值读。主动提问模式只把「答过的题」交给后端。提交后立刻离开表单页 —— 长活在后台。'},
  {tab:'over', tree:'/planner/tasks', sl:'接入即返回', title:'第 3 站 · 202 Accepted，长活丢后台',
   text:'<code>POST /planner/tasks</code> 只做三件事：建 <code>PlanTask</code>、<code>submit</code> 进队列、返回 task_id。真正的推理由 <code>PlanningExecutor</code> 用 <code>asyncio.create_task</code> 跑。这是整个系统「不阻塞用户」的地基。'},
  {tab:'over', tree:'PlanningExecutor', sl:'后台执行', title:'第 4 站 · 执行器与事件桥',
   text:'执行器把 agent 发出的事件桥接成 <code>BroadcastHub.publish("planner:{id}")</code>，WebSocket 订阅者实时看到 phase / trace / artifact。<b>注意</b>：hub 是进程内的，多 worker 部署要换 Redis —— 这是当前架构最明确的扩展点。'},
  {tab:'over', tree:'PlanningPipeline', sl:'四步编排', title:'第 5 站 · 四步编排，一步一个降级策略',
   text:'<code>collect → assemble → finalize → servicing</code>。<code>CollectAgentsStep</code> 七路并行；<code>PlanAssembleStep</code> 内聚评审循环；<code>FinalizePlanStep</code> 回填与门控。<b>关键设计</b>：每个步骤自己声明 <code>on_failure</code>，采集能降级、定稿能降级，只有 planner 失败才 raise。'},
  {tab:'seq', tree:'CollectAgentsStep', sl:'七路采集', title:'第 6 站 · 七路并行采集（切到时序图）',
   text:'看时序图 ② 段：景点 / 天气 / 酒店 / 美食 / 大交通 / 折扣 / 机票七路 <code>asyncio.gather(return_exceptions=True)</code>。<b>单路异常只会把该产物标 failed</b>，餐饮还会再降级到编排层直调 <code>search_foods</code>。系统永远产出某种东西，这是和「LLM 一把梭」最大的区别。'},
  {tab:'flow', tree:'planner_agent', sl:'评审循环', title:'第 7 站 · 评审循环（切到流程图）',
   text:'<code>planner_agent</code> 出候选后，先 <code>compute_budget</code> 用真实 stops 覆盖 LLM 估值，再过 <b>DrivingGate</b>（不通过直接带反馈重排，省一次评审 token），最后交 <code>critic_agent</code>。<b>passed 只看 score 阈值</b>，不信模型自报的布尔值；critic 有可应用 fix 就原子修订后定稿。'},
  {tab:'over', tree:'FinalizePlanStep', sl:'门控定稿', title:'第 8 站 · 门控只报告不阻断',
   text:'<code>FinalizePlanStep</code> 回填大交通 / 天气 / 机票方案，再跑 TimeGate（营业时间、每天 ≤5 站 / 480 分钟）、MultiCity 分段、<code>plan_b</code> 备选。<b>任一规则失败都降级成 warning</b> —— 用户拿到的是一份带诚实提示的行程，而不是一个 500。'},
  {tab:'over', tree:'TripDetailView', sl:'前端落地', title:'第 9 站 · 时机决定界面',
   text:'<code>TripDetailView</code> 用 <code>phase</code> 四态（planning / prep / live / finished）决定页头主操作与工作台 tab。行前看机票特价与住宿，行中看天气与顺延，已结束进回顾。<b>坑</b>：flag 关闭时 tabs 必须为空且 keys 为 null，否则会出现点了不生效的死 tab。'},
  {tab:'over', tree:null, sl:'自由探索', title:'🎉 导览完成',
   text:'现在自由探索：左侧树 / 中间图 / 右侧说明卡，点任何一处都会三方联动并画连线。建议按「<b>新增</b>」chip 只看核心链路，再按「<b>复用</b>」看外部与基线。随时可以点顶栏「🧭 跟流程走一遍」重来。'},
];
