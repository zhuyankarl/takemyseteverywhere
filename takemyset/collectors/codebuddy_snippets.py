"""CodeBuddy / CodeBuddy CN 用户代码片段（snippets）采集器。

代码片段位于 User/snippets/ 目录下，每个 .json 文件为一组代码片段。
"""

from __future__ import annotations

import os
import platform
from pathlib import Path

from takemyset.collectors.base import Collector, CollectorRegistry


def _codebuddy_user_dir() -> Path:
    """返回 CodeBuddy (国际版) User 目录。"""
    system = platform.system()
    e = lambda p: Path(os.path.expandvars(os.path.expanduser(p)))
    if system == "Windows":
        return e(r"%APPDATA%\CodeBuddy\User")
    elif system == "Darwin":
        return e("~/Library/Application Support/CodeBuddy/User")
    else:
        return e("~/.config/CodeBuddy/User")


def _codebuddy_cn_user_dir() -> Path:
    """返回 CodeBuddy CN (中国版) User 目录。"""
    system = platform.system()
    e = lambda p: Path(os.path.expandvars(os.path.expanduser(p)))
    if system == "Windows":
        return e(r"%APPDATA%\CodeBuddy CN\User")
    elif system == "Darwin":
        return e("~/Library/Application Support/CodeBuddy CN/User")
    else:
        return e("~/.config/CodeBuddy CN/User")


@CollectorRegistry.register
class CodeBuddySnippetsCollector(Collector):
    """采集 CodeBuddy (国际版) 的用户代码片段。"""

    source = "codebuddy"

    def collect(self):
        snippets_dir = _codebuddy_user_dir() / "snippets"
        if not snippets_dir.exists():
            return []

        items = []
        for f in sorted(snippets_dir.iterdir()):
            if f.is_file() and f.suffix == ".json":
                try:
                    item = self._make_item(
                        item_id=f"codebuddy_snippet_{f.stem}",
                        item_type="rule",  # snippets 归类为 rule（配置类）
                        target_path=f"codebuddy-user://snippets/{f.name}",
                        absolute_path=f,
                        overwrite_policy="skip",
                    )
                    items.append(item)
                except Exception as e:
                    print(f"[warn] CodeBuddySnippetsCollector: skip {f.name}: {e}")
        return items


@CollectorRegistry.register
class CodeBuddyCNSnippetsCollector(Collector):
    """采集 CodeBuddy CN (中国版) 的用户代码片段。"""

    source = "codebuddy-cn"

    def collect(self):
        snippets_dir = _codebuddy_cn_user_dir() / "snippets"
        if not snippets_dir.exists():
            return []

        items = []
        for f in sorted(snippets_dir.iterdir()):
            if f.is_file() and f.suffix == ".json":
                try:
                    item = self._make_item(
                        item_id=f"codebuddy_cn_snippet_{f.stem}",
                        item_type="rule",
                        target_path=f"codebuddy-cn-user://snippets/{f.name}",
                        absolute_path=f,
                        overwrite_policy="skip",
                    )
                    items.append(item)
                except Exception as e:
                    print(f"[warn] CodeBuddyCNSnippetsCollector: skip {f.name}: {e}")
        return items
