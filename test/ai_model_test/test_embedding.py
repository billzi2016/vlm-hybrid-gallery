#!/usr/bin/env python3
import json
import math
import sys
import urllib.error
import urllib.request


DEFAULT_MODEL = "qwen3-embedding:8b"
OLLAMA_URL = "http://127.0.0.1:11434/api/embed"
QUERY_TASK = "Given a photo search query, retrieve relevant photo summaries that answer the query."
QUERY_TEXT = "找和多模态模型、图像理解相关的内容"
DOCUMENTS = [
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


def format_query(task: str, query: str) -> str:
    return f"Instruct: {task}\nQuery: {query}"


def main() -> int:
    formatted_query = format_query(QUERY_TASK, QUERY_TEXT)
    input_texts = [formatted_query] + DOCUMENTS

    try:
        response_json = call_ollama(DEFAULT_MODEL, input_texts)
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

    if len(embeddings) != len(input_texts):
        print("错误：返回的向量数量与输入文本数量不一致。", file=sys.stderr)
        return 1

    query_embedding = embeddings[0]
    document_embeddings = embeddings[1:]

    print(f"模型: {DEFAULT_MODEL}")
    print(f"文本数量: {len(input_texts)}")
    print(f"向量维度: {len(embeddings[0]) if embeddings else 0}")
    print()

    print("Query 侧输入（带前缀）:")
    print(formatted_query)
    print()

    print("Document 侧输入（原始文本，不加前缀）:")
    for index, document in enumerate(DOCUMENTS, start=1):
        print(f"{index}. {document}")
    print()

    similarities = []
    for index, document_embedding in enumerate(document_embeddings):
        score = cosine_similarity(query_embedding, document_embedding)
        similarities.append((score, index))
    similarities.sort(reverse=True)

    print("Query 与各个 Document 的相似度（从高到低）:")
    for rank, (score, index) in enumerate(similarities, start=1):
        print(f"{rank}. score={score:.4f}")
        print(f"   Document: {DOCUMENTS[index]}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
