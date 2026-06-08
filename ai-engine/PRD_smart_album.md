# 智能相册 PRD

## 1. 目标

构建一个本地“智能相册”系统，对上一级 `photos/` 目录中的图片进行自动理解、摘要、向量化和快速检索。系统应支持增量更新，避免对已处理图片重复生成描述、摘要和向量。

## 2. 核心能力

- 扫描上一级 `photos/` 下的图片文件。
- 使用 `VLM` 对图片生成描述和摘要。
- 将图片元数据、描述、摘要保存到可增量更新的 `JSON` 文件。
- 对摘要使用 `embedding` 模型生成向量。
- 将向量保存到 `H5` 文件，使用 `h5py` 的 `gzip` 压缩，`compression_opts=1`。
- 使用 `FAISS` 建立向量索引，支持快速相似检索。
- 用户输入查询文本时，先做 embedding，再做 `FAISS` 检索，返回最相似图片。
- 增加一层智能过滤与重排，减少无用召回。

## 3. 范围

本期包含：

- 图片扫描与去重识别。
- 描述与摘要生成。
- 增量式 `JSON` 持久化。
- 摘要向量化。
- `H5` 向量存储。
- `FAISS` 索引构建与查询。
- 基础的结果过滤与重排。

本期不包含：

- Web UI。
- 多用户系统。
- 云端同步。
- 视频处理。

## 4. 输入与输出

输入：

- 图片目录：`../photos/`
- 用户查询文本

输出：

- 图片元数据与语义信息：`../data/photo_index.json`
- 摘要向量文件：`../data/summary_embeddings.h5`
- FAISS 索引文件：`../data/summary_embeddings.faiss`
- 可选的映射文件：`../data/faiss_id_map.json`
- 统一配置文件：`ai-engine/config.yaml`

## 5. 数据流程

### 5.1 首次构建

1. 扫描上一级 `photos/` 中全部图片。
2. 为每张图片生成稳定标识。
3. 检查 `photo_index.json` 中是否已存在该图片记录。
4. 不存在则调用 `VLM` 生成：
   - `description`
   - `summary`
5. 将结果写入 `photo_index.json`。
6. 读取所有有效摘要，作为 `document` 原文输入，使用 `embedding` 模型生成向量。
7. 将向量写入 `summary_embeddings.h5`。
8. 用同一批向量构建 `FAISS` 索引并保存。

### 5.2 增量更新

1. 再次扫描上一级 `photos/`。
2. 对每张图片计算稳定标识和变更指纹。
3. 如果图片已存在且内容未变，不重新生成描述和摘要。
4. 如果图片新增或内容变化，仅对该图片重新生成描述、摘要与向量。
5. 更新 `JSON`、`H5`、`FAISS` 和映射关系。

## 6. 增量策略

建议每张图片保存以下去重与变更信息：

- `relative_path`
- `file_name`
- `file_size`
- `mtime`
- `sha256`
- `image_width`
- `image_height`

增量判断规则：

- 优先使用 `sha256` 判断内容是否变化。
- 如果 `relative_path` 相同但 `sha256` 变化，视为图片已更新。
- 如果 `sha256` 已存在但路径变化，视为同一图片被移动或重命名，可复用已有描述、摘要和向量。

## 7. JSON 设计

建议采用单文件可增量结构：

```json
{
  "version": 1,
  "vlm_model": "qwen3.6:35b",
  "embedding_model": "qwen3-embedding:8b",
  "updated_at": "2026-06-08T12:00:00Z",
  "items": [
    {
      "id": "img_000001",
      "relative_path": "../photos/IMG_3316.JPG",
      "file_name": "IMG_3316.JPG",
      "file_size": 1234567,
      "mtime": 1760000000,
      "sha256": "xxx",
      "width": 3024,
      "height": 4032,
      "description": "......",
      "summary": "......",
      "ocr_text": "",
      "tags": [],
      "embedding_row": 0,
      "faiss_id": 0,
      "status": "ready"
    }
  ]
}
```

设计原则：

- `items` 中只保存业务可读信息和向量定位信息。
- 不把大向量直接塞进 JSON。
- `embedding_row` 用于对应 `H5` 中的行号。
- `faiss_id` 用于对应 `FAISS` 索引内 ID。

## 8. H5 设计

建议使用 `h5py` 保存：

