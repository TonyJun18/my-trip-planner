<script setup>
import { ref, reactive, computed, onMounted, onBeforeUnmount } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import * as api from '@/api'
import { trackFunnel, FUNNEL_EVENTS, consumeFunnelOnce } from '@/api/modules/analytics'
import { parseDescription } from '@/api/modules/planParse'
import { listDateWindows } from '@/api/modules/dateWindows'
import {
  mergePrefill,
  missingHints,
  recognizedChips,
} from '@/utils/planParse'
import {
  seasonLabel,
  confidenceLabel,
  windowRangeText,
  windowPatch,
} from '@/utils/dateWindows'
import { useAuthStore } from '@/stores/auth'
import HotelRecommend from '@/components/HotelRecommend.vue'
import QualityCard from '@/components/QualityCard.vue'
import TripServicing from '@/components/TripServicing.vue'

const router = useRouter()
const route = useRoute()
const { t, locale } = useI18n()

// 热门城市：显示名走 i18n（cities.*），点击时映射回中文契约值（后端地理编码用）
const hotCityKeys = ['hangzhou', 'chengdu', 'beijing', 'shanghai', 'dali', 'xiamen']
const hotCityValueMap = {
  hangzhou: '杭州', chengdu: '成都', beijing: '北京', shanghai: '上海', dali: '大理', xiamen: '厦门',
}
function hotCityValue(key) {
  return hotCityValueMap[key] || key
}

const formRef = ref(null)
const submitting = ref(false)
const result = ref(null)
const activeStep = ref(0)
const taskStatus = ref('pending')
const errorMsg = ref('')
// ── 规划额度提示（task-quota-governance-eval：只提示不拦截，未登录静默不显示） ──
const quota = ref(null)
const auth = useAuthStore()
async function loadQuota() {
  if (!auth.isLoggedIn) return // 未登录不发请求：避免 401 拦截器把访客踢去登录页
  try {
    quota.value = await api.getPlanQuota()
  } catch {
    quota.value = null // 接口异常：不打扰用户，也不阻断提交
  }
}
function bumpQuotaAfterSubmit() {
  if (!quota.value) return
  const used = (quota.value.used || 0) + 1
  quota.value = {
    ...quota.value,
    used,
    remaining: Math.max(0, (quota.value.limit || 0) - used),
    soft_limit_reached: used >= (quota.value.limit || Infinity),
  }
}
let pollTimer = null
let wsClose = null
let wsFailed = false  // WS 连接失败/关闭 → 切轮询兜底

// ── 实时事件流（WS 优先；events 也由轮询快照回填） ────────
const liveEvents = ref([])      // phase / artifact / trace 事件（按到达顺序）
const liveState = ref(null)     // 阶段状态机：{ collecting: {status, summary}, ... }
const artifacts = ref({})       // artifact 名 → data（最新一条覆盖）

// 阶段定义与状态归并
const PHASES = ['collecting', 'assembling', 'reviewing', 'completed']
const PHASE_META = {
  collecting: { icon: 'Search', key: 'phaseCollecting' },
  assembling: { icon: 'MagicStick', key: 'phaseAssembling' },
  reviewing: { icon: 'CircleCheck', key: 'phaseReviewing' },
  completed: { icon: 'Trophy', key: 'phaseCompleted' },
}

// 整体进度：已完成阶段占比（用于顶部进度条）
const donePhaseCount = computed(() => PHASES.filter((p) => (liveState.value || {})[p]?.status === 'completed').length)
const progressPercent = computed(() => Math.round((donePhaseCount.value / PHASES.length) * 100))

function applyEvent(evt) {
  if (!evt || !evt.type) return
  liveEvents.value = [...liveEvents.value, evt]
  if (evt.type === 'phase') {
    const st = { ...(liveState.value || {}) }
    st[evt.phase] = { status: evt.status || 'running', summary: evt.summary || null }
    liveState.value = st
  } else if (evt.type === 'artifact') {
    artifacts.value = { ...artifacts.value, [evt.artifact]: evt.data }
  }
}

// 阶段状态机视图：collecting → assembling → reviewing → completed
const phaseView = computed(() =>
  PHASES.map((p) => {
    const meta = PHASE_META[p]
    const st = (liveState.value || {})[p] || { status: 'pending' }
    const info = collectArtifactInfo(p)
    return { phase: p, ...meta, ...st, ...info }
  })
)

// 各阶段关联的制品信息（供阶段卡片展示"选中 N 个"）
function collectArtifactInfo(phase) {
  if (phase === 'collecting') {
    return {
      count: ['attractions', 'weather', 'hotels', 'foods', 'flight_deals'].reduce(
        (n, k) => n + (Array.isArray(artifacts.value[k]) ? artifacts.value[k].length : 0), 0),
      subItems: [
        { key: 'attractions', label: t('planWizard.artAttractions'), n: artifacts.value.attractions?.length || 0 },
        { key: 'weather', label: t('planWizard.artWeather'), n: artifacts.value.weather?.length || 0 },
        { key: 'hotels', label: t('planWizard.artHotels'), n: artifacts.value.hotels?.length || 0 },
        { key: 'foods', label: t('planWizard.artFoods'), n: artifacts.value.foods?.length || 0 },
        { key: 'flight_deals', label: t('planWizard.artFlights'), n: artifacts.value.flight_deals?.length || 0 },
      ],
    }
  }
  if (phase === 'assembling') {
    const draft = artifacts.value.draft
    return { count: draft?.days || 0, subItems: [], draft }
  }
  if (phase === 'reviewing') {
    const q = artifacts.value.quality
    return {
      count: q?.score != null ? 1 : 0,
      subItems: [],
      score: q?.score,
      passed: q?.passed,
      issueCount: Array.isArray(q?.issues) ? q.issues.length : 0,
    }
  }
  return { count: 0, subItems: [] }
}

// 制品展开（收集候选 chips）
const collectingArtifacts = computed(() => [
  { key: 'attractions', label: t('planWizard.artAttractions'), items: artifacts.value.attractions || [] },
  { key: 'weather', label: t('planWizard.artWeather'), items: artifacts.value.weather || [] },
  { key: 'hotels', label: t('planWizard.artHotels'), items: artifacts.value.hotels || [] },
  { key: 'foods', label: t('planWizard.artFoods'), items: artifacts.value.foods || [] },
  { key: 'flight_deals', label: t('planWizard.artFlights'), items: artifacts.value.flight_deals || [] },
])

const form = reactive({
  destination: '',
  departure: '',
  start_date: '',
  end_date: '',
  travelers: 2,
  budget: 3000,
  preferences: ['food', 'nature'],
  dietary: ['none'],
  trip_type: 'leisure',
  pace: 'balanced',
  provider: 'auto',
})

// 节奏档：表单内部存 key（语言切换不丢），提交时原样传后端契约值
const paceKeyMap = {
  compact: 'compact',
  balanced: 'balanced',
  relaxed: 'relaxed',
}
const paceOptions = [
  { key: 'compact', labelKey: 'paceCompact' },
  { key: 'balanced', labelKey: 'paceBalanced' },
  { key: 'relaxed', labelKey: 'paceRelaxed' },
]
function pickPace(k) { form.pace = k }

// 出行性质：表单内部存 key（语言切换不丢），提交时映射为稳定的中文契约值
const tripTypeKeyMap = {
  leisure: '休闲旅游',
  business: '商务出差',
  family: '亲子出游',
  honeymoon: '蜜月度假',
  visiting: '探亲访友',
}
const tripTypeOptions = [
  { key: 'leisure', labelKey: 'tripTypeLeisure' },
  { key: 'business', labelKey: 'tripTypeBusiness' },
  { key: 'family', labelKey: 'tripTypeFamily' },
  { key: 'honeymoon', labelKey: 'tripTypeHoneymoon' },
  { key: 'visiting', labelKey: 'tripTypeVisiting' },
]
function pickTripType(k) { form.trip_type = k }

// ── 主动提问（马蜂窝 AI 路书差异化：规划前动态追问需求澄清） ──
// 问题/选项定义用 i18n key，答案存独立状态（qaAnswers）：
// 切换语言不丢已填答案；提交时把 key 解析为当前语言的自然语言 label。
const qaDefs = [
  { key: 'q1', options: ['q1o1', 'q1o2', 'q1o3', 'q1o4', 'q1o5'] },
  { key: 'q2', options: ['q2o1', 'q2o2', 'q2o3'] },
  { key: 'q3', options: ['q3o1', 'q3o2', 'q3o3'] },
  { key: 'q4', options: [] },
]
const qaAnswers = reactive({ q1: '', q2: '', q3: '', q4: '' })

function pickQuestion(q, option) {
  qaAnswers[q.key] = qaAnswers[q.key] === option ? '' : option
}

function answeredQuestions() {
  return qaDefs
    .filter((q) => (qaAnswers[q.key] || '').trim())
    .map((q) => ({
      question: t(`planWizard.${q.key}`),
      options: q.options.map((o) => t(`planWizard.${o}`)),
      answer: qaAnswers[q.key] ? t(`planWizard.${qaAnswers[q.key]}`) : '',
    }))
}

function defaultDates() {
  // 用本地日期格式化（toISOString 是 UTC 日期：UTC+8 晚间 20:00 后
  // 本地已过午夜但 UTC 未过，默认出发日期会变成「昨天」）
  const fmt = (d) => {
    const y = d.getFullYear()
    const m = String(d.getMonth() + 1).padStart(2, '0')
    const day = String(d.getDate()).padStart(2, '0')
    return `${y}-${m}-${day}`
  }
  const start = new Date()
  const end = new Date()
  end.setDate(end.getDate() + 2)
  form.start_date = fmt(start)
  form.end_date = fmt(end)
}
defaultDates()

const rules = {
  destination: [{ required: true, message: t('planWizard.reqDestMsg'), trigger: 'blur' }],
  start_date: [{ required: true, message: t('planWizard.reqStartMsg') }],
  end_date: [{ required: true, message: t('planWizard.reqEndMsg') }],
}

