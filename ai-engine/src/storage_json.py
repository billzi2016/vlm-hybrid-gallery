"""JSON 索引存储。

负责维护图片语义索引的主数据文件。这个文件是整条增量链路的真源，
描述、摘要、OCR、向量定位信息都以它为主。
"""

import json
from pathlib import Path

from utils import ensure_parent_dir


def default_index(config: dict) -> dict:
    # JSON 是整个项目的主索引真源：图片级语义信息都先落这里，向量和 FAISS 只做加速层。
    return {
        "version": 1,
        "vlm_model": config["vlm_model"],
        "embedding_model": config["embedding_model"],
        "items": [],
    }


def load_index(path: Path, config: dict) -> dict:
    # 首次运行时直接返回默认结构，这样上层流程不需要为“文件不存在”写分支。
    if not path.is_file():
        return default_index(config)

    # 这里补默认字段，是为了兼容未来结构演进，避免旧 JSON 因缺字段直接报错。
    data = json.loads(path.read_text(encoding="utf-8"))
    data.setdefault("items", [])
    data.setdefault("version", 1)
    data.setdefault("vlm_model", config["vlm_model"])
    data.setdefault("embedding_model", config["embedding_model"])
    return data


def save_index(path: Path, index_data: dict) -> None:
    # 先写临时文件再替换，避免处理中断时把主索引写坏。
    # 这个文件一旦写坏，后续 embedding / faiss / 查询都会失去主数据来源，所以必须保守处理。
    ensure_parent_dir(path)
    temp_path = path.with_suffix(path.suffix + ".tmp")
    temp_path.write_text(
        json.dumps(index_data, ensure_ascii=False, indent=2, sort_keys=False),
        encoding="utf-8",
    )
    temp_path.replace(path)


def next_item_id(index_data: dict) -> str:
    # 这里用顺序 ID，主要是为了让 JSON 更稳定、调试更直观，不依赖路径本身做主键。
    existing_ids = []
    for item in index_data["items"]:
        item_id = item.get("id", "")
        if item_id.startswith("img_"):
            try:
                existing_ids.append(int(item_id.split("_", 1)[1]))
            except ValueError:
                continue
    next_number = max(existing_ids, default=0) + 1
    return f"img_{next_number:06d}"


def build_item_lookups(index_data: dict) -> tuple[dict, dict, dict]:
    # 查询、增量更新、去重都会频繁按路径或哈希查 item，提前建索引能降低复杂度。
    # by_path 适合处理“同路径图片是否变化”，by_sha 适合处理“同内容图片是否被移动或重命名”。
    by_path = {}
    by_sha = {}
    by_id = {}
    for item in index_data["items"]:
        if item.get("relative_path"):
            by_path[item["relative_path"]] = item
        if item.get("sha256"):
            by_sha[item["sha256"]] = item
        if item.get("id"):
            by_id[item["id"]] = item
    return by_path, by_sha, by_id


def upsert_item(index_data: dict, item: dict) -> None:
    # 统一通过 id 覆盖，避免不同阶段的更新把同一图片插成多条记录。
    for idx, existing in enumerate(index_data["items"]):
        if existing.get("id") == item.get("id"):
            index_data["items"][idx] = item
            return
    index_data["items"].append(item)
