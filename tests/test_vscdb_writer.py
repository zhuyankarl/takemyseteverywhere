"""Tests for the VscdbWriter module."""

import json
import sqlite3
from pathlib import Path

import pytest

from takemyset.core.vscdb_writer import write_vscdb_keys, VscdbWriteResult


def _create_vscdb(path: Path, data: dict | None = None):
    """创建测试用 state.vscdb 文件。"""
    con = sqlite3.connect(str(path))
    cur = con.cursor()
    cur.execute("CREATE TABLE ItemTable (key TEXT PRIMARY KEY, value TEXT)")
    if data:
        for k, v in data.items():
            cur.execute("INSERT INTO ItemTable (key, value) VALUES (?, ?)", (k, v))
    con.commit()
    con.close()


class TestWriteVscdbKeys:
    """Tests for write_vscdb_keys()."""

    def test_insert_new_keys(self, tmp_path):
        """向空数据库插入新键值。"""
        db = tmp_path / "state.vscdb"
        _create_vscdb(db)

        data = {
            "CodeBuddy.settings": json.dumps({"autoRun": True}),
            "Tencent-Cloud.coding-copilot": json.dumps({"model": "gpt-4"}),
        }
        result = write_vscdb_keys(db, data)

        assert result.total_written == 2
        assert len(result.inserted) == 2
        assert len(result.updated) == 0

        # 验证数据确实写入
        con = sqlite3.connect(str(db))
        cur = con.cursor()
        cur.execute("SELECT key, value FROM ItemTable ORDER BY key")
        rows = dict(cur.fetchall())
        con.close()

        assert json.loads(rows["CodeBuddy.settings"]) == {"autoRun": True}

    def test_update_existing_keys(self, tmp_path):
        """更新已存在的键。"""
        db = tmp_path / "state.vscdb"
        _create_vscdb(db, {"CodeBuddy.settings": '{"autoRun": false}'})

        result = write_vscdb_keys(db, {
            "CodeBuddy.settings": {"autoRun": True, "newKey": "value"},
        })

        assert result.total_written == 1
        assert len(result.updated) == 1
        assert len(result.inserted) == 0

    def test_skip_secret_keys(self, tmp_path):
        """secret:// 前缀的键应被跳过。"""
        db = tmp_path / "state.vscdb"
        _create_vscdb(db)

        data = {
            "CodeBuddy.settings": "normal value",
            "secret://my-token": "should-skip",
            "secret://Tencent-Cloud.product-cache": "skip-too",
        }
        result = write_vscdb_keys(db, data)

        assert result.total_written == 1
        assert len(result.skipped_secret) == 2

    def test_skip_redacted_values(self, tmp_path):
        """值为 <redacted> 的键应被跳过。"""
        db = tmp_path / "state.vscdb"
        _create_vscdb(db)

        data = {
            "CodeBuddy.settings": "normal",
            "some.key": "<redacted>",
        }
        result = write_vscdb_keys(db, data)

        assert result.total_written == 1
        assert len(result.skipped_secret) == 1

    def test_db_not_found(self, tmp_path):
        """数据库不存在 → errors 中记录。"""
        db = tmp_path / "nonexistent.vscdb"
        result = write_vscdb_keys(db, {"key": "value"})

        assert result.total_written == 0
        assert len(result.errors) == 1

    def test_dict_value_serialization(self, tmp_path):
        """dict/list 值自动序列化为 JSON 字符串。"""
        db = tmp_path / "state.vscdb"
        _create_vscdb(db)

        data = {
            "dict_key": {"nested": "value"},
            "list_key": [1, 2, 3],
            "str_key": "plain string",
        }
        result = write_vscdb_keys(db, data)

        assert result.total_written == 3

        # 验证序列化结果
        con = sqlite3.connect(str(db))
        cur = con.cursor()
        cur.execute("SELECT key, value FROM ItemTable ORDER BY key")
        rows = dict(cur.fetchall())
        con.close()

        assert json.loads(rows["dict_key"]) == {"nested": "value"}
        assert json.loads(rows["list_key"]) == [1, 2, 3]
        assert rows["str_key"] == "plain string"

    def test_summary_output(self, tmp_path):
        """验证 summary() 输出格式。"""
        db = tmp_path / "state.vscdb"
        _create_vscdb(db)

        data = {
            "key1": "val1",
            "secret://token": "skip",
        }
        result = write_vscdb_keys(db, data)
        summary = result.summary()

        assert "1 keys written" in summary
        assert "1 inserted" in summary
        assert "1 secret keys" in summary
