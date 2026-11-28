/**
 * 按行程的模块开关（trip-feature-toggle §4）——纯函数，零 IO、零 Vue 依赖。
 *
 * ⚠️ 与 `utils/flags.js`（全站 `tripDetail.*` env kill switch）**不是一回事**（design D5）：
 * 这里是**行级**用户偏好，落库在 `trips.settings`，owner 按行程逐个开关
 * `expenses | bookings | collab | story`。两者不互相覆盖：kill switch 出事故时关的是
 * 「新版详情页 IA」，本文件的开关关的是「这条行程的某个模块」。
 *
 * 真实后端契约（2026-11-28 核对，卡片 t_776e9f68 已有记录）：
 * - `GET/PUT /api/v1/trips/{id}/settings`（**PUT**，不是 PATCH），response =
 *   四键 + `defaults_applied`（backend/app/schemas/trip_settings.py:37-45）；
 * - 缺失键 / `settings IS NULL` 一律 `true`（老行程零迁移回填）；
 * - `collab=false` 时签发端点 409 + `{"error":{"code":"collab_disabled"}}`
 *   （backend/app/core/exceptions.py:72-76、services/trip_settings_service.py:163-174）；
 * - `GET /trips/{id}`（TripOut，backend/app/schemas/trip.py:115-151）**不返回** settings
 *   （⚠️ 2026-11-28 share-settings-parity 起**已返回**：`settings` 为只读派生字段，
 *   四键缺省全开；`SharedTripOut` 继承即得 → 同伴页与所有者同口径）；
 * - owner 侧仍以 `GET /trips/{id}/settings`（含 `defaults_applied`）为准；同伴页没有独立
 *   settings 端点，直接用行程详情里的 `settings`（详见 `shareModuleVisible`）。
 */

/** 后端白名单四键，顺序即设置面板里开关的展示顺序。 */
export const SETTING_KEYS = ['expenses', 'bookings', 'collab', 'story']

/** 模块 → 后端拒绝错误码（目前只有 collab 有硬语义：关闭时拒绝签发新令牌）。 */
export const MODULE_MESSAGES = { collab: 'collab_disabled' }

/**
 * 模块 → 详情页工具箱面板 key（TripDetailToolbox 的 `keys` 白名单）。
 * `story` 覆盖两个面板：行后故事卡 + 旅行护照（同属「行后」模块）。
 * `collab` 在工具箱里没有面板（入口在页头分享按钮与工作台投票区），故为空。
 */
export const MODULE_PANEL_KEYS = {
  expenses: ['expense'],
  bookings: ['booking'],
  collab: [],
  story: ['story', 'passport'],
}

/**
 * 工具箱全部面板 key（= `TripDetailToolbox.vue` 模板里 `has('<key>')` 的并集）。
 * `keys` 传 null 时组件会渲染全部，因此「隐藏某个面板」必须给出显式白名单，
 * 这个常量就是那份「全部」。
 */
export const ALL_TOOLBOX_PANEL_KEYS = [
  'revise', 'planb', 'timegate', 'quality', 'qualityReport',
  'booking', 'journey', 'expense', 'passport', 'story',
  'packing', 'servicing', 'flights', 'hotel', 'events',
]

/** 归一化成完整四键布尔映射：缺键 / 非布尔 / 非对象一律 `true`（缺省全开）。 */
export function effectiveSettings(raw) {
  const src = raw && typeof raw === 'object' && !Array.isArray(raw) ? raw : {}
  const out = {}
  for (const key of SETTING_KEYS) {
    out[key] = typeof src[key] === 'boolean' ? src[key] : true
  }
  return out
}

/** 被隐藏的模块 key 数组（按 SETTING_KEYS 顺序）；全开 → 空数组。 */
export function hiddenModules(settings) {
  const eff = effectiveSettings(settings)
  return SETTING_KEYS.filter((key) => eff[key] === false)
}

/** 能否签发新的分享 / 受邀编辑令牌（`collab` 关闭时后端会 409）。 */
export function canIssueShare(settings) {
  return effectiveSettings(settings).collab === true
}