// 偏好项存内部 key；语言切换时高亮不丢；提交时映射当前语言 label
const prefLabelKeyMap = {
  food: 'prefFood', nature: 'prefNature', history: 'prefHistory',
  shopping: 'prefShopping', family: 'prefFamily', hiking: 'prefHiking',
  museum: 'prefMuseum', nightlife: 'prefNightlife', photo: 'prefPhoto',
  hotspring: 'prefHotspring',
}
const preferenceKeys = ['food', 'nature', 'history', 'shopping', 'family', 'hiking', 'museum', 'nightlife', 'photo', 'hotspring']
function prefLabel(k) {
  return t(`planWizard.${prefLabelKeyMap[k]}`)
}
const prefEmoji = {
  food: '🍜', nature: '🏔️', history: '🏯', shopping: '🛍️', family: '👨‍👩‍👧', hiking: '🥾',
  museum: '🏛️', nightlife: '🌃', photo: '📷', hotspring: '♨️',
}
const preferenceOptions = computed(() => preferenceKeys.map((k) => ({ key: k, label: prefLabel(k), emoji: prefEmoji[k] })))

function togglePref(p) {
  const i = form.preferences.indexOf(p.key)
  if (i >= 0) form.preferences.splice(i, 1)
  else form.preferences.push(p.key)
}

// 饮食偏好：内部存稳定 key（语言切换不丢），none 与具体项互斥
const dietaryKeys = ['vegetarian', 'halal', 'no-seafood', 'no-pork', 'gluten-free', 'none']
const dietaryLabelKeyMap = {
  vegetarian: 'dietaryVegetarian',
  halal: 'dietaryHalal',
  'no-seafood': 'dietaryNoSeafood',
  'no-pork': 'dietaryNoPork',
  'gluten-free': 'dietaryGlutenFree',
  none: 'dietaryNone',
}
const dietaryEmoji = {
  vegetarian: '🥬',
  halal: '🕌',
  'no-seafood': '🦐',
  'no-pork': '🐖',
  'gluten-free': '🌾',
  none: '✅',
}
const dietaryOptions = computed(() => dietaryKeys.map((k) => ({
  key: k,
  label: t(`planWizard.${dietaryLabelKeyMap[k]}`),
  emoji: dietaryEmoji[k],
})))

function toggleDietary(k) {
  if (k === 'none') {
    form.dietary = ['none']
    return
  }
  const picked = form.dietary.filter((x) => x !== 'none')
  const i = picked.indexOf(k)
  if (i >= 0) picked.splice(i, 1)
  else picked.push(k)
  // 具体项全取消 → 恢复 none（不留空态）
  form.dietary = picked.length ? picked : ['none']
}

// 仪表盘样预算滑块（label 走 i18n）
const budgetPresets = [
  { labelKey: 'budgetEconomy', value: 1500 },
  { labelKey: 'budgetComfort', value: 3000 },
  { labelKey: 'budgetQuality', value: 6000 },
  { labelKey: 'budgetLuxury', value: 12000 },
]
function pickBudget(v) { form.budget = v }

// ── 灵感优先（task-inspiration-mode：还没想好去哪 → 推荐目的地 → 选点预填） ──
// 后端 GET /trips/inspiration 纯规则推荐（零 LLM）；筛选复用偏好 chips 词表
const inspirationOpen = ref(false)
const inspirationLoaded = ref(false)
const inspirationLoading = ref(false)
const inspirationItems = ref([])
const inspirationNote = ref('')
const inspirationError = ref('')
const budgetTierKey = ref('comfort')
const seasonKey = ref('')
const budgetTierOptions = [
  { key: 'economy', labelKey: 'budgetEconomy' },
  { key: 'comfort', labelKey: 'budgetComfort' },
  { key: 'quality', labelKey: 'budgetQuality' },
  { key: 'luxury', labelKey: 'budgetLuxury' },
]
const seasonOptions = [
  { key: '', labelKey: 'inspSeasonAny' },
  { key: 'spring', labelKey: 'inspSeasonSpring' },
  { key: 'summer', labelKey: 'inspSeasonSummer' },
  { key: 'autumn', labelKey: 'inspSeasonAutumn' },
  { key: 'winter', labelKey: 'inspSeasonWinter' },
]
// 后端 budget_tier 与表单预算档（元）对齐
const tierPresetMap = { economy: 1500, comfort: 3000, quality: 6000, luxury: 12000 }
function destTierLabelKey(tier) {
  return { economy: 'budgetEconomy', comfort: 'budgetComfort', quality: 'budgetQuality', luxury: 'budgetLuxury' }[tier] || 'budgetComfort'
}

function toggleInspiration() {
  inspirationOpen.value = !inspirationOpen.value
  if (inspirationOpen.value && !inspirationLoaded.value) {
    inspirationLoaded.value = true
    loadInspiration()
  }
}

async function loadInspiration() {
  inspirationLoading.value = true
  inspirationError.value = ''
  try {
    const data = await api.getInspiration({
      interests: form.preferences.join(','),
      budget_tier: budgetTierKey.value,
      season: seasonKey.value,
      limit: 5,
    })
    inspirationItems.value = data.items || []
    inspirationNote.value = data.note || ''
  } catch {
    inspirationError.value = t('planWizard.inspLoadFailed')
    inspirationItems.value = []
  } finally {
    inspirationLoading.value = false
  }
}

function applyInspiration(dest) {
  // 选点预填创建表单：目的地 + 预算对齐该目的地基准档
  form.destination = dest.name
  form.budget = tierPresetMap[dest.budget_tier] || form.budget
  inspirationOpen.value = false
  syncFormBaseline()
  ElMessage.success(t('planWizard.inspApplied', { dest: dest.name }))
}

// ── 一句话描述预填（nl-description-search：口语化需求 → 表单字段，规则识别） ──
// 后端 POST /planner/parse-description（只读、登录必需）：recognized / missing 都是**字段名列表**，
// 值只在 fields 里；日期不进识别范围（仍由用户确认，见下方「还没定日期」窗口）。
// 口径：只预填、不提交；预填不覆盖用户手改（mergePrefill 比对基线 + userTouched 兜底）。
const nlOpen = ref(false)
const nlText = ref('')
const nlParsing = ref(false)
const nlResult = ref(null)
const nlError = ref('')
const nlAppliedCount = ref(0)
// 天数在表单里没有独立输入（由日期区间决定）：识别到就先记下，
// 用户选出发日期时自动算返程，避免悄悄改已有日期。
const nlDays = ref(0)
// 用户手改过的字段：一旦改动，之后的预填永不覆盖
const userTouched = new Set()
// 预填基线 = 「程序写入的值」（默认值 / 深链 / 灵感选点 / 上一次预填）；
// 与基线不同即视为用户手改。程序写入后调 syncFormBaseline 刷新。
const formBaseline = { ...form, preferences: [...form.preferences], dietary: [...form.dietary] }

function syncFormBaseline() {
  Object.assign(formBaseline, {
    ...form,
    preferences: [...form.preferences],
    dietary: [...form.dietary],
  })
}

function toggleNlParse() {
  nlOpen.value = !nlOpen.value
  if (nlOpen.value) nlError.value = ''
}

const nlChips = computed(() => (
  nlResult.value
    ? recognizedChips(nlResult.value.recognized || [], nlResult.value.fields || {}, t)
    : []
))
const nlMissingHints = computed(() => (
  nlResult.value ? missingHints(nlResult.value.missing || [], t) : []
))
const nlWarnings = computed(() => (
  nlResult.value && Array.isArray(nlResult.value.warnings) ? nlResult.value.warnings : []
))

async function runNlParse() {
  const text = (nlText.value || '').trim()
  if (!text || nlParsing.value) return
  if (!auth.isLoggedIn) {
    nlError.value = t('nlParse.loginRequired')
    return
  }
  nlParsing.value = true
  nlError.value = ''
  try {
    const data = await parseDescription(text)
    nlResult.value = data
    const { patch, skipped } = mergePrefill(form, data.fields || {}, formBaseline)
    // 被基线判定为用户手改的字段：记进 userTouched，后续预填一律跳过
    for (const key of skipped) userTouched.add(key)
    const days = patch.days
    delete patch.days
    if (Number.isFinite(days) && days > 0) nlDays.value = days

    let applied = 0
    for (const [key, value] of Object.entries(patch)) {
      if (userTouched.has(key)) continue
      if (key === 'interests') {
        const picked = value.filter((k) => preferenceKeys.includes(k))
        if (picked.length) {
          form.preferences = picked
          applied += 1
        }
        continue
      }
      form[key] = value
      applied += 1
    }
    if (nlDays.value) applied += 1
    nlAppliedCount.value = applied
    if (!applied) nlError.value = t('nlParse.notRecognized')
    syncFormBaseline()
  } catch {
    nlResult.value = null
    nlAppliedCount.value = 0
    // 静默降级：折叠框内提示，不弹全局错误、不影响手填
    nlError.value = t('nlParse.failed')
  } finally {
    nlParsing.value = false
  }
}

// ── 弹性日期窗口（flexible-date：还没定日期 → 建议窗口 → 一键预填双日期） ──
// 后端 GET /planner/date-windows（只读、登录必需）：items[].start/end 是 ISO 日期（无展示语义，
// 跨年展示由 windowRangeText 补年份）；month_hint 落在过去 → 后端返回空列表 → 显示降级文案。
const dwOpen = ref(false)
const dwLoading = ref(false)
const dwItems = ref([])
// '' | 'needDest' | 'login' | 'empty' | 'failed'
const dwState = ref('')

const dwDegradeText = computed(() => {
  if (dwState.value === 'needDest') return t('dateWindow.needDest')
  if (dwState.value === 'login') return t('nlParse.loginRequired')
  if (dwState.value === 'failed') return t('dateWindow.failed')
  return t('dateWindow.empty')
})

// 用表单里已填的日期区间作为天数提示（1–14 之外交给后端按目的地兜底）
function formDurationDays() {
  const start = Date.parse(form.start_date)
  const end = Date.parse(form.end_date)
  if (!Number.isFinite(start) || !Number.isFinite(end) || end < start) return undefined
  const days = Math.round((end - start) / 86400000) + 1
  return days >= 1 && days <= 14 ? days : undefined
}

async function loadDateWindows() {
  const destination = (form.destination || '').trim()
  dwItems.value = []
  dwState.value = ''
  if (!destination) {
    dwState.value = 'needDest'
    return
  }
  if (!auth.isLoggedIn) {
    dwState.value = 'login'
    return
  }
  dwLoading.value = true
  try {
    const data = await listDateWindows({ destination, durationDays: formDurationDays(), limit: 3 })
    dwItems.value = Array.isArray(data?.items) ? data.items : []
    if (!dwItems.value.length) dwState.value = 'empty'
  } catch {
    dwItems.value = []
    dwState.value = 'failed'
  } finally {
    dwLoading.value = false
  }
}

