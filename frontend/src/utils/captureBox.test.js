/**
 * captureBox 纯函数测试（inspiration-capture §4.1，2026-11-28）
 *
 * 口径来自后端实测（见卡片 t_7531324d 的接口核对 comment）：
 * - `CaptureClipOut`（backend/app/schemas/capture.py:38-51）= id/kind/title/body/url/
 *   source_platform/tags/imported_count/created_at，`tags` 是规则标签数组（≤3，无命中为
 *   `["uncategorized"]`，services/content_clip_service.py:124-134）；
 * - `CaptureParseOut.needs_paste`（schemas/capture.py:85-90/102-107）是 **列表** 不是 bool，
 *   元素形状 `{clip_id, url}`；
 * - 正文上限 4000（schemas/capture.py:24），所以预览截断必须有确定语义。
 *
 * 先例：utils/tripSettings.test.js（纯函数 + 断言真实行为）。
 */
import { describe, it, expect } from 'vitest'
import {
  TAG_ORDER,
  UNCATEGORIZED,
  groupClipsByTag,
  clipPreview,
  needsPasteHint,
  inferCaptureKind,
  tagLabelKey,
} from './captureBox.js'

describe('TAG_ORDER / UNCATEGORIZED', () => {
  it('标签顺序即后端规则词表顺序，uncategorized 是兜底标签', () => {
    expect(TAG_ORDER).toEqual(['food', 'attraction', 'hotel', 'transport', 'nightlife', 'shopping'])
    expect(UNCATEGORIZED).toBe('uncategorized')
  })
})

describe('groupClipsByTag', () => {
  it('按 TAG_ORDER 聚合标签桶（不是按条目顺序）', () => {
    const items = [
      { id: 'a', tags: ['attraction'] },
      { id: 'b', tags: ['food'] },
      { id: 'c', tags: ['food'] },
    ]
    const groups = groupClipsByTag(items)
    expect(groups.map((g) => g.tag)).toEqual(['food', 'attraction'])
    expect(groups[0].clips.map((c) => c.id)).toEqual(['b', 'c'])
    expect(groups[1].clips.map((c) => c.id)).toEqual(['a'])
  })

  it('无标签 / 空标签 / 显式 uncategorized 都归入「未分类」桶，且排在最后', () => {
    const items = [
      { id: 'a', tags: [UNCATEGORIZED] },
      { id: 'b', tags: [] },
      { id: 'c' },
      { id: 'd', tags: null },
      { id: 'e', tags: ['food'] },
    ]
    const groups = groupClipsByTag(items)
    expect(groups.map((g) => g.tag)).toEqual(['food', UNCATEGORIZED])
    expect(groups[1].clips.map((c) => c.id)).toEqual(['a', 'b', 'c', 'd'])
  })

  it('多标签条目同时出现在多个桶（筛选用途，不隐藏）', () => {
    const groups = groupClipsByTag([{ id: 'a', tags: ['food', 'attraction'] }])
    expect(groups.map((g) => g.tag)).toEqual(['food', 'attraction'])
    for (const g of groups) expect(g.clips.map((c) => c.id)).toEqual(['a'])
  })

  it('未知标签按首次出现顺序追加在已知标签之后、uncategorized 之前', () => {
    const items = [
      { id: 'a', tags: ['shopping'] },
      { id: 'b', tags: ['custom'] },
      { id: 'c', tags: [] },
      { id: 'd', tags: ['another'] },
    ]
    expect(groupClipsByTag(items).map((g) => g.tag))
      .toEqual(['shopping', 'custom', 'another', UNCATEGORIZED])
  })

  it('空桶不出现；非数组入参安全返回空数组', () => {
    expect(groupClipsByTag([])).toEqual([])
    expect(groupClipsByTag(null)).toEqual([])
    expect(groupClipsByTag(undefined)).toEqual([])
    expect(groupClipsByTag('x')).toEqual([])
    expect(groupClipsByTag([{ id: 'a', tags: ['food'] }]).length).toBe(1)
  })

  it('桶里带 count（= clips.length，供筛选 chip 显示）', () => {
    const groups = groupClipsByTag([
      { id: 'a', tags: ['food'] },
      { id: 'b', tags: ['food'] },
    ])
    expect(groups[0].count).toBe(2)
  })
})

