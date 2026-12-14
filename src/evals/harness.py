import asyncio
import json
import os
from statistics import mean
from textwrap import dedent

from dotenv import load_dotenv
from openai import AsyncOpenAI
from ragas.embeddings.base import embedding_factory
from ragas.llms import llm_factory
from ragas.metrics.collections import AnswerRelevancy, ContextPrecision, Faithfulness

from rag_homework.pipeline import main

load_dotenv()


client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))
llm = llm_factory("gpt-4o-mini", client=client, max_tokens=8192)
embeddings = embedding_factory("openai", model="text-embedding-3-small", client=client)

faithfulness_scorer = Faithfulness(llm=llm)
answer_relevancy_scorer = AnswerRelevancy(llm=llm, embeddings=embeddings)
context_precision_scorer = ContextPrecision(llm=llm)


def load_test_set() -> list[dict]:
    with open("src/evals/test_set.json", "r") as f:
        data = json.load(f)

        queries = data["queries"]

        return queries


def generate_markdown_summary(baseline: dict, reranking: dict):
    return dedent(f"""
    Total evaluation queries: {len(baseline["results"])}
    
    | Metric | Baseline | Reranking | Required |
    |---|---|---|---|
    | Faithfulness | {baseline["faithfulness"]:.3f} | {reranking["faithfulness"]:.3f} | >= 0.70 |
    | Answer Relevance | {baseline["answer_relevance"]:.3f} | {reranking["answer_relevance"]:.3f} | N/A |
    | Context Precision | {baseline["context_precision"]:.3f} | {reranking["context_precision"]:.3f} | >= 0.60 |
    """)


async def evaluate(use_reranking: bool = True) -> dict:
    queries = load_test_set()

    faithfulness_results = []
    relevancy_results = []
    context_precision_results = []

    results = []
    for query in queries:
        question = query["query"]
        ground_truth_answer = query["ground_truth_answer"]
        expected_sources = query["expected_sources"]

        response = main(question, use_reranking=use_reranking)
        generated_answer = response["response"]["answer"]

        retrieved_sources = [doc.metadata["doc_id"] for doc in response["documents"]]

        retrieved_contexts = [doc.page_content for doc in response["documents"]]

        faithfulness_result = await faithfulness_scorer.ascore(
            user_input=question,
            response=generated_answer,
            retrieved_contexts=retrieved_contexts,
        )

        relevancy_result = await answer_relevancy_scorer.ascore(
            user_input=question,
            response=generated_answer,
        )

        context_precision_result = await context_precision_scorer.ascore(
            user_input=question,
            reference=ground_truth_answer,
            retrieved_contexts=retrieved_contexts,
        )

        faithfulness_results.append(faithfulness_result)
        relevancy_results.append(relevancy_result)
        context_precision_results.append(context_precision_result)

        all_values = {
            "query_id": query["id"],
            "question": question,
            "ground_truth_answer": ground_truth_answer,
            "expected_sources": expected_sources,
            "generated_answer": generated_answer,
            "retrieved_sources": retrieved_sources,
            "retrieved_contexts": retrieved_contexts,
            "faithfulness_score": faithfulness_result.value,
            "relevancy_score": relevancy_result.value,
            "context_precision_score": context_precision_result.value,
        }

        results.append(all_values)

    average_faithfulness = mean([result.value for result in faithfulness_results])
    average_relevancy = mean([result.value for result in relevancy_results])
    average_context_precision = mean(
        [result.value for result in context_precision_results]
    )

    strategy = "reranking" if use_reranking else "baseline"

    evaluation_results = {
        "strategy": strategy,
        "faithfulness": average_faithfulness,
        "answer_relevance": average_relevancy,
        "context_precision": average_context_precision,
        "results": results,
    }

    with open(f"src/evals/results/{strategy}.json", "w") as f:
        json.dump(evaluation_results, f, indent=4)

    return evaluation_results


async def run_evals():
    baseline_results = await evaluate(use_reranking=False)
    reranking_results = await evaluate(use_reranking=True)

    markdown_summary = generate_markdown_summary(baseline_results, reranking_results)
    with open("src/evals/results/summary.md", "w") as f:
        f.write(markdown_summary)


if __name__ == "__main__":
    asyncio.run(run_evals())
    print("Evaluation done")
