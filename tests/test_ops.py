from pathlib import Path
from unittest.mock import patch

import great_expectations as gx
import pytest
from langchain_core.documents import Document

from rag_homework.ingest import embed_and_store, ingest


def test_invalid_chunk_stops_ingestion():
    fake_doc = Document(
        page_content="",
        metadata={"doc_id": "test.md", "source": "corpus/test.md"},
    )

    with (
        patch("rag_homework.ingest.load_documents", return_value=[fake_doc]),
        patch("rag_homework.ingest.chunk_documents", return_value=[fake_doc]),
        patch("rag_homework.ingest.embed_and_store") as mock_embed,
        patch("rag_homework.ingest.save_validation_result"),
    ):
        with pytest.raises(ValueError, match="Chunk validation failed"):
            ingest(Path("corpus"))

        mock_embed.assert_not_called()


def test_invalid_embedding_stops_ingestion():
    fake_doc = Document(
        page_content="This is a valid test document.",
        metadata={"doc_id": "test.md", "source": "corpus/test.md"},
    )

    context = gx.get_context(mode="ephemeral")

    with (
        patch("rag_homework.ingest.OpenAIEmbeddings") as mock_embeddings,
        patch("rag_homework.ingest.create_index") as mock_index,
        patch("rag_homework.ingest.save_validation_result"),
    ):
        mock_embeddings.return_value.embed_documents.return_value = [[0.0] * 768]

        with pytest.raises(ValueError, match="Embedding validation failed"):
            embed_and_store([fake_doc], ["test.md:0"], context)

        mock_index.assert_not_called()
