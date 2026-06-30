# Django Web 端 PRD

## 1. 目标

在当前项目中新增一个 Django Web 端，用于把已有的 AI 相册能力变成可交互网页。

这个 Web 端的核心目标有 3 个：

1. 浏览全部图片
2. 通过 AI 提示词搜索图片
3. 在网页里触发“构建索引”，并看到每一步的进度

## 2. 技术栈

- Django
- Django Ninja
- Bootstrap 5
- django-bootstrap5
- htmx（优先用于轻量交互和轮询）
- Django Template
- 原生 JavaScript

## 3. 总体设计

Web 端作为展示层和控制层存在，不重写已有 AI 引擎逻辑。

本期规划里，Django 工程直接放在仓库根目录，不再额外套一层子目录。

职责分工：

- `ai-engine/`
  - 负责扫描图片、生成描述、生成向量、建立 FAISS、执行查询
- Django Web
  - 负责页面展示
  - 负责发起索引构建
  - 负责调用 AI 搜索接口
  - 负责展示搜索结果和任务进度

## 4. Django App 规划

新增一个 Django app：

- `web`

这个 app 负责：

- 首页和相册页面模板
- 全部图片展示
- AI 搜索页面
- 构建索引任务页面交互
- 调用 Django Ninja API

## 5. 页面结构

页面主区域采用 Bootstrap 5。

进入页面后显示两个标签页：

1. `全部图片`
2. `AI 智能搜索`

页面顶部建议包含：

- 项目标题
- 当前索引状态摘要
- `Ollama Health` 状态提示
- `构建索引` 按钮

其中 `Ollama Health` 建议放在页面右上角，用于显示当前本地 Ollama 服务状态。

状态建议包括：

- `checking`
- `healthy`
- `unhealthy`

前端交互尽量优先使用现成套件，不手写复杂 UI 机制。

优先使用：

- Bootstrap 5 Tabs
- Bootstrap 5 Modal
- Bootstrap 5 Progress
- django-bootstrap5
- htmx

## 6. 全部图片 页面

### 6.1 功能

- 展示相册中的全部图片
- 显示图片缩略图
- 显示基础信息：
  - 文件名
  - 摘要
  - OCR 文本摘要
  - 状态

### 6.2 展示方式

建议使用 Bootstrap 5 网格卡片布局：

- 桌面端多列
- 移动端单列或双列

每张图片卡片建议包含：

- 缩略图
- 文件名
- 一段简短摘要
- OCR 文本存在时显示简短标签
- 点击后可打开大图预览

### 6.3 数据来源

来源于主索引 JSON：

- `data/photo_index.json`

### 6.4 图片详情预览

每张图片都应支持点击后查看详情。

本期优先方案：

- 使用 `Bootstrap 5 Modal`

原因：

- 现成组件稳定
- 自带背景变深遮罩
- 不需要手写复杂弹层逻辑
- 移动端和桌面端行为更一致

打开图片后要求：

- 背景颜色变深
- 中间显示放大后的图片
- 侧边或下方显示图片详细信息

详细信息至少包括：

- 文件名
- 相对路径
- 文件大小
- 宽度
- 高度
- `mtime`
- `sha256`
- 摘要
- 描述
- OCR 文本（如有）

## 7. AI 智能搜索 页面

### 7.1 功能

- 输入提示词
- 点击搜索
- 调用 AI 检索接口
- 返回最相关图片

### 7.2 页面元素

- 输入框
- 搜索按钮
- 搜索模式提示
- 搜索结果区域

### 7.3 搜索流程

1. 用户输入提示词
2. 前端调用 Django Ninja 搜索接口
3. 后端调用 `ai-engine` 查询逻辑
4. 返回：
   - query_mode
   - results
5. 前端渲染搜索结果卡片

### 7.4 结果展示

每条结果建议显示：

- 图片缩略图
- 最终分数
- 文件名
- 摘要
- OCR 片段
- 可选的评分细节
- 点击后同样可打开图片详情 Modal

## 8. 构建索引 按钮

### 8.1 目标

网页里提供一个 `构建索引` 按钮，点击后启动整条 AI 引擎流水线。

### 8.2 流程步骤

构建索引至少展示 3 个步骤：

1. `扫描图片`
2. `生成 embedding`
3. `构建 FAISS 索引`

### 8.3 进度条要求

页面上每个步骤都需要有进度条。

建议每一步展示：

- 当前状态
  - `pending`
  - `running`
  - `done`
  - `failed`
- 百分比
- 当前进度值
- 总量
- `ETA`
- 简短说明

建议显示格式：

- `扫描图片 42 / 186`
- `22%`
- `ETA 03:15`

### 8.4 交互方式

前端点击按钮后：

1. 请求创建一个构建任务
2. 后端返回任务 id
3. 前端定时轮询任务状态接口
4. 页面持续更新每一步进度条

## 9. 任务系统设计

本期建议先做轻量任务系统，不必一开始就上 Celery。

初版建议：

- Django 启动一个后台线程或子进程执行任务
- 任务状态保存到：
  - 内存
  - 或 JSON 状态文件

任务状态至少包括：

- `task_id`
- `status`
- `current_step`
- `steps`
- `message`
- `started_at`
- `finished_at`

其中 `steps` 建议结构：

