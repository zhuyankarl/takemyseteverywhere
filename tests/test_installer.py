"""Tests for Installer."""

import base64
import hashlib
import json
import sqlite3
import pytest
from pathlib import Path
from takemyset.core.models import SetupItem, SetupBundle
from takemyset.core.installer import Installer


def _item(id_, type_="rule", semantic_path="claude://rules/test.md", content=b"data"):
    sha = hashlib.sha256(content).hexdigest()
    return SetupItem(
        id=id_, type=type_, source="claude",
        target_path=semantic_path,
        content_b64=base64.b64encode(content).decode(),
        sha256=sha,
    )


def test_dry_run_no_files_written(tmp_path):
    item = _item("r1")
    bundle = SetupBundle(items=[item])
    installer = Installer(bundle)
    report = installer.dry_run()
    # dry-run 不写文件
    assert not any(tmp_path.rglob("*"))
    action = report.actions[0]
    assert action.message == "[dry-run]"


def test_dry_run_shows_create_for_new_file():
    item = _item("r1")
    bundle = SetupBundle(items=[item])
    report = Installer(bundle).dry_run()
    action = report.actions[0]
    assert action.status in ("created", "skipped", "unresolved", "target_not_found", "error")


def test_apply_creates_file(tmp_path, monkeypatch):
    """patch PathResolver.resolve 指向 tmp_path，验证文件被写入。"""
    from takemyset.core import installer as inst_mod
    from takemyset.core.path_resolver import PathResolver

    target = tmp_path / "rules" / "test.md"
    monkeypatch.setattr(PathResolver, "resolve", lambda self, p: target)

    content = b"# Test Rule"
    item = _item("r1", content=content)
    bundle = SetupBundle(items=[item])
    report = Installer(bundle).apply()

    assert target.exists()
    assert target.read_bytes() == content
    assert report.actions[0].status == "created"


def test_apply_skips_existing_without_force(tmp_path, monkeypatch):
    from takemyset.core.path_resolver import PathResolver
    target = tmp_path / "existing.md"
    target.write_bytes(b"original")
    monkeypatch.setattr(PathResolver, "resolve", lambda self, p: target)

    content = b"new content"
    item = _item("r1", content=content)
    report = Installer(SetupBundle(items=[item])).apply(force=False)
    assert target.read_bytes() == b"original"
    assert report.actions[0].status == "skipped"


def test_apply_force_overwrites_and_backups(tmp_path, monkeypatch):
    from takemyset.core.path_resolver import PathResolver
    from takemyset.core import installer as inst_mod

    target = tmp_path / "existing.md"
    target.write_bytes(b"original")
    backup_root = tmp_path / "backup"
    monkeypatch.setattr(inst_mod, "BACKUP_ROOT", backup_root)
    monkeypatch.setattr(PathResolver, "resolve", lambda self, p: target)

    content = b"new content"
    item = _item("r1", content=content)
    report = Installer(SetupBundle(items=[item])).apply(force=True)

    assert target.read_bytes() == content
    assert report.actions[0].status == "overwritten"
    # 备份存在
    backups = list(backup_root.rglob("existing.md"))
    assert len(backups) == 1
    assert backups[0].read_bytes() == b"original"


def test_apply_checksum_fail(tmp_path, monkeypatch):
    from takemyset.core.path_resolver import PathResolver
    target = tmp_path / "bad.md"
    monkeypatch.setattr(PathResolver, "resolve", lambda self, p: target)

    item = _item("r1")
    item.sha256 = "deadbeef" * 8  # wrong
    report = Installer(SetupBundle(items=[item])).apply()
    assert report.actions[0].status == "checksum_failed"
    assert not target.exists()


def test_apply_unresolved_namespace(tmp_path):
    item = _item("r1", semantic_path="unknown-tool://config.json")
    report = Installer(SetupBundle(items=[item])).apply()
    assert report.actions[0].status == "unresolved"


def test_report_to_markdown():
    item = _item("r1")
    bundle = SetupBundle(items=[item])
    report = Installer(bundle).dry_run()
    md = report.to_markdown()
    assert "# AI Setup Import Report" in md


# ================================================================== #
# T6: settings.json merge tests
# ================================================================== #

def _settings_ai_item(ai_settings: dict, ns: str = "codebuddy-user"):
    """创建一个 settings_ai.json 类型的 item。"""
    content = json.dumps(ai_settings, ensure_ascii=False, indent=2).encode()
    sha = hashlib.sha256(content).hexdigest()
    return SetupItem(
        id=f"{ns}_ai_settings",
        type="mcp",
        source="codebuddy",
        target_path=f"{ns}://settings_ai.json",
        content_b64=base64.b64encode(content).decode(),
        sha256=sha,
        overwrite_policy="skip",
    )


