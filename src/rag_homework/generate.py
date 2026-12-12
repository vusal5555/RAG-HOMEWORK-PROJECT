import json
import os

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

from models.models import RAGResponse
from rag_homework.retrieve import retrieve

load_dotenv()


SYSTEM_PROMPT = """
You are a helpful assistant that can answer questions about the user's message.
You can use the following context to answer the question:
{context}

Answer only using the provided context.

Sources:
- Return only document IDs that directly support your answer.
- Never invent source IDs.

Confidence:
- High: The context directly and completely answers the question.
- Medium: The context partially answers the question.
- Low: The context is insufficient or contradictory.

If the context does not contain the answer, acknowledge
that you have insufficient information.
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


if __name__ == "__main__":
    print(main())
