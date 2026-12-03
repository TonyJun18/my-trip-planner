#!/usr/bin/env python3
"""仓库治理门禁：Agent Notes 格式、Markdown 站内链接、父级模块索引、提交信息。

设计文档：docs/superpowers/specs/2026-12-03-vibe-coding-governance-design.md
规范正文：.agents/notes/README.md、AGENTS.md §7

只用标准库。默认跑前三类检查；提交信息检查由 --commit-file / --commit-range 触发。

退出码：0 全部通过；1 有违规；2 用法错误。
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

# ── Agent Notes ──────────────────────────────────────────────────────────────

NOTES_DIR = Path(".agents/notes")
LIFECYCLES = ("proposed", "implemented", "rejected")
ARCHIVE = "archived"
CLASSES = ("feature", "bug-fix", "simplification", "architecture", "process", "testing")
NOTE_FILENAME = re.compile(r"^\d{4}-\d{2}-\d{2}-.+\.md$")
NOTE_TITLE = re.compile(r"^# Agent Note: \S")
STATUS_PATTERNS = {
    "proposed": re.compile(r"^Status: proposed$"),
    "implemented": re.compile(r"^Status: implemented$"),
    "rejected": re.compile(r"^Status: rejected — \S"),
    # 归档文件保留归档时的状态行，不参与状态一致性校验
    ARCHIVE: re.compile(r"^Status: implemented$"),
}
REQUIRED_HEADINGS = {
    "proposed": ("## Problem", "## Proposal", "## Alternatives considered",
                 "## Acceptance criteria", "## Risks"),
    "implemented": ("## Problem", "## Decision", "## Alternatives considered",
                    "## Consequences"),
    "rejected": ("## Problem", "## Proposal", "## Alternatives considered"),
}
BANNED_IN_IMPLEMENTED = re.compile(
    r"^## (?:Proposal|Plan|Migration plan|Acceptance criteria)\b", re.IGNORECASE
)
LIFECYCLE_README = "README.md"


def strip_fenced_blocks(lines: list[str]) -> list[str]:
    """去掉 ``` 围栏内的内容，避免把示例代码里的标题当成真标题。"""
    out: list[str] = []
    in_fence = False
    for line in lines:
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if not in_fence:
            out.append(line)
    return out


def check_notes(root: Path) -> list[str]:
    notes_root = root / NOTES_DIR
    if not notes_root.is_dir():
        return [f"{NOTES_DIR}/: 目录不存在"]

    problems: list[str] = []

    for entry in sorted(notes_root.iterdir()):
        if entry.is_dir():
            if entry.name not in LIFECYCLES and entry.name != ARCHIVE:
                problems.append(f"{NOTES_DIR}/{entry.name}/: 未知生命周期；允许 "
                                f"{', '.join(LIFECYCLES)} 与 {ARCHIVE}")
        elif entry.name == "INDEX.md":
            problems.append(f"{NOTES_DIR}/INDEX.md: 不建条目索引，目录树就是工作清单")
        elif entry.suffix == ".md" and entry.name != LIFECYCLE_README:
            problems.append(f"{NOTES_DIR}/{entry.name}: 根目录只允许 README.md")

    for lifecycle in (*LIFECYCLES, ARCHIVE):
        lifecycle_root = notes_root / lifecycle
        if not lifecycle_root.is_dir():
            continue
        for path in sorted(lifecycle_root.rglob("*.md")):
            rel = path.relative_to(root)
            if path.name == LIFECYCLE_README and path.parent == lifecycle_root:
                continue
            parts = path.relative_to(lifecycle_root).parts
            if len(parts) != 2:
                problems.append(f"{rel}: 路径必须是 {{lifecycle}}/{{class}}/文件.md")
                continue
            note_class, filename = parts
            if note_class not in CLASSES:
                problems.append(f"{rel}: 未知分类 {note_class!r}；允许 {', '.join(CLASSES)}")
                continue
            if not NOTE_FILENAME.match(filename):
                problems.append(f"{rel}: 文件名必须是 yyyy-mm-dd-topic.md")
                continue
            problems.extend(_check_note_file(root, path, lifecycle))

    return problems


def _check_note_file(root: Path, path: Path, lifecycle: str) -> list[str]:
    rel = path.relative_to(root)
    try:
        raw = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return [f"{rel}: 不是合法 UTF-8"]
    lines = raw.splitlines()
    problems: list[str] = []

    if not lines or not NOTE_TITLE.match(lines[0]):
        problems.append(f"{rel}:1: 首行必须是 '# Agent Note: <标题>'")
    if len(lines) < 2 or lines[1] != "":
        problems.append(f"{rel}:2: 第 2 行必须是空行")
    status = lines[2] if len(lines) > 2 else ""
    pattern = STATUS_PATTERNS[lifecycle]
    if not pattern.match(status):
        problems.append(
            f"{rel}:3: 状态行与目录 {lifecycle} 不符，实际 {status!r}；"
            f"期望 {_status_hint(lifecycle)}"
        )

    prose = strip_fenced_blocks(lines)
    headings = [line.rstrip() for line in prose if line.startswith("## ")]
    for required in REQUIRED_HEADINGS[lifecycle]:
        count = headings.count(required)
        if count == 0:
            problems.append(f"{rel}: 缺少必需章节 {required!r}")
        elif count > 1:
            problems.append(f"{rel}: 章节 {required!r} 出现 {count} 次，只能一次")

    if lifecycle == "implemented":
        for heading in headings:
            if BANNED_IN_IMPLEMENTED.match(heading):
                problems.append(
                    f"{rel}: implemented Note 不能保留提案期章节 {heading!r}，"
                    f"请改写成 '## Decision' 或 '## Consequences'"
                )
    return problems


def _status_hint(lifecycle: str) -> str:
    return {
        "proposed": "'Status: proposed'",
        "implemented": "'Status: implemented'",
        "rejected": "'Status: rejected — <一行理由>'",
        ARCHIVE: "'Status: implemented'",
    }[lifecycle]


# ── Markdown 站内链接 ────────────────────────────────────────────────────────

SKIP_DIR_NAMES = {"node_modules", ".venv", ".worktrees", ".git", "__pycache__", ".idea"}
# 历史快照、抓取件、已发布内容资产：不参与链接检查（见设计文档 §5.4）
SKIP_SUBTREES = (
    "docs/archived",
    "docs/nightly/reports",
    "docs/articles",
    "backend/tests/fixtures",
)
MD_SCAN_ROOTS = (".agents", "docs", "openspec", "skills")
SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
LINK = re.compile(r"!?\[[^\]]*\]\(\s*([^)\s]+?)(?:\s+\"[^\"]*\")?\s*\)")
INLINE_CODE = re.compile(r"`[^`]*`")
HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
EXPLICIT_ANCHOR = re.compile(r"<a\s+(?:id|name)=\"([^\"]+)\"")


def iter_markdown(root: Path):
    seen: set[Path] = set()

    for path in sorted(root.glob("*.md")):
        seen.add(path)
        yield path
    for name in MD_SCAN_ROOTS:
        base = root / name
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*.md")):
            if path in seen:
                continue
            if any(part in SKIP_DIR_NAMES for part in path.parts):
                continue
            rel = path.relative_to(root).as_posix()
            if any(rel.startswith(sub + "/") for sub in SKIP_SUBTREES):
                continue
            seen.add(path)
            yield path


def github_slug(text: str) -> str:
    slug = []
    for ch in text.lower():
        if ch.isalnum() or ch in "_-":
            slug.append(ch)
        elif ch == " ":
            slug.append("-")
    return "".join(slug)


def anchors_of(text: str) -> set[str]:
    anchors: set[str] = set()
    occurrences: dict[str, int] = {}
    in_fence = False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = HEADING.match(line)
        if match:
            title = re.sub(r"[*_]{1,3}(.+?)[*_]{1,3}", r"\1", match.group(2))
            title = INLINE_CODE.sub("", title)
            title = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", title)
            base = github_slug(title.strip())
            candidate, suffix = base, occurrences.get(base, 0)
            while candidate in anchors:
                suffix += 1
                candidate = f"{base}-{suffix}"
            occurrences[base] = suffix
            anchors.add(candidate)
        for explicit in EXPLICIT_ANCHOR.finditer(line):
            anchors.add(explicit.group(1))
    return anchors


def check_links(root: Path) -> list[str]:
    problems: list[str] = []
    anchor_cache: dict[Path, set[str]] = {}

    for path in iter_markdown(root):
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            problems.append(f"{path.relative_to(root)}: 不是合法 UTF-8")
            continue
        rel = path.relative_to(root)
        in_fence = False
        for lineno, line in enumerate(text.splitlines(), 1):
            if line.lstrip().startswith("```"):
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            for match in LINK.finditer(INLINE_CODE.sub("", line)):
                url = match.group(1).strip()
                if not url or SCHEME.match(url):
                    continue
                target, _, fragment = url.partition("#")
                if not target:
                    if fragment and fragment not in _anchors(path, anchor_cache):
                        problems.append(
                            f"{rel}:{lineno}: 锚点 #{fragment} 在本文件中不存在"
                        )
                    continue
                resolved = (path.parent / target).resolve()
                if not resolved.exists():
                    problems.append(f"{rel}:{lineno}: 链接目标不存在 {url}")
                    continue
                if fragment and resolved.is_file() and resolved.suffix == ".md":
                    if fragment not in _anchors(resolved, anchor_cache):
                        problems.append(
                            f"{rel}:{lineno}: 锚点 #{fragment} 在 {target} 中不存在"
                        )
    return problems


def _anchors(path: Path, cache: dict[Path, set[str]]) -> set[str]:
    if path not in cache:
        cache[path] = anchors_of(path.read_text(encoding="utf-8"))
    return cache[path]


# ── 父级模块索引 ─────────────────────────────────────────────────────────────

INDEXES = {
    Path("backend/app/README.md"): Path("backend/app"),
    Path("frontend/src/README.md"): Path("frontend/src"),
}
REQUIRED_INDEX_SECTIONS = ("## 接口与依赖", "## 验证")


def check_readme(root: Path) -> list[str]:
    problems: list[str] = []
    for index_rel, module_dir in INDEXES.items():
        index_path = root / index_rel
        if not index_path.is_file():
            problems.append(f"{index_rel}: 缺少父级模块索引")
            continue
        text = index_path.read_text(encoding="utf-8")
        for section in REQUIRED_INDEX_SECTIONS:
            if section not in text:
                problems.append(f"{index_rel}: 缺少章节 {section!r}")

        listed: set[str] = set()
        for match in LINK.finditer(INLINE_CODE.sub("", text)):
            target = match.group(1).strip()
            if not target or SCHEME.match(target):
                continue
            resolved = (index_path.parent / target.split("#")[0]).resolve()
            if resolved.is_dir():
                listed.add(resolved.name)

        on_disk = {
            child.name
            for child in (root / module_dir).iterdir()
            if child.is_dir() and not child.name.startswith((".", "__"))
        }
        for missing in sorted(on_disk - listed):
            problems.append(
                f"{index_rel}: 漏列子模块 {missing}/（磁盘存在但索引里没有）"
            )
        for extra in sorted(listed - on_disk):
            problems.append(
                f"{index_rel}: 多列子模块 {extra}（索引里有但磁盘上不存在）"
            )
    return problems


# ── 提交信息 ─────────────────────────────────────────────────────────────────

COMMIT_TYPES = (
    "feat", "fix", "docs", "chore", "refactor", "perf",
    "test", "build", "ci", "revert", "style", "merge", "specs",
)
SUMMARY_MAX = 50
SUBJECT = re.compile(r"^([a-z]+)(?:\(([a-z0-9][a-z0-9/-]*)\))?!?: (.+)$")
AUTO_GENERATED = re.compile(r"^(?:Merge |Revert \"|fixup! |squash! |amend! )")
CJK = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")
TRAILING_PUNCT = re.compile(r"[。．.]$")
COMMIT_FORMAT = "<类型>[(<范围>)]: <中文摘要>"


def check_commit_message(message: str) -> list[str]:
    lines = [ln for ln in message.replace("\r\n", "\n").split("\n")
             if not ln.startswith("#")]
    while lines and lines[0].strip() == "":
        lines.pop(0)
    if not lines:
        return [f"提交信息为空，应为 {COMMIT_FORMAT}"]

    subject = lines[0].strip()
    if AUTO_GENERATED.match(subject):
        return []

    problems: list[str] = []
    match = SUBJECT.match(subject)
    if not match:
        return [_shape_problem(subject)]

    ctype, scope, summary = match.group(1), match.group(2), match.group(3).strip()
    if ctype not in COMMIT_TYPES:
        problems.append(f"未知类型 {ctype!r}；可用：{'、'.join(COMMIT_TYPES)}")
    if not summary:
        problems.append("摘要为空")
    else:
        length = len(summary)
        if length > SUMMARY_MAX:
            problems.append(f"摘要 {length} 字，上限 {SUMMARY_MAX}")
        if not CJK.search(summary):
            problems.append("摘要用中文写")
        if TRAILING_PUNCT.search(summary):
            problems.append("摘要结尾不要加句号")
    if scope is not None and not re.fullmatch(r"[a-z0-9][a-z0-9/-]*", scope):
        problems.append(f"范围 {scope!r} 只能用小写字母、数字、连字符和斜杠")

    rest = lines[1:]
    if rest and rest[0].strip() != "":
        problems.append("摘要与正文之间要空一行")
    return problems


def _shape_problem(subject: str) -> str:
    if "：" in subject and ":" not in subject:
        return ("冒号要用半角 ':'，且前面必须是类型，"
                f"如 feat(booking): 摘要；实际 {subject!r}")
    if ":" not in subject:
        return f"缺少「类型: 」，应为 {COMMIT_FORMAT}，实际 {subject!r}"
    head = subject.split(":", 1)[0]
    ctype = head.split("(", 1)[0]
    if ctype not in COMMIT_TYPES:
        return f"未知类型 {ctype!r}；可用：{'、'.join(COMMIT_TYPES)}"
    if ":" in subject and not subject.split(":", 1)[1].startswith(" "):
        return f"冒号后要有空格，应为 {COMMIT_FORMAT}"
    return f"格式不符，应为 {COMMIT_FORMAT}，实际 {subject!r}"


def commit_range_subjects(root: Path, commit_range: str) -> list[tuple[str, str]]:
    """只取 first-parent 链上的非合并提交（设计文档 §5.5）。"""
    base, _, head = commit_range.partition("..")
    if not head:
        base, head = f"{commit_range}^", "HEAD"
    result = subprocess.run(
        ["git", "rev-list", "--first-parent", "--no-merges", f"{base}..{head}"],
        cwd=root, capture_output=True, text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "git rev-list 失败")
    subjects: list[tuple[str, str]] = []
    for sha in result.stdout.split():
        msg = subprocess.run(
            ["git", "log", "-1", "--format=%B", sha],
            cwd=root, capture_output=True, text=True, check=True,
        ).stdout
        subjects.append((sha[:8], msg))
    return subjects


# ── CLI ──────────────────────────────────────────────────────────────────────

CHECKS = (("Agent Notes", check_notes), ("Markdown 链接", check_links),
          ("模块索引", check_readme))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="仓库治理门禁（不联网、不写文件）",
    )
    parser.add_argument("--root", default=".", help="仓库根目录，默认当前目录")
    parser.add_argument("--commit-file", help="校验该文件里的提交信息（git 钩子用）")
    parser.add_argument("--commit-range", help="校验 base..HEAD 的提交信息（first-parent）")
    parser.add_argument("--quiet", action="store_true", help="通过时不打印 PASS 行")
    args = parser.parse_args(argv)

    if args.commit_file and args.commit_range:
        parser.error("--commit-file 与 --commit-range 互斥")

    root = Path(args.root).resolve()
    failures: list[str] = []

    if args.commit_file:
        text = Path(args.commit_file).read_text(encoding="utf-8")
        problems = check_commit_message(text)
        if problems:
            failures.append("提交信息")
            print("提交信息不符规范：", file=sys.stderr)
            for problem in problems:
                print(f"  - {problem}", file=sys.stderr)
            print(f"\n格式：{COMMIT_FORMAT}\n示例：feat(booking): 记账支持显式清空服务日期",
                  file=sys.stderr)
        elif not args.quiet:
            print("PASS 提交信息")

    if args.commit_range:
        try:
            subjects = commit_range_subjects(root, args.commit_range)
        except RuntimeError as error:
            print(f"提交范围检查失败：{error}", file=sys.stderr)
            return 1
        bad = 0
        for sha, message in subjects:
            problems = check_commit_message(message)
            if problems:
                bad += 1
                head = message.strip().splitlines()[0] if message.strip() else "(空)"
                print(f"  {sha} {head}", file=sys.stderr)
                for problem in problems:
                    print(f"      - {problem}", file=sys.stderr)
        if bad:
            failures.append("提交信息")
        elif not args.quiet:
            print(f"PASS 提交信息（{len(subjects)} 个提交）")

    if not args.commit_file and not args.commit_range:
        for name, check in CHECKS:
            problems = check(root)
            if problems:
                failures.append(name)
                print(f"{name} 违规：", file=sys.stderr)
                for problem in problems:
                    print(f"  - {problem}", file=sys.stderr)
            elif not args.quiet:
                print(f"PASS {name}")

    if failures:
        print(f"check_governance: FAIL（{', '.join(failures)}）", file=sys.stderr)
        return 1
    if not args.quiet:
        print("check_governance: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
