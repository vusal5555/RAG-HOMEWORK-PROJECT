import json
import time
from statistics import mean

from ops.langsmith.setup import load_test_set
from src.rag_homework.retrieve import retrive_with_reranking


def recall_at_k(
    expected_sources: list[str],
    retrieved_sources: list[str],
    k: int = 5,
) -> float:

    if not expected_sources:
        return 0.0

    expected_sources = set(expected_sources)

    retrieved = set(retrieved_sources[:k])

    matches = expected_sources.intersection(retrieved)
    return len(matches) / len(expected_sources)


def hit_at_k(
    expected_sources: list[str],
    retrieved_sources: list[str],
    k: int = 5,
) -> float:

    if k <= 0:
        raise ValueError("k must be positive")

    expected_sources = set(expected_sources)

    retrieved = set(retrieved_sources[:k])

    matches = expected_sources.intersection(retrieved)

    if len(matches) > 0:
        return 1.0
    return 0.0


def evaluate_retrieval(queries: list[dict], retrieval_fn):
    results = []
    for query in queries:
        question_id = query["id"]
        question = query["query"]
        difficulty = query["difficulty"]
        expected_sources = query["expected_sources"]
        start_time = time.perf_counter()
        documents = retrieval_fn(question)
        latency_ms = (time.perf_counter() - start_time) * 1000
        retrieved_sources = [doc.metadata["doc_id"] for doc in documents]
        results.append(
            {
                "id": question_id,
                "question": question,
                "difficulty": difficulty,
                "expected_sources": expected_sources,
                "retrieved_sources": retrieved_sources,
                "recall": recall_at_k(expected_sources, retrieved_sources, k=8),
                "hit": hit_at_k(expected_sources, retrieved_sources, k=8),
                "latency_ms": latency_ms,
            }
        )
    return results


def summarize_results(results: list[dict]) -> dict:

    if not results:
        return {
            "avg_recall": 0.0,
            "hit_rate": 0.0,
            "avg_latency_ms": 0.0,
            "total_queries": len(results),
        }

    avg_recall = mean(result["recall"] for result in results)
    hit_rate = mean(result["hit"] for result in results)
    avg_latency_ms = mean(result["latency_ms"] for result in results)
    return {
        "avg_recall": avg_recall,
        "hit_rate": hit_rate,
        "avg_latency_ms": avg_latency_ms,
        "total_queries": len(results),
    }


def save_as_json(results: list[dict], path: str):

    summary = summarize_results(results)

    results_dict = {
        "summary": summary,
        "results": results,
    }

    with open(path, "w", encoding="utf-8") as f:
        json.dump(results_dict, f, indent=4)


if __name__ == "__main__":
    queries = load_test_set()
    results = evaluate_retrieval(queries, retrive_with_reranking)

    save_as_json(results, "ops/evaluations/results/reranking_top8.json")

    print(summarize_results(results))
