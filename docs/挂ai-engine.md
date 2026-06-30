# 挂 ai-engine 说明

这个文档专门说明：后续 Django Web 层应该如何挂接当前仓库里的 `ai-engine/`。

目标不是重写一套 AI 流程，而是让 Django 直接复用现有引擎能力。

## 1. 总体原则

Django Web 层只负责：

- 页面展示
- API 暴露
- 任务调度
- 状态查询

`ai-engine/` 负责：

- 扫描图片
- 生成描述 / 摘要 / OCR
- 生成 embedding
- 建立 FAISS 索引
- 执行 AI 搜索

所以接入原则很明确：

- Django 不重写 AI 逻辑
- Django 只“挂”已有 `ai-engine/`

## 2. 推荐挂接方式

有两种主流方式。

### 方式 A：直接 import Python 模块

例如 Django 直接调用：

- `ai-engine/src/scan_and_caption.py`
- `ai-engine/src/build_embeddings.py`
- `ai-engine/src/build_faiss_index.py`
- `ai-engine/src/query_album.py`

优点：

- 速度快
- 代码复用直接
- 结构更清晰
- 更容易拿到函数返回值和中间状态

缺点：

- Django 需要处理 `sys.path`
- 异常会直接在同进程里冒出来

### 方式 B：子进程调用 `main.py`

例如 Django 用 `subprocess` 调：

```bash
python ai-engine/main.py scan
python ai-engine/main.py embed
python ai-engine/main.py index
python ai-engine/main.py query "..."
```

优点：

- 边界清晰
- 和命令行行为一致
- 隔离性更好

缺点：

- 不容易拿到细粒度进度
- 任务状态管理更麻烦
- 解析 stdout 成本更高

## 3. 本项目采用方案

本项目最终采用：

- **方式 A：直接 import 模块**

原因：

1. 你现在已经有清晰的 Python 模块：
   - `scan_and_caption`
   - `build_embeddings`
   - `build_faiss_index`
   - `query_album`
2. Django 页面要展示每一步进度条
3. Django 页面要显示 `current / total / ETA`
4. 这些都更适合同进程直接调用

也就是说：

- 搜索：优先直接 import `query_album`
- 构建索引：优先直接 import `scan_and_caption` / `build_embeddings` / `build_faiss_index`

## 4. Django 侧桥接层

建议在 Django 里单独建一个桥接模块：

- `web/services/ai_engine_bridge.py`

这个模块负责：

- 加载 `ai-engine/config.yaml`
- 调整 `sys.path`
- import `ai-engine/src/` 里的模块
- 提供 Django 可直接调用的包装函数

## 5. 推荐目录职责

建议 Django 侧分成这几个层次：

- `web/api.py`
  - Django Ninja API
- `web/views.py`
  - 页面渲染
- `web/services/ai_engine_bridge.py`
  - 挂 `ai-engine/`
- `web/services/index_task_service.py`
  - 管理索引任务和进度状态
- `web/services/search_service.py`
  - 搜索请求封装
- `web/services/photo_service.py`
  - 图片列表读取封装

## 6. 搜索怎么挂

### 6.1 推荐流程

1. 用户在网页输入提示词
2. Django Ninja `POST /api/search`
3. API 调 `search_service`
4. `search_service` 调 `ai_engine_bridge.search(query)`
5. `ai_engine_bridge` 内部调用：
   - `load_config(...)`
   - `query_album(config, query=...)`
6. 把结果返回前端

### 6.2 推荐桥接接口

建议 `ai_engine_bridge.py` 暴露：

```python
def search(query: str, top_k: int | None = None, top_n: int | None = None) -> dict:
    ...
```

返回值直接透传 `query_album` 的结果即可。

## 7. 全部图片列表怎么挂

这个页面不需要直接调用模型。

推荐方式：

- Django 直接读取：
  - `data/photo_index.json`

建议在 `photo_service.py` 里封装：

```python
def list_photos() -> list[dict]:
    ...
```

返回内容包括：

- relative_path
- file_name
- width / height
- file_size
- mtime
- sha256
- summary
- description
- ocr_text
- status

## 8. 构建索引怎么挂

### 8.1 推荐流程

网页点击 `构建索引` 后：

1. Django API 创建一个任务
2. 后台线程启动
3. 顺序执行：
   - `scan_and_caption`
   - `build_embeddings`
   - `build_faiss_index`
