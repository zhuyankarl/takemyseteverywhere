"""BundlePacker：将 SetupItem 列表序列化为 ai-setup.json 和可选的 ai-setup.zip。"""

from __future__ import annotations

import zipfile
from pathlib import Path

from takemyset.core.models import SetupBundle, SetupItem, BundleSerializer, LARGE_FILE_THRESHOLD


class BundlePacker:
    """打包器：处理大文件 zip 附件并写出清单文件。"""

    JSON_FILENAME = "ai-setup.json"
    ZIP_FILENAME = "ai-setup.zip"

    @classmethod
    def pack(cls, items: list[SetupItem], output_dir: Path) -> tuple[Path, Path | None]:
        """
        将条目列表打包到 output_dir。
        返回 (json_path, zip_path)；若无大文件则 zip_path 为 None。
        """
        output_dir.mkdir(parents=True, exist_ok=True)

        # 分离大文件条目
        large_items = [i for i in items if i.content_b64 is None and i.source_absolute_path]
        has_zip = bool(large_items)

        zip_path: Path | None = None
        if has_zip:
            zip_path = output_dir / cls.ZIP_FILENAME
            with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
                for item in large_items:
                    abs_path = Path(item.source_absolute_path)
                    if abs_path.exists():
                        # 在 zip 内以语义路径存储，去掉 "://"
                        arcname = item.target_path.replace("://", "/")
                        zf.write(abs_path, arcname)
                        item.zip_path = arcname

        bundle = SetupBundle(items=items)
        json_text = BundleSerializer.to_json(bundle)
        json_path = output_dir / cls.JSON_FILENAME
        json_path.write_text(json_text, encoding="utf-8")

        return json_path, zip_path
