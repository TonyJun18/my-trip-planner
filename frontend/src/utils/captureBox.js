/**
 * 灵感收集箱纯函数（inspiration-capture §4）——零 IO、零 Vue 依赖。
 *
 * 真实后端契约（2026-11-28 核对，见卡片 t_7531324d 的接口核对 comment）：
 * - `GET  /api/v1/capture/clips?tag&offset&limit` → `{items, total}`，
 *   条目形状 `CaptureClipOut`（backend/app/schemas/capture.py:38-51）：
 *   `id / kind / title / body / url / source_platform / tags / imported_count / created_at`；
 * - `POST /api/v1/capture/clips` → 首次 **201 + created=true**，幂等命中 **200 + created=false**
 *   （api/v1/capture_clips.py:41-64）——所以「已收集」提示必须看 `created`，不能只看 2xx；
 * - `POST /api/v1/capture/clips/parse`（body `{clip_ids}`，1..50）→
 *   `{candidates, needs_paste, skipped}`，**`needs_paste` 是列表**（`[{clip_id, url}]`），
 *   不是 bool（schemas/capture.py:85-90/102-107）；`skipped` 的 reason ∈ not_owner / not_found；
 * - body 上限 4000（schemas/capture.py:24）→ 列表里必须截断预览。
 */

/** 标签顺序 = 后端规则词表顺序（services/content_clip_service.py:53-63）。 */
export const TAG_ORDER = ['food', 'attraction', 'hotel', 'transport', 'nightlife', 'shopping']

/** 兜底标签：后端仅当没有任何规则命中时返回它（content_clip_service.py:65-69）。 */
export const UNCATEGORIZED = 'uncategorized'

/** 预览默认截断长度（后端 body 上限 4000，列表里不能全文铺开）。 */
export const PREVIEW_LENGTH = 60

/**
 * 按标签聚合收集条目：返回 `[{ tag, count, clips }]`。
 *
 * - 顺序：`TAG_ORDER` → 未知标签（按首次出现）→ `uncategorized`（恒在最后）；
 * - 多标签条目会出现在多个桶（这是「按标签筛选」需要的语义，不是重复 bug）；
 * - 无 tags / 空数组 / `tags` 非法 → `uncategorized` 桶；
 * - 空桶不返回；非数组入参返回 `[]`。
 */
export function groupClipsByTag(items) {
  if (!Array.isArray(items)) return []
  const buckets = new Map()
  const push = (tag, clip) => {
    if (!buckets.has(tag)) buckets.set(tag, [])
    buckets.get(tag).push(clip)
  }

  for (const clip of items) {
    if (!clip || typeof clip !== 'object') continue
    const raw = Array.isArray(clip.tags) ? clip.tags : []
    const tags = raw.filter((tag) => typeof tag === 'string' && tag)
    if (!tags.length) {
      push(UNCATEGORIZED, clip)
      continue
    }
    for (const tag of tags) push(tag, clip)
  }

  const known = TAG_ORDER.filter((tag) => buckets.has(tag))
  const unknown = [...buckets.keys()].filter(
    (tag) => !TAG_ORDER.includes(tag) && tag !== UNCATEGORIZED,
  )
  const ordered = [...known, ...unknown]
  if (buckets.has(UNCATEGORIZED)) ordered.push(UNCATEGORIZED)

  return ordered.map((tag) => ({
    tag,
    count: buckets.get(tag).length,
    clips: buckets.get(tag),
  }))
}

/** 从 URL 里取 host（去 `www.`）；无 scheme 的输入按第一段路径兜底。失败返回 ''。 */
function hostOf(url) {
  const raw = String(url || '').trim()
  if (!raw) return ''
  try {
    const host = new URL(raw).hostname
    if (host) return host.replace(/^www\./i, '').toLowerCase()
  } catch {
    /* 后端允许「无 scheme」的链接输入，走下面的兜底 */
  }
  const first = raw.split('/')[0]
  return first.replace(/^www\./i, '').toLowerCase()
}

/**
 * 条目预览：正文压空白后截断（加 `…`）→ 无正文回退 host（link 类）→ 再回退标题。
 * 入参非法一律返回空串（模板里直接渲染，不抛错）。
 */
export function clipPreview(clip, maxLen = PREVIEW_LENGTH) {
  if (!clip || typeof clip !== 'object') return ''
  const limit = Number.isFinite(maxLen) && maxLen > 0 ? Math.floor(maxLen) : PREVIEW_LENGTH

  const body = String(clip.body || '').replace(/\s+/g, ' ').trim()
  if (body) {
    return body.length > limit ? `${body.slice(0, limit)}…` : body
  }

  const host = hostOf(clip.url)
  if (host) return host

  return String(clip.title || '').trim()
}

/**
 * 「N 条链接需要贴正文」的 i18n 参数。
 * 入参是后端 `needs_paste` 列表（`[{clip_id, url}]`）；空 / 非数组 → `{n: 0}`。
 */
export function needsPasteHint(needsPaste) {
  if (!Array.isArray(needsPaste)) return { n: 0 }
  const n = needsPaste.filter(
    (item) => item && typeof item === 'object' && typeof item.clip_id === 'string' && item.clip_id,
  ).length
  return { n }
}

/**
 * 收集表单该提交哪种 kind（后端校验：link 必须有 url，text|note 必须有正文）。
 * 多行或 >300 字按长文（note）处理，与后端 `LINK_BODY_NOTE_THRESHOLD` 同口径；
 * 两者都空返回空串，界面据此禁用按钮。
 */
export function inferCaptureKind(input) {
  const payload = input && typeof input === 'object' ? input : {}
  const link = String(payload.url || '').trim()
  const text = String(payload.body || '').trim()
  if (!text) return link ? 'link' : ''
  const lines = text.split('\n').filter((line) => line.trim())
  if (lines.length > 1 || text.length > 300) return 'note'
  return 'text'
}

/** 标签 → i18n 键；空 / 未知标签回退 `uncategorized`（避免界面露出原始 key）。 */
export function tagLabelKey(tag) {
  const value = String(tag || '')
  if (value === UNCATEGORIZED || TAG_ORDER.includes(value)) return `capture.tag.${value}`
  return `capture.tag.${UNCATEGORIZED}`
}
