"""查询入口。

负责把用户查询包装成 query embedding，走 FAISS 召回候选，
再交给本地 rerank 模块做过滤和排序，最终返回可展示结果。
"""

import json
from pathlib import Path

import faiss
import numpy as np

from build_embeddings import call_ollama_embed
from rerank import infer_query_mode, rerank_candidates
from storage_json import build_item_lookups, load_index
from utils import format_query


def load_faiss_id_map(path: Path) -> dict:
    # 查询阶段需要从 FAISS id 快速回到 JSON item，这个映射单独落盘最直接。
    rows = json.loads(path.read_text(encoding="utf-8"))
    return {int(row["faiss_id"]): row for row in rows}


def query_album(
    config: dict, query: str, top_k: int | None = None, top_n: int | None = None
) -> dict:
    # 这一层不关心图片生成逻辑，只负责“query -> recall -> rerank -> results”。
    index_data = load_index(Path(config["json_index_path"]), config)
    _, _, by_id = build_item_lookups(index_data)
    faiss_index = faiss.read_index(config["faiss_index_path"])
    faiss_id_map = load_faiss_id_map(Path(config["faiss_id_map_path"]))

    query_mode = infer_query_mode(query)
    # query/document 在 embedding 模型里并不对称，所以查询侧必须补 instruction 前缀。
    # 这里先做 query intent 粗分类，是为了让“找药名/发票”这类请求和“找海边/找蛋糕”走不同提示词。
    instruction = (
        config["ocr_query_instruction"]
        if query_mode == "ocr"
        else config["photo_query_instruction"]
    )
    formatted_query = format_query(instruction, query)
    query_embedding = np.asarray(
        call_ollama_embed(config, [formatted_query]), dtype="float32"
    )
    faiss.normalize_L2(query_embedding)

    recall_size = int(top_k or config["top_k"])
    result_size = int(top_n or config["top_n"])
    scores, ids = faiss_index.search(query_embedding, recall_size)

    candidates = []
    for score, faiss_id in zip(scores[0], ids[0]):
        if faiss_id < 0:
            continue
        mapping = faiss_id_map.get(int(faiss_id))
        if mapping is None:
            continue
        item = by_id.get(mapping["item_id"])
        if item is None or item.get("status") != "ready":
            continue
        candidates.append({"item": item, "embedding_score": float(score)})

    # FAISS 只负责粗召回，真正减少垃圾结果要靠后面的规则过滤与重排。
    # 这里故意先收 top_k，再交给 rerank，而不是直接拿 top1：
    # 因为相似度第一不一定就是最该展示的，尤其在 OCR 查询或重复图场景下更明显。
    results = rerank_candidates(
        query=query,
        candidates=candidates,
        base_threshold=float(config["base_threshold"]),
        top_n=result_size,
    )
    return {"query_mode": query_mode, "results": results}
