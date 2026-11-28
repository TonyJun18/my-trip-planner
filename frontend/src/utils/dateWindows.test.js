/**
 * dateWindows 纯函数测试（flexible-date §3.1，2026-11-28）
 *
 * 口径（openspec/changes/2026-11-27-flexible-date/specs/flexible-date/spec.md）：
 * - 后端 `start` / `end` 是 ISO 日期（无展示语义）；跨年时展示文案必须补年份
 *   ——「12月19日 – 1月3日」在跨年场景是错的（上一张卡实测踩到）；
 * - `season` 后端只有 spring/summer/autumn/winter 四档、`confidence` 只有 high/low 两档，
 *   未知值一律回退原文/空串，不假设更多档位；
 * - 空列表（month_hint 落在过去 → 后端返回 []）不能让弹层炸掉。
 *
 * 先例：utils/escalationView.test.js（纯函数 + t 桩）。
 */
import { describe, it, expect } from 'vitest'
import {
  SEASONS,
  seasonLabel,
  confidenceLabel,
  windowRangeText,
  pickWindowDefaults,
  windowPatch,
} from './dateWindows.js'

const t = (key, params) => (
  params
    ? `${key}(${Object.entries(params).map(([k, v]) => `${k}=${v}`).join(',')})`
    : key
)

describe('SEASONS', () => {
  it('恰好四季（后端只有这四档，不假设更多）', () => {
    expect(SEASONS).toEqual(['spring', 'summer', 'autumn', 'winter'])
  })
})

describe('windowRangeText', () => {
  it('同年 → 只给月日，补零被去掉', () => {
    expect(windowRangeText({ start: '2027-02-06', end: '2027-02-08' }, t))
      .toBe('dateWindow.range.sameYear(sm=2,sd=6,em=2,ed=8)')
  })

  it('跨年 → 两侧都补年份（不能出现「12月19日 – 1月3日」）', () => {
    expect(windowRangeText({ start: '2026-12-19', end: '2027-01-03' }, t))
      .toBe('dateWindow.range.crossYear(sy=2026,sm=12,sd=19,ey=2027,em=1,ed=3)')
  })

  it('起始年 ≠ 结束年时即使同月也走跨年分支', () => {
    const out = windowRangeText({ start: '2026-03-01', end: '2027-03-01' }, t)
    expect(out).toContain('crossYear')
    expect(out).toContain('sy=2026')
    expect(out).toContain('ey=2027')
  })

  it('缺字段 / 非 ISO / 非法日期返回空串（不抛错、不渲染半个日期）', () => {
    expect(windowRangeText(null, t)).toBe('')
    expect(windowRangeText({}, t)).toBe('')
    expect(windowRangeText({ start: '2027-02-06' }, t)).toBe('')
    expect(windowRangeText({ start: 'not-a-date', end: '2027-02-08' }, t)).toBe('')
    expect(windowRangeText({ start: '2027-13-40', end: '2027-02-08' }, t)).toBe('')
  })

  it('兼容带时间的 ISO 串（pydantic date 序列化只到天，防御一下）', () => {
    expect(windowRangeText({ start: '2027-02-06T00:00:00', end: '2027-02-08' }, t))
      .toBe('dateWindow.range.sameYear(sm=2,sd=6,em=2,ed=8)')
  })
})

describe('seasonLabel', () => {
  it('四季分别映射到 i18n 文案', () => {
    expect(seasonLabel('spring', t)).toBe('dateWindow.season.spring')
    expect(seasonLabel('summer', t)).toBe('dateWindow.season.summer')
    expect(seasonLabel('autumn', t)).toBe('dateWindow.season.autumn')
    expect(seasonLabel('winter', t)).toBe('dateWindow.season.winter')
  })

  it('未知季节回退原文（不返回空串、不猜语义）', () => {
    expect(seasonLabel('monsoon', t)).toBe('monsoon')
  })

  it('空值返回空串', () => {
    expect(seasonLabel(null, t)).toBe('')
    expect(seasonLabel(undefined, t)).toBe('')
    expect(seasonLabel('', t)).toBe('')
  })
})

describe('confidenceLabel', () => {
  it('只有 high / low 两档（后端真实口径）', () => {
    expect(confidenceLabel('high', t)).toBe('dateWindow.confidence.high')
    expect(confidenceLabel('low', t)).toBe('dateWindow.confidence.low')
  })

  it('未知档位返回空串（不杜撰中等档）', () => {
    expect(confidenceLabel('medium', t)).toBe('')
    expect(confidenceLabel(null, t)).toBe('')
  })
})

describe('pickWindowDefaults', () => {
  const items = [
    { start: '2027-02-06', end: '2027-02-08', season: 'winter' },
    { start: '2027-02-13', end: '2027-02-15', season: 'winter' },
  ]

  it('返回第一项', () => {
    expect(pickWindowDefaults(items)).toBe(items[0])
  })

  it('空列表 / 非数组返回 null（不抛错）', () => {
    expect(pickWindowDefaults([])).toBe(null)
    expect(pickWindowDefaults(null)).toBe(null)
    expect(pickWindowDefaults(undefined)).toBe(null)
  })
})

describe('windowPatch', () => {
  it('只映射 start_date / end_date 两个表单字段（不改日期必填契约）', () => {
    expect(windowPatch({ start: '2027-02-06', end: '2027-02-08', reason: 'x' }))
      .toEqual({ start_date: '2027-02-06', end_date: '2027-02-08' })
  })

  it('缺字段返回 null', () => {
    expect(windowPatch(null)).toBe(null)
    expect(windowPatch({ start: '2027-02-06' })).toBe(null)
  })
})
