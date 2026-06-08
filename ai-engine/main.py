#!/usr/bin/env python3
"""主入口。

负责把扫描图片、生成向量、构建索引、查询相册这几步串起来，
便于后续直接从命令行驱动整条本地智能相册流水线。
"""

import argparse
import sys
from pathlib import Path

from tqdm import tqdm

ROOT_DIR = Path(__file__).resolve().parent
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from build_embeddings import build_embeddings  # noqa: E402
from build_faiss_index import build_faiss_index  # noqa: E402
from query_album import query_album  # noqa: E402
from scan_and_caption import scan_and_caption  # noqa: E402
from utils import load_config  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    # 所有子命令都围绕 PRD 中的四段主流程展开，避免把控制逻辑散落到多个脚本。
    parser = argparse.ArgumentParser(description="Smart album local pipeline.")
    parser.add_argument(
        "--config",
        default="config.yaml",
        help="Path to the project config file.",
    )

    subparsers = parser.add_subparsers(dest="command", required=False)

    scan_parser = subparsers.add_parser(
        "scan", help="Scan photos and generate captions."
    )
    scan_parser.add_argument(
        "--force", action="store_true", help="Regenerate captions for all images."
    )
    scan_parser.add_argument(
        "--limit", type=int, default=None, help="Limit number of images to process."
    )

    subparsers.add_parser("embed", help="Build or refresh summary embeddings.")
    subparsers.add_parser("index", help="Build or refresh the FAISS index.")

    query_parser = subparsers.add_parser("query", help="Search the smart album.")
    query_parser.add_argument("text", help="Natural language query.")
    query_parser.add_argument(
        "--top-k", type=int, default=None, help="FAISS recall size."
    )
    query_parser.add_argument(
        "--top-n", type=int, default=None, help="Number of final results."
    )

    pipeline_parser = subparsers.add_parser(
        "pipeline", help="Run scan, embed and index in sequence."
    )
    pipeline_parser.add_argument(
        "--force", action="store_true", help="Regenerate captions for all images."
    )
    pipeline_parser.add_argument(
        "--limit", type=int, default=None, help="Limit number of images to process."
    )

    return parser


def print_query_result(result: dict) -> None:
    # 查询结果默认给人看，所以这里直接做成稳定、易扫读的终端输出格式。
    print(f"query_mode: {result['query_mode']}")
    print(f"returned: {len(result['results'])}")
    print()
    for index, item in enumerate(result["results"], start=1):
        print(f"{index}. score={item['final_score']:.4f} path={item['relative_path']}")
        print(f"   summary: {item.get('summary', '')}")
        if item.get("ocr_text"):
            print(f"   ocr_text: {item['ocr_text']}")


def main() -> int:
    # 入口只负责参数调度，不在这里堆业务逻辑，避免后续 CLI 与模块实现耦合过深。
    parser = build_parser()
    args = parser.parse_args()
    config = load_config(Path(args.config))
    # 无参数直接执行全流程，目的是降低首次使用门槛，避免用户必须记住 pipeline 子命令。
    command = args.command or "pipeline"

    if command == "scan":
        result = scan_and_caption(config, force=args.force, limit=args.limit)
        print(result)
        return 0

    if command == "embed":
        result = build_embeddings(config)
        print(result)
        return 0

    if command == "index":
        result = build_faiss_index(config)
        print(result)
        return 0

    if command == "query":
        result = query_album(
            config, query=args.text, top_k=args.top_k, top_n=args.top_n
        )
        print_query_result(result)
        return 0

    if command == "pipeline":
        # 无参数运行时默认走完整流水线，并用阶段级进度条提示当前执行位置。
        steps = [
            (
                "scan",
                lambda: scan_and_caption(
                    config,
                    force=getattr(args, "force", False),
                    limit=getattr(args, "limit", None),
                ),
            ),
            ("embed", lambda: build_embeddings(config)),
            ("index", lambda: build_faiss_index(config)),
        ]
        results = {}
        with tqdm(total=len(steps), desc="pipeline", unit="step") as progress:
            for step_name, step_fn in steps:
                # set_postfix_str 用来实时标记当前阶段，否则总进度条只能看见数字，看不出卡在哪一段。
                progress.set_postfix_str(step_name)
                results[step_name] = step_fn()
                progress.update(1)
        scan_result = results["scan"]
        embed_result = results["embed"]
        index_result = results["index"]
        print({"scan": scan_result, "embed": embed_result, "index": index_result})
        return 0

    parser.error("Unsupported command.")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
