/**
 * tripSettings 纯函数测试（trip-feature-toggle §4.1，2026-11-28）
 *
 * 口径（openspec/changes/2026-11-27-trip-feature-toggle/specs/trip-feature-toggle/spec.md）：
 * - 后端 `TripSettingsOut` = 四键 `expenses|bookings|collab|story` + `defaults_applied`
 *   （backend/app/schemas/trip_settings.py:37-45）；缺失键 / `settings IS NULL` 一律 `true`；
 * - `GET /trips/{id}`（TripOut）**不返回** settings（backend/app/schemas/trip.py:115-137），
 *   所以前端要单独取 `/trips/{id}/settings`，归一化必须容忍 `null` / 缺键 / 脏值；
 * - `collab=false` 时后端签发端点 409 `collab_disabled`
 *   （services/trip_settings_service.py:163-174 + api/v1/trips_share.py:230/406），
 *   前端要能提前判定「能不能签发」并给出文案；
 * - 关闭只影响展示：面板 key 过滤（TripDetailToolbox 白名单 `keys`）不得误伤其他工具。
 *
 * 先例：utils/dateWindows.test.js（纯函数 + t 桩）。
 */
import { describe, it, expect } from 'vitest'
import {
  SETTING_KEYS,
  MODULE_MESSAGES,
  ALL_TOOLBOX_PANEL_KEYS,
  effectiveSettings,
  hiddenModules,
  canIssueShare,
  settingsChangedMessage,
  hiddenToolboxKeys,
  visibleToolboxKeys,
  collabDisabledMessage,
  SHARE_PANEL_KEYS,
  shareModuleVisible,
  shareHiddenPanels,
  sharePanelVisible,
} from './tripSettings.js'

const t = (key, params) => (
  params
    ? `${key}(${Object.entries(params).map(([k, v]) => `${k}=${v}`).join(',')})`
    : key
)

describe('SETTING_KEYS', () => {
  it('恰好后端白名单四键（顺序即面板展示顺序）', () => {
    expect(SETTING_KEYS).toEqual(['expenses', 'bookings', 'collab', 'story'])
  })

  it('每个键都有对应的后端拒绝文案端口（collab 有 409 文案，其余为空）', () => {
    expect(MODULE_MESSAGES.collab).toBe('collab_disabled')
  })
})

describe('effectiveSettings', () => {
  it('null（老行程 settings IS NULL）→ 四键全 true', () => {
    expect(effectiveSettings(null)).toEqual({
      expenses: true, bookings: true, collab: true, story: true,
    })
  })

  it('空对象 → 四键全 true', () => {
    expect(effectiveSettings({})).toEqual({
      expenses: true, bookings: true, collab: true, story: true,
    })
  })

  it('缺键补 true，只保留显式 false', () => {
    expect(effectiveSettings({ expenses: false })).toEqual({
      expenses: false, bookings: true, collab: true, story: true,
    })
  })

  it('白名单外键与非布尔值一律忽略（不污染四键、不抛错）', () => {
    expect(effectiveSettings({ expense: false, story: 'no', trips: 1 })).toEqual({
      expenses: true, bookings: true, collab: true, story: true,
    })
  })

  it('非对象入参（数组 / 字符串 / undefined）→ 四键全 true', () => {
    for (const raw of [undefined, [], 'x', 0]) {
      expect(effectiveSettings(raw)).toEqual({
        expenses: true, bookings: true, collab: true, story: true,
      })
    }
  })
})

describe('hiddenModules', () => {
  it('无设置 / 全开 → 空数组', () => {
    expect(hiddenModules(null)).toEqual([])
    expect(hiddenModules({ expenses: true, bookings: true, collab: true, story: true })).toEqual([])
  })

  it('返回被隐藏模块 key，按 SETTING_KEYS 顺序', () => {
    expect(hiddenModules({ story: false, expenses: false })).toEqual(['expenses', 'story'])
  })

  it('collab=false 也算隐藏模块（入口 + 投票区）', () => {
    expect(hiddenModules({ collab: false })).toEqual(['collab'])
  })
})

describe('canIssueShare', () => {
  it('默认（null / 缺键）可签发', () => {
    expect(canIssueShare(null)).toBe(true)
    expect(canIssueShare({})).toBe(true)
  })

  it('collab=false → 不可签发', () => {
    expect(canIssueShare({ collab: false })).toBe(false)
  })

  it('只关费用不影响签发', () => {
    expect(canIssueShare({ expenses: false, story: false })).toBe(true)
  })
})

describe('settingsChangedMessage', () => {
  it('关闭费用 + 预订 → 「已关闭：费用 / 预订」式文案（走 i18n 键，不硬编码中文）', () => {
    expect(settingsChangedMessage(null, { expenses: false, bookings: false }, t))
      .toBe('tripSettings.changedOff(list=tripSettings.module.expenses / tripSettings.module.bookings)')
  })

  it('只关闭协作 → 单模块文案', () => {
    expect(settingsChangedMessage({}, { collab: false }, t))
      .toBe('tripSettings.changedOff(list=tripSettings.module.collab)')
  })

  it('重新打开 → 用「已打开」文案', () => {
    expect(settingsChangedMessage({ expenses: false }, {}, t))
      .toBe('tripSettings.changedOn(list=tripSettings.module.expenses)')
  })

  it('无变化 → 空串（不弹无意义提示）', () => {
    expect(settingsChangedMessage({ expenses: false }, { expenses: false }, t)).toBe('')
    expect(settingsChangedMessage(null, null, t)).toBe('')
  })
})

