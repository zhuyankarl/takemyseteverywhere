"""Tests for BundlePacker."""

import json
import pytest
from pathlib import Path
from takemyset.core.models import SetupItem, LARGE_FILE_THRESHOLD, make_item_from_file
from takemyset.core.packer import BundlePacker


def test_pack_small_files(tmp_path):
    src = tmp_path / "rule.md"
    src.write_bytes(b"# Rule content")
    item = make_item_from_file("r1", "rule", "claude", "claude://rules/rule.md", src)

    json_path, zip_path = BundlePacker.pack([item], tmp_path / "out")
    assert json_path.exists()
    assert zip_path is None

    import json as _json
    data = _json.loads(json_path.read_text())
    assert data["schema_version"] == "1.0"
    assert len(data["items"]) == 1


def test_pack_large_file_creates_zip(tmp_path):
    src = tmp_path / "big.md"
    src.write_bytes(b"x" * (LARGE_FILE_THRESHOLD + 100))
    item = make_item_from_file("big1", "skill", "claude", "claude://skills/big/big.md", src)
    assert item.content_b64 is None

    json_path, zip_path = BundlePacker.pack([item], tmp_path / "out")
    assert zip_path is not None
    assert zip_path.exists()

    import json as _json
    data = _json.loads(json_path.read_text())
    assert data["items"][0]["zip_path"] is not None
