"""通用工具函数。

这里集中放配置加载、图片基础处理、文本规整等底层能力，
其余模块只依赖这些稳定的小工具，避免重复实现。
"""

import base64
import hashlib
import json
import os
import re
from pathlib import Path

from PIL import Image


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}


def parse_scalar(value: str):
    value = value.strip()
    if not value:
        return ""
    if (value.startswith('"') and value.endswith('"')) or (
        value.startswith("'") and value.endswith("'")
    ):
        return value[1:-1]
    lowered = value.lower()
    if lowered == "true":
        return True
    if lowered == "false":
        return False
    try:
        if "." in value:
            return float(value)
        return int(value)
    except ValueError:
        return value


def load_config(config_path: Path) -> dict:
    # 这里故意使用轻量解析而不是再引入 YAML 依赖，便于先把第一版本地流程跑通。
    # 代价是它只支持当前这种简单 key:value 结构，不适合复杂嵌套配置。
    config_path = config_path.expanduser().resolve()
    if not config_path.is_file():
        raise FileNotFoundError(f"配置文件不存在: {config_path}")

    config = {}
    for raw_line in config_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        config[key.strip()] = parse_scalar(value)

    project_root = config_path.parent
    for key in (
        "photos_dir",
        "json_index_path",
        "h5_embeddings_path",
        "faiss_index_path",
        "faiss_id_map_path",
    ):
        config[key] = str((project_root / str(config[key])).resolve())

    # 这里需要同时保留两个根路径概念：
    # 1. _project_root: 当前 ai-engine 目录
    # 2. _repo_root: 真正的仓库根目录，用于把 photos/、data/ 等路径统一成稳定相对路径
    # 否则当图片和索引目录位于 ai-engine 上一级时，relative_to() 会直接报错。
    photos_root = Path(config["photos_dir"]).resolve()
    data_root = Path(config["json_index_path"]).resolve().parent
    repo_root = Path(
        os.path.commonpath([str(project_root), str(photos_root), str(data_root)])
    )

    config["_project_root"] = str(project_root)
    config["_repo_root"] = str(repo_root)
    config["_config_path"] = str(config_path)
    return config


def ensure_parent_dir(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def list_image_files(photos_dir: Path) -> list[Path]:
    # 统一在这里约束可处理的图片扩展名，后续扫描逻辑不再重复判断。
    return sorted(
        path
        for path in photos_dir.rglob("*")
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
    )


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def get_image_metadata(path: Path) -> dict:
    # 这些字段既用于增量判断，也用于后续的质量评分和调试排查。
    with Image.open(path) as image:
        width, height = image.size
    stat = path.stat()
    return {
        "file_name": path.name,
        "file_size": int(stat.st_size),
        "mtime": int(stat.st_mtime),
        "sha256": sha256_file(path),
        "width": int(width),
        "height": int(height),
    }


def encode_image_base64(image_path: Path) -> str:
    with image_path.open("rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")


def parse_json_content(content: str) -> dict:
    # VLM 实际返回时可能会夹杂额外文本，这里做一次兜底提取，减少解析脆弱性。
    # 真正目标不是“完美解析任意文本”，而是尽量容忍模型偶发的不完全遵守格式。
    content = content.strip()
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        start = content.find("{")
        end = content.rfind("}")
        if start != -1 and end != -1 and start < end:
            return json.loads(content[start : end + 1])
        raise ValueError(f"模型返回内容不是有效 JSON: {content}")


def format_query(instruction: str, query: str) -> str:
    return f"Instruct: {instruction}\nQuery: {query}"


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def tokenize_text(text: str) -> list[str]:
    return re.findall(r"[A-Za-z0-9]+|[\u4e00-\u9fff]+", normalize_text(text))


def keyword_overlap_score(query: str, text: str) -> float:
    # 这是规则重排里的轻量文本信号，不求复杂，但要足够稳定和便宜。
    # 这里先给“整句直接命中”最高分，再退回 token overlap，避免简单明确查询被低估。
    if not query or not text:
        return 0.0

    normalized_query = normalize_text(query)
    normalized_text = normalize_text(text)
    if normalized_query and normalized_query in normalized_text:
        return 1.0

    query_tokens = set(tokenize_text(query))
    text_tokens = set(tokenize_text(text))
    if not query_tokens:
        return 0.0
    overlap = len(query_tokens & text_tokens) / len(query_tokens)
    return clamp(overlap, 0.0, 1.0)


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))
