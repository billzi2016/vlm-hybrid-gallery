"""Django Ninja API。

这里暴露页面需要的四类接口：
1. 全部图片列表
2. AI 搜索
3. 构建索引任务创建与查询
4. Ollama 健康状态
"""

from typing import Optional

from ninja import NinjaAPI, Schema

from web.services import ai_engine_bridge, index_task_service, photo_service, search_service


class SearchRequest(Schema):
    query: str
    top_k: Optional[int] = None
    top_n: Optional[int] = None


class IndexTaskCreateRequest(Schema):
    force: bool = False
    limit: Optional[int] = None


api = NinjaAPI(title="Smart Album API", version="1.0.0", csrf=False)


@api.get("photos")
def list_photos(request, limit: Optional[int] = None):
    return {"items": photo_service.list_photos(limit=limit)}


@api.post("search")
def search_photos(request, payload: SearchRequest):
    return search_service.search(
        query=payload.query,
        top_k=payload.top_k,
        top_n=payload.top_n,
    )


@api.get("ollama/health")
def ollama_health(request):
    return ai_engine_bridge.check_ollama_health()


@api.post("index/build")
def create_index_task(request, payload: IndexTaskCreateRequest):
    return index_task_service.create_index_task(force=payload.force, limit=payload.limit)


@api.get("index/tasks/{task_id}")
def get_index_task(request, task_id: str):
    return index_task_service.get_index_task(task_id)
