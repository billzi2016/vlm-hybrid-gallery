# 管理节点视角下的当前架构

这个项目当前已经很接近“管理节点 + 执行层”的形态。

- `Django` 更像管理节点：负责页面、API、任务创建、状态查询、进度展示。
- `ai-engine` 更像执行层：负责扫描图片、调用模型、生成 embedding、构建 `FAISS` 索引。
- 前端进度更新不是 `SSE`，而是浏览器轮询任务状态接口。

## 当前职责划分

### Django 层

`Django` 主要承担控制面职责：

- 页面入口：`web/views.py`
- API 入口：`web/api.py`
- 索引任务编排：`web/services/index_task_service.py`
- `ai-engine` 桥接：`web/services/ai_engine_bridge.py`
- 前端进度轮询：`web/static/web/js/index_build.js`

这一层的核心特点是：

- 接收“开始构建索引”的请求
- 在本地线程中启动任务
- 维护任务状态
- 提供任务状态查询接口
- 把进度渲染到页面

### ai-engine 层

`ai-engine` 负责真正的执行逻辑：

- 扫描与语义生成：`ai-engine/src/scan_and_caption.py`
- 向量生成：`ai-engine/src/build_embeddings.py`
- `FAISS` 索引构建：`ai-engine/src/build_faiss_index.py`

这一层的核心特点是：

- 真正调用 `Ollama` 做图片理解和 embedding
- 真正读写索引文件、向量文件和映射文件
- 真正构建 `FAISS` 索引

## 构建索引的实际流程

当前“构建索引”不是空壳，也不是只做前端进度条。

完整流程是：

1. 前端点击“构建索引”
2. 浏览器调用 `POST /api/index/build`
3. Django 创建任务并启动后台线程
4. 线程依次执行：
   - `scan`
   - `embed`
   - `index`
5. 每个阶段通过 `progress_callback` 回传状态
6. Django 把状态存进进程内任务表
7. 前端轮询 `GET /api/index/tasks/{task_id}` 获取最新进度
8. 页面更新进度条、状态、ETA 和消息

## Mermaid 架构图

```mermaid
flowchart LR
    U[用户浏览器]
    FE[前端页面<br/>index.html + index_build.js]
    DJ[Django 管理节点<br/>views/api/index_task_service]
    BR[ai_engine_bridge]
    SCAN[scan_and_caption.py<br/>扫描图片 + VLM]
    EMBED[build_embeddings.py<br/>embedding]
    FAISS[build_faiss_index.py<br/>构建 FAISS]
    OLLAMA[Ollama]
    DATA[(photo_index.json / H5 / FAISS 文件)]

    U --> FE
    FE -->|POST /api/index/build| DJ
    FE -->|GET /api/index/tasks/{task_id}| DJ
    DJ --> BR
    BR --> SCAN
    BR --> EMBED
    BR --> FAISS
    SCAN --> OLLAMA
    EMBED --> OLLAMA
    SCAN --> DATA
    EMBED --> DATA
    FAISS --> DATA
    DJ -->|任务状态| FE
```

## Mermaid 调用流程图

```mermaid
sequenceDiagram
    participant B as 浏览器
    participant D as Django
    participant T as index_task_service
    participant A as ai_engine_bridge
    participant S as scan_and_caption
    participant E as build_embeddings
    participant F as build_faiss_index
    participant O as Ollama

    B->>D: POST /api/index/build
    D->>T: create_index_task()
    T-->>B: task_id

    par 轮询任务状态
        loop 每 1.2 秒
            B->>D: GET /api/index/tasks/{task_id}
            D-->>B: 当前状态/进度/ETA
        end
    and 后台执行任务
        T->>A: run_scan()
        A->>S: scan_and_caption()
        S->>O: /api/chat
        S-->>T: progress_callback

        T->>A: run_embed()
        A->>E: build_embeddings()
        E->>O: /api/embed
        E-->>T: progress_callback

        T->>A: run_index()
        A->>F: build_faiss_index()
        F-->>T: progress_callback
    end
```

