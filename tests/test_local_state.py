"""Tests for takemyset.cloud.local_state passphrase round-trip."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from takemyset.cloud import local_state as ls


@pytest.fixture
def _fake_home(tmp_path, monkeypatch):
    monkeypatch.setattr(ls.Path, "home", lambda: tmp_path)
    return tmp_path


class TestPassphraseRoundTrip:

    def test_set_and_get(self, _fake_home):
        ls.update_cloud_state(gist_id="abc123", passphrase="dev42x9")
        state = ls.load_cloud_state()
        assert state["gist_id"] == "abc123"
        assert state["passphrase"] == "dev42x9"
        assert ls.get_passphrase() == "dev42x9"

    def test_clear_with_none(self, _fake_home):
        ls.update_cloud_state(gist_id="abc123", passphrase="dev42x9")
        ls.update_cloud_state(passphrase=None)
        assert "passphrase" not in ls.load_cloud_state()
        assert ls.get_passphrase() is None

    def test_clear_with_empty_string(self, _fake_home):
        ls.update_cloud_state(gist_id="abc", passphrase="dev42x9")
        ls.update_cloud_state(passphrase="")
        assert "passphrase" not in ls.load_cloud_state()
        assert ls.get_passphrase() is None

    def test_omitting_passphrase_preserves_existing(self, _fake_home):
        ls.update_cloud_state(gist_id="abc", passphrase="dev42x9")
        ls.update_cloud_state(last_push_at="2026-04-23T00:00:00Z")
        state = ls.load_cloud_state()
        assert state["passphrase"] == "dev42x9"
        assert state["last_push_at"] == "2026-04-23T00:00:00Z"

    def test_load_legacy_state_without_passphrase(self, _fake_home):
        # Simulate an older version writing state without the field.
        d = _fake_home / ".takemyset"
        d.mkdir()
        (d / "cloud_state.json").write_text(
            json.dumps({"gist_id": "legacy", "device_id": "host/Windows"}),
            encoding="utf-8",
        )
        assert ls.get_passphrase() is None
        assert ls.load_cloud_state()["gist_id"] == "legacy"

    def test_get_passphrase_when_state_missing(self, _fake_home):
        assert ls.get_passphrase() is None