describe('clipPreview', () => {
  it('正文按 maxLen 截断并加省略号', () => {
    expect(clipPreview({ body: '宽窄巷子是成都的老街区' }, 5)).toBe('宽窄巷子是…')
  })

  it('多余空白压成单个空格、首尾去空，短正文不加省略号', () => {
    expect(clipPreview({ body: '  宽窄巷子   人民公园 ' }, 60)).toBe('宽窄巷子 人民公园')
    expect(clipPreview({ body: '宽窄巷子\n\n人民公园' }, 60)).toBe('宽窄巷子 人民公园')
  })

  it('默认截断长度 60（后端 body 上限 4000，列表里不能全文铺开）', () => {
    const preview = clipPreview({ body: '宽'.repeat(100) })
    expect(preview).toBe(`${'宽'.repeat(60)}…`)
    expect(preview.length).toBe(61)
  })

  it('纯链接（无正文）回退显示 host，去掉 www.', () => {
    expect(clipPreview({ kind: 'link', body: '', url: 'https://www.xiaohongshu.com/explore/abc?x=1' }))
      .toBe('xiaohongshu.com')
  })

  it('没有 scheme 的链接也能取到 host 段（后端允许这类输入）', () => {
    expect(clipPreview({ kind: 'link', body: null, url: 'xiaohongshu.com/discovery/item/1' }))
      .toBe('xiaohongshu.com')
  })

  it('没有正文也没有链接时回退标题；全空返回空串（不抛错）', () => {
    expect(clipPreview({ title: '成都攻略合集', body: '', url: '' })).toBe('成都攻略合集')
    expect(clipPreview({ body: '', url: '' })).toBe('')
    expect(clipPreview(null)).toBe('')
    expect(clipPreview(undefined)).toBe('')
  })
})

describe('needsPasteHint', () => {
  it('真实形状（列表）按条数生成 i18n 参数', () => {
    const needsPaste = [
      { clip_id: 'a', url: 'https://x.com/1' },
      { clip_id: 'b', url: '' },
    ]
    expect(needsPasteHint(needsPaste)).toEqual({ n: 2 })
  })

  it('空 / 非数组 → n=0（模板拿它决定是否显示提示）', () => {
    for (const raw of [[], null, undefined, false, 0, 'x']) {
      expect(needsPasteHint(raw)).toEqual({ n: 0 })
    }
  })

  it('只统计带 clip_id 的对象（脏元素不计入）', () => {
    expect(needsPasteHint([{ clip_id: 'a' }, null, {}, { url: 'no-id' }])).toEqual({ n: 1 })
  })
})

describe('inferCaptureKind', () => {
  it('只有链接 → link（后端 kind=link 必须给 url）', () => {
    expect(inferCaptureKind({ url: 'https://x.com/a', body: '' })).toBe('link')
    expect(inferCaptureKind({ url: '  https://x.com/a  ', body: '   ' })).toBe('link')
  })

  it('短单行正文（可带链接）→ text', () => {
    expect(inferCaptureKind({ url: '', body: '宽窄巷子、人民公园' })).toBe('text')
    expect(inferCaptureKind({ url: 'https://x.com/a', body: '宽窄巷子、人民公园' })).toBe('text')
  })

  it('多行正文 → note（长文攻略按行解析，与后端 LINK_BODY_NOTE_THRESHOLD 同口径）', () => {
    expect(inferCaptureKind({ body: '第一行\n第二行' })).toBe('note')
  })

  it('超长单行正文（>300 字）→ note', () => {
    expect(inferCaptureKind({ body: '宽'.repeat(301) })).toBe('note')
  })

  it('全空 → 空串（收集按钮据此禁用）', () => {
    expect(inferCaptureKind({ url: '', body: '' })).toBe('')
    expect(inferCaptureKind({})).toBe('')
    expect(inferCaptureKind(null)).toBe('')
  })
})

describe('tagLabelKey', () => {
  it('已知标签映射到 capture.tag.<tag>（i18n 键，不硬编码中文）', () => {
    expect(tagLabelKey('food')).toBe('capture.tag.food')
    expect(tagLabelKey('uncategorized')).toBe('capture.tag.uncategorized')
  })

  it('空 / 未知标签回退 uncategorized 键', () => {
    expect(tagLabelKey('')).toBe('capture.tag.uncategorized')
    expect(tagLabelKey(null)).toBe('capture.tag.uncategorized')
    expect(tagLabelKey('weird')).toBe('capture.tag.uncategorized')
  })
})
