import asyncio

from langsmith import Client

from ops.langsmith.evaluators.answer_relevancy import evaluate_answer_relevancy
from ops.langsmith.evaluators.custom_csm import custom_judge
from ops.langsmith.evaluators.failthfullness import evaluate_faithfulness
from src.rag_homework.pipeline import main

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
        experiment_prefix="helix-rag-evaluation-v2",
        max_concurrency=1,
        metadata={
            "model": "gpt-6-luna",
            "retrieval_strategy": "reranking",
            "namespace": "helix-rag-v1.0",
            "namespace": "checkpoint-3",
        },
    )


# async def reevaluate_csm():
#     await client.aevaluate(
#         "71a2abc4-2514-4da2-b3f7-6ea236f1d207",
#         evaluators=[custom_judge],
#         max_concurrency=1,
#     )


if __name__ == "__main__":
    asyncio.run(run_evals())
