<script setup>
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { WarningFilled } from '@element-plus/icons-vue'
import {
  escalationIssueLines,
  escalationIssueText,
  escalationReasonLabel,
  escalationReasonOf,
} from '@/utils/escalationView'

/**
 * 人工复核提示条（escalation-review）。
 *
 * 挂载约定（与 TripDetailQaCard / TripDetailRatingCard 一致）：由父组件放在
 * `exportEl` 之外，自带 `@media print` 隐藏 —— 提示类内容不进 PDF / 截图。
 *
 * 数据来源：`trip.escalated`（是否复核）+ `plan.quality`（score/passed/finalized/issues/summary）。
 * 详情页没有 per-trip 的 reason 字段，故 reason 由 `escalationReasonOf` 按后端
 * `escalation_summary` 同优先级派生（finalized > passed===false > degraded），零新请求。
 *
 * 诚实口径：不阻塞任何操作（不弹窗、不拦截修订）；issues 为空则不渲染列表区；
 * basis 标 rule_based（派生自规则，不是 LLM 直出）。
 */
const props = defineProps({
  escalated: { type: Boolean, default: false },
  quality: { type: Object, default: null },
})

const { t } = useI18n()

const visible = computed(() => props.escalated === true)
const reason = computed(() => escalationReasonOf(props.quality))
const reasonLabel = computed(() => escalationReasonLabel(reason.value, t))
const summary = computed(() => props.quality?.summary || '')
const issues = computed(() =>
  escalationIssueLines(props.quality, 5)
    .map(escalationIssueText)
    .filter(Boolean),
)
const score = computed(() => {
  const s = props.quality?.score
  return typeof s === 'number' ? s : null
})
</script>

<template>
  <div v-if="visible" class="escalation-notice" role="note">
    <div class="en-head">
      <span class="en-title">
        <el-icon class="en-icon"><WarningFilled /></el-icon>{{ t('escalation.badge') }}
      </span>
      <span v-if="reasonLabel" class="en-reason">{{ reasonLabel }}</span>
      <span v-if="score != null" class="en-score" :class="{ pass: score >= 80 }">
        {{ t('escalation.scoreLabel') }} {{ score }}/100
      </span>
    </div>

    <p v-if="summary" class="en-summary">{{ summary }}</p>

    <div v-if="issues.length" class="en-issues">
      <span class="en-issues-title">{{ t('escalation.issuesTitle', { n: issues.length }) }}</span>
      <ul class="en-list">
        <li v-for="(line, i) in issues" :key="i">{{ line }}</li>
      </ul>
    </div>

    <p class="en-foot">
      <span class="en-basis">{{ t('escalation.basisLabel') }}: {{ t('escalation.basis.rule_based') }}</span>
      <span class="en-sep">·</span>
      <span>{{ t('escalation.readonlyNote') }}</span>
    </p>
  </div>
</template>

<style scoped>
.escalation-notice {
  margin: 16px 0;
  padding: 12px 16px;
  border: 1px solid #fcd9a5;
  border-left: 3px solid var(--warning);
  border-radius: var(--radius-md);
  background: #fffbf3;
}
.en-head {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.en-title {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 14px;
  font-weight: 600;
  color: #b45309;
}
.en-icon { color: var(--warning); }
.en-reason {
  font-size: 12px;
  color: #b45309;
  background: rgba(217, 119, 6, 0.12);
  padding: 2px 8px;
  border-radius: var(--radius-full);
}
.en-score {
  font-size: 12px;
  font-weight: 700;
  color: var(--warning);
}
.en-score.pass { color: var(--success); }
.en-summary {
  margin: 8px 0 0;
  font-size: 13px;
  color: var(--ink-2);
  line-height: 1.6;
}
.en-issues { margin-top: 8px; }
.en-issues-title {
  font-size: 12px;
  font-weight: 600;
  color: var(--muted);
}
.en-list {
  margin: 4px 0 0;
  padding-left: 18px;
  font-size: 12.5px;
  color: var(--ink-2);
  line-height: 1.7;
}
.en-foot {
  margin: 10px 0 0;
  font-size: 11.5px;
  color: var(--faint);
  line-height: 1.6;
}
.en-basis { font-family: monospace; }
.en-sep { margin: 0 6px; opacity: 0.6; }

/* 双保险：提示条不进 PDF / 打印产物 */
@media print {
  .escalation-notice { display: none !important; }
}
</style>
