"""Tests for CodeBuddy / CodeBuddy CN snippets collectors."""

import base64
import json
from pathlib import Path
from unittest.mock import patch

import pytest

from takemyset.collectors.codebuddy_snippets import (
    CodeBuddySnippetsCollector,
    CodeBuddyCNSnippetsCollector,
)


class TestCodeBuddySnippetsCollector:
    """Tests for CodeBuddySnippetsCollector."""

    def test_empty_dir(self, tmp_path):
        """snippets 目录存在但为空 → 返回空列表。"""
        snippets = tmp_path / "snippets"
        snippets.mkdir()
        with patch.object(
            CodeBuddySnippetsCollector, "collect",
            wraps=CodeBuddySnippetsCollector().collect,
        ):
            from takemyset.collectors import codebuddy_snippets
            with patch.object(codebuddy_snippets, "_codebuddy_user_dir", return_value=tmp_path):
                c = CodeBuddySnippetsCollector()
                items = c.collect()
        assert items == []

    def test_no_snippets_dir(self, tmp_path):
        """snippets 目录不存在 → 返回空列表。"""
        from takemyset.collectors import codebuddy_snippets
        with patch.object(codebuddy_snippets, "_codebuddy_user_dir", return_value=tmp_path):
            c = CodeBuddySnippetsCollector()
            items = c.collect()
        assert items == []

    def test_collects_json_files(self, tmp_path):
        """正常采集 .json 片段文件。"""
        snippets = tmp_path / "snippets"
        snippets.mkdir()

        # 创建两个 snippet 文件
        (snippets / "python.json").write_text(
            json.dumps({"Print": {"prefix": "print", "body": "print($1)"}}),
            encoding="utf-8",
        )
        (snippets / "javascript.json").write_text(
            json.dumps({"Log": {"prefix": "log", "body": "console.log($1)"}}),
            encoding="utf-8",
        )
        # 非 .json 文件应被忽略
        (snippets / "readme.txt").write_text("not a snippet", encoding="utf-8")

        from takemyset.collectors import codebuddy_snippets
        with patch.object(codebuddy_snippets, "_codebuddy_user_dir", return_value=tmp_path):
            c = CodeBuddySnippetsCollector()
            items = c.collect()

        assert len(items) == 2
        assert items[0].id == "codebuddy_snippet_javascript"
        assert items[0].target_path == "codebuddy-user://snippets/javascript.json"
        assert items[0].source == "codebuddy"
        assert items[0].type == "rule"
        assert items[1].id == "codebuddy_snippet_python"


class TestCodeBuddyCNSnippetsCollector:
    """Tests for CodeBuddyCNSnippetsCollector."""

    def test_no_snippets_dir(self, tmp_path):
        from takemyset.collectors import codebuddy_snippets
        with patch.object(codebuddy_snippets, "_codebuddy_cn_user_dir", return_value=tmp_path):
            c = CodeBuddyCNSnippetsCollector()
            items = c.collect()
        assert items == []

    def test_collects_cn_snippets(self, tmp_path):
        snippets = tmp_path / "snippets"
        snippets.mkdir()
        (snippets / "python.json").write_text('{"test": "data"}', encoding="utf-8")

        from takemyset.collectors import codebuddy_snippets
        with patch.object(codebuddy_snippets, "_codebuddy_cn_user_dir", return_value=tmp_path):
            c = CodeBuddyCNSnippetsCollector()
            items = c.collect()

        assert len(items) == 1
        assert items[0].id == "codebuddy_cn_snippet_python"
        assert items[0].target_path == "codebuddy-cn-user://snippets/python.json"
        assert items[0].source == "codebuddy-cn"