/**
 * 保存后的变更提示文案（i18n 化，不硬编码中文）。
 * 有关闭项优先报关闭；只开不放关时才报打开；无变化返回空串（不弹无意义提示）。
 */
export function settingsChangedMessage(before, after, t) {
  const prev = effectiveSettings(before)
  const next = effectiveSettings(after)
  const label = (key) => t(`tripSettings.module.${key}`)
  const closed = SETTING_KEYS.filter((key) => prev[key] && !next[key])
  const opened = SETTING_KEYS.filter((key) => !prev[key] && next[key])
  if (closed.length) {
    return t('tripSettings.changedOff', { list: closed.map(label).join(' / ') })
  }
  if (opened.length) {
    return t('tripSettings.changedOn', { list: opened.map(label).join(' / ') })
  }
  return ''
}

/** 关闭协作时的前端提示（后端 409 文案的 UI 侧同义句，含「已发链接仍可访问」）。 */
export function collabDisabledMessage(t) {
  return t('tripSettings.collabDisabled')
}

/** 需要从工具箱里摘掉的面板 key（去重后数组）。 */
export function hiddenToolboxKeys(settings) {
  const keys = new Set()
  for (const moduleKey of hiddenModules(settings)) {
    for (const panel of MODULE_PANEL_KEYS[moduleKey] || []) keys.add(panel)
  }
  return [...keys]
}

/**
 * 给 `TripDetailToolbox` 的 `keys` 白名单做模块过滤。
 * - `keys` 为数组（时机 tab 的收纳名单）→ 过滤掉隐藏面板；
 * - `keys` 为 null（渲染全部：全部工具 / 导出态 / kill switch 关闭）→
 *   无隐藏项时保持 null（零行为变化），有隐藏项时给出「全部 - 隐藏」的显式白名单。
 */
export function visibleToolboxKeys(keys, settings) {
  const hidden = hiddenToolboxKeys(settings)
  if (!hidden.length) return keys ?? null
  const base = keys ?? ALL_TOOLBOX_PANEL_KEYS
  return base.filter((key) => !hidden.includes(key))
}

// ── 同伴视角（share-settings-parity，2026-11-28）──────────────────
/**
 * 模块 → 分享页区块 key。
 *
 * 分享页没有工具箱，只有固定区块；这里是「某个模块关掉后该隐藏哪些区块」的唯一映射。
 * `bookings` / `story` 当前在分享页**没有对应区块**（预订徽标与行后故事面板只在 owner
 * 详情页出现）→ 空数组：不发明 UI，等面板接上来只需在此加 key。
 */
export const SHARE_PANEL_KEYS = {
  expenses: ['budget', 'cost'],
  collab: ['votes', 'comments'],
  bookings: [],
  story: [],
}

/**
 * 同伴视角下某模块是否可见。
 *
 * `settings` 缺失（旧响应 / 离线缓存 / 旧后端）或含脏值 → `true`（缺省全开）：
 * 老分享链接零行为变化，绝不因为「读不到设置」就误隐藏内容。
 * 未知模块键 → `true`（拼错不隐藏任何真实区块）。
 */
export function shareModuleVisible(settings, moduleKey) {
  if (!SETTING_KEYS.includes(moduleKey)) return true
  return effectiveSettings(settings)[moduleKey] !== false
}

/** 分享页需要隐藏的区块 key 去重数组（按模块顺序展开）；全开 → `[]`。 */
export function shareHiddenPanels(settings) {
  const panels = []
  for (const moduleKey of hiddenModules(settings)) {
    for (const panel of SHARE_PANEL_KEYS[moduleKey] || []) {
      if (!panels.includes(panel)) panels.push(panel)
    }
  }
  return panels
}

/** 分享页某个区块是否该渲染（真值语义，组件里直接 `v-if`）。 */
export function sharePanelVisible(settings, panelKey) {
  return !shareHiddenPanels(settings).includes(panelKey)
}
