<script setup>
import { onMounted, onBeforeUnmount, ref, computed } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Upload, ArrowDown } from '@element-plus/icons-vue'
import { useI18n } from 'vue-i18n'
import * as api from '@/api'
import { readCachedJson, isOnline } from '@/utils/pwa'
import ImportDialog from '@/components/ImportDialog.vue'

const router = useRouter()
const { t } = useI18n()

// ── 内容导入（四通道：笔记/截图/链接/邮件 → 候选并入行程） ──
const importVisible = ref(false)
function openImport() {
  importVisible.value = true
}
function onImported() {
  load()
}

const loading = ref(false)
const trips = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(9)
// PWA 离线降级：网络失败时从 Cache API 读列表缓存（SW 的 api 缓存），仅展示缓存快照
const offlineFallback = ref(false)
// 离线恢复：online 事件回来且当前展示的是缓存快照 → 自动重新拉取并清除标识
function handleOnline() {
  if (offlineFallback.value) load()
}

// ── 手动创建行程（PATCH/POST /trips 后端已支持，前端补入口） ──
const createVisible = ref(false)
const creating = ref(false)
// 出行性质：与 AI 规划同款五档（key 存表单，提交映射稳定中文契约值）
const createTripTypeOptions = [
  { key: 'tripTypeLeisure', value: '休闲旅游' },
  { key: 'tripTypeBusiness', value: '商务出差' },
  { key: 'tripTypeFamily', value: '亲子出游' },
  { key: 'tripTypeHoneymoon', value: '蜜月度假' },
  { key: 'tripTypeVisiting', value: '探亲访友' },
]
const createForm = ref({ title: '', destination: '', departure: '', trip_type: '休闲旅游', start_date: '', end_date: '', travelers: 1, budget: 3000 })

function openCreate() {
  createForm.value = { title: '', destination: '', departure: '', trip_type: '休闲旅游', start_date: '', end_date: '', travelers: 1, budget: 3000 }
  createVisible.value = true
}
async function submitCreate() {
  if (!createForm.value.title.trim() || !createForm.value.destination.trim() || !createForm.value.start_date || !createForm.value.end_date) {
    ElMessage.warning(t('tripList.fillRequired'))
    return
  }
  creating.value = true
  try {
    const trip = await api.createTrip(createForm.value)
    ElMessage.success(t('tripList.tripCreated'))
    createVisible.value = false
    router.push(`/trips/${trip.id}`)
  } catch {
    // api 拦截器已提示
  } finally {
    creating.value = false
  }
}

const statusMap = computed(() => ({
  draft: { label: t('tripList.statusDraft'), type: 'info' },
  planning: { label: t('tripList.statusPlanning'), type: 'warning' },
  confirmed: { label: t('tripList.statusConfirmed'), type: 'success' },
  archived: { label: t('tripList.statusArchived'), type: 'info' },
}))

// 目的地 → 氛围渐变（按城市名哈希取色，避免每次不同）
const gradients = [
  'linear-gradient(135deg, #ff9a9e 0%, #fad0c4 100%)',
  'linear-gradient(135deg, #a1c4fd 0%, #c2e9fb 100%)',
  'linear-gradient(135deg, #fbc2eb 0%, #a6c1ee 100%)',
  'linear-gradient(135deg, #fdcbf1 0%, #e6dee9 100%)',
  'linear-gradient(135deg, #f6d365 0%, #fda085 100%)',
  'linear-gradient(135deg, #84fab0 0%, #8fd3f4 100%)',
  'linear-gradient(135deg, #e0c3fc 0%, #8ec5fc 100%)',
  'linear-gradient(135deg, #fddb92 0%, #e6b0f4 100%)',
  'linear-gradient(135deg, #96fbc4 0%, #f9f586 100%)',
]
function gradientOf(dest) {
  if (!dest) return gradients[0]
  let h = 0
  for (const ch of dest) h = (h * 31 + ch.charCodeAt(0)) >>> 0
  return gradients[h % gradients.length]
}

const tripCountLabel = computed(() => (total.value ? t('tripList.totalTrips', { count: total.value }) : t('tripList.noTrips')))

async function load() {
  loading.value = true
  try {
    try {
      const data = await api.listTrips({ offset: (page.value - 1) * pageSize.value, limit: pageSize.value })
      trips.value = data.items
      total.value = data.total
      offlineFallback.value = false // 在线成功：清除离线标识
    } catch (e) {
      // 离线/网络失败：尝试从 Cache API 读列表缓存（SW 静默缓存当前页），读不到再上抛
      const key = `/api/v1/trips`
      const cached = await readCachedJson(key)
      if (cached && Array.isArray(cached.items)) {
        trips.value = cached.items
        total.value = cached.total ?? cached.items.length
        offlineFallback.value = true
      } else {
        // 无缓存可降级：向用户明示（无缓存 ≠ 静默失败）
        if (!isOnline()) {
          ElMessage.warning(t('tripList.offlineNoCache'))
        }
        throw e
      }
    }
  } finally {
    loading.value = false
  }
}

