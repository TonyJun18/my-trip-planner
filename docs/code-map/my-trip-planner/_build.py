#!/usr/bin/env python3
"""把 _data.js 拼进技能模板，产出 my-trip-planner 架构全景图。"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
TPL = Path("/Users/pengjun/.hermes/skills/external/tony-coding-map-skill/assets/code-map-template.html")
OUT = HERE / "my-trip-planner.html"

html = TPL.read_text(encoding="utf-8")
data = (HERE / "_data.js").read_text(encoding="utf-8")

START = "/* ══════════════ Mermaid 图源 ══════════════ */"
END = "/* ════════ MAP-DATA-END ════════ */"
i = html.index(START)
j = html.index(END)
html = html[:i] + data.rstrip() + "\n\n" + html[j:]

REPL = [
    ("<title>xfg-2-1 开发串联全景图 · 对比基线 xfg-1-3</title>",
     "<title>my-trip-planner 架构全景图 · FastAPI + Vue3 智能行程规划</title>"),
    ("<h1>xfg-2-1 开发串联全景图</h1>",
     "<h1>my-trip-planner 架构全景图</h1>"),
    ("<p>基线 <b>xfg-1-3</b><i>→</i>本节 <b>xfg-2-1</b> · LLM 端口-适配器链路</p>",
     "<p>一句需求 <i>→</i><b>七路采集</b><i>→</i><b>评审循环</b><i>→</i>门控定稿 · FastAPI + Vue3 · 29251 行 Python</p>"),
    ("""    <div class="stat"><span class="num">20</span><span class="lbl">新增文件</span></div>
    <div class="stat"><span class="num amber">4</span><span class="lbl">调整文件</span></div>
    <div class="stat"><span class="num">+3278</span><span class="lbl">/ -1 行</span></div>""",
     """    <div class="stat"><span class="num">20</span><span class="lbl">张数据表</span></div>
    <div class="stat"><span class="num amber">56</span><span class="lbl">个服务模块</span></div>
    <div class="stat"><span class="num">74</span><span class="lbl">个测试文件</span></div>"""),
    ('<span class="proj">cn.xiaofuge.deepseek.harness</span>',
     '<span class="proj">my-trip-planner</span>'),
    ('<div class="cap">变更说明 · vs xfg-1-3</div>',
     '<div class="cap">架构说明 · Onboarding</div>'),
    ('<i><span class="dot" style="background:#e6f6ec;border:1.5px solid #17a45f"></span>🆕 新增</i>',
     '<i><span class="dot" style="background:#e6f6ec;border:1.5px solid #17a45f"></span>🆕 核心链路</i>'),
    ('<i><span class="dot" style="background:#f1f3f6;border:1.5px dashed #9aa3af"></span>1-3 复用</i>',
     '<i><span class="dot" style="background:#f1f3f6;border:1.5px dashed #9aa3af"></span>支撑 / 基线</i>'),
    ('<i><span class="dot" style="background:#eaf1fe;border:1.5px solid #3574f0"></span>外部网关</i>',
     '<i><span class="dot" style="background:#eaf1fe;border:1.5px solid #3574f0"></span>外部系统</i>'),
    ('<h2>xfg-2-1 开发串联全景图</h2>',
     '<h2>my-trip-planner 架构全景图</h2>'),
    ('<div class="w-sub">基线 <b>xfg-1-3</b> → 本节 <b>xfg-2-1</b> · LLM 端口-适配器链路 · 新增 20 文件 / +3278 行</div>',
     '<div class="w-sub"><b>FastAPI + Vue3</b> · 七路采集 → 评审循环 → 门控定稿 · 20 张表 / 56 个服务模块 / 74 个测试文件</div>'),
    ('<li><span class="wi">🧭</span>点上方<b>「跟着流程走」</b>导航条，8 站从装配走到组装，每站自动定位联动</li>\n      <li><span class="wi">🔍</span>左侧工程树支持<b>搜索过滤</b>，像 IDEA 一样展开 / 折叠 / 双击</li>\n      <li><span class="wi">🔗</span>自由探索：树 / 图 / 右侧说明卡<b>三方点击联动</b>，连线直达</li>',
     '<li><span class="wi">🧭</span><span>点上方<b>「跟着流程走」</b>导航条，10 站从「一句需求」走到「一份行程」，每站自动定位联动</span></li>\n      <li><span class="wi">🔍</span><span>左侧工程树支持<b>搜索过滤</b>，像 IDEA 一样展开 / 折叠 / 双击；点右侧说明卡还能反向定位</span></li>\n      <li><span class="wi">🔗</span><span>自由探索：树 / 图 / 说明卡<b>三方点击联动</b>。徽标三色含义：绿 = 核心链路必读，橙 = 支撑模块，灰 = 外部 / 基线</span></li>'),
    ("'xfg21-welcomed'", "'my-trip-planner-welcomed'"),
]

for old, new in REPL:
    assert old in html, "未找到待替换片段：" + old[:60]
    html = html.replace(old, new)

OUT.write_text(html, encoding="utf-8")
print("written:", OUT, len(html), "chars")
