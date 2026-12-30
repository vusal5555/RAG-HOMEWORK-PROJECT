import os
from pathlib import Path

import great_expectations as gx
from dotenv import load_dotenv
from langchain_openai import OpenAIEmbeddings

from ops.data_quality.expectations import (
    create_embeddings_suite,
    create_expectation_suite,
)
from ops.data_quality.validation import (
    prepare_dataframe,
    prepare_embedding_dataframe,
    run_validation,
    save_validation_result,
)
from rag_homework.ingest import chunk_documents, generate_chunk_ids, load_documents

load_dotenv()


if __name__ == "__main__":
    corpus_path = Path("corpus")

    documents = load_documents(corpus_path)

    chunks = chunk_documents(documents, corpus_path)

    chunk_ids = generate_chunk_ids(chunks)
    context = gx.get_context(mode="ephemeral")

    chunk_df = prepare_dataframe(chunks, chunk_ids)
    chunk_suite = create_expectation_suite()
    chunk_result = run_validation(chunk_df, chunk_suite, context)

    save_validation_result(chunk_result, "chunk_validation")

    if not chunk_result.success:
        raise SystemExit(1)

    embeddings_model = OpenAIEmbeddings(
        model="text-embedding-3-small", api_key=os.getenv("OPENAI_API_KEY")
    )

    texts = [chunk.page_content for chunk in chunks]
    embeddings = embeddings_model.embed_documents(texts)
    embedding_df = prepare_embedding_dataframe(chunk_ids, embeddings)
    embedding_suite = create_embeddings_suite()
    embedding_result = run_validation(embedding_df, embedding_suite, context)

    save_validation_result(embedding_result, "embedding_validation")

    if not embedding_result.success:
        raise SystemExit(1)
