"""本地轻量重排。

这里不再额外调用大模型，而是融合 embedding 分数、OCR 命中、摘要关键词重合、
图片质量和重复图惩罚，做低成本的结果过滤与重排。
"""

import math

from utils import clamp, keyword_overlap_score, tokenize_text


LOW_INFO_KEYWORDS = (
    "模糊",
    "遮挡",
    "纯色",
    "纯黑",
    "纯白",
    "看不清",
    "低清晰度",
    "无明显内容",
)
OCR_HINT_KEYWORDS = (
    "药",
    "发票",
    "编号",
    "单据",
    "文字",
    "处方",
    "说明书",
    "菜单",
    "药名",
    "价格",
)


def infer_query_mode(query: str) -> str:
    # 先粗分“语义找图”和“文字找图”，后面同样的候选会走不同权重。
    lowered = query.strip().lower()
    if any(keyword in lowered for keyword in OCR_HINT_KEYWORDS):
        return "ocr"
    if any(char.isdigit() for char in lowered):
        return "ocr"
    return "photo"


def is_short_query(query: str) -> bool:
    # 像“东方”“泳装”“猫”这类短查询天然更泛，不适合沿用长句检索的严格截断逻辑。
    # 这里把“token 很少”或“总长度很短”都视为短查询，后续放宽召回过滤。
    tokens = tokenize_text(query)
    normalized = query.strip()
    if not normalized:
        return False
    return len(tokens) <= 2 or len(normalized) <= 4


def estimate_quality_score(item: dict) -> float:
    # 质量分尽量只依赖预先可得特征，避免查询时再做重计算。
    # 这不是图像美学评分，而是“这张图适不适合被检索返回”的工程型质量分。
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
    # 直觉上就是：如果前几名是一团，后面突然掉一截，那个掉落点就是“手肘”。
    if len(scores) <= 1:
        return max(len(scores) - 1, 0)

    gaps = [scores[idx] - scores[idx + 1] for idx in range(len(scores) - 1)]
    max_gap = max(gaps)
    return gaps.index(max_gap)


def compute_dynamic_threshold(
    scores: list[float], base_threshold: float, short_query: bool = False
) -> float:
    # 阈值跟着本次召回分布走，查询很泛时收紧，查询很准时允许保留更多候选。
    # 这里同时参考：
    # 1. base_threshold：绝对下限
    # 2. mean + sigma：当前召回整体质量
    # 3. s1 - 0.12：相对第一名的保留带宽
    # 三者取 max，本质是在防止“整体分数很差但又被相对差值骗过去”。
    if not scores:
        return base_threshold

    mean_score = sum(scores) / len(scores)
    variance = sum((score - mean_score) ** 2 for score in scores) / len(scores)
    sigma = math.sqrt(variance)
    s1 = scores[0]
    if short_query:
        # 短查询更容易因为语义过泛而分数集中在一小段区间里，
        # 如果还坚持原来的严格阈值，就会出现“明明有一些还可以的结果，但被全部清空”。
        relaxed_base = max(base_threshold - 0.14, 0.20)
        return max(relaxed_base, mean_score + 0.45 * sigma, s1 - 0.22)
    return max(base_threshold, mean_score + 0.8 * sigma, s1 - 0.12)


def filter_candidates(
    query: str, candidates: list[dict], base_threshold: float, query_mode: str
) -> list[dict]:
    # 先做一轮低成本过滤，尽早把低置信候选裁掉，后续重排只处理更小集合。
    # 这里允许直接返回空结果，因为“查不到明确匹配”比“返回一堆垃圾图”更可接受。
    if not candidates:
        return []

    scores = [candidate["embedding_score"] for candidate in candidates]
    s1 = scores[0]
    s2 = scores[1] if len(scores) > 1 else 0.0
    short_query = is_short_query(query)
    effective_base = max(base_threshold - 0.14, 0.20) if short_query else base_threshold

    if s1 < effective_base:
        return []
    if (
        not short_query
        and len(scores) > 1
        and (s1 - s2) < 0.01
        and s1 < base_threshold + 0.08
    ):
        return []

    elbow_index = find_elbow_index(scores)
    threshold = compute_dynamic_threshold(scores, base_threshold, short_query=short_query)
    keep_until = elbow_index
    if short_query:
        # 短查询优先保留更宽的候选带，再交给后面的重排分数去排序，
        # 否则像“东方”这种泛词在手肘法处就会被截得过短。
        keep_until = max(elbow_index, min(len(candidates) - 1, 7))

    filtered = [
        candidate
        for idx, candidate in enumerate(candidates)
        if idx <= keep_until and candidate["embedding_score"] >= threshold
    ]
    # 双重约束的意思是：
    # 1. 先用手肘法限制候选范围
    # 2. 再用动态阈值保证保留下来的每一项都不至于太弱

    if short_query and not filtered and s1 >= max(effective_base, 0.24):
        # 对短查询再给一层保底，至少返回前几名给上层排序，而不是轻易直接空结果。
        return candidates[: min(5, len(candidates))]
    if not filtered and s1 >= max(base_threshold, 0.60):
        # 如果第一名很强，但前面的双重规则一个都没留下，就退回保底策略保留第一名。
        return [candidates[0]]
    return filtered


def compute_final_score(
    query: str, item: dict, embedding_score: float, query_mode: str
) -> tuple[float, dict]:
    # 最终分数不是单一相似度，而是把语义、文本、质量和重复惩罚合成一个可解释分。
    summary_score = keyword_overlap_score(query, item.get("summary", ""))
    description_score = keyword_overlap_score(query, item.get("description", ""))
    ocr_score = keyword_overlap_score(query, item.get("ocr_text", ""))
    quality_score = estimate_quality_score(item)
    duplicate_penalty = 0.15 if item.get("is_duplicate") else 0.0

    if query_mode == "ocr":
        # OCR 查询更依赖可见文字，所以这里主动提高 ocr_score 权重，降低纯语义权重。
        final_score = (
            0.55 * embedding_score
            + 0.10 * summary_score
            + 0.10 * description_score
            + 0.20 * ocr_score
            + 0.05 * quality_score
            - duplicate_penalty
        )
    else:
        # 普通找图更看语义相关性，因此 embedding 与 summary 的权重要更高。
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


def rerank_candidates(
    query: str, candidates: list[dict], base_threshold: float, top_n: int
) -> list[dict]:
    # 这里默认返回给上层的是最终可展示结果，因此在这一层完成过滤、打分和排序。
    query_mode = infer_query_mode(query)
    filtered = filter_candidates(query, candidates, base_threshold, query_mode)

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
