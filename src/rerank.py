"""本地轻量重排。

这里不再额外调用大模型，而是融合 embedding 分数、OCR 命中、摘要关键词重合、
图片质量和重复图惩罚，做低成本的结果过滤与重排。
"""

import math

from utils import clamp, keyword_overlap_score


LOW_INFO_KEYWORDS = ("模糊", "遮挡", "纯色", "纯黑", "纯白", "看不清", "低清晰度", "无明显内容")
OCR_HINT_KEYWORDS = ("药", "发票", "编号", "单据", "文字", "处方", "说明书", "菜单", "药名", "价格")


def infer_query_mode(query: str) -> str:
    # 先粗分“语义找图”和“文字找图”，后面同样的候选会走不同权重。
    lowered = query.strip().lower()
    if any(keyword in lowered for keyword in OCR_HINT_KEYWORDS):
        return "ocr"
    if any(char.isdigit() for char in lowered):
        return "ocr"
    return "photo"


def estimate_quality_score(item: dict) -> float:
    # 质量分尽量只依赖预先可得特征，避免查询时再做重计算。
    width = max(int(item.get("width", 0)), 0)
    height = max(int(item.get("height", 0)), 0)
    file_size = max(int(item.get("file_size", 0)), 0)
    summary = item.get("summary", "")
    pixels = width * height

    resolution_score = clamp(pixels / 1_500_000.0, 0.0, 1.0)
    size_score = clamp(file_size / 600_000.0, 0.0, 1.0)
    low_info_penalty = 0.0
    if any(keyword in summary for keyword in LOW_INFO_KEYWORDS):
        low_info_penalty += 0.3
    if width < 480 or height < 480:
        low_info_penalty += 0.2

    score = 0.6 * resolution_score + 0.4 * size_score - low_info_penalty
    return clamp(score, 0.0, 1.0)


def find_elbow_index(scores: list[float]) -> int:
    # 用相邻分差找自然断点，避免只靠固定 cosine 阈值一刀切。
    if len(scores) <= 1:
        return max(len(scores) - 1, 0)

    gaps = [scores[idx] - scores[idx + 1] for idx in range(len(scores) - 1)]
    max_gap = max(gaps)
    return gaps.index(max_gap)


def compute_dynamic_threshold(scores: list[float], base_threshold: float) -> float:
    # 阈值跟着本次召回分布走，查询很泛时收紧，查询很准时允许保留更多候选。
    if not scores:
        return base_threshold

    mean_score = sum(scores) / len(scores)
    variance = sum((score - mean_score) ** 2 for score in scores) / len(scores)
    sigma = math.sqrt(variance)
    s1 = scores[0]
    return max(base_threshold, mean_score + 0.8 * sigma, s1 - 0.12)


def filter_candidates(candidates: list[dict], base_threshold: float) -> list[dict]:
    # 先做一轮低成本过滤，尽早把低置信候选裁掉，后续重排只处理更小集合。
    if not candidates:
        return []

    scores = [candidate["embedding_score"] for candidate in candidates]
    s1 = scores[0]
    s2 = scores[1] if len(scores) > 1 else 0.0

    if s1 < base_threshold:
        return []
    if len(scores) > 1 and (s1 - s2) < 0.01 and s1 < base_threshold + 0.08:
        return []

    elbow_index = find_elbow_index(scores)
    threshold = compute_dynamic_threshold(scores, base_threshold)

    filtered = [
        candidate
        for idx, candidate in enumerate(candidates)
        if idx <= elbow_index and candidate["embedding_score"] >= threshold
    ]

    if not filtered and s1 >= max(base_threshold, 0.60):
        return [candidates[0]]
    return filtered


def compute_final_score(query: str, item: dict, embedding_score: float, query_mode: str) -> tuple[float, dict]:
    # 最终分数不是单一相似度，而是把语义、文本、质量和重复惩罚合成一个可解释分。
    summary_score = keyword_overlap_score(query, item.get("summary", ""))
    description_score = keyword_overlap_score(query, item.get("description", ""))
    ocr_score = keyword_overlap_score(query, item.get("ocr_text", ""))
    quality_score = estimate_quality_score(item)
    duplicate_penalty = 0.15 if item.get("is_duplicate") else 0.0

    if query_mode == "ocr":
        final_score = (
            0.55 * embedding_score
            + 0.10 * summary_score
            + 0.10 * description_score
            + 0.20 * ocr_score
            + 0.05 * quality_score
            - duplicate_penalty
        )
    else:
        final_score = (
            0.65 * embedding_score
            + 0.15 * summary_score
            + 0.10 * description_score
            + 0.05 * ocr_score
            + 0.05 * quality_score
            - duplicate_penalty
        )

    return final_score, {
        "embedding_score": embedding_score,
        "summary_score": summary_score,
        "description_score": description_score,
        "ocr_score": ocr_score,
        "quality_score": quality_score,
        "duplicate_penalty": duplicate_penalty,
    }


def rerank_candidates(query: str, candidates: list[dict], base_threshold: float, top_n: int) -> list[dict]:
    # 这里默认返回给上层的是最终可展示结果，因此在这一层完成过滤、打分和排序。
    query_mode = infer_query_mode(query)
    filtered = filter_candidates(candidates, base_threshold)

    reranked = []
    for candidate in filtered:
        final_score, score_detail = compute_final_score(
            query=query,
            item=candidate["item"],
            embedding_score=candidate["embedding_score"],
            query_mode=query_mode,
        )
        reranked.append(
            {
                **candidate["item"],
                "final_score": final_score,
                "score_detail": score_detail,
            }
        )

    reranked.sort(key=lambda item: item["final_score"], reverse=True)
    return reranked[:top_n]
