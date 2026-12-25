import os

from dotenv import load_dotenv
from openai import AsyncOpenAI
from ragas.llms import llm_factory
from ragas.metrics.collections import Faithfulness

load_dotenv()


client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))
llm = llm_factory("gpt-6-luna", client=client, max_tokens=8192)


faithfulness_scorer = Faithfulness(llm=llm)


async def evaluate_faithfulness(inputs: dict, outputs: dict) -> dict:
    faithfulness_result = await faithfulness_scorer.ascore(
        user_input=inputs["query"],
        response=outputs["answer"],
        retrieved_contexts=outputs["contexts"],
    )

    return {
        "key": "faithfulness",
        "score": faithfulness_result.value,
    }
