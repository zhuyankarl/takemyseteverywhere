"""~/.takemyset/ 本地状态管理。

管理：
  - credentials.json — GitHub token + username
  - cloud_state.json — Gist ID + 设备标识 + base manifest + 同步时间戳
"""

from __future__ import annotations

import json
import platform
import socket
from pathlib import Path
from typing import Any, Optional


def _takemyset_dir() -> Path:
    return Path.home() / ".takemyset"


def _ensure_dir() -> Path:
    d = _takemyset_dir()
    d.mkdir(parents=True, exist_ok=True)
    return d


def get_device_id() -> str:
    return f"{socket.gethostname()}/{platform.system()}"


# ── credentials ──────────────────────────────────────────────

def save_credentials(token: str, username: str) -> Path:
    d = _ensure_dir()
    path = d / "credentials.json"
    path.write_text(
        json.dumps({"github_token": token, "github_user": username},
                    ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return path


def load_credentials() -> Optional[dict]:
    path = _takemyset_dir() / "credentials.json"
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def remove_credentials() -> bool:
    path = _takemyset_dir() / "credentials.json"
    if path.exists():
        path.unlink()
        return True
    return False


# ── cloud_state ──────────────────────────────────────────────

def load_cloud_state() -> dict:
    path = _takemyset_dir() / "cloud_state.json"
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_cloud_state(state: dict) -> Path:
    d = _ensure_dir()
    path = d / "cloud_state.json"
    path.write_text(
        json.dumps(state, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return path


def update_cloud_state(**kwargs: Any) -> dict:
    state = load_cloud_state()
    # A `passphrase` key set to None or empty string explicitly clears the
    # stored value; any other key is applied as-is.
    if "passphrase" in kwargs:
        val = kwargs.pop("passphrase")
        if val is None or val == "":
            state.pop("passphrase", None)
        else:
            state["passphrase"] = val
    state.update(kwargs)
    save_cloud_state(state)
    return state


def get_passphrase() -> Optional[str]:
    """Return the stored passphrase for the current Gist, or None."""
    state = load_cloud_state()
    val = state.get("passphrase")
    if isinstance(val, str) and val:
        return val
    return None
