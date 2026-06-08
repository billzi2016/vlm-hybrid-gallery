"""ai-engine 桥接层。

本项目最终采用直接 import 模块的方式挂接 ai-engine。
这里统一处理 sys.path、配置加载、健康检查和函数转调，
避免页面层和 API 层直接散落依赖 ai-engine 的细节。
"""

import importlib
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path
from types import ModuleType


REPO_ROOT = Path(__file__).resolve().parents[2]
AI_ENGINE_ROOT = REPO_ROOT / "ai-engine"
AI_ENGINE_SRC = AI_ENGINE_ROOT / "src"


def _ensure_engine_path() -> None:
    for path in (AI_ENGINE_ROOT, AI_ENGINE_SRC):
        path_text = str(path)
        if path_text not in sys.path:
            sys.path.insert(0, path_text)


def _load_module(name: str) -> ModuleType:
    _ensure_engine_path()
    return importlib.import_module(name)


def load_engine_config() -> dict:
    utils = _load_module("utils")
    return utils.load_config(AI_ENGINE_ROOT / "config.yaml")


def check_ollama_health() -> dict:
    """检查 Ollama 健康状态。"""
    config = load_engine_config()
    url = f"{config['ollama_base_url']}/api/tags"
    try:
        with urllib.request.urlopen(url, timeout=3) as response:
            payload = json.loads(response.read().decode("utf-8"))
        models = payload.get("models", [])
        return {
            "status": "healthy",
            "base_url": config["ollama_base_url"],
            "model_count": len(models),
            "vlm_model": config["vlm_model"],
            "embedding_model": config["embedding_model"],
        }
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        return {
            "status": "unhealthy",
            "base_url": config["ollama_base_url"],
            "message": str(exc),
            "vlm_model": config["vlm_model"],
            "embedding_model": config["embedding_model"],
        }


def run_scan(force: bool = False, limit: int | None = None, progress_callback=None) -> dict:
    module = _load_module("scan_and_caption")
    return module.scan_and_caption(
        load_engine_config(),
        force=force,
        limit=limit,
        progress_callback=progress_callback,
    )


def run_embed(progress_callback=None) -> dict:
    module = _load_module("build_embeddings")
    return module.build_embeddings(load_engine_config(), progress_callback=progress_callback)


def run_index(progress_callback=None) -> dict:
    module = _load_module("build_faiss_index")
    return module.build_faiss_index(load_engine_config(), progress_callback=progress_callback)


def search(query: str, top_k: int | None = None, top_n: int | None = None) -> dict:
    module = _load_module("query_album")
    return module.query_album(load_engine_config(), query=query, top_k=top_k, top_n=top_n)
