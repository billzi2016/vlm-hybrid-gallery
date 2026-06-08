"""图片扫描与语义生成。

负责扫描 photos 目录、做增量判断，并在需要时调用 VLM 生成 description、
summary 和 OCR 文本，然后回写到主 JSON 索引。
"""

import json
import time
import urllib.error
import urllib.request
from pathlib import Path

from tqdm import tqdm

from storage_json import (
    build_item_lookups,
    load_index,
    next_item_id,
    save_index,
    upsert_item,
)
from utils import (
    encode_image_base64,
    get_image_metadata,
    list_image_files,
    parse_json_content,
    sha256_text,
)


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


def build_prompt() -> str:
    # 这里把输出强约束成 JSON，是为了降低后续解析的不确定性。
    return (
        "请严格返回 JSON，不要输出 JSON 以外的任何内容。"
        'JSON 结构必须是：{"description":"...","ocr_text":"...","summary":"..."}。'
        "要求如下："
        "1. description：准确描述图片主要内容。"
        "2. ocr_text：只输出图片中能看见的文字；如果没有文字，返回空字符串。"
        "3. summary：基于图片内容生成一段不超过200个中文字符的摘要。"
    )


def call_ollama_caption(config: dict, image_path: Path) -> dict:
    # 每张图都走同一套接口封装，后续替换模型或补重试策略时改这一处即可。
    payload = {
        "model": config["vlm_model"],
        "stream": False,
        "messages": [
            {
                "role": "user",
                "content": build_prompt(),
                "images": [encode_image_base64(image_path)],
            }
        ],
    }
    request = urllib.request.Request(
        f"{config['ollama_base_url']}/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(
        request, timeout=int(config["caption_timeout_seconds"])
    ) as response:
        response_json = json.loads(response.read().decode("utf-8"))

    content = response_json.get("message", {}).get("content", "").strip()
    if not content:
        raise ValueError("VLM 没有返回内容。")
    return parse_json_content(content)


def build_item(
    config: dict,
    image_path: Path,
    metadata: dict,
    existing_item: dict | None,
    caption: dict | None,
) -> dict:
    # 统一把图片物理信息、语义信息、向量定位信息收束成一个 item 结构。
    # 无论是首次生成、增量更新还是失败回写，最终都收敛到同一个 item 结构，后续模块就不用分支判断来源。
    repo_root = Path(config["_repo_root"])
    relative_path = image_path.resolve().relative_to(repo_root).as_posix()
    item_id = existing_item["id"] if existing_item else None
    description = existing_item.get("description", "") if existing_item else ""
    ocr_text = existing_item.get("ocr_text", "") if existing_item else ""
    summary = existing_item.get("summary", "") if existing_item else ""
    status = existing_item.get("status", "ready") if existing_item else "ready"
    error_message = ""

    if caption is not None:
        description = str(caption.get("description", "")).strip()
        ocr_text = str(caption.get("ocr_text", "")).strip()
        summary = str(caption.get("summary", "")).strip()
        status = "ready"

    if not item_id:
        item_id = ""

    return {
        "id": item_id,
        "relative_path": relative_path,
        "file_name": metadata["file_name"],
        "file_size": metadata["file_size"],
        "mtime": metadata["mtime"],
        "sha256": metadata["sha256"],
        "width": metadata["width"],
        "height": metadata["height"],
        "description": description,
        "summary": summary,
        "summary_sha256": sha256_text(summary) if summary else "",
        "ocr_text": ocr_text,
        "tags": existing_item.get("tags", []) if existing_item else [],
        "embedding_row": existing_item.get("embedding_row") if existing_item else None,
        "faiss_id": existing_item.get("faiss_id") if existing_item else None,
        "status": status,
        "error_message": error_message,
    }


