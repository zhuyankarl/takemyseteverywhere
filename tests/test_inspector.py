"""Tests for Inspector."""

import base64
import hashlib
import pytest
from pathlib import Path
from takemyset.core.models import SetupItem, SetupBundle
from takemyset.core.inspector import Inspector, EXPECTED_TYPES


def _item(id, type_, source="claude", content=b"content"):
    sha = hashlib.sha256(content).hexdigest()
    return SetupItem(
        id=id, type=type_, source=source,
        target_path=f"{source}://{type_}/{id}.md",
        content_b64=base64.b64encode(content).decode(),
        sha256=sha,
    )


def test_summary_counts():
    bundle = SetupBundle(items=[
        _item("r1", "rule"),
        _item("r2", "rule"),
        _item("s1", "skill"),
    ])
    inspector = Inspector(bundle)
    rows = inspector.summary()
    rule_rows = [r for r in rows if r.item_type == "rule"]
    assert sum(r.count for r in rule_rows) == 2


def test_missing_type_warnings():
    # 只有 rule，其余类型缺失
    bundle = SetupBundle(items=[_item("r1", "rule")])
    inspector = Inspector(bundle)
    warnings = inspector.missing_type_warnings()
    missing = {w.split("'")[1] for w in warnings}
    assert "memory" in missing
    assert "skill" in missing
    assert "rule" not in missing


def test_no_warnings_when_all_present():
    items = [_item(f"item_{t}", t) for t in EXPECTED_TYPES]
    inspector = Inspector(SetupBundle(items=items))
    assert inspector.missing_type_warnings() == []


def test_list_by_type():
    bundle = SetupBundle(items=[
        _item("r1", "rule"),
        _item("s1", "skill"),
        _item("r2", "rule"),
    ])
    inspector = Inspector(bundle)
    assert len(inspector.list_by_type("rule")) == 2
    assert len(inspector.list_by_type("skill")) == 1
    assert len(inspector.list_by_type("agent")) == 0


def test_preview_text_item():
    content = b"# My Rule\nDo this."
    bundle = SetupBundle(items=[_item("r1", "rule", content=content)])
    inspector = Inspector(bundle)
    preview = inspector.preview("r1")
    assert "# My Rule" in preview
    assert "claude://rule/r1.md" in preview


def test_preview_zip_item():
    item = SetupItem(
        id="big1", type="skill", source="claude",
        target_path="claude://skills/big/SKILL.md",
        content_b64=None,
        sha256="abc",
        zip_path="claude/skills/big/SKILL.md",
    )
    inspector = Inspector(SetupBundle(items=[item]))
    preview = inspector.preview("big1")
    assert "zip" in preview.lower()


def test_preview_not_found():
    inspector = Inspector(SetupBundle(items=[]))
    assert "not found" in inspector.preview("nonexistent")


def test_export_report(tmp_path):
    bundle = SetupBundle(items=[_item("r1", "rule"), _item("s1", "skill")])
    inspector = Inspector(bundle)
    out = tmp_path / "report.md"
    inspector.export_report(out)
    text = out.read_text(encoding="utf-8")
    assert "# AI Setup Inspect Report" in text
    assert "rule" in text
    assert "skill" in text
