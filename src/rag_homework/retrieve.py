import os

from pinecone import Pinecone

from vector_store.vector import vector_store

pc = Pinecone(api_key=os.getenv("PINECONE_API_KEY"))


def retrieve(query: str) -> list:
    response = vector_store.similarity_search(query, k=5)
    return response


def retrive_with_reranking(query: str) -> list:
    response = vector_store.similarity_search(query, k=15)

    page_contents = [doc.page_content for doc in response]

    result = pc.inference.rerank(
        model="bge-reranker-v2-m3", query=query, documents=page_contents, top_n=5
    )

    doc_indexes = [doc["index"] for doc in result.data]

    return [response[i] for i in doc_indexes]


if __name__ == "__main__":
    print(retrive_with_reranking("How much does the Pro plan cost?"))