function toggleDateWindows() {
  dwOpen.value = !dwOpen.value
  if (dwOpen.value) loadDateWindows()
}

// 一键预填：只写 start_date / end_date，不提交、不动日期必填校验
function applyDateWindow(item) {
  const patch = windowPatch(item)
  if (!patch) return
  form.start_date = patch.start_date
  form.end_date = patch.end_date
  syncFormBaseline()
  dwOpen.value = false
}

// 一句话识别到的天数 → 选出发日期时算返程（只改 end_date，不动 start_date）
function syncEndDateFromDays(value) {
  if (!nlDays.value || !value) return
  const start = new Date(`${String(value).slice(0, 10)}T00:00:00`)
  if (Number.isNaN(start.getTime())) return
  start.setDate(start.getDate() + nlDays.value - 1)
  const y = start.getFullYear()
  const m = String(start.getMonth() + 1).padStart(2, '0')
  const d = String(start.getDate()).padStart(2, '0')
  form.end_date = `${y}-${m}-${d}`
}

async function submit() {
  await formRef.value.validate()
  submitting.value = true
  result.value = null
  errorMsg.value = ''
  liveEvents.value = []
  liveState.value = null
  artifacts.value = {}
  wsFailed = false
  activeStep.value = 1
  taskStatus.value = 'running'
  try {
    const payload = {
      ...form,
      // 出行性质 key → 稳定中文契约值（后端按此约束规划）
      trip_type: tripTypeKeyMap[form.trip_type] || '休闲旅游',
      // 偏好传稳定 key（i18n 方案 A：后端 preference_keys_to_keywords 按 key 解析，
      // 不再依赖当前语言 label，语言切换不破坏提交契约）
      preferences: form.preferences,
      // 饮食偏好：内部 key → 过滤 none 后提交（none 不产生关键词）
      dietary: form.dietary.filter((k) => k !== 'none'),
      questions: answeredQuestions(),
      // 显式传当前界面语言（i18n 方案 A：后端按此生成对应语种行程文案；
      // 不传时由 Accept-Language 兜底）
      language: String(locale.value || '').replace('_', '-'),
    }
    const task = await api.planTrip(payload)
    trackFunnel(FUNNEL_EVENTS.planSubmitted, { payload: { task_id: task.task_id } })
    bumpQuotaAfterSubmit()
    startRealtime(task.task_id)
    // 兜底：无论 WS 是否可用，都启动轮询（WS 存活时轮询幂等、开销小）
    schedulePoll(task.task_id)
  } catch (e) {
    submitting.value = false
    activeStep.value = 0
  }
}

// WS 优先：连接成功则靠 push 实时更新；失败/关闭自动切轮询
function startRealtime(taskId) {
  cleanupWs()
  wsFailed = false
  wsClose = api.subscribePlanTask(taskId, {
    onEvent: (evt) => {
      // 快照里的 trace 是数组，直接回填 result（兼容旧服务无 phase/artifact）
      if (evt.type === 'trace' && Array.isArray(evt.trace)) {
        result.value = { ...result.value, trace: evt.trace }
      } else {
        applyEvent(evt)
      }
    },
    onStatus: (msg) => onTaskStatus(msg),
    onClose: () => {
      wsFailed = true  // 切轮询兜底（schedulePoll 已在跑）
    },
  })
}

function cleanupWs() {
  if (wsClose) {
    try { wsClose() } catch { /* noop */ }
    wsClose = null
  }
}

function onTaskStatus(task) {
  // 终态：统一走轮询的结果合并（两者数据一致）
  if (task.status === 'completed') {
    wsFailed = true  // 停止 WS 增量（结果已齐）
    finishSuccess(task)
  } else if (task.status === 'failed') {
    wsFailed = true
    finishFail(task.error)
  } else {
    // running：把新 trace 合并进 result（中间态）
    if (task.trace?.length) result.value = { ...result.value, trace: task.trace }
  }
}

function finishSuccess(task) {
  submitting.value = false
  // WS 与轮询都可能触发 finishSuccess：同一任务只计一次完成
  if (consumeFunnelOnce(`plan_completed:${task.task_id || ''}`)) {
    trackFunnel(FUNNEL_EVENTS.planCompleted, {
      trip_id: task.trip_id || undefined,
      payload: { task_id: task.task_id },
    })
  }
  result.value = { ...task, trace: task.trace || [] }
  if (!liveState.value && task.events?.length) {
    // 轮询路径（WS 未通）：用服务端持久化 events 重建阶段视图
    task.events.forEach(applyEvent)
  }
  activeStep.value = 2
  ElMessage.success(t('planWizard.planSucceed'))
}

function finishFail(err) {
  errorMsg.value = err || t('planWizard.planFailed')
  submitting.value = false
  activeStep.value = 0
  ElMessage.error(errorMsg.value)
}

function schedulePoll(taskId) {
  if (pollTimer) clearTimeout(pollTimer)
  pollTimer = setTimeout(() => pollTask(taskId), 700)
}

async function pollTask(taskId) {
  try {
    const task = await api.getPlanTask(taskId)
    // WS 已关闭（断线/失败）→ 用轮询数据补齐阶段视图
    if (wsFailed && task.events?.length) {
      task.events.forEach(applyEvent)
    }
    if (task.trace?.length) {
      result.value = { ...result.value, trace: task.trace }
    }
    if (task.status === 'completed') {
      finishSuccess(task)
      return
    }
    if (task.status === 'failed') {
      finishFail(task.error)
      return
    }
    // 保底轮询（WS 存活时是幂等兜底；WS 断线时是主通道）
    schedulePoll(taskId)
  } catch (e) {
    // 网络抖动：等 2s 重试
    pollTimer = setTimeout(() => pollTask(taskId), 2000)
  }
}

onMounted(() => {
  loadQuota()
  applyDeepLinkPrefill()
})

// 模板深链预填（ADR-0001 内容发现层）：/plan?dest=杭州&budget=3000
// 守卫把 fullPath 放在 redirect query，登录回跳会原样带回来。
// 只预填目的地 + 预算元；天数/日期不预填（模板无真实日期，避免臆造出行窗口）。
function applyDeepLinkPrefill() {
  const dest = (route.query.dest || '').toString().trim()
  const budgetRaw = (route.query.budget || '').toString().trim()
  if (dest) form.destination = dest
  if (budgetRaw && /^\d+$/.test(budgetRaw)) {
    const v = Number(budgetRaw)
    if (v > 0 && v <= 1000000) form.budget = v
  }
  // 深链预填属「程序写入」：同步基线，避免一句话预填把它当用户手改而跳过
  syncFormBaseline()
}

onBeforeUnmount(() => {
  cleanupWs()
  if (pollTimer) clearTimeout(pollTimer)
})

const traceSteps = computed(() => result.value?.trace || [])
const planDays = computed(() => result.value?.plan?.days || [])
const planBudget = computed(() => result.value?.plan?.budget || {})
// 向导页酒店推荐展示（未落库，暂不安排；详情页可安排）
const planHotels = computed(() => result.value?.plan?.hotels || [])

// ── 行程服务层（方案 B 第二段 servicing 产物：交通/通勤/入住/折扣） ──
const servicingProps = computed(() => ({
  transport: result.value?.plan?.transport || null,
  transit: result.value?.plan?.transit || null,
  checkin: result.value?.plan?.checkin || null,
  discountRules: result.value?.plan?.discount_rules || [],
  discounts: result.value?.plan?.discounts || null,
}))

const typeLabelKeys = { attraction: 'typeAttraction', food: 'typeFood', hotel: 'typeHotel' }
const typeLabel = computed(() => ({
  attraction: t('common.typeAttraction'),
  food: t('common.typeFood'),
  hotel: t('common.typeHotel'),
  transport: t('common.typeTransport'),
}))
const typeEmoji = { attraction: '🏞️', food: '🍜', hotel: '🏨', transport: '🚄' }
const typeColor = { attraction: 'var(--brand)', food: '#c2410c', hotel: '#0d8a5f', transport: '#5b6ee1' }

// Agent 名称映射（trace.thought 存了 agent 名）
const agentLabelKeys = {
  AttractionSearchAgent: 'agentAttraction',
  WeatherQueryAgent: 'agentWeather',
  HotelAgent: 'agentHotel',
  PlannerAgent: 'agentPlanner',
  TravelCriticAgent: 'agentCritic',
  orchestrator: 'agentOrchestrator',
}
function agentName(s) {
  const key = agentLabelKeys[s.thought]
  return key ? t(`planWizard.${key}`) : s.thought || 'Agent'
}

// trace 是否失败（后端 observation 为中文「失败」字样；兼容中英文）
function isTraceFailed(s) {
  return /(失败|failed|error)/i.test(s.observation || '')
}

function goDetail() {
  router.push(`/trips/${result.value.trip_id}`)
}
</script>

