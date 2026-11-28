/**
 * escalationView 纯函数测试（escalation-review-frontend，2026-11-27）
 *
 * 先例：utils/mapLinks.test.js（纯函数 + vitest，前端既有唯一范式）。
 * 口径：未知 reason 不猜测语义（标签函数返回原文，筛选函数返回空数组）。
 */
import { describe, it, expect } from 'vitest'
import {
  KNOWN_ESCALATION_REASONS,
  escalationReasonLabel,
  escalationIssueLines,
  filterEscalations,
  escalationReasonOf,
  mapEscalationItem,
  escalationIssueText,
  escalationTimeText,
} from './escalationView.js'

// t 桩：把 i18n key 前缀化返回，便于断言「走的是 i18n 而不是硬编码文案」
const t = (key) => `T:${key}`

const item = (tripId, reason, extra = {}) => ({ trip_id: tripId, title: `t-${tripId}`, reason, ...extra })

describe('escalationReasonLabel', () => {
  it('已知原因分别返回对应 i18n 文案', () => {
    expect(escalationReasonLabel('finalized', t)).toBe('T:escalation.reason.finalized')
    expect(escalationReasonLabel('critic_failed', t)).toBe('T:escalation.reason.critic_failed')
    expect(escalationReasonLabel('degraded', t)).toBe('T:escalation.reason.degraded')
  })

  it('后端真实产出的 low_confidence 也有标签（不退化成本文）', () => {
    expect(escalationReasonLabel('low_confidence', t)).toBe('T:escalation.reason.low_confidence')
  })

  it('未知原因返回原文（不返回空串、不猜测语义）', () => {
    expect(escalationReasonLabel('weird', t)).toBe('weird')
  })

  it('空值返回空串', () => {
    expect(escalationReasonLabel(null, t)).toBe('')
    expect(escalationReasonLabel(undefined, t)).toBe('')
    expect(escalationReasonLabel('', t)).toBe('')
  })

  it('KNOWN_ESCALATION_REASONS 覆盖规格三态 + 后端真实值', () => {
    expect(KNOWN_ESCALATION_REASONS).toContain('finalized')
    expect(KNOWN_ESCALATION_REASONS).toContain('critic_failed')
    expect(KNOWN_ESCALATION_REASONS).toContain('degraded')
    expect(KNOWN_ESCALATION_REASONS).toContain('low_confidence')
  })
})

describe('escalationIssueLines', () => {
  it('超过 5 条截断到 5 条', () => {
    const raw = { issues: [1, 2, 3, 4, 5, 6, 7] }
    const lines = escalationIssueLines(raw, 5)
    expect(lines.length).toBe(5)
    expect(lines).toEqual([1, 2, 3, 4, 5])
  })

  it('空 issues 返回空数组', () => {
    expect(escalationIssueLines({ issues: [] })).toEqual([])
  })

  it('issues 缺失 / 传 null 不抛错', () => {
    expect(escalationIssueLines({})).toEqual([])
    expect(escalationIssueLines(null)).toEqual([])
    expect(escalationIssueLines(undefined)).toEqual([])
  })

  it('自定义上限生效', () => {
    expect(escalationIssueLines({ issues: ['a', 'b', 'c'] }, 2)).toEqual(['a', 'b'])
  })

  it('issues 不是数组时按空处理（防脏数据）', () => {
    expect(escalationIssueLines({ issues: 'oops' })).toEqual([])
  })
})

describe('filterEscalations', () => {
  const items = [item('1', 'degraded'), item('2', 'finalized'), item('3', 'degraded')]

  it('按原因只返回命中项', () => {
    const got = filterEscalations(items, { reason: 'degraded' })
    expect(got.map((x) => x.trip_id)).toEqual(['1', '3'])
  })

  it('未知原因返回空数组（不得回退全量）', () => {
    expect(filterEscalations(items, { reason: 'nope' })).toEqual([])
  })

  it('无 reason 参数时返回全部且保持原顺序', () => {
    expect(filterEscalations(items, {}).map((x) => x.trip_id)).toEqual(['1', '2', '3'])
    expect(filterEscalations(items).map((x) => x.trip_id)).toEqual(['1', '2', '3'])
    expect(filterEscalations(items, { reason: '' }).map((x) => x.trip_id)).toEqual(['1', '2', '3'])
  })

  it('items 非数组时返回空数组', () => {
    expect(filterEscalations(null, { reason: 'degraded' })).toEqual([])
  })
})

