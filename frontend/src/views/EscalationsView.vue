<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { ArrowRight, WarningFilled } from '@element-plus/icons-vue'
import { listEscalations } from '@/api'
import {
  KNOWN_ESCALATION_REASONS,
  escalationIssueLines,
  escalationIssueText,
  escalationReasonLabel,
  filterEscalations,
  mapEscalationItem,
  escalationTimeText,
} from '@/utils/escalationView'

/**
 * 评审队列页（escalation-review，只读）。
 *
 * 数据：`GET /trips/escalations`（owner 隔离，后端 `trips_escalations.py`）。
 * 形状差异由 `mapEscalationItem` 吸收（后端把 reason/summary/issues/score 嵌在 `quality` 下）。
 *
 * 分页：后端支持 offset/limit（limit ≤ 200）。个人行程量级下按上限一次取回，
 * 再在客户端分页 —— 这样「按原因筛选」作用于**全部命中项**而不是当前一页
 * （若真超过 200 条，页面上会诚实提示只展示了多少）。
 *
 * 未登录：路由未声明 `meta.public`，由 router 守卫跳 /login?redirect=/escalations。
 * 口径：本页只读；不提供「标记已处理 / 指派」——没有真人值守时那会制造
 * 「有人在处理」的假象。
 */
const MAX_FETCH = 200
const PAGE_SIZE = 10

const router = useRouter()
const { t } = useI18n()

const loading = ref(false)
const loadFailed = ref(false)
const rows = ref([])
const total = ref(0)
const page = ref(1)
const reasonFilter = ref('')

const reasonOptions = computed(() =>
  KNOWN_ESCALATION_REASONS.map((key) => ({ key, label: escalationReasonLabel(key, t) })),
)
const filtered = computed(() => filterEscalations(rows.value, { reason: reasonFilter.value }))
const paged = computed(() => filtered.value.slice((page.value - 1) * PAGE_SIZE, page.value * PAGE_SIZE))
const truncated = computed(() => total.value > rows.value.length)

function reasonTagLabel(row) {
  return escalationReasonLabel(row.reason, t)
}
function issueLines(row) {
  return escalationIssueLines(row, 5)
    .map(escalationIssueText)
    .filter(Boolean)
}
function dateRange(row) {
  if (!row.start_date && !row.end_date) return ''
  return `${row.start_date || '?'} → ${row.end_date || '?'}`
}
function openTrip(row) {
  if (row.trip_id) router.push(`/trips/${row.trip_id}`)
}
function onPageChange(p) {
  page.value = p
}
function onFilterChange() {
  page.value = 1
}