function onPageChange(p) {
  page.value = p
  load()
}

function dateRange(trip) {
  if (!trip.start_date && !trip.end_date) return t('tripList.dateUndecided')
  return t('tripList.dateRange', { start: trip.start_date || '?', end: trip.end_date || '?' })
}

function dayCount(t) {
  return t.days?.length || 0
}

async function removeTrip(trip) {
  try {
    await ElMessageBox.confirm(t('tripList.deleteConfirmMsg', { title: trip.title }), t('tripList.deleteConfirmTitle'), {
      type: 'warning',
      confirmButtonText: t('common.delete'),
      cancelButtonText: t('common.cancel'),
      confirmButtonClass: 'el-button--danger',
    })
  } catch {
    return
  }
  await api.deleteTrip(trip.id)
  ElMessage.success(t('tripList.deleted'))
  load()
}

onMounted(() => {
  load()
  window.addEventListener('online', handleOnline)
})
onBeforeUnmount(() => {
  window.removeEventListener('online', handleOnline)
})
</script>

<template>
  <div>
    <!-- 页头 -->
    <div class="page-head">
      <div>
        <h2 class="page-title">{{ t('tripList.title') }}</h2>
        <p class="page-sub">
          <template v-if="trips.length">{{ t('tripList.subHas') }}</template>
          <template v-else>{{ t('tripList.subEmpty') }}</template>
        </p>
      </div>
      <div class="page-actions">
        <button class="btn-primary" @click="router.push('/plan')">
          <el-icon style="margin-right: 6px"><MagicStick /></el-icon>{{ t('tripList.planNew') }}
        </button>
        <el-dropdown trigger="click">
          <button class="btn-ghost">{{ t('tripList.moreActions') }}<el-icon style="margin-left: 4px"><ArrowDown /></el-icon></button>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item :icon="Plus" @click="openCreate">{{ t('tripList.manualCreate') }}</el-dropdown-item>
              <el-dropdown-item :icon="Upload" @click="openImport">{{ t('tripList.importContent') }}</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </div>
    </div>

    <!-- 离线模式标识（PWA：网络失败时读缓存展示，联网自动恢复） -->
    <el-alert
      v-if="offlineFallback"
      class="offline-banner"
      type="warning"
      :closable="false"
      show-icon
    >
      <template #title>
        {{ t('tripList.offlineMode') }} · {{ t('tripList.offlineModeHint') }}
      </template>
    </el-alert>

    <!-- 空状态 -->
    <div v-if="!loading && !trips.length" class="empty">
      <div class="empty-illustration">
        <svg width="140" height="140" viewBox="0 0 140 140" fill="none" aria-hidden="true">
          <defs>
            <linearGradient id="empty-bg" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0" stop-color="#ff8a5c" stop-opacity="0.18" />
              <stop offset="1" stop-color="#ff385c" stop-opacity="0.12" />
            </linearGradient>
          </defs>
          <circle cx="70" cy="70" r="62" fill="url(#empty-bg)" />
          <circle cx="70" cy="70" r="54" fill="#fff0f3" />
          <path d="M70 38c-9 12-16 21-16 30 0 11 7.2 18 16 18s16-7 16-18c0-9-7-18-16-30z" fill="url(#empty-bg)" stroke="#ff385c" stroke-width="1.2" opacity="0.9" />
          <circle cx="70" cy="67" r="6.5" fill="#fff" stroke="#ff385c" stroke-width="1" />
          <path d="M48 98h44" stroke="#ff8a5c" stroke-width="3.5" stroke-linecap="round" />
          <path d="M40 108h60" stroke="#ffb199" stroke-width="3.5" stroke-linecap="round" />
        </svg>
      </div>
      <p class="empty-title">{{ t('tripList.emptyTitle') }}</p>
      <p class="empty-sub">{{ t('tripList.emptySub') }}</p>
      <button class="btn-primary" @click="router.push('/plan')">
        <el-icon style="margin-right: 6px"><MagicStick /></el-icon>{{ t('tripList.startPlan') }}
      </button>
    </div>

    <!-- 卡片网格 -->
    <div v-loading="loading" class="grid-wrap">
      <div class="trip-grid" v-if="trips.length">
        <article
          v-for="trip in trips"
          :key="trip.id"
          class="trip-card"
          @click="router.push(`/trips/${trip.id}`)"
        >
          <!-- 氛围头图：超大首字半透水印沉底 + 全名居中（长名自适应字号 + 省略号） -->
          <div class="card-cover" :style="{ background: gradientOf(trip.destination) }">
            <span class="cover-watermark" aria-hidden="true">{{ (trip.destination || '?').slice(0, 1) }}</span>
            <span class="cover-city" :class="{ 'is-long': (trip.destination || '').length > 6 }">
              {{ trip.destination || '?' }}
            </span>
            <span class="status-badge" :class="(statusMap[trip.status] || statusMap.draft).type">
              {{ (statusMap[trip.status] || statusMap.draft).label }}
            </span>
            <!-- 需复核徽标（escalation-review）：数据源是既有 TripOut.escalated，零新请求；
                 老载荷缺该字段时为 undefined → 不渲染，不报错 -->
            <span v-if="trip.escalated" class="escalate-badge" :title="t('escalation.badgeHint')">
              <el-icon><WarningFilled /></el-icon>{{ t('escalation.badge') }}
            </span>
          </div>

          <!-- 卡片内容 -->
          <div class="card-body">
            <h3 class="card-title">{{ trip.title }}</h3>
            <div class="card-meta">
              <span class="meta-item">
                <el-icon><Calendar /></el-icon>{{ dateRange(trip) }}
              </span>
              <span class="meta-item">
                <el-icon><User /></el-icon>{{ trip.travelers }} {{ t('common.people') }}
              </span>
              <span class="meta-item">
                <el-icon><Clock /></el-icon>{{ dayCount(trip) }} {{ t('common.days') }}
              </span>
            </div>
            <div class="card-bottom">
              <span class="budget" v-if="trip.budget != null">¥{{ trip.budget }}</span>
              <span class="budget muted" v-else>{{ t('tripList.budgetUnset') }}</span>
              <div class="card-actions" @click.stop>
                <el-button link type="danger" @click="removeTrip(trip)">{{ t('common.delete') }}</el-button>
              </div>
            </div>
          </div>
        </article>
      </div>

      <!-- 分页 -->
      <div class="pager" v-if="total > pageSize">
        <el-pagination
          layout="prev, pager, next"
          :total="total"
          :page-size="pageSize"
          :current-page="page"
          background
          @current-change="onPageChange"
        />
      </div>
    </div>

    <!-- 手动创建行程对话框 -->
    <el-dialog v-model="createVisible" :title="t('tripList.createDialogTitle')" width="460px">
      <el-form label-width="80px">
        <el-form-item :label="t('tripList.titleLabel')" required>
          <el-input v-model="createForm.title" :placeholder="t('tripList.titlePlaceholder')" />
        </el-form-item>
        <el-form-item :label="t('tripList.destination')" required>
          <el-input v-model="createForm.destination" :placeholder="t('tripList.destinationPlaceholder')" />
        </el-form-item>
        <el-form-item :label="t('tripList.departure')">
          <el-input v-model="createForm.departure" :placeholder="t('tripList.departurePlaceholder')" />
        </el-form-item>
        <el-form-item :label="t('tripList.tripType')">
          <el-select v-model="createForm.trip_type" style="width: 100%">
            <el-option v-for="opt in createTripTypeOptions" :key="opt.key" :label="t('tripList.' + opt.key)" :value="opt.value" />
          </el-select>
        </el-form-item>
        <el-form-item :label="t('tripList.date')" required>
          <el-date-picker
            v-model="createForm.start_date"
            type="date"
            value-format="YYYY-MM-DD"
            :placeholder="t('tripList.startDate')"
            style="width: 48%"
          />
          <span class="date-sep">→</span>
          <el-date-picker
            v-model="createForm.end_date"
            type="date"
            value-format="YYYY-MM-DD"
            :placeholder="t('tripList.endDate')"
            style="width: 48%"
          />
        </el-form-item>
        <el-form-item :label="t('tripList.travelers')">
          <el-input-number v-model="createForm.travelers" :min="1" :max="20" />
        </el-form-item>
        <el-form-item :label="t('tripList.budgetYuan')">
          <el-input-number v-model="createForm.budget" :min="0" :step="500" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createVisible = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :loading="creating" @click="submitCreate">{{ t('common.create') }}</el-button>
      </template>
    </el-dialog>

    <!-- 内容导入对话框（笔记/截图/链接/邮件 → 候选并入行程） -->
    <ImportDialog v-model="importVisible" @imported="onImported" />
  </div>
