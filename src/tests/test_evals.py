import asyncio
from unittest.mock import patch

from evals.harness import evaluate, load_test_set


def test_evaluate(tmp_path, monkeypatch):
    queries = load_test_set()[:1]

    results_dir = tmp_path / "src/evals/results"
    results_dir.mkdir(parents=True)
    monkeypatch.chdir(tmp_path)

    with patch("evals.harness.load_test_set", return_value=queries):
        results = asyncio.run(evaluate(use_reranking=False))

    assert isinstance(results, dict)
    assert len(results["results"]) == 1
    assert 0 <= results["faithfulness"] <= 1
    assert 0 <= results["answer_relevance"] <= 1
    assert 0 <= results["context_precision"] <= 1
    assert (results_dir / "baseline.json").exists()