4. 每一步都更新任务状态
5. 前端轮询读取状态

### 8.2 推荐桥接接口

建议 `ai_engine_bridge.py` 提供：

```python
def run_scan(force: bool = False, limit: int | None = None) -> dict:
    ...

def run_embed() -> dict:
    ...

def run_index() -> dict:
    ...
```

### 8.3 为什么不要直接调 `main.py`

如果只是为了跑通，调 `main.py` 当然可以。

但你现在页面需求里有：

- 三段进度条
- 当前进度值
- ETA

所以更适合：

- 直接调底层模块
- 在 Django 任务层跟踪状态

## 9. 任务状态怎么挂

建议专门做一个任务管理层：

- `web/services/index_task_service.py`

职责：

- 创建任务 id
- 保存当前步骤
- 保存每一步进度
- 保存状态
- 保存开始/结束时间
- 供 `/api/index/tasks/{task_id}` 查询

建议任务状态结构：

```python
{
    "task_id": "...",
    "status": "running",
    "current_step": "scan",
    "steps": [
        {
            "key": "scan",
            "label": "扫描图片",
            "status": "running",
            "progress": 35,
            "current": 42,
            "total": 186,
            "eta_seconds": 195,
            "eta_text": "03:15",
        },
        ...
    ],
}
```

## 10. 路径怎么挂

这是接入里最容易出错的地方。

当前仓库结构是：

```text
.
├── photos/
├── data/
├── ai-engine/
└── manage.py
```

所以 Django 侧要注意：

- Django 在根目录运行
- `ai-engine/config.yaml` 在子目录
- `config.yaml` 里又会指向：
  - `../photos`
  - `../data`

推荐原则：

- Django 只知道仓库根目录
- `ai_engine_bridge.py` 里统一定位：
  - `repo_root`
  - `ai_engine_root`
  - `config_path`

不要在多个文件里各自拼路径。

## 11. sys.path 怎么挂

因为 `ai-engine/src/` 不在 Django 默认 import 路径里，所以桥接层里要统一处理。

建议做法：

```python
repo_root = Path(__file__).resolve().parents[2]
ai_engine_root = repo_root / "ai-engine"
src_root = ai_engine_root / "src"

if str(src_root) not in sys.path:
    sys.path.insert(0, str(src_root))
```

然后再 import：

```python
from utils import load_config
from scan_and_caption import scan_and_caption
from build_embeddings import build_embeddings
from build_faiss_index import build_faiss_index
from query_album import query_album
```

## 12. Ollama Health 怎么挂

页面右上角要显示：

- `Ollama Health`

建议 Django 提供：

- `GET /api/ollama/health`

桥接方式：

- Django 直接请求 `http://127.0.0.1:11434`
- 或通过桥接层统一封装一个健康检查函数

建议桥接接口：

```python
def check_ollama_health() -> dict:
    ...
```

返回：

- `healthy`
- `unhealthy`
- 错误信息

## 13. 错误处理建议

桥接层需要处理这些常见错误：

- Ollama 未启动
- 模型不存在
- `data/` 文件不存在
- FAISS 索引不存在
- JSON 损坏
- H5 文件损坏

原则：

- 在桥接层统一转成稳定错误结构
- 不要把底层 traceback 原样直接丢给前端

## 14. 为什么尽量不要重写

如果 Django 再自己重写一套：

- 扫描逻辑
- embedding 逻辑
- FAISS 构建逻辑
- 搜索逻辑

后果是：

- 两套行为会慢慢漂移
- CLI 和 Web 结果不一致
- 很难维护

所以正确做法是：

- Django 挂现有 `ai-engine/`
- Web 只负责展示和调度

## 15. 推荐落地顺序

建议你后续实现时按这个顺序来：

1. 先写 `web/services/ai_engine_bridge.py`
2. 先接 `search(query)` 能跑通
3. 再接 `list_photos()`
4. 再接 `run_scan() / run_embed() / run_index()`
5. 再接 `index_task_service.py`
6. 最后做页面和进度条

## 16. 一句话版本

Django 挂 `ai-engine/` 的正确方式，是通过一个统一桥接层直接 import 并复用现有引擎模块，让 Web 层只负责页面、API 和任务状态，而不是重写底层 AI 流程。
