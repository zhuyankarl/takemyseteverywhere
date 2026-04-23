"""Tests for takemyset.cloud.passphrase."""

from __future__ import annotations

import pytest

from takemyset.cloud.passphrase import (
    PASSPHRASE_PREFIX,
    build_description_marker,
    parse_passphrase_from_description,
    validate_passphrase,
)


class TestValidatePassphrase:

    def test_accepts_mixed_case_alphanumeric(self):
        assert validate_passphrase("Dev42x9") == "dev42x9"

    def test_accepts_boundary_length(self):
        assert validate_passphrase("abc123") == "abc123"

    def test_rejects_too_short(self):
        with pytest.raises(ValueError, match="at least 6"):
            validate_passphrase("ab12")

    def test_rejects_letters_only(self):
        with pytest.raises(ValueError, match="at least one digit"):
            validate_passphrase("abcdef")

    def test_rejects_digits_only(self):
        with pytest.raises(ValueError, match="at least one letter"):
            validate_passphrase("123456")

    def test_rejects_punctuation(self):
        with pytest.raises(ValueError, match="ASCII letters and digits"):
            validate_passphrase("dev-42x9")

    def test_rejects_whitespace(self):
        with pytest.raises(ValueError, match="ASCII letters and digits"):
            validate_passphrase("dev 42x9")

    def test_rejects_non_ascii(self):
        with pytest.raises(ValueError, match="ASCII letters and digits"):
            validate_passphrase("中文dev42")

    def test_rejects_non_string(self):
        with pytest.raises(ValueError):
            validate_passphrase(None)  # type: ignore[arg-type]


class TestMarker:

    def test_build_description_marker(self):
        assert build_description_marker("dev42x9") == "takemyset:dev42x9"
        assert build_description_marker("dev42x9").startswith(PASSPHRASE_PREFIX)

    def test_parse_accepts_canonical(self):
        assert parse_passphrase_from_description("takemyset:dev42x9") == "dev42x9"

    def test_parse_is_case_insensitive(self):
        assert parse_passphrase_from_description("TAKEMYSET:Dev42x9") == "dev42x9"

    def test_parse_allows_trailing_text(self):
        assert (
            parse_passphrase_from_description("takemyset:dev42x9 — codebuddy sync")
            == "dev42x9"
        )

    def test_parse_rejects_wrong_prefix(self):
        assert parse_passphrase_from_description("notakemyset:dev42x9") is None

    def test_parse_rejects_empty_and_none(self):
        assert parse_passphrase_from_description("") is None
        assert parse_passphrase_from_description(None) is None

    def test_parse_rejects_prefix_without_value(self):
        assert parse_passphrase_from_description("takemyset:") is None
        assert parse_passphrase_from_description("takemyset:   ") is None


# ──────────────────────────────────────────────────────────────────────────
# CLI handler integration tests (push / pull / connect / status)
# ──────────────────────────────────────────────────────────────────────────
import argparse
import json as _json
from unittest.mock import MagicMock, patch

from takemyset.cli import cloud_commands as cc
from takemyset.cloud import local_state as ls


@pytest.fixture
def fake_home(tmp_path, monkeypatch):
    monkeypatch.setattr(ls.Path, "home", lambda: tmp_path)
    # credentials so _require_credentials passes
    ls.save_credentials("ghp_test", "tester")
    return tmp_path


def _ns(**kw):
    return argparse.Namespace(**kw)


class _FakeBackend:
    """Stand-in for GistBackend with per-test overrides."""

    def __init__(self, gist_ids_by_passphrase=None, update_desc=None):
        self.gist_ids_by_passphrase = gist_ids_by_passphrase or {}
        self.update_desc_calls: list[tuple[str, str]] = []
        self.get_file_content = MagicMock(return_value='{"schema_version": "1.0", "entries": {}}')

    def find_gist_by_passphrase(self, p):
        return list(self.gist_ids_by_passphrase.get(p, []))

    def update_gist_description(self, gid, desc):
        self.update_desc_calls.append((gid, desc))


def _patch_push(monkeypatch, backend, plan_effective=True, collected_items=None):
    """Patch all the external collaborators of cmd_cloud_push."""
    from takemyset.cloud.manifest import CloudManifest

    monkeypatch.setattr(cc, "GistBackend", lambda _tok: backend, raising=False)
    # Actually GistBackend is imported locally; patch its module path instead.
    import takemyset.cloud.gist_backend as gb
    monkeypatch.setattr(gb, "GistBackend", lambda _tok: backend)

    # Collectors + sync engine
    import takemyset.collectors as col_mod
    fake_registry = MagicMock()
    fake_registry.collect_all.return_value = collected_items or []
    monkeypatch.setattr(col_mod, "CollectorRegistry", fake_registry)

    import takemyset.cloud.sync_engine as se
    fake_plan = MagicMock()
    fake_plan.adds = []
    fake_plan.updates = []
    fake_plan.skips = []
    fake_action = MagicMock(action="add", item_id="x", reason="new")
    fake_plan.effective = [fake_action] if plan_effective else []
    monkeypatch.setattr(se, "compute_push_plan", lambda *_a, **_k: fake_plan)
    monkeypatch.setattr(se, "execute_push", lambda *_a, **_k: None)

    # restore_guide is imported deep in the handler; stub out the detector.
    import takemyset.cloud.restore_guide as rg
    monkeypatch.setattr(rg, "detect_needed_restores", lambda _src: [])


