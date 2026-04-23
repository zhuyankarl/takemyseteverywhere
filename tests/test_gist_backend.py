"""GistBackend mock tests."""

from __future__ import annotations

import json
from unittest.mock import patch, MagicMock

import pytest

from takemyset.cloud.gist_backend import GistBackend, GistError

_MOCK_TARGET = "takemyset.cloud.gist_backend.requests.request"


class TestValidateToken:

    def test_valid_token(self):
        backend = GistBackend("ghp_valid")
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"login": "testuser"}

        with patch(_MOCK_TARGET, return_value=mock_resp):
            username = backend.validate_token()
        assert username == "testuser"

    def test_invalid_token(self):
        backend = GistBackend("bad_token")
        mock_resp = MagicMock()
        mock_resp.status_code = 401

        with patch(_MOCK_TARGET, return_value=mock_resp):
            with pytest.raises(GistError, match="401"):
                backend.validate_token()


class TestCreateGist:

    def test_create_success(self):
        backend = GistBackend("ghp_valid")
        mock_resp = MagicMock()
        mock_resp.status_code = 201
        mock_resp.json.return_value = {"id": "gist123", "html_url": "https://gist.github.com/gist123"}

        with patch(_MOCK_TARGET, return_value=mock_resp) as mock_req:
            result = backend.create_gist({"manifest.json": '{"entries": {}}'})

        assert result["id"] == "gist123"
        call_kwargs = mock_req.call_args
        payload = call_kwargs.kwargs.get("json") or call_kwargs[1].get("json")
        assert payload["public"] is False
        assert "manifest.json" in payload["files"]

    def test_create_failure(self):
        backend = GistBackend("ghp_valid")
        mock_resp = MagicMock()
        mock_resp.status_code = 422
        mock_resp.text = "Validation Failed"

        with patch(_MOCK_TARGET, return_value=mock_resp):
            with pytest.raises(GistError, match="422"):
                backend.create_gist({"file.txt": "content"})


class TestGetGist:

    def test_get_success(self):
        backend = GistBackend("ghp_valid")
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.raise_for_status = MagicMock()
        mock_resp.json.return_value = {
            "id": "gist123",
            "files": {"manifest.json": {"content": '{"entries": {}}'}}
        }

        with patch(_MOCK_TARGET, return_value=mock_resp):
            result = backend.get_gist("gist123")
        assert result["id"] == "gist123"

    def test_get_not_found(self):
        backend = GistBackend("ghp_valid")
        mock_resp = MagicMock()
        mock_resp.status_code = 404

        with patch(_MOCK_TARGET, return_value=mock_resp):
            with pytest.raises(GistError, match="not found"):
                backend.get_gist("nonexistent")


class TestUpdateGist:

    def test_update_success(self):
        backend = GistBackend("ghp_valid")
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.raise_for_status = MagicMock()
        mock_resp.json.return_value = {"id": "gist123"}

        with patch(_MOCK_TARGET, return_value=mock_resp):
            result = backend.update_gist("gist123", {"manifest.json": "updated"})
        assert result["id"] == "gist123"


class TestGetFileContent:

    def test_get_file_content(self):
        backend = GistBackend("ghp_valid")
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.raise_for_status = MagicMock()
        mock_resp.json.return_value = {
            "files": {
                "manifest.json": {"content": '{"schema_version": "1.0"}', "truncated": False},
            }
        }

        with patch(_MOCK_TARGET, return_value=mock_resp):
            content = backend.get_file_content("gist123", "manifest.json")
        assert '"schema_version"' in content

    def test_file_not_in_gist(self):
        backend = GistBackend("ghp_valid")
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.raise_for_status = MagicMock()
        mock_resp.json.return_value = {"files": {}}

        with patch(_MOCK_TARGET, return_value=mock_resp):
            content = backend.get_file_content("gist123", "nonexistent.json")
        assert content is None