def scan_and_caption(
    config: dict,
    force: bool = False,
    limit: int | None = None,
    progress_callback=None,
) -> dict:
    # 这是第一阶段主流程：只对新增、变更或缺字段的图片调用 VLM，避免重复花时间。
    photos_dir = Path(config["photos_dir"])
    index_path = Path(config["json_index_path"])
    index_data = load_index(index_path, config)
    by_path, by_sha, _ = build_item_lookups(index_data)

    processed = 0
    skipped = 0
    failed = 0
    pending_images = []
    index_dirty = False

    image_paths = list_image_files(photos_dir)
    if limit is not None:
        image_paths = image_paths[:limit]
    start_time = time.time()

    # 先做一轮轻量预扫描，把“不需要重新跑模型”的图片直接统计进已完成进度。
    # 这样进度条会从真实完成位置起步，而不是每次都从 0 开始看起来像重跑全量。
    for image_path in image_paths:
        metadata = get_image_metadata(image_path)
        relative_path = (
            image_path.resolve().relative_to(Path(config["_repo_root"])).as_posix()
        )
        existing_item = by_path.get(relative_path) or by_sha.get(metadata["sha256"])

        should_generate = (
            force
            or existing_item is None
            or existing_item.get("sha256") != metadata["sha256"]
            or not existing_item.get("description")
            or not existing_item.get("summary")
        )
        # 这里的增量判断不是只看路径：
        # 1. 路径相同但 sha 变化，说明图片内容变了，必须重生成
        # 2. sha 相同但路径变了，说明图片只是移动/重命名，可复用旧语义
        # 3. 字段缺失时也要补跑，否则索引会长期处于不完整状态

        if should_generate:
            pending_images.append((image_path, metadata, existing_item))
            continue

        skipped += 1
        item = build_item(config, image_path, metadata, existing_item, None)
        if not item["id"]:
            item["id"] = next_item_id(index_data)
        upsert_item(index_data, item)
        by_path[item["relative_path"]] = item
        by_sha[item["sha256"]] = item
        index_dirty = True

    if index_dirty:
        save_index(index_path, index_data)

    if progress_callback is not None:
        progress_callback(
            _build_progress_payload(
                status="running",
                current=skipped,
                total=len(image_paths),
                start_time=start_time,
                message="预扫描完成。",
            )
        )

    with tqdm(
        total=len(image_paths), initial=skipped, desc="scan", unit="image"
    ) as progress:
        if not pending_images:
            progress.set_postfix_str("all-up-to-date")

        for image_path, metadata, existing_item in pending_images:
            progress.set_postfix_str(image_path.name)

            caption = None
            try:
                # 只有真正需要时才调用模型，这就是增量式设计的核心收益。
                caption = call_ollama_caption(config, image_path)
                processed += 1

                item = build_item(config, image_path, metadata, existing_item, caption)
                if not item["id"]:
                    item["id"] = next_item_id(index_data)
                upsert_item(index_data, item)
                # 每张图处理后立即落盘，而不是等整批结束再写，是为了支持长流程中断恢复。
                save_index(index_path, index_data)
                by_path[item["relative_path"]] = item
                by_sha[item["sha256"]] = item
            except (urllib.error.URLError, TimeoutError, ValueError) as exc:
                failed += 1
                item = build_item(config, image_path, metadata, existing_item, None)
                if not item["id"]:
                    item["id"] = next_item_id(index_data)
                item["status"] = "failed"
                item["error_message"] = str(exc)
                upsert_item(index_data, item)
                # 失败也要回写索引，否则下一次排查时看不到哪张图坏了、为什么坏。
                save_index(index_path, index_data)
            finally:
                progress.update(1)
                if progress_callback is not None:
                    progress_callback(
                        _build_progress_payload(
                            status="running",
                            current=progress.n,
                            total=len(image_paths),
                            start_time=start_time,
                            message=image_path.name,
                        )
                    )

    if progress_callback is not None:
        progress_callback(
            _build_progress_payload(
                status="done",
                current=len(image_paths),
                total=len(image_paths),
                start_time=start_time,
                message="扫描阶段完成。",
            )
        )

    return {
        "processed": processed,
        "skipped": skipped,
        "failed": failed,
        "total_seen": len(image_paths),
    }
