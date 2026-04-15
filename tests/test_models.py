"""Tests for core models and BundleSerializer."""

import base64
import hashlib
import json
import pytest
from takemyset.core.models import (
    SetupItem, SetupBundle, BundleSerializer, make_item_from_file, LARGE_FILE_THRESHOLD
)
from pathlib import Path
import tempfile


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def test_setup_item_roundtrip():
    content = b"hello rule"
    item = SetupItem(
        id="test_1",
        type="rule",
        source="claude",
        target_path="claude://rules/test.md",
        source_absolute_path="/home/user/.claude/rules/test.md",
        content_b64=base64.b64encode(content).decode(),
        sha256=_sha(content),
    )
    d = item.to_dict()
    restored = SetupItem.from_dict(d)
    assert restored.id == item.id
    assert restored.content_b64 == item.content_b64


def test_bundle_serializer_roundtrip():
    content = b"skill content"
    item = SetupItem(
        id="skill_1",
        type="skill",
        source="claude",
        target_path="claude://skills/mySkill/SKILL.md",
        content_b64=base64.b64encode(content).decode(),
        sha256=_sha(content),
    )
    bundle = SetupBundle(items=[item])
    json_text = BundleSerializer.to_json(bundle)
    restored = BundleSerializer.from_json(json_text)
    assert restored.schema_version == "1.0"
    assert len(restored.items) == 1
    assert restored.items[0].id == "skill_1"


def test_bundle_serializer_verify_ok():
    content = b"memory data"
    item = SetupItem(
        id="mem_1", type="memory", source="claude",
        target_path="claude://memories/mem.md",
        content_b64=base64.b64encode(content).decode(),
        sha256=_sha(content),
    )
    assert BundleSerializer.verify_item(item) is True


def test_bundle_serializer_verify_fail():
    content = b"memory data"
    item = SetupItem(
        id="mem_2", type="memory", source="claude",
        target_path="claude://memories/mem.md",
        content_b64=base64.b64encode(content).decode(),
        sha256="deadbeef" * 8,  # wrong
    )
    assert BundleSerializer.verify_item(item) is False


def test_make_item_small_file(tmp_path):
    f = tmp_path / "test.md"
    f.write_bytes(b"# Rule\ncontent here")
    item = make_item_from_file("r1", "rule", "claude", "claude://rules/test.md", f)
    assert item.content_b64 is not None
    assert item.zip_path is None
    assert BundleSerializer.verify_item(item)


def test_make_item_large_file(tmp_path):
    f = tmp_path / "big.md"
    f.write_bytes(b"x" * (LARGE_FILE_THRESHOLD + 1))
    item = make_item_from_file("big1", "rule", "claude", "claude://rules/big.md", f)
    assert item.content_b64 is None
    assert item.zip_path is None  # 由 BundlePacker 填充