<template>
  <div class="wizard">
    <div class="wizard-head">
      <h2 class="page-title">{{ $t('planWizard.pageTitle') }}</h2>
      <p class="page-sub">{{ $t('planWizard.pageSub') }}</p>
      <span class="ai-badge"><el-icon :size="13"><MagicStick /></el-icon> AI</span>
    </div>

    <!-- Step 指示器 -->
    <div class="steps" :class="{ done: activeStep === 2 }">
      <div class="step" :class="{ active: activeStep === 0, done: activeStep > 0 }">
        <span class="step-num">1</span>
        <span class="step-label">{{ $t('planWizard.stepFill') }}</span>
      </div>
      <div class="step-line" :class="{ filled: activeStep >= 1 }" />
      <div class="step" :class="{ active: activeStep === 1, done: activeStep > 1 }">
        <span class="step-num">
          <el-icon v-if="activeStep === 1" class="is-loading"><Loading /></el-icon>
          <template v-else><el-icon><Check /></el-icon></template>
        </span>
        <span class="step-label">{{ $t('planWizard.stepPlanning') }}</span>
      </div>
      <div class="step-line" :class="{ filled: activeStep >= 2 }" />
      <div class="step" :class="{ active: activeStep === 2, done: activeStep > 2 }">
        <span class="step-num">3</span>
        <span class="step-label">{{ $t('planWizard.stepDone') }}</span>
      </div>
    </div>

    <!-- Step 1: 表单 -->
    <div v-show="activeStep === 0" class="panel">
      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-position="top"
        class="plan-form"
        @submit.prevent
      >
        <!-- 分区：基础信息 -->
        <div class="form-section">
          <div class="section-head">
            <span class="section-ico"><el-icon :size="15"><Location /></el-icon></span>
            <span class="section-title">{{ $t('planWizard.sectionBasics') }}</span>
          </div>

          <!-- 目的地 -->
          <div class="field">
            <label class="field-label">{{ $t('planWizard.destLabel') }} <span class="req">*</span></label>
            <div class="dest-row">
              <el-input
                v-model="form.destination"
                size="large"
                :placeholder="$t('planWizard.destPlaceholder')"
                clearable
                class="dest-input"
              >
                <template #prefix><el-icon><Location /></el-icon></template>
              </el-input>
              <div class="hot-cities">
                <button v-for="c in hotCityKeys" :key="c" type="button" class="chip" :class="{ picked: form.destination === hotCityValue(c) }"
                        @click="form.destination = hotCityValue(c)">
                  {{ t('cities.' + c) }}
                </button>
              </div>
            </div>
            <!-- 灵感优先入口：还没想好去哪 → 目的地推荐卡片 → 选点预填 -->
            <div class="insp-entry">
              <button type="button" class="insp-toggle" @click="toggleInspiration">
                <el-icon style="margin-right: 6px"><MagicStick /></el-icon>{{ $t('planWizard.inspTitle') }}
                <el-icon class="insp-arrow" :class="{ open: inspirationOpen }"><ArrowDown /></el-icon>
              </button>

              <div v-if="inspirationOpen" class="insp-panel">
                <div class="insp-filters">
                  <div class="insp-filter">
                    <span class="insp-filter-label">{{ $t('planWizard.budgetLabel') }}</span>
                    <button v-for="b in budgetTierOptions" :key="b.key" type="button"
                            class="chip" :class="{ picked: budgetTierKey === b.key }"
                            @click="budgetTierKey = b.key; loadInspiration()">
                      {{ $t('planWizard.' + b.labelKey) }}
                    </button>
                  </div>
                  <div class="insp-filter">
                    <span class="insp-filter-label">{{ $t('planWizard.inspSeasonLabel') }}</span>
                    <button v-for="s in seasonOptions" :key="s.key" type="button"
                            class="chip" :class="{ picked: seasonKey === s.key }"
                            @click="seasonKey = s.key; loadInspiration()">
                      {{ $t('planWizard.' + s.labelKey) }}
                    </button>
                  </div>
                  <div class="insp-filter">
                    <span class="insp-filter-label">{{ $t('planWizard.prefLabel') }}</span>
                    <button v-for="p in preferenceOptions" :key="p.key" type="button"
                            class="chip pref" :class="{ picked: form.preferences.includes(p.key) }"
                            @click="togglePref(p); loadInspiration()">
                      <span class="pref-emoji">{{ p.emoji }}</span>
                      {{ p.label }}
                    </button>
                  </div>
                </div>

                <div v-if="inspirationLoading" class="insp-loading">
                  <el-icon class="is-loading"><Loading /></el-icon> {{ $t('planWizard.inspLoading') }}
                </div>
                <div v-else-if="inspirationError" class="insp-empty">{{ inspirationError }}</div>
                <div v-else-if="!inspirationItems.length" class="insp-empty">{{ $t('planWizard.inspEmpty') }}</div>
                <div v-else>
                  <div class="insp-note">{{ inspirationNote }}</div>
                  <div class="insp-cards">
                    <button v-for="d in inspirationItems" :key="d.name" type="button"
                            class="insp-card" @click="applyInspiration(d)">
                      <div class="insp-card-main">
                        <div class="insp-card-head">
                          <span class="insp-card-name">{{ d.name }}</span>
                          <el-tag size="small" round class="insp-tier">{{ $t('planWizard.' + destTierLabelKey(d.budget_tier)) }}
                            · ¥{{ d.est_daily_budget }}/天</el-tag>
                        </div>
                        <div class="insp-card-reason">{{ d.reason }}</div>
                        <div v-if="d.play" class="insp-card-play">🎯 {{ d.play }}</div>
                        <div v-if="d.season_note" class="insp-card-note">{{ d.season_note }}</div>
                        <div class="insp-card-meta">
                          <span v-for="tag in d.matched_tags" :key="tag" class="insp-tag">{{ $t('planWizard.' + (prefLabelKeyMap[tag] || '')) }}</span>
                          <span class="insp-basis">rule-based</span>
                        </div>
                      </div>
                      <span class="insp-apply">{{ $t('planWizard.inspApply') }} <el-icon><Right /></el-icon></span>
                    </button>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <!-- 一句话描述预填（nl-description-search：口语化需求 → 表单字段，用户确认后提交） -->
          <div class="field">
            <div class="insp-entry">
              <button type="button" class="insp-toggle" @click="toggleNlParse">
                <el-icon style="margin-right: 6px"><ChatDotRound /></el-icon>{{ $t('nlParse.title') }}
                <el-icon class="insp-arrow" :class="{ open: nlOpen }"><ArrowDown /></el-icon>
              </button>

              <div v-if="nlOpen" class="insp-panel">
                <div class="nl-intro">{{ $t('nlParse.subtitle') }}</div>
                <el-input
                  v-model="nlText"
                  type="textarea"
                  :rows="2"
                  maxlength="1000"
                  show-word-limit
                  :placeholder="$t('nlParse.placeholder')"
                />
                <div class="nl-row">
                  <el-button type="primary" :loading="nlParsing" @click="runNlParse">
                    {{ nlParsing ? $t('nlParse.parsing') : $t('nlParse.action') }}
                  </el-button>
                  <span class="nl-basis">{{ $t('nlParse.basis') }}</span>
                </div>

                <div v-if="nlError" class="insp-empty">{{ nlError }}</div>

                <template v-else-if="nlResult">
                  <div v-if="nlChips.length" class="nl-block">
                    <span class="nl-label">{{ $t('nlParse.recognizedTitle') }}</span>
                    <span class="nl-chips">
                      <span v-for="(chip, i) in nlChips" :key="i" class="nl-chip">{{ chip }}</span>
                    </span>
                  </div>
                  <div v-if="nlMissingHints.length" class="nl-hint">
                    {{ $t('nlParse.missingTitle') }}{{ nlMissingHints.join(' / ') }}
                  </div>
                  <div v-if="nlWarnings.length" class="nl-warn">
                    {{ $t('nlParse.warningsTitle') }}{{ nlWarnings.join('；') }}
                  </div>
                  <div v-if="nlAppliedCount" class="nl-hint">
                    {{ $t('nlParse.applied', { n: nlAppliedCount }) }}
                  </div>
                </template>
              </div>
            </div>
          </div>

          <!-- 出发地（可选）：提供后 AI 会查询大交通方案 -->
          <div class="field">
            <label class="field-label">{{ $t('planWizard.departureLabel') }} <span class="opt">{{ $t('planWizard.optional') }}</span></label>
            <div class="dest-row">
              <el-input
                v-model="form.departure"
                size="large"
                :placeholder="$t('planWizard.departurePlaceholder')"
                clearable
                class="dest-input"
              >
                <template #prefix><el-icon><Promotion /></el-icon></template>
              </el-input>
            </div>
            <div class="tt-tip">{{ $t('planWizard.departureTip') }}</div>
          </div>

          <!-- 出行性质 -->
          <div class="field">
            <label class="field-label">{{ $t('planWizard.tripTypeLabel') }}</label>
            <div class="pref-list">
              <button v-for="tt in tripTypeOptions" :key="tt.key"
                      type="button" class="chip" :class="{ picked: form.trip_type === tt.key }"
                      @click="pickTripType(tt.key)">
                <span v-if="form.trip_type === tt.key" style="margin-right: 4px">✓</span>
                {{ $t('planWizard.' + tt.labelKey) }}
              </button>
            </div>
          </div>

          <!-- 行程节奏档（task-pacing-leisure：结构化排程约束，联动 TimeGate） -->
          <div class="field">
            <label class="field-label">{{ $t('planWizard.paceLabel') }}</label>
            <div class="pref-list">
              <button v-for="p in paceOptions" :key="p.key"
                      type="button" class="chip" :class="{ picked: form.pace === p.key }"
                      @click="pickPace(p.key)">
                <span v-if="form.pace === p.key" style="margin-right: 4px">✓</span>
                {{ $t('planWizard.' + p.labelKey) }}
              </button>
            </div>
          </div>

          <!-- 日期（+ 弹性日期窗口：还没定日期 → 建议窗口 → 一键预填，仍走必填校验） -->
          <div class="field">
            <div class="dw-head">
              <label class="field-label">{{ $t('planWizard.dateLabel') }}</label>
              <button type="button" class="dw-toggle" @click="toggleDateWindows">
                <el-icon style="margin-right: 4px"><Calendar /></el-icon>{{ $t('dateWindow.title') }}
              </button>
            </div>
            <div class="date-row">
              <el-date-picker
                v-model="form.start_date" type="date" value-format="YYYY-MM-DD"
                :placeholder="$t('planWizard.dateDepart')" style="flex:1" size="large"
                @change="syncEndDateFromDays"
              />
              <span class="date-sep">→</span>
              <el-date-picker
                v-model="form.end_date" type="date" value-format="YYYY-MM-DD"
                :placeholder="$t('planWizard.dateReturn')" style="flex:1" size="large"
              />
            </div>

            <div v-if="dwOpen" class="insp-panel dw-panel">
              <div class="dw-note-row">
                <span class="nl-intro">{{ $t('dateWindow.intro') }}</span>
                <button type="button" class="dw-close" @click="dwOpen = false">{{ $t('dateWindow.close') }}</button>
              </div>
              <div v-if="dwLoading" class="insp-loading">
                <el-icon class="is-loading"><Loading /></el-icon> {{ $t('dateWindow.loading') }}
              </div>
              <div v-else-if="!dwItems.length" class="insp-empty">{{ dwDegradeText }}</div>
              <div v-else class="insp-cards">
                <button v-for="w in dwItems" :key="w.start" type="button" class="insp-card" @click="applyDateWindow(w)">
                  <div class="insp-card-main">
                    <div class="dw-range">{{ windowRangeText(w, t) }}</div>
                    <div class="insp-card-reason">{{ w.reason }}</div>
                    <div class="insp-card-meta">
                      <span class="insp-tag">{{ seasonLabel(w.season, t) }}</span>
                      <span class="insp-tag">{{ confidenceLabel(w.confidence, t) }}</span>
                      <span class="insp-basis">{{ $t('dateWindow.basis') }}</span>
                    </div>
                  </div>
                  <span class="insp-apply">{{ $t('dateWindow.useThis') }} <el-icon><Right /></el-icon></span>
                </button>
              </div>
            </div>
          </div>

          <div class="two-col">
            <!-- 人数 -->
            <div class="field">
              <label class="field-label">{{ $t('planWizard.travelersLabel') }}</label>
              <el-input-number v-model="form.travelers" :min="1" :max="20" size="large" style="width: 100%" />
            </div>
            <!-- 预算 -->
            <div class="field">
              <label class="field-label">{{ $t('planWizard.budgetLabel') }}</label>
              <el-input-number v-model="form.budget" :min="0" :step="500" size="large" style="width: 100%" />
            </div>
          </div>

          <!-- 预算快捷档 -->
          <div class="budget-presets">
            <button v-for="p in budgetPresets" :key="p.value"
                    type="button" class="chip" :class="{ picked: form.budget === p.value }"
                    @click="pickBudget(p.value)">{{ $t('planWizard.' + p.labelKey) }} ¥{{ p.value }}</button>
          </div>
        </div>

        <!-- 分区：需求偏好 -->
        <div class="form-section">
          <div class="section-head">
            <span class="section-ico"><el-icon :size="15"><Star /></el-icon></span>
            <span class="section-title">{{ $t('planWizard.sectionPrefs') }}</span>
          </div>

          <!-- 偏好 -->
          <div class="field">
            <label class="field-label">{{ $t('planWizard.prefLabel') }}</label>
            <div class="pref-list">
              <button v-for="p in preferenceOptions" :key="p.key"
                      type="button" class="chip pref" :class="{ picked: form.preferences.includes(p.key) }"
                      @click="togglePref(p)">
                <span class="pref-emoji">{{ p.emoji }}</span>
                <span class="pref-check" v-if="form.preferences.includes(p.key)">✓</span>
                {{ p.label }}
              </button>
            </div>
          </div>

          <!-- 饮食偏好（结构化 chips：none 默认，与具体项互斥） -->
          <div class="field">
            <label class="field-label">{{ $t('planWizard.dietaryGroupTitle') }}</label>
            <div class="pref-list">
              <button v-for="d in dietaryOptions" :key="d.key"
                      type="button" class="chip pref" :class="{ picked: form.dietary.includes(d.key) }"
                      @click="toggleDietary(d.key)">
                <span class="pref-emoji">{{ d.emoji }}</span>
                <span class="pref-check" v-if="form.dietary.includes(d.key)">✓</span>
                {{ d.label }}
              </button>
            </div>
            <div class="tt-tip">{{ $t('planWizard.dietaryHint') }}</div>
          </div>
        </div>

        <!-- 分区：补充说明 -->
        <div class="form-section">
          <div class="section-head">
            <span class="section-ico"><el-icon :size="15"><ChatDotRound /></el-icon></span>
            <span class="section-title">{{ $t('planWizard.sectionExtra') }}</span>
          </div>
          <!-- 主动提问：规划前需求澄清（可选，未答不提交） -->
          <div class="field qa-field">
            <label class="field-label">
              {{ $t('planWizard.qaTitle') }}
              <span class="qa-tip">{{ $t('planWizard.qaTip') }}</span>
            </label>
            <div class="qa-list">
              <div v-for="q in qaDefs" :key="q.key" class="qa-item">
                <div class="qa-q">{{ $t('planWizard.' + q.key) }}</div>
                <div v-if="q.options.length" class="qa-opts">
                  <button v-for="opt in q.options" :key="opt"
                          type="button" class="chip" :class="{ picked: qaAnswers[q.key] === opt }"
                          @click="pickQuestion(q, opt)">
                    <span v-if="qaAnswers[q.key] === opt" style="margin-right: 4px">✓</span>{{ $t('planWizard.' + opt) }}
                  </button>
                </div>
                <el-input
                  v-else
                  v-model="qaAnswers[q.key]"
                  size="default"
                  :placeholder="$t('planWizard.q4Placeholder')"
                  clearable
                  class="qa-input"
                />
              </div>
            </div>
          </div>
        </div>

        <button class="btn-primary big" :disabled="submitting" @click.prevent="submit">
          <el-icon style="margin-right: 8px"><MagicStick /></el-icon>{{ $t('planWizard.startBtn') }}
        </button>
        <!-- 额度软提示（task-quota-governance-eval）：只提示，不 disabled、不拦截提交 -->
        <p
          v-if="quota"
          class="quota-hint"
          :class="{ 'quota-hint-warn': quota.soft_limit_reached }"
        >
          {{
            quota.soft_limit_reached
              ? $t('planWizard.quotaSoftWarn', { used: quota.used, limit: quota.limit })
              : $t('planWizard.quotaUsed', { used: quota.used, limit: quota.limit })
          }}
        </p>
      </el-form>
    </div>

    <!-- Step 2: 规划中 -->
    <div v-if="submitting" class="panel planning">
      <div class="planning-hero">
        <div class="pulse-ring">
          <div class="pulse-inner">
            <el-icon class="is-loading" :size="30" color="#fff"><Loading /></el-icon>
          </div>
        </div>
        <h3>{{ $t('planWizard.planningTitle', { dest: form.destination || $t('planWizard.planningDestFallback') }) }}</h3>
        <p class="planning-sub">{{ $t('planWizard.planningSub') }}</p>
      </div>

      <!-- 整体进度条 -->
      <div class="progress-wrap">
        <div class="progress-track">
          <div class="progress-fill" :style="{ width: progressPercent + '%' }" />
        </div>
        <div class="progress-meta">
          <span>{{ $t('planWizard.phaseStepsDone', { done: donePhaseCount, total: PHASES.length }) }}</span>
          <span class="progress-pct">{{ progressPercent }}%</span>
        </div>
      </div>

      <!-- 阶段状态机（WS 实时 / events 回填） -->
      <div class="phase-steps">
        <div v-for="(phase, i) in phaseView" :key="phase.phase" class="phase-step"
             :class="{ pending: phase.status === 'pending', running: phase.status === 'running', done: phase.status === 'completed' }">
          <span class="phase-rail" />
          <div class="phase-head">
            <span class="phase-icon"><el-icon :size="17"><component :is="phase.icon" /></el-icon></span>
            <span class="phase-label">{{ $t('planWizard.' + phase.key) }}</span>
            <span v-if="phase.status === 'running'" class="phase-running"><el-icon class="is-loading"><Loading /></el-icon></span>
            <span v-else-if="phase.status === 'completed'" class="phase-check"><el-icon><Check /></el-icon></span>
            <span v-else class="phase-pending">{{ $t('planWizard.phasePending') }}</span>
            <span v-if="phase.status === 'completed' && phase.summary" class="phase-summary">{{ phase.summary }}</span>
          </div>

          <!-- 收集阶段制品：候选 chips -->
          <div v-if="phase.phase === 'collecting' && phase.status !== 'pending'" class="phase-body">
            <div v-for="art in collectingArtifacts" :key="art.key" class="artifact-row">
              <span class="artifact-label">{{ art.label }}</span>
              <span class="artifact-count">{{ art.items.length }}</span>
              <div class="artifact-chips">
                <span v-for="(item, idx) in art.items.slice(0, 8)" :key="idx" class="chip-mini">
                  {{ item.name }}{{ item.estimated_cost ? ' · ¥' + item.estimated_cost : '' }}
                </span>
                <span v-if="!art.items.length" class="chip-mini empty">{{ $t('planWizard.pending') }}</span>
              </div>
            </div>
          </div>

          <!-- 编排阶段：天数草案 -->
          <div v-if="phase.phase === 'assembling' && phase.draft" class="phase-body">
            <div class="draft-days">
              <span class="chip-mini draft">{{ $t('planWizard.draftDays', { n: phase.draft.days }) }}</span>
              <span v-for="(th, idx) in phase.draft.themes" :key="idx" class="chip-mini theme">{{ th }}</span>
            </div>
          </div>

          <!-- 质检阶段：评分 -->
          <div v-if="phase.phase === 'reviewing' && phase.score != null" class="phase-body">
            <div class="quality-row">
              <span class="quality-score" :class="{ pass: phase.passed }">{{ phase.score }}/100</span>
              <span class="quality-issues">{{ $t('planWizard.issuesCount', { n: phase.issueCount }) }}</span>
            </div>
          </div>
        </div>
      </div>

      <!-- 实时轨迹（折叠，保留技术日志） -->
      <div v-if="liveEvents.length" class="trace-live">
        <el-collapse class="trace-collapse">
          <el-collapse-item :title="$t('planWizard.traceLive')" name="live">
            <div class="agent-steps">
              <div v-for="(evt, i) in liveEvents.filter(e => e.type === 'trace')" :key="i" class="agent-step" :class="{ done: !isTraceFailed(evt.trace) }">
                <span class="agent-dot" />
                <div class="agent-content">
                  <div class="agent-row">
                    <span class="agent-name">{{ agentName(evt.trace) }}</span>
                    <span class="agent-action">{{ evt.trace.action }}</span>
                  </div>
                  <div class="agent-obs">{{ evt.trace.observation }}</div>
                </div>
              </div>
              <div v-if="!liveEvents.filter(e => e.type === 'trace').length" class="planning-wait">
                <span class="dots"><span>.</span><span>.</span><span>.</span></span> {{ $t('planWizard.waking') }}
              </div>
            </div>
          </el-collapse-item>
        </el-collapse>
      </div>
      <div v-else class="planning-wait">
        <span class="dots"><span>.</span><span>.</span><span>.</span></span> {{ $t('planWizard.waking') }}
      </div>
    </div>

    <!-- Step 3: 完成 -->
    <div v-if="result && !submitting && activeStep === 2" class="panel result">
      <!-- 成功横幅 -->
      <div class="success-banner">
        <div class="success-icon">
          <el-icon :size="40" color="#fff"><Check /></el-icon>
        </div>
        <div>
          <h3 class="success-title">{{ $t('planWizard.successTitle') }}</h3>
          <p class="success-sub">{{ $t('planWizard.successSub', { dest: result.plan?.destination, days: planDays.length, budget: planBudget.total_estimated || 0 }) }}</p>
        </div>
        <div class="success-actions">
          <button class="btn-primary" @click="goDetail">{{ $t('planWizard.viewDetail') }}</button>
          <button class="btn-ghost" @click="activeStep = 0">{{ $t('planWizard.planAnother') }}</button>
        </div>
      </div>

      <!-- 行程摘要 -->
      <div class="summary-grid">
        <div class="summary-card">
          <span class="summary-ico"><el-icon :size="19"><Location /></el-icon></span>
          <div class="summary-body">
            <div class="summary-label">{{ $t('planWizard.summaryDest') }}</div>
            <div class="summary-value">{{ result.plan?.destination }}</div>
          </div>
        </div>
        <div class="summary-card">
          <span class="summary-ico"><el-icon :size="19"><Calendar /></el-icon></span>
          <div class="summary-body">
            <div class="summary-label">{{ $t('planWizard.summaryDays') }}</div>
            <div class="summary-value">{{ planDays.length }} {{ $t('common.days') }}</div>
          </div>
        </div>
        <div class="summary-card accent">
          <span class="summary-ico"><el-icon :size="19"><Money /></el-icon></span>
          <div class="summary-body">
            <div class="summary-label">{{ $t('planWizard.summaryBudget') }}</div>
            <div class="summary-value">¥{{ planBudget.total_estimated || 0 }}</div>
          </div>
        </div>
      </div>

      <!-- 每日计划 -->
      <div class="day-flow">
        <div v-for="day in planDays" :key="day.day_number" class="day-card">
          <div class="day-badge">
            <span class="day-badge-num">{{ day.day_number }}</span>
            <span class="day-badge-label">DAY</span>
          </div>
          <div class="day-content">
            <div class="day-headline">
              <h4 class="day-theme">{{ day.theme || $t('common.freeExplore') }}</h4>
              <span class="day-date">{{ day.date || '' }}</span>
            </div>
            <div class="stops">
              <div v-for="(stop, idx) in day.stops" :key="idx" class="stop">
                <span class="stop-dot" :style="{ background: typeColor[stop.type] || 'var(--brand)' }">{{ idx + 1 }}</span>
                <div class="stop-main">
                  <div class="stop-name-line">
                    <span class="stop-name">{{ stop.name }}</span>
                    <el-tag size="small" round :style="{ color: typeColor[stop.type] || 'var(--brand)', background: (typeColor[stop.type] || 'var(--brand)') + '1a', border: 'none' }">
                      {{ typeEmoji[stop.type] }} {{ typeLabel[stop.type] || stop.type }}
                    </el-tag>
                  </div>
                  <div class="stop-meta">
                    <span v-if="stop.estimated_cost" class="stop-meta-item cost">¥{{ stop.estimated_cost }}</span>
                    <span v-if="stop.duration_minutes" class="stop-meta-item">{{ stop.duration_minutes }} {{ $t('common.minutes') }}</span>
                    <span v-if="stop.description" class="stop-desc">{{ stop.description }}</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- 行程质检报告（AI 质检专家评审结果） -->
      <QualityCard :quality="result.plan?.quality" class="wizard-quality" />

      <!-- 住宿推荐（来自 AI 酒店专家的候选；详情页可一键安排） -->
      <HotelRecommend
        :hotels="planHotels"
        :days="planDays"
        class="wizard-hotel"
      />

      <!-- 行程服务层（大交通 / 市内通勤 / 入住办理 / 折扣） -->
      <TripServicing
        :transport="servicingProps.transport"
        :transit="servicingProps.transit"
        :checkin="servicingProps.checkin"
        :discount-rules="servicingProps.discountRules"
        :discounts="servicingProps.discounts"
        class="wizard-servicing"
      />

      <!-- 预算明细 -->
      <div class="budget-card">
        <h4 class="budget-title"><el-icon :size="16"><PieChart /></el-icon>{{ $t('common.budgetTitle') }}</h4>
        <div class="budget-bars">
          <div v-for="(label, k) in { attraction: $t('common.typeAttraction'), food: $t('common.typeFood'), hotel: $t('common.typeHotel'), transport: $t('common.typeTransport') }" :key="k" class="budget-bar-row">
            <span class="budget-bar-label">{{ label }}</span>
            <div class="budget-bar-track">
              <div class="budget-bar-fill" :style="{
                width: planBudget.total_estimated ? Math.round((planBudget.by_type?.[k] || 0) / planBudget.total_estimated * 100) + '%' : '0%',
                background: typeColor[k] || 'var(--brand)'
              }" />
            </div>
            <span class="budget-bar-value">¥{{ planBudget.by_type?.[k] || 0 }}</span>
          </div>
          <div class="budget-total-row">
            <span>{{ $t('common.total') }}</span>
            <span class="budget-total">¥{{ planBudget.total_estimated || 0 }}</span>
          </div>
        </div>
      </div>

      <!-- Agent 轨迹（折叠） -->
      <el-collapse class="trace-collapse">
        <el-collapse-item :title="$t('planWizard.traceTitle')" name="trace">
          <div class="agent-steps">
            <div v-for="(s, i) in traceSteps" :key="i" class="agent-step done">
              <span class="agent-dot" />
              <div class="agent-content">
                <div class="agent-row">
                  <span class="agent-name">{{ agentName(s) }}</span>
                  <span class="agent-action">{{ s.action }}</span>
                </div>
                <div class="agent-obs">{{ s.observation }}</div>
              </div>
            </div>
          </div>
          <el-empty v-if="!traceSteps.length" :description="$t('planWizard.traceEmpty')" :image-size="60" />
        </el-collapse-item>
      </el-collapse>
    </div>
  </div>
