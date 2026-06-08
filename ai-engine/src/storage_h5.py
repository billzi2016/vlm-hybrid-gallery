"""H5 向量存储。

摘要向量不适合直接塞回 JSON，这里单独用 H5 保存，既节省体积，
也方便后续批量加载给 FAISS 建索引。
"""

from pathlib import Path

import h5py
import numpy as np

from utils import ensure_parent_dir


def save_embeddings_h5(path: Path, rows: list[dict]) -> None:
    # embeddings 用 gzip level 1 压缩，优先兼顾空间占用和写入速度。
    # 向量不进 JSON 的原因很现实：体积大、可读性差、每次写回都很重，JSON 更适合只存定位信息。
    ensure_parent_dir(path)
    string_dtype = h5py.string_dtype(encoding="utf-8")

    if rows:
        embeddings = np.asarray([row["embedding"] for row in rows], dtype="float32")
        ids = [row["item_id"] for row in rows]
        relative_paths = [row["relative_path"] for row in rows]
        sha256s = [row["sha256"] for row in rows]
    else:
        embeddings = np.zeros((0, 0), dtype="float32")
        ids = []
        relative_paths = []
        sha256s = []

    with h5py.File(path, "w") as h5_file:
        h5_file.create_dataset(
            "embeddings",
            data=embeddings,
            compression="gzip",
            compression_opts=1,
        )
        h5_file.create_dataset("ids", data=np.asarray(ids, dtype=string_dtype))
        h5_file.create_dataset(
            "relative_paths", data=np.asarray(relative_paths, dtype=string_dtype)
        )
        h5_file.create_dataset("sha256s", data=np.asarray(sha256s, dtype=string_dtype))


def load_embeddings_h5(path: Path) -> list[dict]:
    # 查询阶段真正要用的是“向量 + item 映射关系”，这里直接恢复成统一的行结构。
    # 这样上层不需要知道 H5 的 dataset 细节，只需要按行处理即可。
    if not path.is_file():
        return []

    with h5py.File(path, "r") as h5_file:
        embeddings = h5_file["embeddings"][:]
        ids = [
            value.decode("utf-8") if isinstance(value, bytes) else str(value)
            for value in h5_file["ids"][:]
        ]
        relative_paths = [
            value.decode("utf-8") if isinstance(value, bytes) else str(value)
            for value in h5_file["relative_paths"][:]
        ]
        sha256s = [
            value.decode("utf-8") if isinstance(value, bytes) else str(value)
            for value in h5_file["sha256s"][:]
        ]

    rows = []
    for idx, embedding in enumerate(embeddings):
        rows.append(
            {
                "item_id": ids[idx],
                "relative_path": relative_paths[idx],
                "sha256": sha256s[idx],
                "embedding": embedding,
            }
        )
    return rows
