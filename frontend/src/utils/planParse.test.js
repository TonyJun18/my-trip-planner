/**
 * planParse 纯函数测试（nl-description-search §3.1，2026-11-28）
 *
 * 口径（openspec/changes/2026-11-27-nl-description-search/specs/nl-plan-parse/spec.md）：
 * - 只把识别到的字段写进表单，绝不覆盖用户已改的值（预填 ≠ 替你决定）；
 * - `missing` 渲染成「还需你选：…」，未识别的 key 不能漏出原始 key 到界面；
 * - chips 顺序稳定，未知 key 静默跳过。
 *
 * 先例：utils/escalationView.test.js（纯函数 + t 桩）。
 */
import { describe, it, expect } from 'vitest'
import {
  PREFILL_FIELDS,
  prefillPatch,
  mergePrefill,
  missingHints,
  recognizedChips,
} from './planParse.js'

// t 桩：key 前缀化 + 参数展开，便于断言「走的是 i18n 而不是硬编码文案」
const t = (key, params) => (
  params
    ? `${key}(${Object.entries(params).map(([k, v]) => `${k}=${v}`).join(',')})`
    : key
)

describe('PREFILL_FIELDS', () => {
  it('与后端 _PREFILL_FIELDS 顺序一致（recognized/missing 的渲染顺序来源）', () => {
    expect(PREFILL_FIELDS).toEqual([
      'destination', 'days', 'travelers', 'budget', 'pace', 'interests', 'trip_type',
    ])
  })
})

describe('prefillPatch', () => {
  it('只返回白名单内已识别的 key，且顺序稳定', () => {
    const patch = prefillPatch({
      destination: '成都', days: 3, travelers: 2, budget: 3000,
      pace: 'relaxed', interests: ['food', 'museum'], trip_type: 'family',
    })
    expect(Object.keys(patch)).toEqual([
      'destination', 'days', 'travelers', 'budget', 'pace', 'interests', 'trip_type',
    ])
    expect(patch).toEqual({
      destination: '成都', days: 3, travelers: 2, budget: 3000,
      pace: 'relaxed', interests: ['food', 'museum'], trip_type: 'family',
    })
  })

  it('不写 undefined / null / 空串 / 空数组，也不透传非白名单 key（如日期）', () => {
    const patch = prefillPatch({
      destination: '成都',
      days: undefined,
      budget: null,
      travelers: '',
      interests: [],
      start_date: '2027-02-06',
      end_date: '2027-02-08',
      evil: 'x',
    })
    expect(patch).toEqual({ destination: '成都' })
  })

  it('空对象 / 非对象输入返回空补丁（不抛错）', () => {
    expect(prefillPatch({})).toEqual({})
    expect(prefillPatch(null)).toEqual({})
    expect(prefillPatch(undefined)).toEqual({})
  })

  it('interests 拷贝数组，不与入参共享引用', () => {
    const source = { interests: ['food'] }
    const patch = prefillPatch(source)
    patch.interests.push('museum')
    expect(source.interests).toEqual(['food'])
  })
})

describe('mergePrefill', () => {
  const baseline = { destination: '', days: 3, travelers: 2, budget: 3000, pace: 'balanced' }

  it('未改动的字段被预填，用户已改的字段被跳过（不覆盖用户修改）', () => {
    const form = { ...baseline, budget: 5000, destination: '西安' }
    const { patch, skipped } = mergePrefill(form, { budget: 8000, travelers: 4, pace: 'relaxed' }, baseline)
    expect(patch).toEqual({ travelers: 4, pace: 'relaxed' })
    expect(skipped).toEqual(['budget'])
    // 用户改的值原样保留
    expect(form.budget).toBe(5000)
    expect(form.destination).toBe('西安')
  })

  it('baseline 中不存在的 key 视为未填 → 可以预填', () => {
    const form = { destination: '' }
    const { patch, skipped } = mergePrefill(form, { destination: '成都', interests: ['food'] }, { destination: '' })
    expect(patch).toEqual({ destination: '成都', interests: ['food'] })
    expect(skipped).toEqual([])
  })

  it('数组按值比较（同内容不算改动）', () => {
    const form = { preferences: ['food', 'nature'] }
    const { patch } = mergePrefill(form, { interests: ['museum'] }, { preferences: ['food', 'nature'] })
    expect(patch).toEqual({ interests: ['museum'] })
  })

  it('缺参返回空补丁（不抛错）', () => {
    expect(mergePrefill(null, null, null)).toEqual({ patch: {}, skipped: [] })
  })
})

describe('missingHints', () => {
  it('start_date / end_date / destination 映射成提示文案，顺序与输入一致', () => {
    const hints = missingHints(['start_date', 'end_date', 'destination'], t)
    expect(hints).toEqual([
      'nlParse.missing.start_date',
      'nlParse.missing.end_date',
      'nlParse.missing.destination',
    ])
  })

  it('全部九个字段都有提示文案（不出现原始 key 兜底）', () => {
    const all = [
      'destination', 'days', 'travelers', 'budget', 'pace', 'interests', 'trip_type',
      'start_date', 'end_date',
    ]
    expect(missingHints(all, t)).toEqual(all.map((k) => `nlParse.missing.${k}`))
  })

  it('未知 key 静默跳过、重复 key 去重', () => {
    expect(missingHints(['start_date', 'weird', 'start_date'], t)).toEqual(['nlParse.missing.start_date'])
  })

  it('非数组 / 空数组返回空数组（不抛错）', () => {
    expect(missingHints(null, t)).toEqual([])
    expect(missingHints(undefined, t)).toEqual([])
    expect(missingHints([], t)).toEqual([])
  })
})

describe('recognizedChips', () => {
  const fields = { destination: '成都', days: 3, budget: 3000, travelers: 2, pace: 'relaxed' }

  it('生成「成都 / 3 天 / ¥3000 / 2 人」，顺序跟随 recognized', () => {
    const chips = recognizedChips(['destination', 'days', 'budget', 'travelers'], fields, t)
    expect(chips).toEqual([
      '成都',
      'nlParse.chip.days(n=3)',
      'nlParse.chip.budget(amount=3000)',
      'nlParse.chip.travelers(n=2)',
    ])
  })

  it('节奏 / 兴趣 / 出行性质走各自词表 key', () => {
    const rich = {
      ...fields,
      interests: ['food', 'museum'],
      trip_type: 'family',
    }
    const chips = recognizedChips(['pace', 'interests', 'trip_type'], rich, t)
    expect(chips).toEqual([
      'nlParse.pace.relaxed',
      'nlParse.interest.food',
      'nlParse.interest.museum',
      'nlParse.tripType.family',
    ])
  })

  it('fields 里缺失或值为空的 key 不出 chip；未知 key 也不出', () => {
    expect(recognizedChips(['destination', 'days', 'weird'], { destination: '成都' }, t)).toEqual(['成都'])
    expect(recognizedChips(['budget'], { budget: null }, t)).toEqual([])
  })

  it('非数组输入返回空数组（不抛错）', () => {
    expect(recognizedChips(null, fields, t)).toEqual([])
    expect(recognizedChips(['destination'], null, t)).toEqual([])
  })
})
