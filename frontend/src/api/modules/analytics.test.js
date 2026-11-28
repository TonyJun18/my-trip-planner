/**
 * 漏斗一次性守卫测试（plan_completed 双路径去重）。
 */
import { describe, it, expect, beforeEach } from 'vitest'
import { consumeFunnelOnce, resetFunnelOnce } from './analytics.js'

describe('consumeFunnelOnce', () => {
  beforeEach(() => resetFunnelOnce())

  it('同一 key 只放行一次（WS + 轮询重复完成只计一次）', () => {
    expect(consumeFunnelOnce('plan_completed:t1')).toBe(true)
    expect(consumeFunnelOnce('plan_completed:t1')).toBe(false)
  })

  it('不同 key 互不影响', () => {
    expect(consumeFunnelOnce('plan_completed:t1')).toBe(true)
    expect(consumeFunnelOnce('plan_completed:t2')).toBe(true)
  })

  it('空 key 不拦截（普通事件语义）', () => {
    expect(consumeFunnelOnce('')).toBe(true)
    expect(consumeFunnelOnce(null)).toBe(true)
  })
})
