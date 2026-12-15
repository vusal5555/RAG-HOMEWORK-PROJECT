from evals.harness import load_test_set
from rag_homework.retrieve import retrieve, retrive_with_reranking


def test_retrieve():
    queries = load_test_set()

    for query in queries:
        results = retrieve(query["query"])
        assert results is not None
        assert len(results) > 0


def test_retrieve_with_reranking():
    queries = load_test_set()

    for query in queries:
        results = retrive_with_reranking(query["query"])
        assert results is not None
        assert 0 < len(results) <= 5
