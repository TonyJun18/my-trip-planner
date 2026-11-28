<script setup>
// 按行程的模块开关面板（trip-feature-toggle §4.2）
//
// 口径（design D3 / spec「前端按开关隐藏模块」）：
// - 四个开关 expenses / bookings / collab / story，缺省全开；后端老行程 `settings IS NULL`
//   与「全开」同义，这里只做展示与提交，不做任何回填；
// - 关闭**只影响展示与新签令牌**：不删数据、不吊销既有链接 —— 面板必须把这两点写在明面上，
//   否则用户会以为「关掉 = 删掉」而不敢用；
// - `collab` 关闭时额外提示「已发出的链接仍可访问，如需收回请到分享设置撤销」（design D2）；
// - 与全站 `tripSettings` 无关的 kill switch（`utils/flags.js` / `tripDetail.*`）不在此处，
//   两者语义不同（行级偏好 vs 运维全站回滚），别合并。
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import { Setting } from '@element-plus/icons-vue'
import { getTripSettings, updateTripSettings } from '@/api/modules/tripSettings'
import { SETTING_KEYS, effectiveSettings, settingsChangedMessage, canIssueShare } from '@/utils/tripSettings'

const props = defineProps({
  tripId: { type: String, required: true },
})

// update:settings = 归一化后的完整四键（owner 详情页据此过滤工具箱面板 / 拦截分享）
const emit = defineEmits(['update:settings'])

const { t } = useI18n()
const loading = ref(false)
const savingKey = ref('')
const failed = ref(false)
const settings = ref(effectiveSettings(null))

const collabOn = computed(() => canIssueShare(settings.value))
const canRetry = computed(() => failed.value && !loading.value)

function sync(next) {
  settings.value = effectiveSettings(next)
  emit('update:settings', settings.value)
}

async function load() {
  if (!props.tripId) return
  loading.value = true
  failed.value = false
  try {
    sync(await getTripSettings(props.tripId))
  } catch {
    // 拦截器已 toast；面板降级为「按默认全开显示」并给重试入口，不阻塞详情页
    failed.value = true
    sync(null)
  } finally {
    loading.value = false
  }
}

async function onToggle(key, value) {
  if (savingKey.value) return
  const before = { ...settings.value }
  // 乐观更新：开关手感要即时；失败再回滚（回滚值来自后端真实响应或重新拉取）
  settings.value = { ...settings.value, [key]: value }
  savingKey.value = key
  try {
    const next = await updateTripSettings(props.tripId, { [key]: value })
    sync(next)
    const msg = settingsChangedMessage(before, settings.value, t)
    if (msg) ElMessage.success(msg)
  } catch {
    // 保留原值：重新拉一次比相信本地更可靠（同行程可能在别的设备上被改过）
    await load()
  } finally {
    savingKey.value = ''
  }
}

onMounted(load)
</script>

<template>
  <el-card class="trip-settings-card" shadow="never">
    <template #header>
      <div class="ts-head">
        <span class="ts-title">
          <el-icon><Setting /></el-icon>
          {{ t('tripSettings.title') }}
        </span>
        <el-button v-if="canRetry" link type="primary" size="small" @click="load">
          {{ t('tripSettings.retry') }}
        </el-button>
      </div>
    </template>

    <p class="ts-hint">{{ t('tripSettings.hint') }}</p>

    <div v-loading="loading" class="ts-rows">
      <div v-for="key in SETTING_KEYS" :key="key" class="ts-row">
        <div class="ts-row-main">
          <span class="ts-row-label">{{ t(`tripSettings.module.${key}`) }}</span>
          <span class="ts-row-desc">{{ t(`tripSettings.desc.${key}`) }}</span>
        </div>
        <el-switch
          :model-value="settings[key]"
          :loading="savingKey === key"
          :disabled="!!savingKey && savingKey !== key"
          @update:model-value="(v) => onToggle(key, v)"
        />
      </div>
    </div>

    <!-- 关闭协作：既有链接不受影响（只拦新签发），必须说清楚否则用户不敢关 -->
    <el-alert
      v-if="!collabOn"
      class="ts-alert"
      type="warning"
      :closable="false"
      show-icon
    >
      <template #title>{{ t('tripSettings.collabDisabled') }}</template>
    </el-alert>

    <!-- 数据保留说明：关闭 = 只是不展示，不是删除 -->
    <p class="ts-note">
      <strong>{{ t('tripSettings.dataKept') }}</strong>
      {{ t('tripSettings.dataKeptDetail') }}
    </p>
  </el-card>
</template>

<style scoped>
.trip-settings-card { margin-top: 16px; }
.ts-head { display: flex; align-items: center; justify-content: space-between; }
.ts-title { display: inline-flex; align-items: center; gap: 6px; font-weight: 600; }
.ts-hint { margin: 0 0 12px; color: var(--el-text-color-secondary); font-size: 13px; }
.ts-rows { display: flex; flex-direction: column; gap: 4px; }
.ts-row {
  display: flex; align-items: center; justify-content: space-between;
  gap: 12px; padding: 8px 0; border-bottom: 1px solid var(--el-border-color-lighter);
}
.ts-row:last-child { border-bottom: none; }
.ts-row-main { display: flex; flex-direction: column; gap: 2px; min-width: 0; }
.ts-row-label { font-size: 14px; }
.ts-row-desc { font-size: 12px; color: var(--el-text-color-secondary); }
.ts-alert { margin-top: 12px; }
.ts-note {
  margin: 12px 0 0; padding: 10px 12px; border-radius: 8px;
  background: var(--el-fill-color-lighter); font-size: 12px; line-height: 1.6;
  color: var(--el-text-color-regular);
}
@media print { .trip-settings-card { display: none; } }
</style>
