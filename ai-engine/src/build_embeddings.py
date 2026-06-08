"""摘要向量构建。

负责把 JSON 索引中的 summary 转成 embedding，并保存到 H5。
这一层会优先复用未变化摘要的旧向量，避免每次全量重算。
"""

import json
import time
import urllib.request
from pathlib import Path

from tqdm import tqdm

from storage_h5 import load_embeddings_h5, save_embeddings_h5
from storage_json import load_index, save_index
from utils import sha256_text


def _build_progress_payload(
    status: str,
    current: int,
    total: int,
    start_time: float,
    message: str = "",
) -> dict:
    progress = int((current / total) * 100) if total else 100
    eta_seconds = None
    eta_text = None
    if current > 0 and total > current:
        elapsed = max(time.time() - start_time, 0.001)
        rate = current / elapsed
        if rate > 0:
            eta_seconds = max(int((total - current) / rate), 0)
            minutes, seconds = divmod(eta_seconds, 60)
            eta_text = f"{minutes:02d}:{seconds:02d}"
    return {
        "status": status,
        "progress": progress,
        "current": current,
        "total": total,
        "eta_seconds": eta_seconds,
        "eta_text": eta_text,
        "message": message,
    }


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
    with urllib.request.urlopen(
        request, timeout=int(config["embed_timeout_seconds"])
    ) as response:
        response_json = json.loads(response.read().decode("utf-8"))

    embeddings = response_json.get("embeddings", [])
    if len(embeddings) != len(texts):
        raise ValueError("Embedding 返回数量与输入文本数量不一致。")
    return embeddings


def build_embeddings(
    config: dict, batch_size: int = 8, progress_callback=None
) -> dict:
    # 通过 summary 哈希判断是否需要重算向量，这是第二层增量更新的关键。
    # 第一层增量是“图片要不要重新做 caption”，第二层增量是“摘要没变时向量可直接复用”。
    index_path = Path(config["json_index_path"])
    h5_path = Path(config["h5_embeddings_path"])

    index_data = load_index(index_path, config)
    existing_rows = load_embeddings_h5(h5_path)
    existing_by_id = {row["item_id"]: row for row in existing_rows}

    items = [
        item
        for item in index_data["items"]
        if item.get("status") == "ready" and item.get("summary")
    ]
    rows = []
    pending_items = []
    generated = 0
    reused = 0
    start_time = time.time()

    for item in items:
        old_summary_hash = item.get("summary_sha256", "")
        new_summary_hash = sha256_text(item["summary"])
        existing_row = existing_by_id.get(item["id"])
        if existing_row is not None and old_summary_hash == new_summary_hash:
            # 摘要没变就直接复用旧向量，避免重复调用 embedding 模型。
            # 这里按 item_id 复用，而不是按路径复用，是因为路径可能变化，但同一图片记录的身份不变。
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
        # summary_sha256 始终跟着当前 summary 更新，后续任何摘要改动都会触发重新向量化。

    batch_starts = list(range(0, len(pending_items), batch_size))
    if progress_callback is not None:
        progress_callback(
            _build_progress_payload(
                status="running",
                current=reused,
                total=len(items),
                start_time=start_time,
                message="开始生成摘要向量。",
            )
        )
    with tqdm(total=len(items), initial=reused, desc="embed", unit="item") as progress:
        if not pending_items:
            progress.set_postfix_str("all-reused")

        for start in batch_starts:
            # embedding 接口天然适合批处理，这里按小批次走，兼顾吞吐和失败范围控制。
            batch_items = pending_items[start : start + batch_size]
            if batch_items:
                progress.set_postfix_str(
                    f"{batch_items[0]['id']}..{batch_items[-1]['id']}"
                )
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
            # embedding 进度条按图片数推进，而不是按 batch 数推进，显示更贴近真实完成度。
            progress.update(len(batch_items))
            if progress_callback is not None:
                progress_callback(
                    _build_progress_payload(
                        status="running",
                        current=progress.n,
                        total=len(items),
                        start_time=start_time,
                        message=f"{batch_items[0]['id']}..{batch_items[-1]['id']}",
                    )
                )

    rows.sort(key=lambda row: row["item_id"])
    # H5 里的行顺序必须稳定，否则上一次记录的 embedding_row 会全部漂移，不利于调试和回表。
    item_by_id = {item["id"]: item for item in items}
    for row_index, row in enumerate(rows):
        item = item_by_id[row["item_id"]]
        # embedding_row 是 JSON 到 H5 的“物理行定位”，它不是业务主键，但排查数据对应关系时很有用。
        item["embedding_row"] = row_index

    save_embeddings_h5(h5_path, rows)
    save_index(index_path, index_data)

    if progress_callback is not None:
        progress_callback(
            _build_progress_payload(
                status="done",
                current=len(items),
                total=len(items),
                start_time=start_time,
                message="向量阶段完成。",
            )
        )

    return {
        "ready_items": len(items),
        "generated_embeddings": generated,
        "reused_embeddings": reused,
        "saved_rows": len(rows),
    }
