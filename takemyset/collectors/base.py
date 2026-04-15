"""Collector 抽象基类和注册表。"""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Iterator

from takemyset.core.models import SetupItem, ItemType, make_item_from_file, LARGE_FILE_THRESHOLD
from takemyset.core.path_resolver import PathResolver

# 敏感字段关键词（大小写不敏感）
_SENSITIVE_PATTERN = re.compile(
    r"(key|token|secret|password|passwd|credential|auth)", re.IGNORECASE
)


def redact_dict(d: dict) -> dict:
    """递归脱敏字典中的敏感字段值。"""
    result = {}
    for k, v in d.items():
        if isinstance(v, dict):
            result[k] = redact_dict(v)
        elif isinstance(v, str) and _SENSITIVE_PATTERN.search(k):
            result[k] = "***REDACTED***"
        else:
            result[k] = v
    return result


class Collector(ABC):
    """所有采集器的抽象基类。"""

    #: 子类声明自己的 source 标识，如 "vscode"、"claude"
    source: str = ""

    def __init__(self):
        self._resolver = PathResolver()

    def _make_item(
        self,
        item_id: str,
        item_type: ItemType,
        target_path: str,
        absolute_path: Path,
        overwrite_policy="skip",
    ) -> SetupItem:
        return make_item_from_file(
            item_id=item_id,
            item_type=item_type,
            source=self.source,
            target_path=target_path,
            absolute_path=absolute_path,
            overwrite_policy=overwrite_policy,
        )

    def _normalize(self, absolute_path: Path) -> str:
        """将绝对路径转为语义路径。"""
        return self._resolver.normalize(absolute_path)

    @abstractmethod
    def collect(self) -> list[SetupItem]:
        """采集并返回配置条目列表。路径不存在时返回空列表，不抛异常。"""
        ...

    def _iter_files(self, base: Path, glob: str = "**/*") -> Iterator[Path]:
        """安全递归遍历目录，目录不存在时静默跳过。"""
        if not base.exists():
            return
        for p in base.glob(glob):
            if p.is_file():
                yield p


class CollectorRegistry:
    """采集器注册表，管理所有已注册的 Collector 子类。"""

    _registry: list[type[Collector]] = []

    @classmethod
    def register(cls, collector_cls: type[Collector]) -> type[Collector]:
        """装饰器：注册一个 Collector 子类。"""
        if collector_cls not in cls._registry:
            cls._registry.append(collector_cls)
        return collector_cls

    @classmethod
    def all_collectors(cls) -> list[Collector]:
        """实例化并返回所有已注册的采集器。"""
        return [c() for c in cls._registry]

    @classmethod
    def collect_all(cls) -> list[SetupItem]:
        """调用所有采集器，汇总结果。单个采集器异常不影响其他。"""
        items: list[SetupItem] = []
        for collector in cls.all_collectors():
            try:
                result = collector.collect()
                items.extend(result)
            except Exception as e:
                print(f"[warn] Collector {type(collector).__name__} failed: {e}")
        return items
