"""VSCode / Cursor / Windsurf MCP 配置采集器。"""

from __future__ import annotations

import json
import platform
import os
from pathlib import Path

from takemyset.collectors.base import Collector, CollectorRegistry, redact_dict
from takemyset.core.models import SetupItem


def _vscode_user_dirs() -> list[tuple[str, Path]]:
    """返回各 IDE 的 User 配置目录候选列表，(namespace, path)。"""
    system = platform.system()
    candidates = []

    def e(p: str) -> Path:
        return Path(os.path.expandvars(os.path.expanduser(p)))

    if system == "Windows":
        candidates = [
            ("vscode",    e(r"%APPDATA%\Code\User")),
            ("cursor",    e(r"%APPDATA%\Cursor\User")),
            ("windsurf",  e(r"%APPDATA%\Windsurf\User")),
        ]
    elif system == "Darwin":
        candidates = [
            ("vscode",    e("~/Library/Application Support/Code/User")),
            ("cursor",    e("~/Library/Application Support/Cursor/User")),
            ("windsurf",  e("~/Library/Application Support/Windsurf/User")),
        ]
    else:
        candidates = [
            ("vscode",    e("~/.config/Code/User")),
            ("cursor",    e("~/.config/Cursor/User")),
            ("windsurf",  e("~/.config/Windsurf/User")),
        ]
    return candidates


@CollectorRegistry.register
class VSCodeMCPCollector(Collector):
    """采集 VS Code / Cursor / Windsurf 的 MCP 服务器配置。"""

    source = "vscode"

    def collect(self) -> list[SetupItem]:
        items: list[SetupItem] = []
        for ns, user_dir in _vscode_user_dirs():
            self.source = ns
            # 候选文件：mcp.json 或 settings.json
            for fname in ("mcp.json", "settings.json"):
                fpath = user_dir / fname
                if not fpath.exists():
                    continue
                try:
                    raw = json.loads(fpath.read_text(encoding="utf-8"))
                except Exception:
                    continue

                # 判断是否含 MCP 配置
                mcp_data = None
                if fname == "mcp.json":
                    mcp_data = raw
                elif isinstance(raw, dict) and ("mcpServers" in raw or "mcp" in raw):
                    mcp_data = raw.get("mcpServers") or raw.get("mcp")

                if mcp_data is None:
                    continue

                # 脱敏后写回临时文件内容
                clean = redact_dict(mcp_data) if isinstance(mcp_data, dict) else mcp_data
                clean_bytes = json.dumps(clean, ensure_ascii=False, indent=2).encode()

                import hashlib, base64
                sha = hashlib.sha256(clean_bytes).hexdigest()
                semantic = f"{ns}://{fname}"

                items.append(SetupItem(
                    id=f"{ns}_mcp_{fname.replace('.', '_')}",
                    type="mcp",
                    source=ns,
                    target_path=semantic,
                    source_absolute_path=str(fpath),
                    content_b64=base64.b64encode(clean_bytes).decode(),
                    sha256=sha,
                    overwrite_policy="skip",
                ))
        self.source = "vscode"  # 恢复默认
        return items
