#!/usr/bin/env python3
import argparse
import base64
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path


DEFAULT_MODEL = "qwen3.6:35b"
OLLAMA_URL = "http://127.0.0.1:11434/api/chat"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Use Ollama VLM to describe an image, extract OCR text, and generate a short summary."
    )
    parser.add_argument("image", help="Path to the input image")
    parser.add_argument(
        "--model",
        default=DEFAULT_MODEL,
        help=f"Ollama model name, default: {DEFAULT_MODEL}",
    )
    return parser.parse_args()


def image_to_base64(image_path: Path) -> str:
    with image_path.open("rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")


def build_prompt() -> str:
    return (
        "请严格返回 JSON，不要输出 JSON 以外的任何内容。"
        'JSON 结构必须是：{"description":"...","ocr_text":"...","summary_200":"..."}。'
        "要求如下："
        "1. description：准确描述图片主要内容。"
        "2. ocr_text：只输出图片中能看见的文字；如果没有文字，返回空字符串。"
        "3. summary_200：基于图片内容生成一段不超过200个中文字符的摘要。"
    )


def call_ollama(model: str, image_b64: str) -> dict:
    payload = {
        "model": model,
        "stream": False,
        "messages": [
            {
                "role": "user",
                "content": build_prompt(),
                "images": [image_b64],
            }
        ],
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


def parse_model_content(response_json: dict) -> dict:
    content = (
        response_json.get("message", {}).get("content", "").strip()
    )
    if not content:
        raise ValueError("模型没有返回内容。")

    try:
        return json.loads(content)
    except json.JSONDecodeError:
        start = content.find("{")
        end = content.rfind("}")
        if start != -1 and end != -1 and start < end:
            return json.loads(content[start : end + 1])
        raise ValueError(f"模型返回的内容不是有效 JSON：\n{content}")


def print_result(result: dict) -> None:
    ocr_text = result.get("ocr_text", "").strip()

    print("图片描述:")
    print(result.get("description", "").strip())
    print()

    print("OCR文字:")
    print(ocr_text if ocr_text else "未检测到可见文字")
    print()

    print("200字以内摘要:")
    print(result.get("summary_200", "").strip())


def main() -> int:
    args = parse_args()
    image_path = Path(args.image).expanduser().resolve()

    if not image_path.is_file():
        print(f"错误：图片不存在: {image_path}", file=sys.stderr)
        return 1

    try:
        image_b64 = image_to_base64(image_path)
        response_json = call_ollama(args.model, image_b64)
        result = parse_model_content(response_json)
    except urllib.error.URLError as exc:
        print(f"错误：无法连接到 Ollama：{exc}", file=sys.stderr)
        return 1
    except TimeoutError:
        print("错误：请求 Ollama 超时。", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1

    print_result(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