- 数据集名：`embeddings`
- 形状：`[N, D]`
- 类型：`float32`
- 压缩：`compression="gzip"`
- 压缩级别：`compression_opts=1`

建议同时保存辅助数据集：

- `ids`
- `relative_paths`
- `sha256s`

好处：

- 读取快。
- 空间占用低于纯 JSON。
- 易于和 `FAISS` 重建流程对齐。

## 9. FAISS 设计

建议初版使用：

- 小规模数据：`IndexFlatIP`
- 向量先做 `L2 normalize`
- 使用内积近似余弦相似度

原因：

- 实现简单。
- 结果稳定。
- 适合先把功能跑通。

如果未来图片很多，再升级到：

- `IndexIVFFlat`
- `IndexHNSWFlat`

## 10. Query / Document Embedding 策略

`Qwen3-Embedding-8B` 的 `query` 侧和 `document` 侧不应完全同样处理。

### 10.1 Document 侧

入库时，图片摘要作为 `document` 输入，直接使用原始文本，不添加 instruction 前缀。

示例：

```text
一张室内场景照片，桌上摆着药盒和说明书。
```

### 10.2 Query 侧

查询时，用户输入应包装为带 instruction 的 `query`，以获得更稳定的检索效果。

推荐格式：

```text
Instruct: Given a photo search query, retrieve relevant photo summaries that answer the query.
Query: 找有药盒的照片
```

如果是 OCR / 文本查找型查询，可切换成更偏文本检索的 instruction：

```text
Instruct: Given a text lookup query, retrieve relevant photo OCR text and summaries that answer the query.
Query: 找包含阿莫西林的照片
```

## 11. 查询流程

1. 用户输入查询文本。
2. 识别查询意图，选择合适的 query instruction。
3. 将用户查询包装成 `Instruct + Query` 格式。
4. 使用 `qwen3-embedding:8b` 对 query 文本生成向量。
5. 对查询向量做归一化。
6. 使用 `FAISS` 检索 top-k 候选图片。
7. 根据候选图片的摘要、描述、OCR、路径和质量特征进行过滤与重排。
8. 返回最终排序结果。

## 11.1 配置文件约定

建议在 `ai-engine/` 目录使用 `config.yaml`，至少包含以下字段：

- `vlm_model`: `qwen3.6:35b`
- `embedding_model`: `qwen3-embedding:8b`
- `photo_query_instruction`
- `ocr_query_instruction`
- `photos_dir`
- `json_index_path`
- `h5_embeddings_path`
- `faiss_index_path`
- `faiss_id_map_path`
- `top_k`
- `top_n`
- `base_threshold`

## 12. 智能过滤与重排

这是系统效果的关键，不建议只做“裸 FAISS + 固定 cosine 阈值”。

建议的策略：

- 先召回 `top_k=30` 候选，不直接只取第一名。
- 使用手肘法在分数序列中寻找自然断点。
- 叠加最低置信度和动态阈值过滤。
- 对候选做规则过滤，去掉明显无关或低价值图片。
- 再对剩余候选做重排，返回最终 `top_n=5` 或 `top_n=10`。
- 支持“无结果返回”，而不是硬返回无用召回。

这里的 `rerank` 指的是本地规则重排，不再额外调用一次大模型或 VLM。原因是再次调用 `qwen3.6:35b` 做 rerank 成本高且速度慢，不适合作为默认检索链路。

### 12.1 手肘法动态截断

将 `FAISS` 返回的分数按从高到低排序：

```text
s1, s2, s3, ..., sk
```

计算相邻分差：

```text
gap_i = s_i - s_(i+1)
```

如果某个位置的 `gap` 明显最大，并且该位置之前的分数整体较高，则该位置可视为一个自然断点。

示例：

```text
0.83, 0.81, 0.80, 0.78, 0.52, 0.50, 0.49
```

这里 `0.78 -> 0.52` 是明显拐点，则前 4 个候选可视为高置信召回。

### 12.2 动态阈值

不能只依赖一个固定阈值。建议结合以下量：

- `s1`：第一名分数
- `s2`：第二名分数
- `mu`：top-k 平均分
- `sigma`：top-k 标准差
- `gap = s1 - s2`

可采用类似规则：

```text
dynamic_threshold = max(
  base_threshold,
  mu + 0.8 * sigma,
  s1 - 0.12
)
```

然后只保留：

```text
score >= dynamic_threshold
```

如果 `s1` 本身偏低，或者所有分数都挤在一起，则宁可返回空结果。