</template>

<style scoped>
.wizard { max-width: 800px; margin: 0 auto; }
.wizard-head { margin-bottom: 24px; position: relative; }
.page-title { margin: 0; font-size: 28px; font-weight: 700; letter-spacing: -0.02em; color: var(--ink); }
.page-sub { margin: 6px 0 0; font-size: 14px; color: var(--muted); }
.ai-badge {
  position: absolute; top: 2px; right: 0;
  display: inline-flex; align-items: center; gap: 4px;
  font-size: 12px; font-weight: 700; letter-spacing: .06em; color: var(--brand);
  background: var(--brand-soft); border: 1px solid var(--el-color-primary-light-8);
  padding: 4px 10px; border-radius: var(--radius-full);
}

/* ── 表单分区 ── */
.form-section {
  border: 1px solid var(--line); border-radius: var(--radius-lg);
  padding: 18px 20px; margin-bottom: 18px; background: var(--surface);
  transition: border-color .2s, box-shadow .2s;
}
.form-section:focus-within { border-color: var(--el-color-primary-light-8); box-shadow: 0 2px 8px rgba(255,56,92,0.05); }
.section-head { display: flex; align-items: center; gap: 10px; margin-bottom: 16px; }
.section-ico {
  width: 28px; height: 28px; border-radius: 8px; flex-shrink: 0;
  display: flex; align-items: center; justify-content: center;
  background: var(--brand-soft); color: var(--brand);
}
.section-title { font-size: 15px; font-weight: 700; color: var(--ink); letter-spacing: -0.01em; }

