/**
 * 弹性日期窗口展示（flexible-date §3）——纯函数，零 IO。
 *
 * 后端契约（backend/app/api/v1/planner.py 的 DateWindowOut）：
 *   GET /planner/date-windows → { items, total }
 *   items[] = { start, end, label, reason, season, basis, confidence }
 *   start/end 是 ISO 日期（pydantic date 序列化，只到天）——**没有展示语义**；
 *   season 只有 spring/summer/autumn/winter 四档；confidence 只有 high/low 两档；
 *   basis 恒 "rule_based"。
 *
 * 已知实测坑（上一张卡）：跨年窗口「2026-12-19 – 2027-01-03」若只渲染月日，
 * 会读成「12月19日 – 1月3日」（反向的 5 天），展示必须跨年补年份。
 * month_hint 落在过去时后端返回**空列表** → 弹层显示降级文案，日期仍可手填。
 */

export const SEASONS = ['spring', 'summer', 'autumn', 'winter']

// 只做拆解与补零剥离，不做本地化（文案统一走 i18n）。
function parseIsoDate(value) {
  if (typeof value !== 'string') return null
  const m = value.trim().match(/^(\d{4})-(\d{2})-(\d{2})(?:[T ].*)?$/)
  if (!m) return null
  const year = Number(m[1])
  const month = Number(m[2])
  const day = Number(m[3])
  if (month < 1 || month > 12 || day < 1 || day > 31) return null
  return { year, month, day }
}

/** 季节 → i18n 文案；未知季节回退原文，空值返回空串（不假设后端有更多档位）。 */
export function seasonLabel(season, t) {
  if (season === undefined || season === null || season === '') return ''
  if (typeof t === 'function' && SEASONS.includes(season)) return t(`dateWindow.season.${season}`)
  return String(season)
}

/** confidence → i18n 文案；只认 high / low，其它返回空串（不杜撰中等档）。 */
export function confidenceLabel(confidence, t) {
  if (typeof t !== 'function') return ''
  if (confidence === 'high' || confidence === 'low') return t(`dateWindow.confidence.${confidence}`)
  return ''
}

/**
 * 窗口起止文案：同年 → 「M月D日 – M月D日」；跨年 → 两侧补年份。
 * 缺字段 / 非法日期返回空串（宁可不渲染，也不渲染半个日期）。
 */
export function windowRangeText(win, t) {
  if (!win || typeof win !== 'object' || typeof t !== 'function') return ''
  const start = parseIsoDate(win.start)
  const end = parseIsoDate(win.end)
  if (!start || !end) return ''
  if (start.year === end.year) {
    return t('dateWindow.range.sameYear', {
      sm: start.month, sd: start.day, em: end.month, ed: end.day,
    })
  }
  return t('dateWindow.range.crossYear', {
    sy: start.year, sm: start.month, sd: start.day,
    ey: end.year, em: end.month, ed: end.day,
  })
}

/** 默认选中项：第一项；空列表 / 非数组返回 null（后端空列表是合法降级，不抛错）。 */
export function pickWindowDefaults(items) {
  if (!Array.isArray(items) || !items.length) return null
  return items[0]
}

/** 窗口 → 表单补丁：只映射 start_date / end_date（日期必填契约与校验不动）。 */
export function windowPatch(item) {
  if (!item || typeof item !== 'object') return null
  const start = parseIsoDate(item.start)
  const end = parseIsoDate(item.end)
  if (!start || !end) return null
  return {
    start_date: item.start.trim().slice(0, 10),
    end_date: item.end.trim().slice(0, 10),
  }
}