class TestCmdCloudPush:

    def test_first_push_with_passphrase_stores_state(self, fake_home, monkeypatch):
        backend = _FakeBackend(gist_ids_by_passphrase={"dev42x9": []})
        _patch_push(monkeypatch, backend)
        # After execute_push, the handler reloads state to read gist_id — simulate
        # the sync engine having written it.

        def fake_execute_push(*_a, **_k):
            ls.update_cloud_state(gist_id="new_gist_id")
        import takemyset.cloud.sync_engine as se
        monkeypatch.setattr(se, "execute_push", fake_execute_push)

        rc = cc.cmd_cloud_push(_ns(dry_run=False, passphrase="Dev42x9"))
        assert rc == 0
        state = ls.load_cloud_state()
        assert state["gist_id"] == "new_gist_id"
        assert state["passphrase"] == "dev42x9"
        assert backend.update_desc_calls == [("new_gist_id", "takemyset:dev42x9")]

    def test_repush_same_passphrase_is_idempotent(self, fake_home, monkeypatch):
        ls.update_cloud_state(gist_id="existing", passphrase="dev42x9")
        backend = _FakeBackend(gist_ids_by_passphrase={"dev42x9": ["existing"]})
        _patch_push(monkeypatch, backend)

        rc = cc.cmd_cloud_push(_ns(dry_run=False, passphrase="dev42x9"))
        assert rc == 0
        assert ls.load_cloud_state()["passphrase"] == "dev42x9"
        assert backend.update_desc_calls == [("existing", "takemyset:dev42x9")]

    def test_push_aborts_on_conflict(self, fake_home, monkeypatch, capsys):
        ls.update_cloud_state(gist_id="mine")
        backend = _FakeBackend(gist_ids_by_passphrase={"dev42x9": ["someone_else"]})
        _patch_push(monkeypatch, backend)

        rc = cc.cmd_cloud_push(_ns(dry_run=False, passphrase="dev42x9"))
        assert rc == 1
        err = capsys.readouterr().err
        assert "someone_else" in err
        assert backend.update_desc_calls == []
        # passphrase NOT stored
        assert "passphrase" not in ls.load_cloud_state()

    def test_push_reapplies_stored_passphrase(self, fake_home, monkeypatch):
        ls.update_cloud_state(gist_id="existing", passphrase="dev42x9")
        backend = _FakeBackend(gist_ids_by_passphrase={"dev42x9": ["existing"]})
        _patch_push(monkeypatch, backend)

        # No --passphrase on the CLI.
        rc = cc.cmd_cloud_push(_ns(dry_run=False, passphrase=None))
        assert rc == 0
        assert backend.update_desc_calls == [("existing", "takemyset:dev42x9")]

    def test_push_invalid_passphrase_exits(self, fake_home, monkeypatch):
        backend = _FakeBackend()
        _patch_push(monkeypatch, backend)
        with pytest.raises(SystemExit) as exc:
            cc.cmd_cloud_push(_ns(dry_run=False, passphrase="short"))
        assert exc.value.code == 1


def _patch_pull(monkeypatch, backend):
    import takemyset.cloud.gist_backend as gb
    monkeypatch.setattr(gb, "GistBackend", lambda _tok: backend)