def _make_list_resp(items, next_url=None):
    """Build a mocked list-Gists response."""
    resp = MagicMock()
    resp.status_code = 200
    resp.raise_for_status = MagicMock()
    resp.json.return_value = items
    if next_url:
        resp.headers = {"Link": f'<{next_url}>; rel="next", <https://x/last>; rel="last"'}
    else:
        resp.headers = {}
    return resp


class TestListUserGists:

    def test_single_page(self):
        backend = GistBackend("ghp_valid")
        items = [
            {"id": "a1", "description": "takemyset:dev42x9", "updated_at": "2026-01-01T00:00:00Z"},
            {"id": "b2", "description": None, "updated_at": "2026-01-02T00:00:00Z"},
        ]
        with patch(_MOCK_TARGET, return_value=_make_list_resp(items)):
            out = backend.list_user_gists()
        assert len(out) == 2
        assert out[0]["id"] == "a1"
        assert out[0]["description"] == "takemyset:dev42x9"
        assert out[1]["description"] == ""  # None normalized to ""

    def test_follows_pagination(self):
        backend = GistBackend("ghp_valid")
        page1 = _make_list_resp(
            [{"id": "a1", "description": "", "updated_at": ""}],
            next_url="https://api.github.com/gists?page=2&per_page=100",
        )
        page2 = _make_list_resp(
            [{"id": "b2", "description": "other", "updated_at": ""}],
        )
        with patch(_MOCK_TARGET, side_effect=[page1, page2]) as mock_req:
            out = backend.list_user_gists()
        assert [x["id"] for x in out] == ["a1", "b2"]
        assert mock_req.call_count == 2
        second_call_url = mock_req.call_args_list[1].args[1]
        assert "page=2" in second_call_url

    def test_invalid_token(self):
        backend = GistBackend("bad")
        mock_resp = MagicMock()
        mock_resp.status_code = 401
        with patch(_MOCK_TARGET, return_value=mock_resp):
            with pytest.raises(GistError, match="401"):
                backend.list_user_gists()


class TestUpdateGistDescription:

    def test_patch_payload(self):
        backend = GistBackend("ghp_valid")
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.raise_for_status = MagicMock()
        mock_resp.text = ""

        with patch(_MOCK_TARGET, return_value=mock_resp) as mock_req:
            backend.update_gist_description("gist123", "takemyset:dev42x9")

        call = mock_req.call_args
        assert call.args[0] == "PATCH"
        assert call.args[1].endswith("/gists/gist123")
        payload = call.kwargs.get("json") or call[1].get("json")
        assert payload == {"description": "takemyset:dev42x9"}

    def test_not_found(self):
        backend = GistBackend("ghp_valid")
        mock_resp = MagicMock()
        mock_resp.status_code = 404
        mock_resp.text = "Not Found"

        with patch(_MOCK_TARGET, return_value=mock_resp):
            with pytest.raises(GistError, match="not found"):
                backend.update_gist_description("missing", "takemyset:x9")


class TestFindGistByPassphrase:

    def _patch_list(self, backend, items):
        return patch.object(backend, "list_user_gists", return_value=items)

    def test_zero_match(self):
        backend = GistBackend("ghp_valid")
        items = [{"id": "a1", "description": "unrelated", "updated_at": ""}]
        with self._patch_list(backend, items):
            assert backend.find_gist_by_passphrase("dev42x9") == []

    def test_one_match_case_insensitive(self):
        backend = GistBackend("ghp_valid")
        items = [
            {"id": "a1", "description": "TAKEMYSET:Dev42x9 — notes", "updated_at": ""},
            {"id": "b2", "description": "", "updated_at": ""},
        ]
        with self._patch_list(backend, items):
            assert backend.find_gist_by_passphrase("dev42x9") == ["a1"]

    def test_multiple_matches(self):
        backend = GistBackend("ghp_valid")
        items = [
            {"id": "a1", "description": "takemyset:dev42x9", "updated_at": ""},
            {"id": "b2", "description": "takemyset:dev42x9", "updated_at": ""},
        ]
        with self._patch_list(backend, items):
            assert backend.find_gist_by_passphrase("dev42x9") == ["a1", "b2"]
