"""搜索服务。

负责把 ai-engine 的搜索结果整理成网页结果卡片需要的结构。
"""

from web.services import ai_engine_bridge, photo_service


def search(query: str, top_k: int | None = None, top_n: int | None = None) -> dict:
    result = ai_engine_bridge.search(query=query, top_k=top_k, top_n=top_n)
    items = []
    for row in result.get("results", []):
        photo = photo_service.serialize_photo_item(row)
        photo.update(
            {
                "final_score": row.get("final_score", 0.0),
                "embedding_score": row.get("embedding_score", 0.0),
                "query_mode": result.get("query_mode", "photo"),
            }
        )
        items.append(photo)
    return {"query_mode": result.get("query_mode", "photo"), "results": items}
