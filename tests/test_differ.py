"""Tests for the Differ module."""

import hashlib
import base64

import pytest

from takemyset.core.models import SetupBundle, SetupItem
from takemyset.core.differ import Differ, DiffReport


def _make_item(target_path: str, content: str, source: str = "test") -> SetupItem:
    """创建一个测试用 SetupItem。"""
    raw = content.encode("utf-8")
    return SetupItem(
        id=target_path.replace("://", "_").replace("/", "_"),
        type="rule",
        source=source,
        target_path=target_path,
        content_b64=base64.b64encode(raw).decode(),
        sha256=hashlib.sha256(raw).hexdigest(),
    )


class TestDiffer:
    """Tests for Differ.diff()."""

    def test_identical_bundles(self):
        """两个完全相同的 bundle → 全部 unchanged。"""
        items = [
            _make_item("test://a.md", "hello"),
            _make_item("test://b.md", "world"),
        ]
        current = SetupBundle(items=list(items))
        snapshot = SetupBundle(items=list(items))

        report = Differ(current, snapshot).diff()
        assert report.counts == {"unchanged": 2}

    def test_added_items(self):
        """current 有而 snapshot 没有的 → added。"""
        current = SetupBundle(items=[
            _make_item("test://a.md", "hello"),
            _make_item("test://b.md", "world"),
        ])
        snapshot = SetupBundle(items=[
            _make_item("test://a.md", "hello"),
        ])

        report = Differ(current, snapshot).diff()
        assert report.counts.get("added") == 1
        assert report.counts.get("unchanged") == 1

    def test_removed_items(self):
        """snapshot 有而 current 没有的 → removed。"""
        current = SetupBundle(items=[
            _make_item("test://a.md", "hello"),
        ])
        snapshot = SetupBundle(items=[
            _make_item("test://a.md", "hello"),
            _make_item("test://b.md", "world"),
        ])

        report = Differ(current, snapshot).diff()
        assert report.counts.get("removed") == 1
        assert report.counts.get("unchanged") == 1

    def test_modified_items(self):
        """同一路径但内容不同 → modified。"""
        current = SetupBundle(items=[
            _make_item("test://a.md", "hello v2"),
        ])
        snapshot = SetupBundle(items=[
            _make_item("test://a.md", "hello v1"),
        ])

        report = Differ(current, snapshot).diff()
        assert report.counts == {"modified": 1}

    def test_mixed_changes(self):
        """混合场景：添加 + 删除 + 修改 + 不变。"""
        current = SetupBundle(items=[
            _make_item("test://unchanged.md", "same"),
            _make_item("test://modified.md", "new content"),
            _make_item("test://added.md", "brand new"),
        ])
        snapshot = SetupBundle(items=[
            _make_item("test://unchanged.md", "same"),
            _make_item("test://modified.md", "old content"),
            _make_item("test://removed.md", "going away"),
        ])

        report = Differ(current, snapshot).diff()
        assert report.counts.get("unchanged") == 1
        assert report.counts.get("modified") == 1
        assert report.counts.get("added") == 1
        assert report.counts.get("removed") == 1

    def test_empty_bundles(self):
        """两个空 bundle → 空报告。"""
        report = Differ(SetupBundle(), SetupBundle()).diff()
        assert report.entries == []

    def test_report_text_output(self):
        """验证报告文本生成不报错。"""
        current = SetupBundle(items=[
            _make_item("test://a.md", "hello"),
        ])
        snapshot = SetupBundle(items=[
            _make_item("test://b.md", "world"),
        ])

        report = Differ(current, snapshot).diff()
        text = report.detail_text()
        assert "Added" in text
        assert "Removed" in text

    def test_report_markdown_output(self):
        """验证 Markdown 报告生成。"""
        current = SetupBundle(items=[
            _make_item("test://a.md", "v2"),
        ])
        snapshot = SetupBundle(items=[
            _make_item("test://a.md", "v1"),
        ])

        report = Differ(current, snapshot).diff()
        md = report.to_markdown()
        assert "# Configuration Diff Report" in md
        assert "Modified" in md
