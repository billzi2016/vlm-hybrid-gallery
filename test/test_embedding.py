#!/usr/bin/env python3
import json
import math
import sys
import urllib.error
import urllib.request


DEFAULT_MODEL = "qwen3-embedding:8b"
OLLAMA_URL = "http://127.0.0.1:11434/api/embed"
SENTENCES = [
    "今天天气很好，适合去公园散步。",
    "阳光不错，很适合外出走走。",
    "我喜欢研究多模态模型和图像理解。",
    "视觉语言模型可以同时处理图片和文字。",
    "麻辣火锅很好吃，尤其适合和朋友一起吃。",
]


def call_ollama(model: str, texts: list[str]) -> dict:
    payload = {
        "model": model,
        "input": texts,
        "truncate": True,
    }
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        OLLAMA_URL,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=300) as response:
        return json.loads(response.read().decode("utf-8"))


def cosine_similarity(vec1: list[float], vec2: list[float]) -> float:
    dot_product = sum(a * b for a, b in zip(vec1, vec2))
    norm1 = math.sqrt(sum(v * v for v in vec1))
    norm2 = math.sqrt(sum(v * v for v in vec2))
    if norm1 == 0 or norm2 == 0:
        raise ValueError("向量范数为 0，无法计算相似度。")
    return dot_product / (norm1 * norm2)


def main() -> int:
    try:
        response_json = call_ollama(DEFAULT_MODEL, SENTENCES)
        embeddings = response_json.get("embeddings", [])
    except urllib.error.URLError as exc:
        print(f"错误：无法连接到 Ollama：{exc}", file=sys.stderr)
        return 1
    except TimeoutError:
        print("错误：请求 Ollama 超时。", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1

    if len(embeddings) != len(SENTENCES):
        print("错误：返回的向量数量与输入文本数量不一致。", file=sys.stderr)
        return 1

    print(f"模型: {DEFAULT_MODEL}")
    print(f"文本数量: {len(SENTENCES)}")
    print(f"向量维度: {len(embeddings[0]) if embeddings else 0}")
    print()

    print("测试文本:")
    for index, sentence in enumerate(SENTENCES, start=1):
        print(f"{index}. {sentence}")
    print()

    similarities = []
    for i in range(len(SENTENCES)):
        for j in range(i + 1, len(SENTENCES)):
            score = cosine_similarity(embeddings[i], embeddings[j])
            similarities.append((score, i, j))

    similarities.sort(reverse=True)

    print("两两相似度（从高到低）:")
    for score, i, j in similarities:
        print(f"{i + 1} <-> {j + 1}: {score:.4f}")
        print(f"  A: {SENTENCES[i]}")
        print(f"  B: {SENTENCES[j]}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
