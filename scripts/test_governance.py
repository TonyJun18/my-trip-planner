#!/usr/bin/env python3
"""check_governance.py 的自测。只证明「规则会对也会错」，不测真实仓库内容。

跑法：python3 scripts/test_governance.py     （或 python3 -m unittest 同路径）
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_governance as g  # noqa: E402

VALID_NOTE = """# Agent Note: 测试用决定

Status: implemented

## Problem

需要验证门禁。

## Decision

写一条合法 Note。

## Alternatives considered

没有真实替代方案，本用例只验证格式。

## Consequences

无。
"""


def build_repo(root: Path, files: dict[str, str]) -> None:
    for rel, content in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


class NotesCheckTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_valid_note_passes(self) -> None:
        build_repo(self.root, {
            ".agents/notes/implemented/process/2026-12-03-ok.md": VALID_NOTE,
        })
        self.assertEqual(g.check_notes(self.root), [])

    def test_notes_readme_is_exempt(self) -> None:
        build_repo(self.root, {
            ".agents/notes/README.md": "# 说明\n\n随便写，不是 Agent Note。\n",
            ".agents/notes/implemented/README.md": "# 分类说明\n",
        })
        self.assertEqual(g.check_notes(self.root), [])

    def test_missing_alternatives_fails(self) -> None:
        bad = VALID_NOTE.replace("## Alternatives considered", "## 别的")
        build_repo(self.root, {
            ".agents/notes/implemented/process/2026-12-03-bad.md": bad,
        })
        problems = g.check_notes(self.root)
        self.assertTrue(any("Alternatives considered" in p for p in problems), problems)

    def test_implemented_with_proposal_fails(self) -> None:
        bad = VALID_NOTE + "\n## Proposal\n\n旧提案残留。\n"
        build_repo(self.root, {
            ".agents/notes/implemented/process/2026-12-03-bad.md": bad,
        })
        problems = g.check_notes(self.root)
        self.assertTrue(any("提案期章节" in p for p in problems), problems)

    def test_status_must_match_lifecycle(self) -> None:
        bad = VALID_NOTE.replace("Status: implemented", "Status: proposed")
        build_repo(self.root, {
            ".agents/notes/implemented/process/2026-12-03-bad.md": bad,
        })
        problems = g.check_notes(self.root)
        self.assertTrue(any("状态行" in p for p in problems), problems)

    def test_bad_filename_fails(self) -> None:
        build_repo(self.root, {
            ".agents/notes/implemented/process/no-date.md": VALID_NOTE,
        })
        problems = g.check_notes(self.root)
        self.assertTrue(any("yyyy-mm-dd" in p for p in problems), problems)


class LinksCheckTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_dead_link_fails(self) -> None:
        build_repo(self.root, {
            "README.md": "看 [这里](./nope.md)。\n",
        })
        problems = g.check_links(self.root)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("不存在", problems[0])

    def test_live_link_and_anchor_pass(self) -> None:
        build_repo(self.root, {
            "README.md": "看 [文档](./docs/a.md#决策记录) 和 [外链](https://x.test/a)。\n",
            "docs/a.md": "# 标题\n\n## 决策记录\n\n正文。\n",
        })
        self.assertEqual(g.check_links(self.root), [])

    def test_inline_code_is_ignored(self) -> None:
        build_repo(self.root, {
            "README.md": "示例写法 `[x](./nope.md)` 不算链接。\n",
        })
        self.assertEqual(g.check_links(self.root), [])


class ReadmeIndexTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_missing_submodule_in_index_fails(self) -> None:
        build_repo(self.root, {
            "backend/app/README.md": (
                "# 索引\n\n## 接口与依赖\n\n无。\n\n## 验证\n\n无。\n"
            ),
            "backend/app/agent/__init__.py": "",
            "frontend/src/README.md": (
                "# 索引\n\n- [views/](views/)\n\n## 接口与依赖\n\n无。\n\n## 验证\n\n无。\n"
            ),
            "frontend/src/views/.gitkeep": "",

        })
        problems = g.check_readme(self.root)
        self.assertTrue(any("漏列子模块 agent/" in p for p in problems), problems)

    def test_complete_index_passes(self) -> None:
        build_repo(self.root, {
            "backend/app/README.md": (
                "# 索引\n\n- [agent/](agent/)\n\n## 接口与依赖\n\n无。\n\n## 验证\n\n无。\n"
            ),
            "backend/app/agent/__init__.py": "",
            "frontend/src/README.md": (
                "# 索引\n\n- [views/](views/)\n\n## 接口与依赖\n\n无。\n\n## 验证\n\n无。\n"
            ),
            "frontend/src/views/.gitkeep": "",

        })
        self.assertEqual(g.check_readme(self.root), [])


class CommitMessageTest(unittest.TestCase):
    def test_valid_messages_pass(self) -> None:
        for message in (
            "feat(booking): 记账支持显式清空服务日期\n",
            "docs(nightly): 竞品分析 2026-12-03 —— 代理预订终局\n\n正文说明。\n",
            "chore: 移除误提交的符号链接\n",
            "merge: feature/frame-marketplace —— 收编七次提交\n",
            "Merge pull request #7 from TonyJun18/feat/x\n",
        ):
            self.assertEqual(g.check_commit_message(message), [], message)

    def test_rejections(self) -> None:
        cases = {
            "竞品分析 2026-12-03：没有类型\n": "半角",
            "feat(booking): no chinese here\n": "中文",
            f"feat(booking): {'很长的摘要' * 20}\n": "上限",
            "feat(booking): 结尾有句号。\n": "句号",
            "checkpoint(2026-12-03): 类型未知\n": "未知类型",
            "feat(Bad_Scope): 大写与下划线\n": "格式不符",
            # 日期型 scope 是合法的：scope 只校验字符形状，不是白名单
            "feat(2026-12-03): 日期型范围也合法\n": "__passes__",
            "feat(booking): 摘要\n正文紧贴。\n": "空一行",
        }
        for message, expected in cases.items():
            problems = g.check_commit_message(message)
            if expected == "__passes__":
                self.assertEqual(problems, [], message)
                continue
            self.assertTrue(any(expected in p for p in problems), (message, problems))


if __name__ == "__main__":
    unittest.main(verbosity=2)
