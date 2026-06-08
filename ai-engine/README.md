# 智能相册项目说明

这是一个本地“智能相册”引擎目录，用来对上一级的 `photos/` 目录中的图片做增量式理解、向量化和检索。

项目当前采用两类模型：

- `qwen3.6:35b`
  - 用于图片理解
  - 生成 `description`、`summary`、`ocr_text`
- `qwen3-embedding:8b`
  - 用于把摘要或查询文本转成向量
  - 配合 `FAISS` 做相似检索

## 项目目标

整条链路分成 4 步：

1. 扫描上一级 `photos/` 目录中的图片
2. 用 `VLM` 为图片生成描述、摘要和 OCR 文本
3. 将摘要转成向量并保存到 `H5`
4. 用 `FAISS` 建立索引，支持自然语言查询

这个项目是增量式的：

- 已处理且未变化的图片不会重复生成描述和摘要
- 已处理且摘要未变化的图片不会重复生成 embedding

## 目录结构

当前项目的主要结构如下：

```text
.
├── .gitignore
├── photos/
├── data/
└── ai-engine/
    ├── main.py
    ├── config.yaml
    ├── README.md
    ├── PRD_smart_album.md
    ├── project_tree.md
    ├── src/
    └── test/
```

各目录和文件作用：

- `ai-engine/main.py`
  - 命令行入口
- `ai-engine/config.yaml`
  - 项目配置
  - 包括模型名、上一级 `photos/` 和 `data/` 路径、检索参数
- `photos/`
  - 位于上一级目录的原始图片目录
- `data/`
  - 位于上一级目录的 JSON / H5 / FAISS 输出目录
- `ai-engine/src/`
  - 正式程序代码
- `ai-engine/test/ai_model_test/`
  - 模型能力测试脚本
- `ai-engine/test/unittest/`
  - 正式程序的单元测试
- `ai-engine/PRD_smart_album.md`
  - 项目产品设计说明
- `ai-engine/project_tree.md`
  - 预期项目结构说明

## 依赖环境

你当前使用的是 `conda base` 环境，不需要创建新的虚拟环境。

项目依赖：

- `ollama`
- `qwen3.6:35b`
- `qwen3-embedding:8b`
- `h5py`
- `faiss`
- `Pillow`

运行前请确认：

- `ollama` 已启动
- 本地已拉取模型：
  - `qwen3.6:35b`
  - `qwen3-embedding:8b`

## 配置文件

项目配置文件是：

```text
ai-engine/config.yaml
```

当前关键字段包括：

- `photos_dir`
- `json_index_path`
- `h5_embeddings_path`
- `faiss_index_path`
- `faiss_id_map_path`
- `vlm_model`
- `embedding_model`
- `photo_query_instruction`
- `ocr_query_instruction`
- `top_k`
- `top_n`
- `base_threshold`

如果要换模型，主要改这里：

```yaml
vlm_model: qwen3.6:35b
embedding_model: qwen3-embedding:8b
```

## 运行方式

请先进入 `ai-engine/` 目录再运行。

```bash
cd ai-engine
```

### 0. 直接运行完整流程

如果不带任何子命令：

```bash
python3 main.py
```

会默认直接执行完整流水线，等价于：

```bash
python3 main.py pipeline
```

运行过程中会使用 `tqdm` 显示阶段进度条、扫描图片进度条和 embedding 批处理进度条。

### 1. 扫描图片并生成描述

```bash
python3 main.py scan
```

如果只想先小范围测试：

```bash
python3 main.py scan --limit 2
```

如果要强制重新生成所有图片描述：

```bash
python3 main.py scan --force
```

### 2. 构建摘要 embedding

```bash
python3 main.py embed
```

### 3. 构建 FAISS 索引

```bash
python3 main.py index
```

### 4. 查询图片

```bash
python3 main.py query "找有药盒的照片"
```

也可以查询文字型内容：

```bash
python3 main.py query "找包含阿莫西林的照片"
```

### 5. 一次跑完整流水线

```bash
python3 main.py pipeline
```

如果只先测少量图片：

```bash
python3 main.py pipeline --limit 2
```

## 输出文件

处理后会在上一级 `data/` 下生成这些文件：

- `photo_index.json`
  - 图片主索引
  - 保存描述、摘要、OCR、文件信息、向量定位信息
- `summary_embeddings.h5`
  - 摘要向量文件
- `summary_embeddings.faiss`
  - FAISS 索引文件
- `faiss_id_map.json`
  - FAISS id 到图片记录的映射

## 检索策略

当前检索分两层：

1. 召回层
  - 用 `qwen3-embedding:8b` 把用户查询转成向量
  - 用 `FAISS` 做相似召回

2. 重排层
  - 不再额外调用大模型
  - 只做本地规则重排
  - 结合：
    - embedding 分数
    - summary 关键词重合
    - OCR 命中
    - 图片质量分
    - 重复图惩罚

另外还会结合：

- 手肘法动态截断
- 动态阈值过滤
- 低置信度空结果返回

## 测试

### 1. 模型测试脚本

目录：

```text
ai-engine/test/ai_model_test/
```

包括：

- `test_vlm.py`
  - 用于测试图片理解
- `test_embedding.py`
  - 用于测试 query/document embedding 差异

### 2. 单元测试

目录：

```text
ai-engine/test/unittest/
```

运行方式：

```bash
python3 -m unittest discover -s test/unittest -p 'test_*.py'
```

## 注意事项

- 上一级 `photos/` 已被根目录 `.gitignore` 忽略
- 上一级 `photos/` 中的图片可能涉及版权，不应提交到版本库
- 第一次运行会在上一级 `data/` 下生成索引和向量文件
- 当前项目已经实现了第一版骨架，但真实效果仍取决于：
  - 图片质量
  - VLM 摘要质量
  - embedding 召回表现
  - rerank 规则质量

## 建议联调顺序

如果你要做真实联调，建议按这个顺序跑：

```bash
python3 main.py scan --limit 2
python3 main.py embed
python3 main.py index
python3 main.py query "找你想测试的内容"
```
