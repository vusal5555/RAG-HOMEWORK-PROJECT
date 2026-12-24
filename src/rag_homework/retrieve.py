import os

from langsmith import traceable
from pinecone import Pinecone

from vector_store.vector import vector_store

pc = Pinecone(api_key=os.getenv("PINECONE_API_KEY"))


@traceable(name="Vector Search", run_type="retriever")
def retrieve(query: str, k: int = 5) -> list:
    response = vector_store.similarity_search(query, k=k)
    return response


@traceable(name="Reranking", run_type="retriever")
def rerank(query: str, documents: list, top_n: int = 5) -> list:

    page_contents = [doc.page_content for doc in documents]

    result = pc.inference.rerank(
        model="bge-reranker-v2-m3", query=query, documents=page_contents, top_n=top_n
    )

    doc_indexes = [doc["index"] for doc in result.data]

    return [documents[i] for i in doc_indexes]


@traceable(name="Retrieval with Reranking", run_type="chain")
def retrive_with_reranking(query: str) -> list:
    documents = retrieve(query, k=15)
    return rerank(query, documents, top_n=5)


if __name__ == "__main__":
    print(retrive_with_reranking("How much does the Pro plan cost?"))
