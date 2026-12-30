import os

from langsmith import traceable
from opentelemetry import trace
from pinecone import Pinecone

from vector_store.vector import vector_store

pc = Pinecone(api_key=os.getenv("PINECONE_API_KEY"))


tracer = trace.get_tracer("helix-rag")

BGE_RERANKER_MODEL = "bge-reranker-v2-m3"
PINECONE_RERANKER_MODEL = "pinecone-rerank-v0"


@traceable(name="Vector Search", run_type="retriever")
def retrieve(query: str, k: int = 5):
    with tracer.start_as_current_span("Vector Search") as span:
        response = vector_store.similarity_search(query, k=k)

        span.set_attribute("query", query)
        span.set_attribute("top_k", k)
        span.set_attribute("num_chunks", len(response))
        span.set_attribute("documents", [doc.metadata["doc_id"] for doc in response])

        return response


@traceable(name="Reranking", run_type="retriever")
def rerank(query: str, documents: list, top_n: int = 5):
    with tracer.start_as_current_span("Reranking") as span:
        page_contents = [doc.page_content for doc in documents]

        response = pc.inference.rerank(
            model=PINECONE_RERANKER_MODEL,
            query=query,
            documents=page_contents,
            top_n=top_n,
        )

        doc_indexes = [doc["index"] for doc in response.data]
        reranked_documents = [documents[i] for i in doc_indexes]

        span.set_attribute("query", query)

        span.set_attribute("top_n", top_n)
        span.set_attribute("model", PINECONE_RERANKER_MODEL)
        span.set_attribute("input_count", len(documents))
        span.set_attribute("output_count", len(reranked_documents))
        span.set_attribute(
            "documents",
            [doc.metadata["doc_id"] for doc in reranked_documents],
        )

        return reranked_documents


@traceable(name="Retrieval with Reranking", run_type="chain")
def retrive_with_reranking(query: str) -> list:
    documents = retrieve(query, k=15)
    return rerank(query, documents, top_n=8)


if __name__ == "__main__":
    print(retrive_with_reranking("How much does the Pro plan cost?"))