describe('escalationReasonOf（详情页：从 plan.quality 派生原因）', () => {
  it('finalized 优先', () => {
    expect(escalationReasonOf({ finalized: true, passed: false })).toBe('finalized')
  })

  it('passed===false → low_confidence（与后端 escalation_summary 同口径）', () => {
    expect(escalationReasonOf({ passed: false, score: 70 })).toBe('low_confidence')
  })

  it('degraded → degraded', () => {
    expect(escalationReasonOf({ degraded: true, passed: true })).toBe('degraded')
  })

  it('正常通过 / 空值 / passed 缺失 → null（不升级）', () => {
    expect(escalationReasonOf({ passed: true, score: 92 })).toBeNull()
    expect(escalationReasonOf({})).toBeNull()
    expect(escalationReasonOf(null)).toBeNull()
  })
})

describe('escalationTimeText（触发时间 → 本地可读时间）', () => {
  it('空值返回空串', () => {
    expect(escalationTimeText('')).toBe('')
    expect(escalationTimeText(null)).toBe('')
  })

  it('合法 ISO（含微秒与时区）格式化为 YYYY-MM-DD HH:mm', () => {
    const out = escalationTimeText('2026-11-27T06:45:30.963433+00:00')
    expect(out).toMatch(/^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$/)
  })

  it('无法解析的值原样返回（不显示 Invalid Date）', () => {
    expect(escalationTimeText('not-a-date')).toBe('not-a-date')
  })
})

describe('escalationIssueText（问题条目 → 单行文案）', () => {
  it('字符串条目原样返回', () => {
    expect(escalationIssueText('第 2 天过载')).toBe('第 2 天过载')
  })

  it('对象条目取 message（后端 Critic issue 结构）', () => {
    expect(escalationIssueText({ severity: 'warning', message: '第 2 天 6 个站点', suggestion: '减 1 站' })).toBe(
      '第 2 天 6 个站点',
    )
  })

  it('无 message 时退回 suggestion，再退回空串（不渲染 JSON）', () => {
    expect(escalationIssueText({ suggestion: '减 1 站' })).toBe('减 1 站')
    expect(escalationIssueText({ severity: 'info' })).toBe('')
    expect(escalationIssueText(null)).toBe('')
    expect(escalationIssueText(undefined)).toBe('')
  })
})

// 真实载荷形状取自 backend/app/schemas/escalation.py（EscalationOut.quality 嵌套）
describe('mapEscalationItem（队列项：嵌套 quality → 扁平行）', () => {
  const nested = {
    trip_id: 't1',
    title: '杭州三日',
    destination: '杭州',
    start_date: '2026-12-01',
    end_date: '2026-12-03',
    budget: 3000,
    escalated_at: '2026-11-27T10:00:00',
    quality: { reason: 'low_confidence', summary: '第 2 天过载', issues: ['a', 'b'], score: 68 },
  }

  it('摊平 quality 并保留行程字段', () => {
    expect(mapEscalationItem(nested)).toEqual({
      trip_id: 't1',
      title: '杭州三日',
      destination: '杭州',
      start_date: '2026-12-01',
      end_date: '2026-12-03',
      budget: 3000,
      escalated_at: '2026-11-27T10:00:00',
      reason: 'low_confidence',
      summary: '第 2 天过载',
      issues: ['a', 'b'],
      score: 68,
    })
  })

  it('缺 quality.score / quality.issues → null / []（而非 undefined）', () => {
    const got = mapEscalationItem({
      trip_id: 't2',
      title: '无摘要',
      quality: { reason: 'degraded' },
    })
    expect(got.score).toBeNull()
    expect(got.issues).toEqual([])
    expect(got.summary).toBeNull()
    expect(got.reason).toBe('degraded')
  })

  it('quality 整个缺失 / 入参为 null 时不抛错，字段仍有缺省值', () => {
    const noQuality = mapEscalationItem({ trip_id: 't3', title: 'x' })
    expect(noQuality.reason).toBeNull()
    expect(noQuality.issues).toEqual([])
    expect(noQuality.score).toBeNull()
    expect(mapEscalationItem(null)).toMatchObject({ trip_id: null, reason: null, issues: [], score: null })
  })

  it('已是扁平载荷（老格式）也接受，不丢字段', () => {
    const got = mapEscalationItem({
      trip_id: 't4',
      title: '扁平',
      reason: 'finalized',
      summary: 's',
      issues: ['i'],
      score: 88,
    })
    expect(got.reason).toBe('finalized')
    expect(got.score).toBe(88)
    expect(got.issues).toEqual(['i'])
  })
})
