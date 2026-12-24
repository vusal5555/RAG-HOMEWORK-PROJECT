from langchain_core.prompts import ChatPromptTemplate
from langsmith import traceable

from rag_homework.generate import SYSTEM_PROMPT, USER_MESSAGE, llm
from rag_homework.retrieve import retrieve, retrive_with_reranking

prompt = ChatPromptTemplate.from_messages(
    [
        ("system", SYSTEM_PROMPT),
        ("user", USER_MESSAGE),
    ]
)


@traceable(name="Format Context", run_type="chain")
def format_context(documents: list) -> str:
    return "\n\n".join(
        [
            f"Source: {doc.metadata['doc_id']}\nContent: {doc.page_content}"
            for doc in documents
        ]
    )


chain = prompt | llm


@traceable(name="RAG Pipeline", run_type="chain")
def main(query: str, use_reranking: bool = True) -> dict:

    if use_reranking:
        documents = retrive_with_reranking(query)
    else:
        documents = retrieve(query)

    context = format_context(documents)

    response = chain.invoke({"user_message": query, "context": context})
    return {
        "response": response.model_dump(),
        "documents": documents,
    }