class TestCmdCloudPull:

    def test_pull_with_unknown_passphrase(self, fake_home, monkeypatch, capsys):
        backend = _FakeBackend(gist_ids_by_passphrase={})
        _patch_pull(monkeypatch, backend)
        rc = cc.cmd_cloud_pull(_ns(passphrase="nonexistent42", passphrase_flag=None,
                                    dry_run=False, yes=True))
        assert rc == 1
        err = capsys.readouterr().err
        assert "No Gist found" in err
        assert "passphrase" not in ls.load_cloud_state()

    def test_pull_with_ambiguous_passphrase(self, fake_home, monkeypatch, capsys):
        backend = _FakeBackend(gist_ids_by_passphrase={"dev42x9": ["a", "b"]})
        _patch_pull(monkeypatch, backend)
        rc = cc.cmd_cloud_pull(_ns(passphrase="dev42x9", passphrase_flag=None,
                                    dry_run=False, yes=True))
        assert rc == 1
        err = capsys.readouterr().err
        assert "Multiple Gists" in err
        assert "passphrase" not in ls.load_cloud_state()

    def test_pull_resolves_and_persists_before_pull(self, fake_home, monkeypatch):
        # Single match. The rest of the pull pipeline is heavyweight; stub
        # it out so we only verify the resolution/persistence step.
        backend = _FakeBackend(gist_ids_by_passphrase={"dev42x9": ["resolved_id"]})
        # Make get_file_content raise so the pull aborts right after resolve;
        # we still expect state to be persisted.
        backend.get_file_content = MagicMock(side_effect=RuntimeError("stop"))
        _patch_pull(monkeypatch, backend)
        rc = cc.cmd_cloud_pull(_ns(passphrase="dev42x9", passphrase_flag=None,
                                    dry_run=False, yes=True))
        assert rc == 1
        state = ls.load_cloud_state()
        assert state["gist_id"] == "resolved_id"
        assert state["passphrase"] == "dev42x9"

    def test_pull_without_passphrase_uses_stored_gist_id(self, fake_home, monkeypatch):
        ls.update_cloud_state(gist_id="legacy_id")
        backend = _FakeBackend()
        backend.get_file_content = MagicMock(side_effect=RuntimeError("stop"))
        _patch_pull(monkeypatch, backend)
        rc = cc.cmd_cloud_pull(_ns(passphrase=None, passphrase_flag=None,
                                    dry_run=False, yes=True))
        assert rc == 1  # the RuntimeError path returns 1, that's fine; we want to confirm no passphrase lookup occurred
        # No passphrase got added
        assert "passphrase" not in ls.load_cloud_state()


class TestCmdCloudConnect:

    def test_mutually_exclusive(self, fake_home, monkeypatch, capsys):
        backend = _FakeBackend()
        _patch_pull(monkeypatch, backend)
        rc = cc.cmd_cloud_connect(_ns(gist_id="raw123", passphrase="dev42x9", yes=True))
        assert rc == 1
        assert "mutually exclusive" in capsys.readouterr().err

    def test_neither_supplied(self, fake_home, monkeypatch, capsys):
        backend = _FakeBackend()
        _patch_pull(monkeypatch, backend)
        rc = cc.cmd_cloud_connect(_ns(gist_id=None, passphrase=None, yes=True))
        assert rc == 1
        assert "either" in capsys.readouterr().err

    def test_connect_by_passphrase_stores_state(self, fake_home, monkeypatch):
        backend = _FakeBackend(gist_ids_by_passphrase={"dev42x9": ["gistABC"]})
        _patch_pull(monkeypatch, backend)
        rc = cc.cmd_cloud_connect(_ns(gist_id=None, passphrase="Dev42x9", yes=True))
        assert rc == 0
        state = ls.load_cloud_state()
        assert state["gist_id"] == "gistABC"
        assert state["passphrase"] == "dev42x9"

    def test_connect_by_passphrase_unknown(self, fake_home, monkeypatch):
        backend = _FakeBackend(gist_ids_by_passphrase={})
        _patch_pull(monkeypatch, backend)
        rc = cc.cmd_cloud_connect(_ns(gist_id=None, passphrase="nomatch42", yes=True))
        assert rc == 1
        assert "gist_id" not in ls.load_cloud_state()


class TestCmdCloudStatus:

    def test_status_shows_passphrase_when_set(self, fake_home, monkeypatch, capsys):
        ls.update_cloud_state(gist_id="abc", passphrase="dev42x9")
        backend = _FakeBackend()
        # Make the downstream manifest download fail fast so we only exercise
        # the header block (which is where the passphrase line lives).
        backend.get_file_content = MagicMock(side_effect=RuntimeError("stop"))
        _patch_pull(monkeypatch, backend)
        # Stub CollectorRegistry so the later collect call is harmless.
        import takemyset.collectors as col_mod
        fake_registry = MagicMock()
        fake_registry.collect_all.return_value = []
        monkeypatch.setattr(col_mod, "CollectorRegistry", fake_registry)
        cc.cmd_cloud_status(_ns())
        out = capsys.readouterr().out
        assert "Passphrase: dev42x9" in out

    def test_status_omits_passphrase_when_absent(self, fake_home, monkeypatch, capsys):
        ls.update_cloud_state(gist_id="abc")
        backend = _FakeBackend()
        backend.get_file_content = MagicMock(side_effect=RuntimeError("stop"))
        _patch_pull(monkeypatch, backend)
        import takemyset.collectors as col_mod
        fake_registry = MagicMock()
        fake_registry.collect_all.return_value = []
        monkeypatch.setattr(col_mod, "CollectorRegistry", fake_registry)
        cc.cmd_cloud_status(_ns())
        out = capsys.readouterr().out
        assert "Passphrase" not in out
