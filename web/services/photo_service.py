"""图片列表服务。

这里不调用模型，只负责读取主 JSON 索引并整理成前端可直接消费的数据结构。
"""

import json
import math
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
    # 全部图片页默认按时间倒序展示，limit 只负责限制单页加载上限，不改变排序方式。
    items = sorted(_load_items(), key=lambda item: item.get("mtime", 0), reverse=True)
    serialized = [serialize_photo_item(item) for item in items]
    if limit is not None:
        return serialized[:limit]
    return serialized


def paginate_photos(
    page: int,
    page_size: int = 100,
    page_window: int = 7,
) -> dict:
    """对全部图片做服务端分页。

    这里把分页计算收敛在服务层，避免视图和模板层重复处理边界条件。
    """
    all_items = list_photos(limit=None)
    total_items = len(all_items)
    total_pages = max(1, math.ceil(total_items / page_size))
    current_page = max(1, min(page, total_pages))

    start = (current_page - 1) * page_size
    end = start + page_size
    items = all_items[start:end]

    half_window = page_window // 2
    page_start = max(1, current_page - half_window)
    page_end = min(total_pages, page_start + page_window - 1)
    page_start = max(1, page_end - page_window + 1)
    page_numbers = list(range(page_start, page_end + 1))

    return {
        "items": items,
        "page_size": page_size,
        "total_items": total_items,
        "total_pages": total_pages,
        "current_page": current_page,
        "has_previous": current_page > 1,
        "has_next": current_page < total_pages,
        "previous_page": current_page - 1,
        "next_page": current_page + 1,
        "page_numbers": page_numbers,
        "start_index": start + 1 if total_items else 0,
        "end_index": min(end, total_items),
    }