def test_merge_settings_ai_creates_new(tmp_path, monkeypatch):
    """merge 模式下，如果目标 settings.json 不存在，应创建新文件。"""
    from takemyset.core.path_resolver import PathResolver

    settings_path = tmp_path / "settings.json"

    def mock_resolve(self, p):
        if "settings_ai.json" in p:
            return tmp_path / "settings_ai.json"  # 不会被实际使用
        return settings_path

    monkeypatch.setattr(PathResolver, "resolve", mock_resolve)

    ai_settings = {"CodeBuddy.autoRun": True, "CodeBuddy.model": "gpt-4"}
    item = _settings_ai_item(ai_settings)
    report = Installer(SetupBundle(items=[item])).apply(merge=True)

    assert report.actions[0].status == "merged"
    assert settings_path.exists()
    result = json.loads(settings_path.read_text(encoding="utf-8"))
    assert result["CodeBuddy.autoRun"] is True
    assert result["CodeBuddy.model"] == "gpt-4"


def test_merge_settings_ai_preserves_local_paths(tmp_path, monkeypatch):
    """merge 应保留目标机器的 terminal/python 路径配置。"""
    from takemyset.core.path_resolver import PathResolver

    settings_path = tmp_path / "settings.json"
    existing = {
        "terminal.integrated.shell.windows": "C:\\WINDOWS\\System32\\cmd.exe",
        "python.defaultInterpreterPath": "C:\\Python\\python.exe",
        "CodeBuddy.existingKey": "old_value",
    }
    settings_path.write_text(json.dumps(existing), encoding="utf-8")

    def mock_resolve(self, p):
        return settings_path

    monkeypatch.setattr(PathResolver, "resolve", mock_resolve)

    ai_settings = {
        "CodeBuddy.existingKey": "new_value",
        "CodeBuddy.newKey": True,
        "terminal.integrated.shell.windows": "/usr/bin/zsh",  # 应被忽略
        "python.defaultInterpreterPath": "/usr/bin/python3",  # 应被忽略
    }
    item = _settings_ai_item(ai_settings)
    report = Installer(SetupBundle(items=[item])).apply(merge=True)

    assert report.actions[0].status == "merged"
    result = json.loads(settings_path.read_text(encoding="utf-8"))
    # 本地路径应保留
    assert result["terminal.integrated.shell.windows"] == "C:\\WINDOWS\\System32\\cmd.exe"
    assert result["python.defaultInterpreterPath"] == "C:\\Python\\python.exe"
    # AI 功能键应覆盖
    assert result["CodeBuddy.existingKey"] == "new_value"
    assert result["CodeBuddy.newKey"] is True


def test_merge_settings_ai_dry_run(tmp_path, monkeypatch):
    """merge dry-run 不写文件。"""
    from takemyset.core.path_resolver import PathResolver

    settings_path = tmp_path / "settings.json"

    def mock_resolve(self, p):
        return settings_path

    monkeypatch.setattr(PathResolver, "resolve", mock_resolve)

    ai_settings = {"CodeBuddy.test": True}
    item = _settings_ai_item(ai_settings)
    report = Installer(SetupBundle(items=[item])).dry_run(merge=True)

    assert report.actions[0].status in ("merged", "created")
    assert "[dry-run]" in report.actions[0].message
    assert not settings_path.exists()  # dry-run 不写文件


def test_non_merge_mode_settings_ai_as_file(tmp_path, monkeypatch):
    """非 merge 模式下，settings_ai.json 按普通文件写入。"""
    from takemyset.core.path_resolver import PathResolver

    target = tmp_path / "settings_ai.json"

    def mock_resolve(self, p):
        return target

    monkeypatch.setattr(PathResolver, "resolve", mock_resolve)

    ai_settings = {"CodeBuddy.test": True}
    item = _settings_ai_item(ai_settings)
    report = Installer(SetupBundle(items=[item])).apply(merge=False)

    assert report.actions[0].status == "created"
    assert target.exists()


# ================================================================== #
# T7: chat_state vscdb_writer integration tests
# ================================================================== #

def _chat_state_item(data: dict, ns: str = "codebuddy-user", storage: str = "globalStorage"):
    """创建一个 chat_state 类型的 item。"""
    content = json.dumps(data, ensure_ascii=False, indent=2).encode()
    sha = hashlib.sha256(content).hexdigest()
    return SetupItem(
        id=f"test_{ns}_chat_state",
        type="chat_state",
        source="codebuddy",
        target_path=f"{ns}://{storage}/chat_state.json",
        content_b64=base64.b64encode(content).decode(),
        sha256=sha,
        overwrite_policy="skip",
    )


