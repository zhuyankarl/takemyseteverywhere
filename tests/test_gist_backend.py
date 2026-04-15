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