```json
[
  {
    "key": "scan",
    "label": "扫描图片",
    "status": "running",
    "progress": 35,
    "current": 42,
    "total": 186,
    "eta_seconds": 195,
    "eta_text": "03:15"
  },
  {
    "key": "embed",
    "label": "生成 embedding",
    "status": "pending",
    "progress": 0,
    "current": 0,
    "total": 186,
    "eta_seconds": null,
    "eta_text": ""
  },
  {
    "key": "index",
    "label": "构建索引",
    "status": "pending",
    "progress": 0,
    "current": 0,
    "total": 1,
    "eta_seconds": null,
    "eta_text": ""
  }
]
```

说明：

- `progress` 用于 Bootstrap Progress 百分比展示
- `current` / `total` 用于展示真实进度
- `eta_text` 用于直接渲染给用户看

## 10. Django Ninja API 规划

建议提供以下接口。

### 10.1 图片列表

- `GET /api/photos`

返回：

- 图片列表
- 分页信息

### 10.2 AI 搜索

- `POST /api/search`

请求：

```json
{
  "query": "找有药盒的照片"
}
```

返回：

- `query_mode`
- `results`

### 10.3 创建构建索引任务

- `POST /api/index/build`

返回：

- `task_id`
- 初始任务状态

### 10.4 查询任务状态

- `GET /api/index/tasks/{task_id}`

返回：

- 当前步骤
- 每一步状态
- 每一步进度
- 每一步 `current / total`
- 每一步 `ETA`
- 总状态

### 10.5 当前索引摘要

- `GET /api/index/status`

返回：

- 是否存在索引
- 图片总数
- ready 数量
- failed 数量
- 最近更新时间

### 10.6 Ollama 健康检查

- `GET /api/ollama/health`

返回：

- 当前 Ollama 是否可连接
- 当前模型服务是否可用
- 错误信息（如有）

建议返回结构：

```json
{
  "status": "healthy",
  "message": "Ollama is reachable"
}
```

或：

```json
{
  "status": "unhealthy",
  "message": "Connection refused"
}
```

## 11. Template 组织方式

模板要求拆成 3 类文件：

- HTML
- CSS
- JS

建议结构：

- HTML
  - 页面骨架
  - 标签页
  - 卡片容器
  - 进度条容器
  - 图片详情 Modal 容器
- CSS
  - 页面布局
  - 卡片样式
  - 搜索结果样式
  - 进度区样式
- JS
  - 搜索提交
  - 标签切换增强
  - 构建任务轮询
  - 进度条更新
  - 图片详情 Modal 数据填充

## 12. Bootstrap 5 使用要求

前端统一用 Bootstrap 5。

重点使用：

- `nav nav-tabs`
- `container`
- `row / col`
- `card`
- `progress`
- `badge`
- `button`
- `modal`

补充约束：

- 优先使用 Bootstrap 官方组件，不手写遮罩层和弹窗系统
- 优先使用 `django-bootstrap5` 输出表单和基础样式
- 优先使用 `htmx` 做轮询和局部刷新，减少自写前端状态管理

## 13. 页面交互流程

### 13.1 首页进入

1. 用户打开页面
2. 默认展示 `全部图片`
3. 同时展示索引状态摘要

### 13.2 AI 搜索

1. 用户切换到 `AI 智能搜索`
2. 输入提示词
3. 点击搜索
4. 前端请求 `/api/search`
5. 渲染结果

### 13.3 构建索引

1. 用户点击 `构建索引`
2. 前端请求 `/api/index/build`
3. 获取 `task_id`
4. 开始轮询 `/api/index/tasks/{task_id}`
5. 更新每一步进度条
6. 任务完成后刷新状态摘要

## 14. 与现有 AI 引擎的关系

Django Web 端不重写 AI 引擎算法。

它应尽量复用：

- `ai-engine/main.py`
- `ai-engine/src/scan_and_caption.py`
- `ai-engine/src/build_embeddings.py`
- `ai-engine/src/build_faiss_index.py`
- `ai-engine/src/query_album.py`

建议方式：

- Django 后端直接调用这些 Python 模块
- 不建议网页层再去复制一份 AI 逻辑
- Web 页面和 API 默认从仓库根目录读取 `photos/` 和 `data/`，由 `ai-engine/` 负责底层处理逻辑

## 15. 本期不做

- 用户系统
- 权限系统
- 图片上传
- 多任务并发队列
- WebSocket
- 复杂后台管理

## 16. 测试目录规划

除了 `ai-engine/test/unittest/` 之外，根目录还需要单独保留 Django/Web 层测试目录：

- `test/unittest/`

职责区分如下：

- `ai-engine/test/unittest/`
  - AI 引擎层单元测试
- `test/unittest/`
  - Django 页面层、Django Ninja API、任务状态接口、前后端交互相关测试

后续 Django 实现完成后，建议这里至少包含：

- 页面视图测试
- API 测试
- 构建索引任务状态测试
- Ollama Health 接口测试
- 搜索接口测试

## 17. 成功标准

- 用户能在网页里浏览全部图片
- 用户能通过提示词搜索图片
- 用户能点击按钮构建索引
- 页面能看到每一步进度条
- 页面整体风格统一，使用 Bootstrap 5

## 18. 一句话版本

这是一个基于 `Django + Django Ninja + Bootstrap 5` 的相册网页层，提供“全部图片浏览”“AI 智能搜索”“构建索引进度展示”三项核心能力，并复用现有 `ai-engine` 作为底层 AI 能力引擎。
