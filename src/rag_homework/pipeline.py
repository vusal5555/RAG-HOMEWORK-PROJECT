from langchain_core.prompts import ChatPromptTemplate

from rag_homework.generate import SYSTEM_PROMPT, USER_MESSAGE, llm
from rag_homework.retrieve import retrieve, retrive_with_reranking

prompt = ChatPromptTemplate.from_messages(
    [
        ("system", SYSTEM_PROMPT),
        ("user", USER_MESSAGE),
    ]
)

chain = prompt | llm


def main(query: str, use_reranking: bool = True) -> dict:

    if use_reranking:
        context = retrive_with_reranking(query)
    else:
        context = retrieve(query)

    documents = context

    context = "\n\n".join(
        [
            f"Source: {doc.metadata['doc_id']}\nContent: {doc.page_content}"
            for doc in context
        ]
    )
    response = chain.invoke({"user_message": query, "context": context})
    return {
        "response": response.model_dump(),
        "documents": documents,
    }
