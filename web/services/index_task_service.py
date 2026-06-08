"""索引任务服务。

构建索引是长流程，页面需要查看阶段状态、current/total 和 ETA。
这里先用轻量线程 + 进程内状态表实现，后续如果任务规模变大再换更重的队列系统。
"""

import threading
import time
import uuid
from copy import deepcopy

from web.services import ai_engine_bridge


STEP_LABELS = {
    "scan": "扫描图片",
    "embed": "生成 embedding",
    "index": "构建 FAISS 索引",
}

TASKS: dict[str, dict] = {}
TASKS_LOCK = threading.Lock()


def _new_step(key: str) -> dict:
    return {
        "key": key,
        "label": STEP_LABELS[key],
        "status": "pending",
        "progress": 0,
        "current": 0,
        "total": 0,
        "eta_seconds": None,
        "eta_text": None,
        "message": "",
    }


def _new_task(force: bool, limit: int | None) -> dict:
    task_id = uuid.uuid4().hex
    return {
        "task_id": task_id,
        "status": "pending",
        "current_step": None,
        "message": "",
        "started_at": int(time.time()),
        "finished_at": None,
        "options": {"force": force, "limit": limit},
        "steps": [_new_step("scan"), _new_step("embed"), _new_step("index")],
    }


def _update_step(task_id: str, step_key: str, payload: dict) -> None:
    with TASKS_LOCK:
        task = TASKS[task_id]
        task["current_step"] = step_key
        if payload.get("status") == "running":
            task["status"] = "running"

        for step in task["steps"]:
            if step["key"] != step_key:
                continue
            step["status"] = payload.get("status", step["status"])
            step["progress"] = payload.get("progress", step["progress"])
            step["current"] = payload.get("current", step["current"])
            step["total"] = payload.get("total", step["total"])
            step["eta_seconds"] = payload.get("eta_seconds", step["eta_seconds"])
            step["eta_text"] = payload.get("eta_text", step["eta_text"])
            step["message"] = payload.get("message", step["message"])
            break


def _run_task(task_id: str, force: bool, limit: int | None) -> None:
    try:
        with TASKS_LOCK:
            TASKS[task_id]["status"] = "running"
            TASKS[task_id]["message"] = "任务开始执行。"

        scan_result = ai_engine_bridge.run_scan(
            force=force,
            limit=limit,
            progress_callback=lambda payload: _update_step(task_id, "scan", payload),
        )
        _update_step(
            task_id,
            "scan",
            {
                "status": "done",
                "progress": 100,
                "message": f"processed={scan_result['processed']} skipped={scan_result['skipped']} failed={scan_result['failed']}",
            },
        )

        embed_result = ai_engine_bridge.run_embed(
            progress_callback=lambda payload: _update_step(task_id, "embed", payload),
        )
        _update_step(
            task_id,
            "embed",
            {
                "status": "done",
                "progress": 100,
                "message": f"generated={embed_result['generated_embeddings']} reused={embed_result['reused_embeddings']}",
            },
        )

        index_result = ai_engine_bridge.run_index(
            progress_callback=lambda payload: _update_step(task_id, "index", payload),
        )
        _update_step(
            task_id,
            "index",
            {
                "status": "done",
                "progress": 100,
                "message": f"index_size={index_result['index_size']} dimension={index_result['dimension']}",
            },
        )

        with TASKS_LOCK:
            TASKS[task_id]["status"] = "done"
            TASKS[task_id]["message"] = "索引构建完成。"
            TASKS[task_id]["finished_at"] = int(time.time())
    except Exception as exc:  # noqa: BLE001
        with TASKS_LOCK:
            task = TASKS[task_id]
            task["status"] = "failed"
            task["message"] = str(exc)
            task["finished_at"] = int(time.time())
            current_step = task.get("current_step")
            if current_step:
                for step in task["steps"]:
                    if step["key"] == current_step:
                        step["status"] = "failed"
                        step["message"] = str(exc)
                        break


def create_index_task(force: bool = False, limit: int | None = None) -> dict:
    task = _new_task(force=force, limit=limit)
    with TASKS_LOCK:
        TASKS[task["task_id"]] = task

    worker = threading.Thread(
        target=_run_task,
        kwargs={"task_id": task["task_id"], "force": force, "limit": limit},
        daemon=True,
    )
    worker.start()
    return deepcopy(task)


def get_index_task(task_id: str) -> dict:
    with TASKS_LOCK:
        task = TASKS.get(task_id)
        if task is None:
            return {"task_id": task_id, "status": "not_found", "message": "任务不存在。", "steps": []}
        return deepcopy(task)
