/**
 * 一句话描述预填（nl-description-search §3）——纯函数，零 IO。
 *
 * 后端契约（backend/app/schemas/plan_parse.py + services/nl_plan_parse.py）：
 *   POST /planner/parse-description  →  { fields, recognized, missing, warnings, basis }
 *   `recognized` / `missing` 都是**字段名 list[str]**，值只在 `fields` 里；
 *   `basis` 恒 "rule_based"；日期不解析 → missing 恒含 start_date / end_date。
 *
 * 前端职责（openspec .../specs/nl-plan-parse/spec.md「前端确认后预填」）：
 * 只把识别到的字段写进表单项，渲染「还需你选：…」；不自动提交、不改校验、不动埋点。
 * 预填 ≠ 替你决定：用户手改过的字段不被预填覆盖（mergePrefill 比对 baseline）。
 */

// 与后端 _PREFILL_FIELDS 顺序一致：recognized / missing / chips 的渲染顺序来源。
export const PREFILL_FIELDS = [
  'destination', 'days', 'travelers', 'budget', 'pace', 'interests', 'trip_type',
]

// 缺字段提示支持的 key（含日期两项：日期不由 NLP 解析，恒在 missing 里）。
const HINT_KEYS = new Set([...PREFILL_FIELDS, 'start_date', 'end_date'])

// recognized chip 的词表 key（动态拼接，需与 locales 双侧对齐）。
const CHIP_LABEL_KEYS = {
  pace: (v) => `nlParse.pace.${v}`,
  tripTypeLabel: (v) => `nlParse.tripType.${v}`,
  interest: (v) => `nlParse.interest.${v}`,
}

function isMeaningful(value) {
  if (value === undefined || value === null) return false
  if (typeof value === 'string') return value.trim() !== ''
  if (typeof value === 'number') return Number.isFinite(value)
  if (Array.isArray(value)) return value.length > 0
  return true
}

function sameValue(a, b) {
  // 数组/对象按值比较：偏好、兴趣是数组，引用比较会把「内容没变」误判成用户改动。
  if (Array.isArray(a) || Array.isArray(b)) {
    return JSON.stringify(a ?? null) === JSON.stringify(b ?? null)
  }
  return a === b
}

/**
 * `fields` → 表单补丁：只保留白名单内的已识别字段，按固定顺序。
 * 不写 undefined / null / 空串 / 空数组；非白名单 key（如 start_date）不透传。
 */
export function prefillPatch(fields) {
  const source = fields && typeof fields === 'object' ? fields : {}
  const patch = {}
  for (const key of PREFILL_FIELDS) {
    const value = source[key]
    if (!isMeaningful(value)) continue
    patch[key] = Array.isArray(value) ? [...value] : value
  }
  return patch
}

/**
 * 把补丁安全地并入表单：与 `baseline`（打开表单时的初始快照）不同的字段视为
 * 「用户已手改」，一律跳过 —— 预填不得覆盖用户输入。
 *
 * @returns {{patch: object, skipped: string[]}} patch 为实际可写入的字段，skipped 为被保护字段名。
 */
export function mergePrefill(form, fields, baseline) {
  const patch = {}
  const skipped = []
  if (!form || typeof form !== 'object') return { patch, skipped }
  const base = baseline && typeof baseline === 'object' ? baseline : {}
  for (const [key, value] of Object.entries(prefillPatch(fields))) {
    if (!sameValue(form[key], base[key])) {
      skipped.push(key)
      continue
    }
    patch[key] = value
  }
  return { patch, skipped }
}

/** `missing` 字段名 → 「还需你选：…」提示文案数组（未知 key 静默跳过、去重、保持顺序）。 */
export function missingHints(missing, t) {
  if (!Array.isArray(missing) || typeof t !== 'function') return []
  const out = []
  const seen = new Set()
  for (const key of missing) {
    if (typeof key !== 'string' || !HINT_KEYS.has(key) || seen.has(key)) continue
    seen.add(key)
    out.push(t(`nlParse.missing.${key}`))
  }
  return out
}

/** `recognized` + `fields` → 已识别字段 chips（顺序跟随 recognized；空值/未知 key 跳过）。 */
export function recognizedChips(recognized, fields, t) {
  if (!Array.isArray(recognized) || typeof t !== 'function') return []
  const source = fields && typeof fields === 'object' ? fields : {}
  const chips = []
  for (const key of recognized) {
    const value = source[key]
    if (!isMeaningful(value)) continue
    switch (key) {
      case 'destination':
        chips.push(String(value))
        break
      case 'days':
        chips.push(t('nlParse.chip.days', { n: value }))
        break
      case 'travelers':
        chips.push(t('nlParse.chip.travelers', { n: value }))
        break
      case 'budget':
        chips.push(t('nlParse.chip.budget', { amount: value }))
        break
      case 'pace':
        chips.push(t(CHIP_LABEL_KEYS.pace(value)))
        break
      case 'trip_type':
        chips.push(t(CHIP_LABEL_KEYS.tripTypeLabel(value)))
        break
      case 'interests':
        for (const item of value) chips.push(t(CHIP_LABEL_KEYS.interest(item)))
        break
      default:
        break // 未知 key：不渲染原始字段名
    }
  }
  return chips
}
