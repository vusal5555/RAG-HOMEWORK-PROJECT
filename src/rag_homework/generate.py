import json
import os

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

from models.models import RAGResponse
from rag_homework.retrieve import retrieve

load_dotenv()


SYSTEM_PROMPT = """
You are a Helix customer support assistant.

Answer the user's question accurately and completely using
only the provided context.

## Context
{context}

## Answering rules
- Answer the main question directly.
- Review all retrieved documents before answering.
- Combine relevant information from multiple documents.
- Include applicable conditions, limitations, exceptions,
  consequences, and required next steps.
- When troubleshooting, consider all relevant documented
  causes and recovery procedures.
- Include exact numerical limits, deadlines, and policy
  restrictions when relevant.
- Keep answers concise without omitting essential details.

## Grounding
- Every factual claim must be supported by the context.
- Never invent facts, capabilities, policies, or guarantees.
- If information is missing, explain what cannot be confirmed.
- If sources contradict each other, acknowledge the conflict.

## Sources
- Return only document IDs that support your answer.
- Never invent source IDs.

## Confidence
- high: The context fully supports a complete answer.
- medium: The context supports a partial answer.
- low: The context is insufficient or contradictory.

Before responding, silently verify that your answer covers
all relevant documented facts and contains no unsupported claims.
"""

USER_MESSAGE = """
{user_message}

"""


api_key = os.getenv("OPENAI_API_KEY")

llm = ChatOpenAI(model="gpt-6-luna", temperature=1, api_key=api_key)

llm = llm.with_structured_output(RAGResponse)


def main():

    query = "How much does the Pro plan cost?"
    context = retrieve(USER_MESSAGE.format(user_message=query))

    context = "\n\n".join(
        [
            f"Source: {doc.metadata['doc_id']}\nContent: {doc.page_content}"
            for doc in context
        ]
    )

    response = llm.invoke(
        [
            (
                "system",
                SYSTEM_PROMPT.format(context=context),
            ),
            (
                "human",
                USER_MESSAGE.format(user_message=query),
            ),
        ]
    )
    return json.dumps(response.model_dump(), indent=4)