async function load() {
  loading.value = true
  loadFailed.value = false
  try {
    const data = await listEscalations({ offset: 0, limit: MAX_FETCH })
    rows.value = (data?.items || []).map(mapEscalationItem)
    total.value = Number(data?.total) || rows.value.length
  } catch {
    // 加载失败 ≠ 没有待复核行程：显式区分，避免把失败伪装成空态（诚实口径）。
    // api 拦截器已提示（401 会清会话并跳登录）。
    rows.value = []
    total.value = 0
    loadFailed.value = true
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div>
    <div class="page-head">
      <div>
        <h2 class="page-title">{{ t('escalation.queueTitle') }}</h2>
        <p class="page-sub">{{ t('escalation.queueSub') }}</p>
      </div>
      <div class="page-actions">
        <el-select
          :model-value="reasonFilter"
          class="reason-select"
          size="default"
          :placeholder="t('escalation.filterLabel')"
          @update:model-value="(v) => { reasonFilter = v; onFilterChange() }"
        >
          <el-option :label="t('escalation.filterAll')" value="" />
          <el-option v-for="opt in reasonOptions" :key="opt.key" :label="opt.label" :value="opt.key" />
        </el-select>
      </div>
    </div>

    <el-alert class="readonly-note" type="info" :closable="false" show-icon>
      <template #title>{{ t('escalation.readonlyNote') }}</template>
    </el-alert>

    <!-- 加载失败：显式区分于「没有待复核行程」 -->
    <div v-if="!loading && loadFailed" class="empty">
      <p class="empty-title">{{ t('escalation.loadFail') }}</p>
      <el-button size="small" style="margin-top: 8px" @click="load">{{ t('escalation.retry') }}</el-button>
    </div>

    <!-- 空态：没有命中项（不等于「全部通过」） -->
    <div v-else-if="!loading && !rows.length" class="empty">
      <p class="empty-title">{{ t('escalation.emptyTitle') }}</p>
      <p class="empty-sub">{{ t('escalation.emptySub') }}</p>
    </div>

    <!-- 有数据但当前筛选无命中 -->
    <div v-else-if="!loading && rows.length && !filtered.length" class="empty">
      <p class="empty-title">{{ t('escalation.filterEmpty') }}</p>
    </div>

    <div v-loading="loading" class="queue-wrap">
      <p v-if="truncated" class="truncated-note">
        {{ t('escalation.truncatedNote', { shown: rows.length, total }) }}
      </p>

      <article v-for="row in paged" :key="row.trip_id" class="queue-card">
        <div class="qc-head">
          <span class="qc-title">{{ row.title || t('escalation.unnamed') }}</span>
          <span v-if="reasonTagLabel(row)" class="qc-reason">
            <el-icon><WarningFilled /></el-icon>{{ reasonTagLabel(row) }}
          </span>
          <span v-if="row.score != null" class="qc-score" :class="{ pass: row.score >= 80 }">
            {{ t('escalation.scoreLabel') }} {{ row.score }}/100
          </span>
        </div>

        <div class="qc-meta">
          <span v-if="row.destination">{{ row.destination }}</span>
          <span v-if="dateRange(row)" class="qc-dates">{{ dateRange(row) }}</span>
          <span v-if="row.escalated_at" class="qc-at">
            {{ t('escalation.triggeredAt', { time: escalationTimeText(row.escalated_at) }) }}
          </span>
        </div>

        <p v-if="row.summary" class="qc-summary">{{ row.summary }}</p>

        <div v-if="issueLines(row).length" class="qc-issues">
          <span class="qc-issues-title">{{ t('escalation.issuesTitle', { n: issueLines(row).length }) }}</span>
          <ul class="qc-list">
            <li v-for="(line, i) in issueLines(row)" :key="i">{{ line }}</li>
          </ul>
        </div>

        <div class="qc-foot">
          <el-button link type="primary" @click="openTrip(row)">
            {{ t('escalation.openTrip') }}<el-icon style="margin-left: 2px"><ArrowRight /></el-icon>
          </el-button>
        </div>
      </article>

      <div v-if="filtered.length > PAGE_SIZE" class="pager">
        <el-pagination
          layout="prev, pager, next"
          :total="filtered.length"
          :page-size="PAGE_SIZE"
          :current-page="page"
          background
          @current-change="onPageChange"
        />
      </div>
    </div>
  </div>
</template>

<style scoped>
.page-head {
  display: flex; align-items: flex-end; justify-content: space-between;
  margin-bottom: 16px; gap: 16px; flex-wrap: wrap;
}
.page-title {
  margin: 0; font-size: 28px; font-weight: 700; letter-spacing: -0.02em; color: var(--ink);
}
.page-sub { margin: 6px 0 0; font-size: 14px; color: var(--muted); max-width: 640px; }
.page-actions { display: flex; align-items: center; gap: 8px; flex-shrink: 0; }
.reason-select { width: 180px; }
.readonly-note { margin-bottom: 16px; }

.empty { text-align: center; padding: 64px 0 48px; }
.empty-title { font-size: 20px; font-weight: 600; margin: 0 0 8px; color: var(--ink); }
.empty-sub { font-size: 13.5px; color: var(--muted); line-height: 1.7; margin: 0; }

.queue-wrap { min-height: 160px; display: flex; flex-direction: column; gap: 14px; }
.truncated-note { margin: 0; font-size: 12px; color: var(--muted); }

.queue-card {
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: var(--radius-lg);
  padding: 14px 18px;
  box-shadow: var(--shadow-card);
}
.qc-head { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.qc-title { font-size: 16px; font-weight: 600; color: var(--ink); }
.qc-reason {
  display: inline-flex; align-items: center; gap: 3px;
  font-size: 11.5px; font-weight: 600; color: #b45309;
  background: rgba(217, 119, 6, 0.12);
  padding: 2px 8px; border-radius: var(--radius-full);
}
.qc-reason .el-icon { font-size: 11px; }
.qc-score { font-size: 12px; font-weight: 700; color: var(--warning); }
.qc-score.pass { color: var(--success); }

.qc-meta {
  display: flex; flex-wrap: wrap; gap: 4px 12px;
  margin-top: 6px; font-size: 12.5px; color: var(--muted);
}
.qc-summary { margin: 8px 0 0; font-size: 13px; color: var(--ink-2); line-height: 1.6; }
.qc-issues { margin-top: 8px; }
.qc-issues-title { font-size: 12px; font-weight: 600; color: var(--muted); }
.qc-list {
  margin: 4px 0 0; padding-left: 18px;
  font-size: 12.5px; color: var(--ink-2); line-height: 1.7;
}
.qc-foot { margin-top: 10px; display: flex; justify-content: flex-end; }

.pager { display: flex; justify-content: center; margin-top: 12px; }
</style>