### 12.3 低置信度空结果

以下情况应允许直接返回“未找到明确匹配结果”：

- `s1` 低于最低可接受分数
- 手肘点不明显
- `s1` 与 `s2` 差距过小，说明没有明确第一名
- 动态阈值过滤后没有高质量候选

### 12.4 过滤规则

- `summary` 为空的图片降权。
- 明显无语义价值的图片降权，例如纯黑、纯白、严重模糊、误拍地面、镜头遮挡。
- 重复图片只保留最清晰或分辨率最高的一张。
- OCR 查询强相关时，优先保留含有效 `ocr_text` 的图片。

### 12.5 重排信号

候选最终分数可由以下信号加权组成：

- `embedding_similarity`
- `summary_query_overlap`
- `description_query_overlap`
- `ocr_query_overlap`
- 图片质量分
- 是否为重复图主图

可先用简单加权：

```text
final_score =
0.70 * embedding_similarity +
0.15 * summary_overlap +
0.10 * ocr_overlap +
0.05 * quality_score
```

说明：

- `embedding_similarity` 来自 `FAISS` 召回结果
- `summary_overlap` 由 query 与 summary 的关键词重合度得到
- `ocr_overlap` 主要用于药名、票据、菜单等文本型查询
- `quality_score` 由预先计算的图片质量特征得到
- `duplicate_penalty` 可作为额外扣分项，避免重复图占满结果

### 12.6 查询意图识别

可以把查询大致分成几类，采用不同重排策略：

- 视觉对象型：例如“找猫”“找蛋糕”“找海边”
- 场景事件型：例如“聚餐照片”“旅游照片”
- 文本查找型：例如“找有药名的照片”“找发票”
- 时间线索型：例如“最近拍的菜单”

策略建议：

- 文本查找型提高 `ocr_text` 权重。
- 视觉对象型提高 `summary` 与 `description` 权重。
- 时间线索型可把 `mtime` 作为轻量重排因子。

## 13. 无用图片排除

你提到“排除无用的”，建议单独做一层图片质量与可检索价值评估。

每张图片可增加：

- `quality_score`
- `is_duplicate`
- `is_low_information`
- `is_blurry`
- `is_occluded`

初版可以用规则近似：

- 分辨率过低，降权。
- 文件极小且内容单一，降权。
- VLM 摘要出现“模糊”“遮挡”“纯色背景”等关键词，降权。
- 与已存在图片哈希接近或向量极近时，标记为重复候选。

## 14. 模型建议

建议初版使用：

- VLM：`qwen3.6:35b`
- Embedding：`qwen3-embedding:8b`

原因：

- 这两个模型你本地已经测试过。
- 便于先打通从图片理解到向量检索的完整链路。

## 15. 失败恢复

需要支持中断恢复：

- `JSON` 应先写临时文件，再原子替换。
- 每张图片单独记录处理状态。
- 某张图片失败不影响整体流程继续。
- 向量文件和索引文件支持重建。

建议状态：

- `pending`
- `ready`
- `failed`
- `skipped`

## 16. 成功标准

- 已处理图片不会被重复描述和摘要。
- 新增图片能被增量加入。
- 查询能在本地快速返回相似图片。
- 相似结果中明显无关图片比例较低。
- 数据文件可长期复用，而不是每次全量重建。

## 17. 后续实现建议

建议后续实现拆成 4 个模块：

- `scan_and_caption.py`
- `build_embeddings.py`
- `build_faiss_index.py`
- `query_album.py`
- `rerank.py`

配置内容包括：

- 图片目录
- JSON 路径
- H5 路径
- FAISS 路径
- VLM 模型名
- Embedding 模型名
- Query instruction
- OCR query instruction
- top_k / top_n

## 18. 测试目录规划

后续正式程序的单元测试目录统一放在：

- `ai-engine/test/unittest/`

这个目录用于测试 PRD 对应的正式实现模块，例如：

- 图片扫描与增量判断
- JSON 持久化
- H5 向量保存
- FAISS 索引构建
- 查询流程
- 手肘法动态截断
- 动态阈值过滤
- 重排逻辑

## 19. 一句话版本

这是一个本地增量式智能相册：先用 `VLM` 给图片生成描述和摘要，落到 `JSON`；再把摘要转成向量存到 `H5`；最后用 `FAISS` 建索引，支持自然语言查询和更智能的结果过滤与重排。
