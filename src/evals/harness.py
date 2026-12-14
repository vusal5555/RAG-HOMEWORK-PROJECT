import asyncio
import json
import os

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


async def evaluate() -> dict:
    queries = load_test_set()
    for query in queries:
        question = query["query"]
        ground_truth_answer = query["ground_truth_answer"]
        expected_sources = query["expected_sources"]

        response = main(question, use_reranking=True)
        generated_answer = response["response"]["answer"]

        retrieved_sources = [doc.metadata["doc_id"] for doc in response["documents"]]

        retrieved_contexts = [doc.page_content for doc in response["documents"]]

        all_values = {
            "question": question,
            "ground_truth_answer": ground_truth_answer,
            "expected_sources": expected_sources,
            "generated_answer": generated_answer,
            "retrieved_sources": retrieved_sources,
            "retrieved_contexts": retrieved_contexts,
        }

        faithfulness_result = await faithfulness_scorer.ascore(
            user_input=all_values["question"],
            response=all_values["generated_answer"],
            retrieved_contexts=all_values["retrieved_contexts"],
        )

        relevancy_result = await answer_relevancy_scorer.ascore(
            user_input=all_values["question"],
            response=all_values["generated_answer"],
        )

        context_precision_result = await context_precision_scorer.ascore(
            user_input=all_values["question"],
            reference=all_values["ground_truth_answer"],
            retrieved_contexts=all_values["retrieved_contexts"],
        )

        print(f"Faithfulness Score: {faithfulness_result.value}")
        print(f"Relevancy Score: {relevancy_result.value}")
        print(f"Context Precision Score: {context_precision_result.value}")


asyncio.run(evaluate())
