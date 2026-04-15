"""VscdbWriter：向 state.vscdb (SQLite) 的 ItemTable 写入 key-value 对。

用于恢复 chat_state 类型的配置。secret:// 前缀的键会被跳过。
"""

from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path

# secret:// 前缀的键含 token，恢复时应跳过
_SECRET_KEY_RE = re.compile(r"^secret://", re.IGNORECASE)


class VscdbWriteResult:
    """写入结果。"""

    def __init__(self):
        self.inserted: list[str] = []
        self.updated: list[str] = []
        self.skipped_secret: list[str] = []
        self.errors: list[tuple[str, str]] = []

    @property
    def total_written(self) -> int:
        return len(self.inserted) + len(self.updated)

    def summary(self) -> str:
        lines = [
            f"VscdbWriter: {self.total_written} keys written "
            f"({len(self.inserted)} inserted, {len(self.updated)} updated)",
        ]
        if self.skipped_secret:
            lines.append(f"  Skipped {len(self.skipped_secret)} secret keys (re-login required)")
        if self.errors:
            lines.append(f"  Errors: {len(self.errors)}")
            for key, err in self.errors[:5]:
                lines.append(f"    - {key}: {err}")
        return "\n".join(lines)


def write_vscdb_keys(db_path: Path, data: dict) -> VscdbWriteResult:
    """将 key-value 对写入 state.vscdb 的 ItemTable。

    Args:
        db_path: state.vscdb 文件路径
        data: 要写入的 key-value 字典。value 为 Python 对象时序列化为 JSON 字符串。

    Returns:
        VscdbWriteResult 描述写入结果。
    """
    result = VscdbWriteResult()

    if not db_path.exists():
        result.errors.append(("*", f"Database not found: {db_path}"))
        return result

    con = sqlite3.connect(str(db_path))
    try:
        cur = con.cursor()

        # 确保 ItemTable 存在
        cur.execute(
            "CREATE TABLE IF NOT EXISTS ItemTable (key TEXT PRIMARY KEY, value TEXT)"
        )

        for key, value in data.items():
            # 跳过 secret 键
            if _SECRET_KEY_RE.match(key):
                result.skipped_secret.append(key)
                continue

            # 跳过已脱敏的值
            if value == "<redacted>":
                result.skipped_secret.append(key)
                continue

            try:
                # 序列化 value
                if isinstance(value, (dict, list)):
                    str_value = json.dumps(value, ensure_ascii=False)
                elif isinstance(value, str):
                    str_value = value
                else:
                    str_value = json.dumps(value)

                # 检查是否已存在
                cur.execute("SELECT 1 FROM ItemTable WHERE key = ?", (key,))
                exists = cur.fetchone() is not None

                if exists:
                    cur.execute(
                        "UPDATE ItemTable SET value = ? WHERE key = ?",
                        (str_value, key),
                    )
                    result.updated.append(key)
                else:
                    cur.execute(
                        "INSERT INTO ItemTable (key, value) VALUES (?, ?)",
                        (key, str_value),
                    )
                    result.inserted.append(key)

            except Exception as e:
                result.errors.append((key, str(e)))

        con.commit()
    finally:
        con.close()

    return result
