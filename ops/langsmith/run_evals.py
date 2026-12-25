from src.rag_homework.pipeline import main


def target(inputs: dict) -> dict:

    question = inputs["query"]

    response = main(question, use_reranking=True)

    return {
        "answer": response["response"]["answer"],
        "sources": response["response"]["sources"],
        "confidence": response["response"]["confidence"],
        "contexts": [doc.page_content for doc in response["documents"]],
        "retrieved_sources": [doc.metadata["doc_id"] for doc in response["documents"]],
    }


def run_evals():
    pass