</template>

<style scoped>
.page-head {
  display: flex; align-items: flex-end; justify-content: space-between;
  margin-bottom: 24px; gap: 16px; flex-wrap: wrap;
}
/* PWA 离线模式标识（task-pwa-cache-deep） */
.page-actions { display: flex; align-items: center; gap: 8px; flex-shrink: 0; }
.offline-banner { margin-bottom: 16px; }
.page-title {
  margin: 0; font-size: 28px; font-weight: 700; letter-spacing: -0.02em; color: var(--ink);
}
.page-sub { margin: 6px 0 0; font-size: 14px; color: var(--muted); }

/* ── 空状态 ── */
.empty { text-align: center; padding: 80px 0 60px; }
.empty-illustration { margin-bottom: 20px; }
.empty-title { font-size: 22px; font-weight: 600; margin: 0 0 8px; color: var(--ink); }
.empty-sub { font-size: 14px; color: var(--muted); line-height: 1.7; margin: 0 0 24px; }

/* ── 卡片网格 ── */
.grid-wrap { min-height: 200px; }
.trip-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: 20px;
}
.trip-card {
  position: relative;
  background: var(--surface);
  border-radius: var(--radius-xl);
  box-shadow: var(--shadow-card);
  overflow: hidden;
  cursor: pointer;
  transition: transform .25s ease, box-shadow .25s ease;
  border: 1px solid var(--line);
}
.trip-card:hover {
  transform: translateY(-4px);
  box-shadow: var(--shadow-float);
}

