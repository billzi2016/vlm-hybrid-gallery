"""图片列表服务。

这里不调用模型，只负责读取主 JSON 索引并整理成前端可直接消费的数据结构。
"""

import json
from pathlib import Path

from django.urls import reverse

from web.services import ai_engine_bridge


def _load_items() -> list[dict]:
    config = ai_engine_bridge.load_engine_config()
    index_path = Path(config["json_index_path"])
    if not index_path.is_file():
        return []
    payload = json.loads(index_path.read_text(encoding="utf-8"))
    return payload.get("items", [])


def serialize_photo_item(item: dict) -> dict:
    relative_path = item.get("relative_path", "")
    return {
        "id": item.get("id", ""),
        "status": item.get("status", ""),
        "file_name": item.get("file_name", ""),
        "relative_path": relative_path,
        "file_size": item.get("file_size", 0),
        "mtime": item.get("mtime", 0),
        "sha256": item.get("sha256", ""),
        "width": item.get("width", 0),
        "height": item.get("height", 0),
        "summary": item.get("summary", ""),
        "description": item.get("description", ""),
        "ocr_text": item.get("ocr_text", ""),
        "image_url": reverse("web:photo-file", kwargs={"relative_path": relative_path}) if relative_path else "",
    }


def list_photos(limit: int | None = None) -> list[dict]:
    items = sorted(_load_items(), key=lambda item: item.get("mtime", 0), reverse=True)
    serialized = [serialize_photo_item(item) for item in items]
    if limit is not None:
        return serialized[:limit]
    return serialized
