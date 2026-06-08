# 测试脚本使用说明

## 1. test_vlm.py

这个脚本用于调用本地 `ollama` 的 `qwen3.6:35b`，对图片输出以下内容：

- 图片描述
- OCR文字
- 200字以内摘要

## 目录说明

- 脚本路径：`test/ai_model_test/test_vlm.py`
- 图片目录：`../photos/`

## 使用相对路径测试

请先进入 `ai-engine/` 目录再运行。

示例：

```bash
python3 test/ai_model_test/test_vlm.py ../photos/IMG_3316.JPG
```

这里的 `../photos/IMG_3316.JPG` 是上一级目录中真实存在的一张图片，使用的是相对路径。

```bash
python3 test/ai_model_test/test_vlm.py ../photos/IMG_3316.JPG
```

## 指定模型

默认模型是 `qwen3.6:35b`，也可以手动指定：

```bash
python3 test/ai_model_test/test_vlm.py ../photos/IMG_3316.JPG --model qwen3.6:35b
```

## 运行前提

- 本地已安装并启动 `ollama`
- 本地已拉取模型 `qwen3.6:35b`
- 图片文件放在上一级目录的 `photos/` 目录下

## 输出效果

运行后终端会打印三部分内容：

1. 图片描述
2. OCR文字
3. 200字以内摘要

如果图片中没有可见文字，终端会明确打印：

```text
未检测到可见文字
```

## 2. test_embedding.py

这个脚本用于调用本地 `ollama` 的 `qwen3-embedding:8b`，对内置的几句中文文本生成向量，并计算两两相似度。

### 运行方式

请在项目根目录下运行：

```bash
python3 test/ai_model_test/test_embedding.py
```

## 运行前提

- 本地已安装并启动 `ollama`
- 本地已拉取模型 `qwen3-embedding:8b`

## 输出效果

运行后终端会打印以下内容：

1. 当前使用的 embedding 模型名
2. 测试文本数量
3. 向量维度
4. 内置测试文本
5. 两两相似度结果（从高到低排序）
