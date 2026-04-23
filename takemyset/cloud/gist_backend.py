"""GitHub Gist 存储后端。

封装 Gist API 的 CRUD 操作，用于云端配置存储。
"""

from __future__ import annotations

import json
import time
from typing import Optional

import requests

_API_BASE = "https://api.github.com"
_TIMEOUT = 30
_MAX_RETRIES = 3
_RETRY_BACKOFF = (2, 5, 10)


def _request_with_retry(method: str, url: str, **kwargs) -> requests.Response:
    """带自动重试的 HTTP 请求，遇到 5xx 或网络错误时最多重试 _MAX_RETRIES 次。"""
    last_exc: Exception | None = None
    for attempt in range(_MAX_RETRIES + 1):
        try:
            resp = requests.request(method, url, **kwargs)
            if resp.status_code < 500 or attempt == _MAX_RETRIES:
                return resp
            wait = _RETRY_BACKOFF[min(attempt, len(_RETRY_BACKOFF) - 1)]
            print(f"  [retry] GitHub API returned {resp.status_code}, retrying in {wait}s ({attempt + 1}/{_MAX_RETRIES})...")
            time.sleep(wait)
        except requests.RequestException as exc:
            last_exc = exc
            if attempt == _MAX_RETRIES:
                raise
            wait = _RETRY_BACKOFF[min(attempt, len(_RETRY_BACKOFF) - 1)]
            print(f"  [retry] Network error: {exc}, retrying in {wait}s ({attempt + 1}/{_MAX_RETRIES})...")
            time.sleep(wait)
    raise last_exc  # unreachable but satisfies type checker


class GistError(Exception):
    """Gist API 操作失败。"""


class GistBackend:
    """GitHub Gist 存储后端。"""

    def __init__(self, token: str):
        self._token = token
        self._headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }

    def validate_token(self) -> str:
        """校验 PAT 有效性，返回 GitHub 用户名。"""
        resp = _request_with_retry(
            "GET", f"{_API_BASE}/user",
            headers=self._headers,
            timeout=_TIMEOUT,
        )
        if resp.status_code == 401:
            raise GistError("Invalid GitHub token (401 Unauthorized)")
        resp.raise_for_status()
        username = resp.json().get("login", "")
        if not username:
            raise GistError("Could not determine GitHub username")
        return username

    def create_gist(self, files: dict[str, str], description: str = "") -> dict:
        """创建 secret Gist。

        Args:
            files: {filename: content_string}
            description: Gist 描述

        Returns:
            Gist API 响应 dict（含 id, html_url 等）
        """
        payload = {
            "description": description or "takemyset cloud sync",
            "public": False,
            "files": {name: {"content": content} for name, content in files.items()},
        }
        resp = _request_with_retry(
            "POST", f"{_API_BASE}/gists",
            headers=self._headers,
            json=payload,
            timeout=_TIMEOUT,
        )
        if resp.status_code not in (200, 201):
            raise GistError(f"Failed to create Gist: {resp.status_code} {resp.text[:200]}")
        return resp.json()

    def get_gist(self, gist_id: str) -> dict:
        """获取 Gist 内容。"""
        resp = _request_with_retry(
            "GET", f"{_API_BASE}/gists/{gist_id}",
            headers=self._headers,
            timeout=_TIMEOUT,
        )
        if resp.status_code == 404:
            raise GistError(f"Gist not found: {gist_id}")
        resp.raise_for_status()
        return resp.json()

    def update_gist(self, gist_id: str, files: dict[str, Optional[str]]) -> dict:
        """更新 Gist 文件。

        Args:
            gist_id: Gist ID
            files: {filename: content_string} — content=None 表示删除该文件
        """
        gist_files = {}
        for name, content in files.items():
            if content is None:
                gist_files[name] = None
            else:
                gist_files[name] = {"content": content}

        payload = {"files": gist_files}
        resp = _request_with_retry(
            "PATCH", f"{_API_BASE}/gists/{gist_id}",
            headers=self._headers,
            json=payload,
            timeout=_TIMEOUT,
        )
        if resp.status_code == 404:
            raise GistError(f"Gist not found: {gist_id}")
        resp.raise_for_status()
        return resp.json()

    def get_file_content(self, gist_id: str, filename: str) -> Optional[str]:
        """获取 Gist 中单个文件的内容。"""
        gist = self.get_gist(gist_id)
        files = gist.get("files", {})
        file_info = files.get(filename)
        if not file_info:
            return None
        if file_info.get("truncated"):
            raw_url = file_info.get("raw_url")
            if raw_url:
                resp = _request_with_retry("GET", raw_url, headers=self._headers, timeout=_TIMEOUT)
                resp.raise_for_status()
                return resp.text
        return file_info.get("content")

    def list_user_gists(self) -> list[dict]:
        """List all Gists owned by the authenticated user.

        Follows the ``Link: rel="next"`` pagination header. Returns a list of
        ``{"id", "description", "updated_at"}`` dicts.
        """
        results: list[dict] = []
        url: Optional[str] = f"{_API_BASE}/gists?per_page=100"
        while url:
            resp = _request_with_retry(
                "GET", url,
                headers=self._headers,
                timeout=_TIMEOUT,
            )
            if resp.status_code == 401:
                raise GistError("Invalid GitHub token (401 Unauthorized)")
            resp.raise_for_status()
            for entry in resp.json():
                results.append({
                    "id": entry.get("id", ""),
                    "description": entry.get("description") or "",
                    "updated_at": entry.get("updated_at", ""),
                })
            url = self._next_link(resp.headers.get("Link"))
        return results

    @staticmethod
    def _next_link(link_header: Optional[str]) -> Optional[str]:
        """Parse a GitHub ``Link`` header and return the ``rel="next"`` URL, or None."""
        if not link_header:
            return None
        for part in link_header.split(","):
            segs = part.strip().split(";")
            if len(segs) < 2:
                continue
            url_part = segs[0].strip()
            if not (url_part.startswith("<") and url_part.endswith(">")):
                continue
            rels = [s.strip() for s in segs[1:]]
            if any(r == 'rel="next"' for r in rels):
                return url_part[1:-1]
        return None

    def update_gist_description(self, gist_id: str, description: str) -> None:
        """Update a Gist's description (metadata only, no file changes)."""
        resp = _request_with_retry(
            "PATCH", f"{_API_BASE}/gists/{gist_id}",
            headers=self._headers,
            json={"description": description},
            timeout=_TIMEOUT,
        )
        if resp.status_code == 404:
            raise GistError(f"Gist not found: {gist_id}")
        if resp.status_code >= 300:
            raise GistError(
                f"Failed to update Gist description: {resp.status_code} {resp.text[:200]}"
            )

    def find_gist_by_passphrase(self, passphrase: str) -> list[str]:
        """Return IDs of Gists whose description advertises ``passphrase``.

        ``passphrase`` must already be lowercased/validated. Matching is
        case-insensitive and uses the ``takemyset:<passphrase>`` marker.
        """
        from takemyset.cloud.passphrase import parse_passphrase_from_description

        matches: list[str] = []
        for entry in self.list_user_gists():
            extracted = parse_passphrase_from_description(entry.get("description"))
            if extracted == passphrase:
                matches.append(entry["id"])
        return matches
