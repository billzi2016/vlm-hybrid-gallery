"""FAISS 索引构建。

负责从 H5 向量文件中读取摘要 embedding，做归一化后写入 FAISS，
并同步生成 faiss_id 到 item 的映射文件，供查询阶段回表。
"""

import json
from pathlib import Path

import faiss
import numpy as np

from storage_h5 import load_embeddings_h5
from storage_json import build_item_lookups, load_index, save_index
from utils import ensure_parent_dir


def build_faiss_index(config: dict) -> dict:
    # 第一版优先用 FlatIP，换取实现简单和结果稳定；规模上来后再升级索引结构。
    # 这里刻意不先做 IVF / HNSW，是因为当前图片规模还小，先保证正确性和可解释性更重要。
    h5_path = Path(config["h5_embeddings_path"])
    faiss_path = Path(config["faiss_index_path"])
    id_map_path = Path(config["faiss_id_map_path"])
    index_path = Path(config["json_index_path"])

    index_data = load_index(index_path, config)
    _, _, by_id = build_item_lookups(index_data)
    rows = load_embeddings_h5(h5_path)
    if not rows:
        raise ValueError("没有可用的 embedding 数据，无法构建 FAISS 索引。")

    embeddings = np.asarray([row["embedding"] for row in rows], dtype="float32")
    # 先做 L2 normalize，再用内积近似余弦相似度，便于后续分数解释保持一致。
    # 如果不先 normalize，IndexFlatIP 给出的就是“内积大小”，而不是更容易理解的余弦相似度近似。
    faiss.normalize_L2(embeddings)

    dimension = embeddings.shape[1]
    index = faiss.IndexIDMap2(faiss.IndexFlatIP(dimension))
    ids = np.asarray(list(range(len(rows))), dtype="int64")
    index.add_with_ids(embeddings, ids)

    ensure_parent_dir(faiss_path)
    faiss.write_index(index, str(faiss_path))

    id_map = []
    for row_index, row in enumerate(rows):
        # JSON item 里保留 faiss_id，后续调试召回问题时更容易对齐三份数据。
        # 三个定位字段分工如下：
        # 1. item_id: JSON 主记录身份
        # 2. embedding_row: H5 中的行号
        # 3. faiss_id: FAISS 索引中的向量 id
        # 它们不能混用，但联合起来能把一条结果追回原图。
        item = by_id[row["item_id"]]
        item["faiss_id"] = row_index
        id_map.append(
            {
                "faiss_id": row_index,
                "item_id": row["item_id"],
                "relative_path": row["relative_path"],
            }
        )

    ensure_parent_dir(id_map_path)
    id_map_path.write_text(json.dumps(id_map, ensure_ascii=False, indent=2), encoding="utf-8")
    save_index(index_path, index_data)

    return {"index_size": int(index.ntotal), "dimension": int(dimension)}
