from pathlib import Path
from unittest.mock import patch

from rag_homework.ingest import chunk_documents, ingest, load_documents


def test_load_documents():
    documents = load_documents(Path("corpus"))
    assert len(documents) > 0
    assert all(doc.page_content.strip() for doc in documents)
    assert all("source" in doc.metadata for doc in documents)


def test_chunk_documents():
    corpus_path = Path("corpus")
    documents = load_documents(corpus_path)
    chunks = chunk_documents(documents, corpus_path)
    assert len(chunks) > 0
    assert all(chunk.page_content.strip() for chunk in chunks)
    assert all("doc_id" in chunk.metadata for chunk in chunks)
    assert all(len(chunk.page_content) <= 1000 for chunk in chunks)


def test_ingestion():
    corpus_path = Path("corpus")

    with (
        patch("rag_homework.ingest.create_index") as mock_create_index,
        patch("rag_homework.ingest.OpenAIEmbeddings") as mock_embeddings,
        patch("rag_homework.ingest.PineconeVectorStore") as mock_vector_store,
    ):
        ingest(corpus_path)

        mock_create_index.assert_called_once()
        mock_embeddings.assert_called_once()
        mock_vector_store.assert_called_once()
        mock_vector_store.return_value.add_documents.assert_called_once()