.card-cover {
  position: relative;
  height: 132px;
  display: flex; align-items: center; justify-content: center;
  gap: 10px;
  padding: 0 12px;
}
.card-cover::after {
  content: '';
  position: absolute;
  inset: 0;
  background: linear-gradient(180deg, rgba(0, 0, 0, 0.02) 0%, rgba(0, 0, 0, 0.08) 100%);
  pointer-events: none;
}
/* 超大首字水印：半透明白、沉底靠右，纯装饰（aria-hidden 不进读屏） */
.cover-watermark {
  position: absolute;
  right: 2px;
  bottom: -12px;
  z-index: 1;
  font-size: 132px;
  font-weight: 800;
  line-height: 1;
  letter-spacing: -0.02em;
  color: rgba(255, 255, 255, 0.14);
  user-select: none;
  pointer-events: none;
}
.cover-city {
  position: relative;
  z-index: 2;
  font-size: 30px; font-weight: 700; color: rgba(255, 255, 255, 0.96);
  letter-spacing: 0.04em;
  text-shadow: 0 2px 12px rgba(0, 0, 0, 0.2);
  /* 给右上角状态徽章留位；超长地名省略，避免溢出卡片 */
  max-width: calc(100% - 40px);
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.cover-city.is-long { font-size: 23px; letter-spacing: 0.02em; }
.status-badge {
  position: absolute; top: 12px; right: 12px;
  font-size: 11px; font-weight: 600;
  padding: 4px 10px; border-radius: var(--radius-full);
  background: rgba(255, 255, 255, 0.88);
  backdrop-filter: saturate(150%) blur(6px);
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.08);
}
.status-badge.success { color: var(--success); }
.status-badge.warning { color: var(--warning); }
.status-badge.info { color: var(--muted); }

/* 需复核徽标（escalation-review）：左上角，与右上角状态徽标错开 */
.escalate-badge {
  position: absolute; top: 12px; left: 12px; z-index: 2;
  display: inline-flex; align-items: center; gap: 3px;
  font-size: 11px; font-weight: 600;
  padding: 4px 10px; border-radius: var(--radius-full);
  color: #b45309;
  background: rgba(255, 251, 235, 0.94);
  backdrop-filter: saturate(150%) blur(6px);
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.08);
}
.escalate-badge .el-icon { font-size: 11px; }

.card-body { padding: 16px 18px 14px; }
.card-title {
  margin: 0 0 10px; font-size: 17px; font-weight: 600; color: var(--ink);
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.card-meta {
  display: flex; flex-wrap: wrap; gap: 8px 14px;
  font-size: 12.5px; color: var(--muted); margin-bottom: 12px;
}
.meta-item { display: inline-flex; align-items: center; gap: 4px; }
.meta-item .el-icon { font-size: 13px; color: var(--faint); }

.card-bottom {
  display: flex; align-items: center; justify-content: space-between;
  border-top: 1px solid var(--line); padding-top: 10px;
}
.budget { font-size: 15px; font-weight: 600; color: var(--brand); }
.budget.muted { color: var(--faint); font-weight: 400; font-size: 13px; }
.card-actions { display: flex; gap: 2px; }

.pager { display: flex; justify-content: center; margin-top: 28px; }

@media (max-width: 720px) {
  .trip-grid { grid-template-columns: 1fr; }
}
</style>