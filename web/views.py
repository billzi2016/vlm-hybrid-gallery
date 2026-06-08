"""页面视图。

这里只负责页面渲染和图片文件输出，不直接承载 AI 逻辑。
AI 能力统一通过 services 层桥接 ai-engine。
"""

from pathlib import Path

from django.http import FileResponse, Http404
from django.shortcuts import render

from web.services import ai_engine_bridge, photo_service


def index(request):
    """首页。

    首屏先带一批图片卡片，避免页面进来完全空白。
    搜索和索引构建交互交给前端 JS 调 API 完成。
    """
    page_limit = 100
    try:
        page = int(request.GET.get("page", "1"))
    except ValueError:
        page = 1

    pagination = photo_service.paginate_photos(page=page, page_size=page_limit)
    context = {
        "page_title": "智能相册",
        "photos": pagination["items"],
        "photo_count": len(pagination["items"]),
        "page_limit": page_limit,
        "current_page": pagination["current_page"],
        "total_pages": pagination["total_pages"],
        "total_items": pagination["total_items"],
        "page_numbers": pagination["page_numbers"],
        "has_previous": pagination["has_previous"],
        "has_next": pagination["has_next"],
        "previous_page": pagination["previous_page"],
        "next_page": pagination["next_page"],
        "start_index": pagination["start_index"],
        "end_index": pagination["end_index"],
    }
    return render(request, "web/index.html", context)


def photo_file_view(request, relative_path: str):
    """安全输出图片文件。

    页面展示和放大预览都需要真实图片地址，但又不能让前端随意读仓库文件。
    这里强制要求请求路径必须落在 photos/ 目录内。
    """
    config = ai_engine_bridge.load_engine_config()
    repo_root = Path(config["_repo_root"]).resolve()
    target_path = (repo_root / relative_path).resolve()
    photos_root = Path(config["photos_dir"]).resolve()

    try:
        target_path.relative_to(photos_root)
    except ValueError as exc:
        raise Http404("图片路径非法。") from exc

    if not target_path.is_file():
        raise Http404("图片不存在。")

    return FileResponse(target_path.open("rb"))
