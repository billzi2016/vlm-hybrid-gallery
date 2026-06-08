"""摘要向量构建。

负责把 JSON 索引中的 summary 转成 embedding，并保存到 H5。
这一层会优先复用未变化摘要的旧向量，避免每次全量重算。
"""

import json
import urllib.request
from pathlib import Path

from storage_h5 import load_embeddings_h5, save_embeddings_h5
from storage_json import load_index, save_index
from utils import sha256_text


def call_ollama_embed(config: dict, texts: list[str]) -> list[list[float]]:
    # 这里只封装 document/query 共用的 embedding 接口，具体前缀策略由上层决定。
    payload = {
        "model": config["embedding_model"],
        "input": texts,
        "truncate": True,
    }
    request = urllib.request.Request(
        f"{config['ollama_base_url']}/api/embed",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=int(config["embed_timeout_seconds"])) as response:
        response_json = json.loads(response.read().decode("utf-8"))

    embeddings = response_json.get("embeddings", [])
    if len(embeddings) != len(texts):
        raise ValueError("Embedding 返回数量与输入文本数量不一致。")
    return embeddings


def build_embeddings(config: dict, batch_size: int = 8) -> dict:
    # 通过 summary 哈希判断是否需要重算向量，这是第二层增量更新的关键。
    index_path = Path(config["json_index_path"])
    h5_path = Path(config["h5_embeddings_path"])

    index_data = load_index(index_path, config)
    existing_rows = load_embeddings_h5(h5_path)
    existing_by_id = {row["item_id"]: row for row in existing_rows}

    items = [item for item in index_data["items"] if item.get("status") == "ready" and item.get("summary")]
    rows = []
    pending_items = []
    generated = 0
    reused = 0

    for item in items:
        old_summary_hash = item.get("summary_sha256", "")
        new_summary_hash = sha256_text(item["summary"])
        existing_row = existing_by_id.get(item["id"])
        if existing_row is not None and old_summary_hash == new_summary_hash:
            # 摘要没变就直接复用旧向量，避免重复调用 embedding 模型。
            rows.append(
                {
                    "item_id": item["id"],
                    "relative_path": item["relative_path"],
                    "sha256": item["sha256"],
                    "embedding": existing_row["embedding"],
                }
            )
            reused += 1
        else:
            pending_items.append(item)
        item["summary_sha256"] = new_summary_hash

    for start in range(0, len(pending_items), batch_size):
        # embedding 接口天然适合批处理，这里按小批次走，兼顾吞吐和失败范围控制。
        batch_items = pending_items[start : start + batch_size]
        batch_texts = [item["summary"] for item in batch_items]
        batch_embeddings = call_ollama_embed(config, batch_texts)
        for item, embedding in zip(batch_items, batch_embeddings):
            rows.append(
                {
                    "item_id": item["id"],
                    "relative_path": item["relative_path"],
                    "sha256": item["sha256"],
                    "embedding": embedding,
                }
            )
            generated += 1

    rows.sort(key=lambda row: row["item_id"])
    item_by_id = {item["id"]: item for item in items}
    for row_index, row in enumerate(rows):
        item = item_by_id[row["item_id"]]
        item["embedding_row"] = row_index

    save_embeddings_h5(h5_path, rows)
    save_index(index_path, index_data)

    return {
        "ready_items": len(items),
        "generated_embeddings": generated,
        "reused_embeddings": reused,
        "saved_rows": len(rows),
    }