/* ── Step 指示器 ── */
.steps { display: flex; align-items: center; margin: 8px 0 32px; }
.step { display: flex; align-items: center; gap: 8px; }
.step-num {
  width: 30px; height: 30px; border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  background: var(--fill); color: var(--muted); font-weight: 600; font-size: 14px;
  border: 1px solid transparent;
  transition: all .3s;
}
.step.active .step-num { background: #fff; color: var(--brand); border-color: var(--brand); box-shadow: 0 0 0 4px var(--brand-soft); }
.step.done .step-num { background: var(--success); color: #fff; border-color: var(--success); }
.step-label { font-size: 13px; color: var(--muted); }
.step.active .step-label { color: var(--ink); font-weight: 600; }
.step-line { flex: 1; height: 2px; background: var(--line); margin: 0 14px; border-radius: 2px; }
.step-line.filled { background: var(--success); }

/* ── 面板 ── */
.panel {
  background: var(--surface);
  border-radius: var(--radius-xl);
  border: 1px solid var(--line);
  box-shadow: var(--shadow-card);
  padding: 32px 36px;
}
.field { margin-bottom: 22px; }
.field-label {
  display: block; font-size: 14px; font-weight: 600; color: var(--ink);
  margin-bottom: 8px;
}
.req { color: var(--brand); }
  .opt { color: var(--faint); font-weight: 400; font-size: 12px; margin-left: 4px; }
  .tt-tip { font-size: 12px; color: var(--faint); margin-top: 6px; }
  .dest-row { display: flex; flex-direction: column; gap: 10px; }
.hot-cities { display: flex; flex-wrap: wrap; gap: 8px; }
.chip {
  border: 1px solid var(--line); background: #fff; cursor: pointer;
  font-size: 13px; color: var(--ink-2); padding: 7px 15px;
  border-radius: var(--radius-full);
  transition: all .2s;
}
.chip:hover { border-color: var(--brand); color: var(--brand); transform: translateY(-1px); }
.chip.picked { background: var(--brand); border-color: var(--brand); color: #fff; box-shadow: 0 2px 8px rgba(255,56,92,0.25); }
.chip.pref { display: inline-flex; align-items: center; gap: 6px; }
.pref-emoji { font-size: 14px; line-height: 1; }
.pref-check { font-size: 11px; }
.date-row { display: flex; align-items: center; gap: 10px; }
.date-sep { color: var(--faint); font-size: 16px; }
.two-col { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
.budget-presets { display: flex; flex-wrap: wrap; gap: 8px; margin: -8px 0 22px; }
.pref-list { display: flex; flex-wrap: wrap; gap: 8px; }

/* ── 灵感优先（task-inspiration-mode：目的地推荐卡片） ── */
.insp-entry { margin-top: 12px; }
.insp-toggle {
  display: inline-flex; align-items: center; gap: 6px;
  border: 1px dashed var(--line); background: var(--brand-soft); color: var(--brand);
  font-size: 13.5px; font-weight: 600; padding: 9px 16px; border-radius: var(--radius-full);
  cursor: pointer; transition: all .2s;
}
.insp-toggle:hover { border-color: var(--brand); background: #fff; }
.insp-arrow { transition: transform .25s; font-size: 12px; }
.insp-arrow.open { transform: rotate(180deg); }
.insp-panel {
  margin-top: 14px; border: 1px solid var(--line); border-radius: var(--radius-lg);
  background: var(--canvas); padding: 16px 18px;
}
.insp-filters { display: flex; flex-direction: column; gap: 12px; margin-bottom: 12px; }
.insp-filter { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.insp-filter-label { font-size: 12.5px; color: var(--faint); width: 68px; flex-shrink: 0; }
.insp-loading, .insp-empty { display: flex; align-items: center; gap: 8px; font-size: 13.5px; color: var(--muted); padding: 18px 4px; }
.insp-note { font-size: 12.5px; color: var(--faint); margin-bottom: 10px; }
.insp-cards { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
.insp-card {
  display: flex; flex-direction: column; gap: 8px; text-align: left;
  border: 1px solid var(--line); background: #fff; border-radius: var(--radius-lg);
  padding: 14px 16px; cursor: pointer; transition: all .2s;
}
.insp-card:hover { border-color: var(--brand); box-shadow: var(--shadow-card); transform: translateY(-1px); }
.insp-card-main { flex: 1; min-width: 0; }
.insp-card-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 6px; flex-wrap: wrap; }
.insp-card-name { font-size: 15px; font-weight: 700; color: var(--ink); }
.insp-tier { background: var(--brand-soft) !important; color: var(--brand) !important; border: none; }
.insp-card-reason { font-size: 13px; color: var(--ink-2); line-height: 1.45; }
.insp-card-play { font-size: 12.5px; color: var(--muted); margin-top: 4px; }
.insp-card-note { font-size: 12px; color: #c2410c; background: #fff7ed; border-radius: var(--radius); padding: 4px 8px; margin-top: 6px; }
.insp-card-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-top: 8px; }
.insp-tag { font-size: 11.5px; color: var(--muted); background: var(--fill); border-radius: var(--radius-full); padding: 2px 8px; }
.insp-basis { font-size: 10.5px; color: var(--faint); margin-left: auto; font-family: monospace; }
.insp-apply {
  display: inline-flex; align-items: center; gap: 4px; align-self: flex-end;
  font-size: 12.5px; font-weight: 600; color: var(--brand); flex-shrink: 0;
}
.insp-apply .el-icon { font-size: 12px; }

/* ── 一句话描述预填（nl-description-search）+ 弹性日期窗口（flexible-date） ── */
.nl-intro { font-size: 12.5px; color: var(--faint); margin-bottom: 8px; line-height: 1.5; }
.nl-row { display: flex; align-items: center; gap: 10px; margin-top: 10px; flex-wrap: wrap; }
.nl-block { display: flex; align-items: baseline; gap: 8px; margin-top: 12px; flex-wrap: wrap; }
.nl-label { font-size: 12.5px; color: var(--muted); }
.nl-chips { display: inline-flex; flex-wrap: wrap; gap: 6px; }
.nl-chip {
  font-size: 12.5px; font-weight: 600; color: var(--brand);
  background: var(--brand-soft); border-radius: var(--radius-full); padding: 3px 10px;
}
.nl-hint { font-size: 12.5px; color: var(--muted); margin-top: 8px; line-height: 1.5; }
.nl-warn { font-size: 12px; color: #c2410c; background: #fff7ed; border-radius: var(--radius); padding: 5px 9px; margin-top: 8px; }
.dw-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.dw-toggle {
  display: inline-flex; align-items: center; font-size: 12.5px; font-weight: 600;
  color: var(--brand); background: var(--brand-soft); border: 1px solid transparent;
  border-radius: var(--radius-full); padding: 4px 12px; cursor: pointer; transition: all .18s;
}
.dw-toggle:hover { border-color: var(--brand); }
.dw-panel { margin-top: 10px; }
.dw-note-row { display: flex; align-items: flex-start; justify-content: space-between; gap: 10px; }
.dw-close {
  flex-shrink: 0; font-size: 12px; color: var(--muted); background: none; border: none;
  cursor: pointer; padding: 0; text-decoration: underline;
}
.dw-range { font-size: 15px; font-weight: 700; color: var(--ink); letter-spacing: -0.01em; }
@media (max-width: 640px) {
  .insp-cards { grid-template-columns: 1fr; }
  .insp-filter-label { width: 56px; font-size: 12px; }
}

/* ── 主动提问（需求澄清） ── */
.qa-field { background: var(--canvas); border: 1px solid var(--line); border-radius: var(--radius-lg); padding: 16px 18px; }
.qa-tip { font-size: 12px; color: var(--faint); font-weight: 400; margin-left: 4px; }
.qa-list { display: flex; flex-direction: column; gap: 14px; }
.qa-item { display: flex; flex-direction: column; gap: 8px; }
.qa-q { font-size: 14px; font-weight: 600; color: var(--ink); }
.qa-opts { display: flex; flex-wrap: wrap; gap: 8px; }
.qa-input { max-width: 480px; }

/* .btn-primary/.btn-ghost 全局唯一来源在 theme.css；此处仅保留 PlanWizard 的大按钮修饰符 */
.btn-primary.big { width: 100%; margin-top: 6px; font-size: 16px; padding: 15px; letter-spacing: .02em; }
/* 额度软提示：常态弱化，达阈值转琥珀色——只提示，不阻断 */
.quota-hint { margin: 8px 0 0; font-size: 12px; line-height: 1.5; text-align: center; color: var(--muted); }
.quota-hint-warn { color: #b45309; }

/* ── 规划中 ── */
.planning { text-align: center; }
.planning-hero { padding: 20px 0 18px; }
.pulse-ring {
  width: 84px; height: 84px; margin: 0 auto 18px;
  border-radius: 50%; background: var(--brand-soft);
  display: flex; align-items: center; justify-content: center;
  animation: pulse 1.6s ease-in-out infinite;
}
.pulse-inner {
  width: 60px; height: 60px; border-radius: 50%;
  background: var(--brand); color: #fff;
  display: flex; align-items: center; justify-content: center;
  box-shadow: 0 4px 12px rgba(255,56,92,0.35);
}
@keyframes pulse {
  0%, 100% { box-shadow: 0 0 0 0 rgba(255,56,92,0.28); }
  50% { box-shadow: 0 0 0 18px rgba(255,56,92,0); }
}
.planning-hero h3 { margin: 0 0 6px; font-size: 19px; font-weight: 700; color: var(--ink); letter-spacing: -0.01em; }
.planning-sub { margin: 0; font-size: 13.5px; color: var(--muted); }
.planning-wait { margin-top: 20px; color: var(--faint); font-size: 13px; }
.dots span { animation: blink 1.4s infinite; }
.dots span:nth-child(2) { animation-delay: .2s; }
.dots span:nth-child(3) { animation-delay: .4s; }
@keyframes blink { 0%,100% { opacity: .2; } 50% { opacity: 1; } }

/* ── 整体进度条 ── */
.progress-wrap { margin: 6px 0 22px; }
.progress-track {
  height: 10px; border-radius: var(--radius-full);
  background: var(--fill); overflow: hidden;
}
.progress-fill {
  height: 100%; border-radius: var(--radius-full);
  background: linear-gradient(90deg, var(--brand), #ff7a5c);
  transition: width .6s ease;
  box-shadow: 0 0 8px rgba(255,56,92,0.3);
}
.progress-meta {
  margin-top: 8px; display: flex; justify-content: space-between;
  font-size: 12px; color: var(--muted);
}
.progress-pct { font-weight: 700; color: var(--brand); }

/* ── 规划中：阶段状态机 + 制品卡片 ── */
.phase-steps { margin-top: 8px; text-align: left; display: flex; flex-direction: column; gap: 12px; }
.phase-step {
  position: relative; overflow: hidden;
  border: 1px solid var(--line); border-radius: var(--radius-lg);
  padding: 15px 18px; background: #fff;
  box-shadow: 0 1px 2px rgba(0,0,0,0.02);
  transition: all .25s;
}
.phase-rail {
  position: absolute; left: 0; top: 0; bottom: 0; width: 4px;
  background: var(--line);
}
.phase-step.running {
  border-color: var(--brand); box-shadow: 0 4px 16px rgba(255,56,92,0.10);
}
.phase-step.running .phase-rail { background: var(--brand); }
.phase-step.running::after {
  content: ''; position: absolute; inset: 0;
  background: linear-gradient(105deg, transparent 40%, rgba(255,56,92,0.08) 50%, transparent 60%);
  background-size: 200% 100%;
  animation: shimmer 1.8s linear infinite;
  pointer-events: none;
}
@keyframes shimmer {
  0% { background-position: 200% 0; }
  100% { background-position: -200% 0; }
}
.phase-step.done .phase-rail { background: var(--success); }
.phase-step.pending { opacity: .6; }
.phase-head { display: flex; align-items: center; gap: 10px; position: relative; z-index: 1; }
.phase-icon {
  width: 30px; height: 30px; border-radius: 9px; flex-shrink: 0;
  display: flex; align-items: center; justify-content: center;
  background: var(--fill); color: var(--muted);
}
.phase-step.running .phase-icon { background: var(--brand-soft); color: var(--brand); }
.phase-step.done .phase-icon { background: rgba(13,138,95,0.12); color: var(--success); }
.phase-label { font-size: 14px; font-weight: 600; color: var(--ink); }
.phase-running { color: var(--brand); display: inline-flex; animation: pulse-soft 1.2s ease-in-out infinite; }
@keyframes pulse-soft { 0%,100% { opacity: 1; } 50% { opacity: .45; } }
.phase-check { color: var(--success); display: inline-flex; }
.phase-pending { font-size: 11px; color: var(--faint); text-transform: uppercase; letter-spacing: .04em; margin-left: 4px; }
.phase-summary { margin-left: auto; font-size: 12px; color: var(--muted); }
.phase-body { margin-top: 12px; display: flex; flex-direction: column; gap: 8px; position: relative; z-index: 1; }
.artifact-row { display: flex; align-items: baseline; gap: 8px; flex-wrap: wrap; }
.artifact-label { font-size: 12px; font-weight: 600; color: var(--ink-2); min-width: 52px; }
.artifact-count {
  font-size: 11px; font-weight: 600; color: var(--brand);
  background: var(--brand-soft); border-radius: var(--radius-full);
  padding: 1px 8px;
}
.artifact-chips { display: flex; flex-wrap: wrap; gap: 6px; flex: 1; }
.chip-mini {
  font-size: 11.5px; color: var(--ink-2); background: var(--fill);
  border-radius: var(--radius-full); padding: 3px 10px; white-space: nowrap;
}
.chip-mini.empty { color: var(--faint); background: transparent; font-style: italic; }
.chip-mini.draft { background: var(--brand-soft); color: var(--brand); font-weight: 600; }
.chip-mini.theme { background: #f2f7ff; color: var(--ink-2); }
.draft-days { display: flex; flex-wrap: wrap; gap: 6px; }
.quality-row { display: flex; align-items: center; gap: 12px; }
.quality-score {
  font-size: 22px; font-weight: 700; color: #d97706;
}
.quality-score.pass { color: var(--success); }
.quality-issues { font-size: 12.5px; color: var(--muted); }
.trace-live { margin-top: 14px; text-align: left; }
.trace-live .agent-steps { margin-top: 8px; }

/* ── Agent 步骤轨迹 ── */
.agent-steps { text-align: left; margin-top: 24px; display: flex; flex-direction: column; gap: 0; }
.agent-step { display: flex; gap: 12px; padding: 10px 0; border-bottom: 1px dashed var(--line); }
.agent-step:last-child { border-bottom: none; }
.agent-dot {
  width: 10px; height: 10px; border-radius: 50%; margin-top: 5px; flex-shrink: 0;
  background: var(--faint);
}
.agent-step.done .agent-dot { background: var(--success); }
.agent-row { display: flex; align-items: center; gap: 8px; }
.agent-name { font-size: 13px; font-weight: 600; color: var(--ink); }
.agent-action {
  font-size: 11px; color: var(--brand); background: var(--brand-soft);
  padding: 2px 8px; border-radius: var(--radius-full);
}
.agent-obs { font-size: 12.5px; color: var(--muted); margin-top: 3px; }

/* ── 结果 ── */
.success-banner {
  display: flex; align-items: center; gap: 16px; flex-wrap: wrap;
  background: linear-gradient(135deg, var(--brand-soft), #fff 55%);
  border: 1px solid #ffdbe0; border-radius: var(--radius-xl);
  padding: 24px 28px; margin-bottom: 24px;
  box-shadow: 0 2px 10px rgba(255,56,92,0.06);
}
.success-icon {
  width: 60px; height: 60px; border-radius: 50%; flex-shrink: 0;
  background: var(--brand); display: flex; align-items: center; justify-content: center;
  box-shadow: 0 6px 18px rgba(255,56,92,0.35);
}
.success-title { margin: 0 0 4px; font-size: 20px; font-weight: 700; color: var(--ink); letter-spacing: -0.01em; }
.success-sub { margin: 0; font-size: 13.5px; color: var(--muted); }
.success-actions { margin-left: auto; display: flex; gap: 10px; }

.summary-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; margin-bottom: 30px; }
.summary-card {
  background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius-lg);
  padding: 18px 20px; display: flex; align-items: center; gap: 14px;
  box-shadow: 0 1px 3px rgba(0,0,0,0.03);
  transition: transform .2s, box-shadow .2s, border-color .2s;
}
.summary-card:hover { transform: translateY(-2px); box-shadow: var(--shadow-hover); border-color: var(--el-color-primary-light-8); }
.summary-card.accent { background: linear-gradient(135deg, var(--brand-soft), #fff); border-color: #ffdbe0; }
.summary-ico {
  width: 42px; height: 42px; border-radius: 12px; flex-shrink: 0;
  display: flex; align-items: center; justify-content: center;
  background: var(--fill); color: var(--muted);
}
.summary-card.accent .summary-ico { background: #fff; color: var(--brand); }
.summary-body { min-width: 0; }
.summary-label { font-size: 12px; color: var(--muted); margin-bottom: 3px; letter-spacing: .02em; }
.summary-value { font-size: 19px; font-weight: 700; color: var(--ink); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.summary-card.accent .summary-value { color: var(--brand); }

.day-flow { display: flex; flex-direction: column; gap: 16px; margin-bottom: 30px; }
.day-card {
  display: flex; gap: 20px; border: 1px solid var(--line);
  border-radius: var(--radius-lg); padding: 22px 24px; background: #fff;
  box-shadow: 0 1px 3px rgba(0,0,0,0.03);
  transition: box-shadow .2s, transform .2s, border-color .2s;
}
.day-card:hover { box-shadow: var(--shadow-hover); border-color: var(--el-color-primary-light-8); }
.day-card + .day-card { margin-top: 0; }
.day-badge {
  flex-shrink: 0; width: 60px; height: 60px; border-radius: var(--radius-md);
  background: linear-gradient(135deg, var(--ink), #444); color: #fff;
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  box-shadow: 0 4px 10px rgba(0,0,0,0.12);
}
.day-badge-num { font-size: 22px; font-weight: 800; line-height: 1; }
.day-badge-label { font-size: 10px; letter-spacing: .08em; margin-top: 3px; opacity: .75; }
.day-content { flex: 1; min-width: 0; }
.day-headline { display: flex; align-items: baseline; justify-content: space-between; gap: 8px; margin-bottom: 16px; padding-bottom: 10px; border-bottom: 1px dashed var(--line); }
.day-theme { margin: 0; font-size: 16px; font-weight: 600; color: var(--ink); }
.day-date { font-size: 12.5px; color: var(--faint); }
.stops { display: flex; flex-direction: column; }
.stop { display: flex; gap: 14px; position: relative; padding-bottom: 18px; }
.stop:last-child { padding-bottom: 0; }
/* 纵向连接线（时间轴） */
.stop::before {
  content: ''; position: absolute; left: 11px; top: 26px; bottom: -2px;
  width: 2px; background: var(--line); border-radius: 2px;
}
.stop:last-child::before { display: none; }
.stop-dot {
  width: 24px; height: 24px; border-radius: 50%; flex-shrink: 0;
  color: #fff; font-size: 12px; font-weight: 600;
  display: flex; align-items: center; justify-content: center;
  box-shadow: 0 0 0 3px #fff, 0 0 0 4px var(--line);
  z-index: 1;
}
.stop-main { flex: 1; min-width: 0; }
.stop-name-line { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.stop-name { font-size: 14.5px; font-weight: 600; color: var(--ink); }
.stop-meta { display: flex; gap: 10px; flex-wrap: wrap; font-size: 12.5px; color: var(--muted); margin-top: 4px; }
.stop-meta-item.cost { color: var(--brand); font-weight: 600; }
.stop-desc { color: var(--faint); }

.budget-card {
  border: 1px solid var(--line); border-radius: var(--radius-lg);
  padding: 22px 24px; margin-bottom: 20px; background: #fff;
}
.wizard-hotel { margin-bottom: 20px; }
.wizard-quality { margin-bottom: 20px; }
.wizard-servicing { margin-bottom: 20px; }
.budget-title {
  margin: 0 0 16px; font-size: 15px; font-weight: 700; color: var(--ink);
  display: flex; align-items: center; gap: 8px;
}
.budget-title :deep(.el-icon) { color: var(--brand); }
.budget-bar-row { display: flex; align-items: center; gap: 12px; margin-bottom: 12px; }
.budget-bar-label { width: 40px; font-size: 13px; color: var(--muted); }
.budget-bar-track { flex: 1; height: 10px; border-radius: var(--radius-full); background: var(--fill); overflow: hidden; }
.budget-bar-fill { height: 100%; border-radius: var(--radius-full); transition: width .6s ease; }
.budget-bar-value { width: 64px; text-align: right; font-size: 13px; font-weight: 600; color: var(--ink); }
.budget-total-row {
  display: flex; justify-content: space-between; align-items: center;
  border-top: 1px solid var(--line); padding-top: 14px; margin-top: 8px;
  font-size: 14px; color: var(--muted);
}
.budget-total { font-size: 18px; font-weight: 700; color: var(--brand); }

.trace-collapse { border: none; }
.trace-collapse :deep(.el-collapse-item__header) {
  border: none; font-size: 13px; font-weight: 500; color: var(--muted);
  padding: 4px 12px; border-radius: var(--radius-full);
  transition: background .2s, color .2s;
}
.trace-collapse :deep(.el-collapse-item__header:hover) { background: var(--fill); color: var(--ink); }
.trace-collapse :deep(.el-collapse-item__wrap) { border: none; }

/* 响应式 */
@media (max-width: 720px) {
  .panel { padding: 24px 20px; }
  .two-col { grid-template-columns: 1fr; }
  .summary-grid { grid-template-columns: repeat(2, 1fr); }
  .day-card { flex-direction: column; }
  .success-actions { margin-left: 0; width: 100%; }
}

/* ── 移动端（≤640px）断点适配（task-mobile-views）：375px 表单/规划/结果三流程可用、无水平滚动 ── */
@media (max-width: 640px) {
  .wizard { padding: 0 12px; }
  .wizard-head { margin-bottom: 16px; }
  .page-title { font-size: 22px; }
  .ai-badge { position: static; display: inline-flex; margin-top: 8px; }
  .panel { padding: 16px 14px; }
  .form-section { padding: 14px; }
  /* 日期双选：纵向堆叠（两个 date-picker 并排必然溢出 375px），箭头旋转分隔 */
  .date-row { flex-direction: column; align-items: stretch; gap: 4px; }
  .date-sep { align-self: center; transform: rotate(90deg); }
  .date-row :deep(.el-date-editor) { width: 100% !important; }
  /* 触控目标：chips ≥40px（目的地快捷/出行性质/偏好/预算档/澄清问题） */
  .chip { min-height: 40px; display: inline-flex; align-items: center; justify-content: center; }
  .step-num { width: 26px; height: 26px; }
  .step-label { font-size: 11px; }
  /* 结果：摘要卡单列（2 列在 375px 过窄挤爆） */
  .summary-grid { grid-template-columns: 1fr; }
  .success-banner { padding: 18px 16px; }
  .success-actions :deep(.btn-primary) { min-height: 44px; }
  .day-card { padding: 16px; gap: 12px; }
  .qa-field { padding: 12px; }
  /* 规划中：阶段头允许换行（summary 独占一行，避免挤压状态文案） */
  .phase-head { flex-wrap: wrap; }
  .phase-summary { margin-left: 0; width: 100%; }
}
</style>