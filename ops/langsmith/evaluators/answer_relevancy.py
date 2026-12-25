import os

from dotenv import load_dotenv
from openai import AsyncOpenAI
from ragas.embeddings.base import embedding_factory
from ragas.llms import llm_factory
from ragas.metrics.collections import AnswerRelevancy

load_dotenv()


client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))
llm = llm_factory("gpt-6-luna", client=client, max_tokens=8192)
embeddings = embedding_factory("openai", model="text-embedding-3-small", client=client)

answer_relevancy_scorer = AnswerRelevancy(llm=llm, embeddings=embeddings)


async def evaluate_answer_relevancy(inputs: dict, outputs: dict) -> dict:
    answer_relevancy_result = await answer_relevancy_scorer.ascore(
        user_input=inputs["query"],
        response=outputs["answer"],
    )

    return {
        "key": "answer_relevancy",
        "score": answer_relevancy_result.value,
    }
