#!/usr/bin/env python3
"""把 git 的钩子目录指向仓库内的 .githooks，让提交信息校验对每个 clone 生效。

幂等：已经指向 .githooks 时直接退出；已经指向别处时只警告，不覆盖别人的配置。
CI 容器与发布包解压目录没有 .git，跳过。

跑法：python3 scripts/install_git_hooks.py
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

HOOKS_PATH = ".githooks"
ROOT = Path(__file__).resolve().parent.parent


def git(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)


def main() -> int:
    if not (ROOT / ".git").exists():
        print("install_git_hooks: 当前目录不是 git 仓库，跳过")
        return 0

    current = git("config", "--get", "core.hooksPath").stdout.strip()
    if current == HOOKS_PATH:
        print(f"install_git_hooks: 已启用（core.hooksPath={HOOKS_PATH}）")
        return 0
    if current:
        print(
            f"install_git_hooks: core.hooksPath 已是 {current}，未改动。\n"
            f"  提交信息校验需要指向 {HOOKS_PATH}；确认无冲突后手动执行：\n"
            f"  git config core.hooksPath {HOOKS_PATH}",
            file=sys.stderr,
        )
        return 1

    result = git("config", "core.hooksPath", HOOKS_PATH)
    if result.returncode != 0:
        print(f"install_git_hooks: 设置失败：{result.stderr.strip()}", file=sys.stderr)
        return 1
    print(f"install_git_hooks: 已启用提交信息校验（{HOOKS_PATH}/commit-msg）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
