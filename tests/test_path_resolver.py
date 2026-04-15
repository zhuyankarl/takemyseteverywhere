"""Tests for PathResolver."""

import platform
import pytest
from unittest.mock import patch
from takemyset.core.path_resolver import PathResolver, ResolveError


def test_resolve_claude_on_current_platform():
    resolver = PathResolver()
    result = resolver.resolve("claude://rules/myRule.md")
    # 只验证路径以 .claude/rules/myRule.md 结尾
    assert str(result).replace("\\", "/").endswith(".claude/rules/myRule.md")


def test_resolve_home_namespace():
    resolver = PathResolver()
    result = resolver.resolve("home://.config/custom/file.json")
    assert str(result).replace("\\", "/").endswith(".config/custom/file.json")


def test_resolve_unknown_namespace_raises():
    resolver = PathResolver()
    with pytest.raises(ResolveError) as exc_info:
        resolver.resolve("unknown-tool://config.json")
    assert exc_info.value.kind == "unresolved"


def test_resolve_invalid_format_raises():
    resolver = PathResolver()
    with pytest.raises(ResolveError):
        resolver.resolve("/absolute/path/no/namespace")


def test_normalize_claude_path():
    resolver = PathResolver()
    from pathlib import Path
    import os
    claude_base = Path(os.path.expanduser("~/.claude"))
    test_path = claude_base / "rules" / "myRule.md"
    semantic = resolver.normalize(test_path)
    assert semantic == "claude://rules/myRule.md"


def test_normalize_unknown_path_falls_back_to_home():
    resolver = PathResolver()
    from pathlib import Path
    home = Path.home()
    unknown = home / "some" / "custom" / "tool" / "config.json"
    semantic = resolver.normalize(unknown)
    assert semantic.startswith("home://")


@patch("platform.system", return_value="Darwin")
def test_resolve_vscode_on_macos(mock_sys):
    resolver = PathResolver()
    resolver._os = "Darwin"
    result = resolver.resolve("vscode://User/mcp.json")
    assert "Code" in str(result) or "vscode" in str(result).lower()
