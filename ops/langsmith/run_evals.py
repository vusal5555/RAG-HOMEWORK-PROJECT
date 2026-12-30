import asyncio

from langsmith import Client

from ops.langsmith.evaluators.answer_relevancy import evaluate_answer_relevancy
from ops.langsmith.evaluators.custom_csm import custom_judge
from ops.langsmith.evaluators.failthfullness import evaluate_faithfulness
from src.rag_homework.pipeline import main
from vector_store.vector import PINECONE_NAMESPACE

client = Client()

DATASET_NAME = "helix-rag-v1.0"


async def target(inputs: dict) -> dict:

    question = inputs["query"]

    response = await asyncio.to_thread(main, question, use_reranking=True)

    return {
        "answer": response["response"]["answer"],
        "sources": response["response"]["sources"],
        "confidence": response["response"]["confidence"],
        "contexts": [doc.page_content for doc in response["documents"]],
        "retrieved_sources": [doc.metadata["doc_id"] for doc in response["documents"]],
    }


async def run_evals():
    await client.aevaluate(
        target,
        data=DATASET_NAME,
        evaluators=[
            evaluate_answer_relevancy,
            custom_judge,
            evaluate_faithfulness,
        ],
        experiment_prefix="helix-rag-evaluation-v6",
        max_concurrency=1,
        metadata={
            "model": "gpt-6-luna",
            "retrieval_strategy": "reranking",
            "reranker_model": "pinecone-rerank-v0",
            "namespace": PINECONE_NAMESPACE,
            "prompt_version": "v2",
            "top_n": 8,
        },
    )


if __name__ == "__main__":
    asyncio.run(run_evals())
