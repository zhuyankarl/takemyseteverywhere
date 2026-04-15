"""VSCode / Cursor / Windsurf 插件列表采集器。"""

from __future__ import annotations

import base64
import hashlib
import json
import platform
import subprocess
import os
from pathlib import Path

from takemyset.collectors.base import Collector, CollectorRegistry
from takemyset.core.models import SetupItem

_IDE_CMDS = [
    ("vscode",   ["code",      "--list-extensions"]),
    ("cursor",   ["cursor",    "--list-extensions"]),
    ("windsurf", ["windsurf",  "--list-extensions"]),
]

_EXTENSION_DIRS: dict[str, list[str]] = {
    "Windows": [
        r"%USERPROFILE%\.vscode\extensions",
        r"%USERPROFILE%\.cursor\extensions",
    ],
    "Darwin": [
        "~/.vscode/extensions",
        "~/.cursor/extensions",
    ],
    "Linux": [
        "~/.vscode/extensions",
        "~/.cursor/extensions",
    ],
}


def _run_list_extensions(cmd: list[str]) -> list[str] | None:
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        if result.returncode == 0:
            return [l.strip() for l in result.stdout.splitlines() if l.strip()]
    except Exception:
        pass
    return None


def _scan_extension_dir(ext_dir: Path) -> list[str]:
    if not ext_dir.exists():
        return []
    return [p.name for p in ext_dir.iterdir() if p.is_dir()]


@CollectorRegistry.register
class VSCodePluginCollector(Collector):
    source = "vscode"

    def collect(self) -> list[SetupItem]:
        items: list[SetupItem] = []
        system = platform.system()

        for ns, cmd in _IDE_CMDS:
            exts = _run_list_extensions(cmd)

            if exts is None:
                # 降级：扫描扩展目录
                dirs = _EXTENSION_DIRS.get(system, _EXTENSION_DIRS["Linux"])
                all_exts: list[str] = []
                for d in dirs:
                    all_exts.extend(_scan_extension_dir(
                        Path(os.path.expandvars(os.path.expanduser(d)))
                    ))
                exts = all_exts if all_exts else None

            if not exts:
                continue

            content = json.dumps({"extensions": exts}, ensure_ascii=False, indent=2).encode()
            sha = hashlib.sha256(content).hexdigest()
            items.append(SetupItem(
                id=f"{ns}_plugins",
                type="plugin",
                source=ns,
                target_path=f"{ns}://extensions.json",
                content_b64=base64.b64encode(content).decode(),
                sha256=sha,
                overwrite_policy="skip",
            ))

        return items