## 为什么说它适合做管理节点

适合的原因：

- 已经有统一入口创建任务
- 已经有统一状态查询接口
- 已经有前端任务展示能力
- 已经把执行细节收敛到 `ai_engine_bridge` 后面

不适合直接长期承担重计算的原因：

- 任务状态保存在进程内内存，重启就丢
- 后台执行依赖本地线程，不适合横向扩展
- `Django` 进程自己承担模型调用和索引构建，耦合度偏高

## 更自然的演进方向

如果后续要正式演进成“管理节点 + 执行节点”，通常会这样拆：

- `Django` 保留：
  - 页面
  - API
  - 任务创建
  - 任务状态查询
  - 权限与调度入口
- 执行节点承接：
  - 图片扫描
  - 模型调用
  - embedding 生成
  - `FAISS` 构建
  - 执行结果回传

## 目标架构

目标形态可以理解为：`Django` 只负责控制面，真正的长任务交给独立执行节点。

### 目标职责划分

管理节点负责：

- 用户入口
- API 网关
- 任务创建
- 调度策略
- 任务状态存储
- 执行结果展示

执行节点负责：

- 拉取任务
- 执行 `scan`
- 执行 `embed`
- 执行 `FAISS index`
- 回传进度与结果

### Mermaid 目标架构图

```mermaid
flowchart LR
    U[用户浏览器]
    FE[前端页面]
    DJ[Django 管理节点]
    DB[(任务库 / 状态库)]
    Q[任务队列]
    W1[执行节点 A]
    W2[执行节点 B]
    W3[执行节点 N]
    OLLAMA[Ollama / 模型服务]
    DATA[(索引文件 / 向量文件 / 元数据)]

    U --> FE
    FE --> DJ
    DJ --> DB
    DJ --> Q
    W1 --> Q
    W2 --> Q
    W3 --> Q
    W1 --> OLLAMA
    W2 --> OLLAMA
    W3 --> OLLAMA
    W1 --> DATA
    W2 --> DATA
    W3 --> DATA
    W1 --> DB
    W2 --> DB
    W3 --> DB
    DJ --> DB
    DJ --> FE
```

### Mermaid 下发流程图

```mermaid
sequenceDiagram
    participant B as 浏览器
    participant D as Django 管理节点
    participant S as 状态库
    participant Q as 任务队列
    participant W as 执行节点
    participant O as 模型服务
    participant F as 文件存储

    B->>D: POST /api/index/build
    D->>S: 创建任务记录
    D->>Q: 投递索引任务
    D-->>B: 返回 task_id

    loop 前端轮询
        B->>D: GET /api/index/tasks/{task_id}
        D->>S: 读取任务状态
        D-->>B: 返回状态/进度/结果
    end

    W->>Q: 拉取任务
    W->>S: 更新为 running
    W->>O: 调用 caption / embed
    W->>F: 写入 JSON / H5 / FAISS
    W->>S: 持续回传 progress
    W->>S: 更新为 done / failed
```

## 当前方案与目标方案差异

当前方案：

- `Django` 进程自己起线程执行任务
- 任务状态只存在进程内内存
- 页面通过轮询拿状态
- 单机可用，但不适合多实例和高并发长任务

目标方案：

- `Django` 只负责任务编排和状态查询
- 执行节点独立消费任务
- 状态进入持久化存储
- 可扩展到多 worker、多机器、多模型实例

## 演进时最先该拆的层

如果要低风险演进，优先拆这三层：

1. 把 `TASKS` 进程内状态表替换成持久化状态存储
2. 把 `threading.Thread` 本地执行替换成队列投递
3. 把 `ai_engine_bridge` 后面的执行逻辑移到独立 worker

这样可以先保留前端和 API 不变，再逐步替换后端执行方式。

## 一句话结论

当前项目不是“只有 Django + SSE”的壳子，而是：

- `Django` 负责管理和编排
- `ai-engine` 负责真实计算
- 前端通过轮询展示长任务进度

它已经很适合被视为一个单机版管理节点原型。