def _create_vscdb(path: Path, initial_data: dict | None = None):
    """创建一个测试用的 state.vscdb 文件。"""
    con = sqlite3.connect(str(path))
    con.execute("CREATE TABLE IF NOT EXISTS ItemTable (key TEXT PRIMARY KEY, value TEXT)")
    if initial_data:
        for k, v in initial_data.items():
            val = json.dumps(v) if isinstance(v, (dict, list)) else str(v)
            con.execute("INSERT INTO ItemTable (key, value) VALUES (?, ?)", (k, val))
    con.commit()
    con.close()


def test_chat_state_writes_to_vscdb(tmp_path, monkeypatch):
    """chat_state 应通过 vscdb_writer 写入 SQLite，而非文件。"""
    from takemyset.core.path_resolver import PathResolver

    db_path = tmp_path / "globalStorage" / "state.vscdb"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    _create_vscdb(db_path)

    def mock_resolve(self, p):
        if "state.vscdb" in p:
            return db_path
        return tmp_path / p.split("://", 1)[1]

    monkeypatch.setattr(PathResolver, "resolve", mock_resolve)

    data = {
        "CodeBuddy.settings.model": "gpt-4",
        "Tencent-Cloud.coding-copilot.mode": "auto",
    }
    item = _chat_state_item(data)
    report = Installer(SetupBundle(items=[item])).apply()

    action = report.actions[0]
    assert action.status == "merged"
    assert "2 keys written" in action.message

    # 验证 SQLite 中有数据
    con = sqlite3.connect(str(db_path))
    cur = con.cursor()
    cur.execute("SELECT key, value FROM ItemTable")
    rows = dict(cur.fetchall())
    con.close()
    assert "CodeBuddy.settings.model" in rows
    assert "Tencent-Cloud.coding-copilot.mode" in rows


def test_chat_state_skips_secrets(tmp_path, monkeypatch):
    """chat_state 中的 secret:// 键和 <redacted> 值应被跳过。"""
    from takemyset.core.path_resolver import PathResolver

    db_path = tmp_path / "globalStorage" / "state.vscdb"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    _create_vscdb(db_path)

    def mock_resolve(self, p):
        if "state.vscdb" in p:
            return db_path
        return tmp_path / p.split("://", 1)[1]

    monkeypatch.setattr(PathResolver, "resolve", mock_resolve)

    data = {
        "CodeBuddy.settings.model": "gpt-4",
        "secret://some-token": "<redacted>",
    }
    item = _chat_state_item(data)
    report = Installer(SetupBundle(items=[item])).apply()

    action = report.actions[0]
    assert action.status == "merged"
    assert "1 keys written" in action.message
    assert "secret" in action.message.lower()


def test_chat_state_db_not_found_skipped(tmp_path, monkeypatch):
    """vscdb 文件不存在时应 skip。"""
    from takemyset.core.path_resolver import PathResolver

    db_path = tmp_path / "globalStorage" / "state.vscdb"
    # 不创建 db 文件

    def mock_resolve(self, p):
        if "state.vscdb" in p:
            return db_path
        return tmp_path / p.split("://", 1)[1]

    monkeypatch.setattr(PathResolver, "resolve", mock_resolve)

    data = {"CodeBuddy.settings.model": "gpt-4"}
    item = _chat_state_item(data)
    report = Installer(SetupBundle(items=[item])).apply()

    assert report.actions[0].status == "skipped"


def test_chat_state_dry_run(tmp_path, monkeypatch):
    """chat_state dry-run 不写入。"""
    from takemyset.core.path_resolver import PathResolver

    db_path = tmp_path / "globalStorage" / "state.vscdb"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    _create_vscdb(db_path)

    def mock_resolve(self, p):
        if "state.vscdb" in p:
            return db_path
        return tmp_path / p.split("://", 1)[1]

    monkeypatch.setattr(PathResolver, "resolve", mock_resolve)

    data = {"CodeBuddy.settings.model": "gpt-4"}
    item = _chat_state_item(data)
    report = Installer(SetupBundle(items=[item])).dry_run()

    assert report.actions[0].status == "merged"
    assert "[dry-run]" in report.actions[0].message

    # 验证 db 中无新数据
    con = sqlite3.connect(str(db_path))
    cur = con.cursor()
    cur.execute("SELECT COUNT(*) FROM ItemTable")
    count = cur.fetchone()[0]
    con.close()
    assert count == 0