describe('hiddenToolboxKeys / visibleToolboxKeys', () => {
  it('关闭费用 → 只隐藏工具箱的 expense 面板', () => {
    expect(hiddenToolboxKeys({ expenses: false })).toEqual(['expense'])
  })

  it('关闭预订 → 只隐藏 booking', () => {
    expect(hiddenToolboxKeys({ bookings: false })).toEqual(['booking'])
  })

  it('关闭 story → 同时隐藏 story 与 passport（两个面板同属行后模块）', () => {
    expect(hiddenToolboxKeys({ story: false })).toEqual(['story', 'passport'])
  })

  it('关闭 collab 不隐藏工具箱面板（工具箱里没有协作面板）', () => {
    expect(hiddenToolboxKeys({ collab: false })).toEqual([])
  })

  it('visibleToolboxKeys：白名单数组按隐藏项过滤，保留其他工具', () => {
    expect(visibleToolboxKeys(['booking', 'hotel', 'expense', 'story', 'passport'], { expenses: false, story: false }))
      .toEqual(['booking', 'hotel'])
  })

  it('visibleToolboxKeys：null（渲染全部）→ 有关闭项时返回「全部面板 - 隐藏项」，否则保持 null', () => {
    expect(visibleToolboxKeys(null, { expenses: false }))
      .toEqual(ALL_TOOLBOX_PANEL_KEYS.filter((k) => k !== 'expense'))
    expect(visibleToolboxKeys(null, null)).toBe(null)
    expect(visibleToolboxKeys(undefined, {})).toBe(null)
  })
})

describe('collabDisabledMessage', () => {
  it('给出 i18n 键 + 已发链接说明（不硬编码后端中文）', () => {
    expect(collabDisabledMessage(t)).toBe('tripSettings.collabDisabled')
  })
})

// ── 同伴视角（share-settings-parity，2026-11-28）────────────────────
// 口径：SharedTripOut 现在**带 settings**（继承 TripOut 派生字段），分享页按隐藏模块渲染；
// `settings` 缺失（旧响应 / 离线缓存 / 旧后端）一律视为全开 → 老链接零行为变化。
describe('同伴视角：shareModuleVisible', () => {
  it('settings 缺失（null/undefined/非对象）→ 全开', () => {
    expect(shareModuleVisible(null, 'expenses')).toBe(true)
    expect(shareModuleVisible(undefined, 'collab')).toBe(true)
    expect(shareModuleVisible('broken', 'story')).toBe(true)
  })

  it('显式 false → 该模块不可见，其余模块仍可见', () => {
    const settings = { expenses: false, bookings: true, collab: true, story: true }
    expect(shareModuleVisible(settings, 'expenses')).toBe(false)
    expect(shareModuleVisible(settings, 'bookings')).toBe(true)
    expect(shareModuleVisible(settings, 'collab')).toBe(true)
  })

  it('缺键 / 非布尔脏值 → 视为 true（不因脏数据误隐藏）', () => {
    expect(shareModuleVisible({}, 'expenses')).toBe(true)
    expect(shareModuleVisible({ expenses: 'false' }, 'expenses')).toBe(true)
    expect(shareModuleVisible({ expenses: 0 }, 'expenses')).toBe(true)
  })

  it('未知模块键 → true（拼错不隐藏任何真实区块）', () => {
    expect(shareModuleVisible({ expenses: false }, 'nope')).toBe(true)
  })
})

describe('同伴视角：SHARE_PANEL_KEYS / shareHiddenPanels / sharePanelVisible', () => {
  it('模块→分享页区块映射覆盖费用/协作；bookings/story 当前无区块（不发明 UI）', () => {
    expect(SHARE_PANEL_KEYS.expenses).toEqual(['budget', 'cost'])
    expect(SHARE_PANEL_KEYS.collab).toEqual(['votes', 'comments'])
    expect(SHARE_PANEL_KEYS.bookings).toEqual([])
    expect(SHARE_PANEL_KEYS.story).toEqual([])
  })

  it('全开 / 缺失 → 无隐藏区块', () => {
    expect(shareHiddenPanels(null)).toEqual([])
    expect(shareHiddenPanels({ expenses: true, collab: true })).toEqual([])
    expect(shareHiddenPanels('broken')).toEqual([])
  })

  it('关闭 expenses → 隐藏 budget 与 cost；关闭 collab → 隐藏 votes 与 comments', () => {
    expect(shareHiddenPanels({ expenses: false })).toEqual(['budget', 'cost'])
    expect(shareHiddenPanels({ collab: false })).toEqual(['votes', 'comments'])
    expect(shareHiddenPanels({ expenses: false, collab: false }))
      .toEqual(['budget', 'cost', 'votes', 'comments'])
  })

  it('sharePanelVisible：被隐藏模块的区块 false，其他区块（地图/行程/质检）不受影响', () => {
    const settings = { expenses: false }
    expect(sharePanelVisible(settings, 'budget')).toBe(false)
    expect(sharePanelVisible(settings, 'cost')).toBe(false)
    expect(sharePanelVisible(settings, 'votes')).toBe(true)
    expect(sharePanelVisible(settings, 'comments')).toBe(true)
    expect(sharePanelVisible(null, 'budget')).toBe(true)
  })
})
