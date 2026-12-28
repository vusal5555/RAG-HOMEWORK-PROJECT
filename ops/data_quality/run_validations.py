from pathlib import Path

import great_expectations as gx
import pandas as pd
from langchain_core.documents import Document

from ops.data_quality.expectations import create_expectation_suite
from src.rag_homework.ingest import chunk_documents, generate_chunk_ids, load_documents


def prepare_dataframe(chunks: list[Document]) -> pd.DataFrame:

    chunk_ids = generate_chunk_ids(chunks)

    rows = []

    for chunk_id, chunk in zip(chunk_ids, chunks, strict=True):
        row = {
            "doc_id": chunk.metadata.get("doc_id"),
            "chunk_id": chunk_id,
            "content": chunk.page_content,
            "chunk_length": len(chunk.page_content),
            "source": chunk.metadata.get("source"),
        }
        rows.append(row)

    return pd.DataFrame(rows)


def prepare_embedding_dataframe(
    chunk_ids: list[str],
    embeddings: list[list[float]],
) -> pd.DataFrame:

    if not embeddings or not chunk_ids:
        raise ValueError("Embeddings and chunk IDs cannot be empty")

    if len(chunk_ids) != len(embeddings):
        raise ValueError("chunk_ids and embeddings must have the same length")

    rows = []
    for chunk_id, embedding in zip(chunk_ids, embeddings, strict=True):
        row = {
            "chunk_id": chunk_id,
            "embedding_dimension": len(embedding) if embedding is not None else None,
        }
        rows.append(row)
    return pd.DataFrame(rows)


def run_validation(df: pd.DataFrame, suite: gx.ExpectationSuite, context):

    data_source = context.data_sources.add_pandas(name="helix_data_source")

    data_asset = data_source.add_dataframe_asset(name=f"{suite.name}_asset")

    batch = data_asset.add_batch_definition_whole_dataframe(
        name=f"{suite.name}_batch",
    )

    registered_suite = context.suites.add(suite)

    validation_definition = gx.ValidationDefinition(
        name=f"{suite.name}_validation",
        data=batch,
        suite=registered_suite,
    )

    context.validation_definitions.add(validation_definition)

    result = validation_definition.run(batch_parameters={"dataframe": df})

    return result


if __name__ == "__main__":
    document_path = Path("corpus")
    documents = load_documents(document_path)
    chunks = chunk_documents(documents, document_path)
    df = prepare_dataframe(chunks)

    context = gx.get_context(mode="ephemeral")
    suite = create_expectation_suite()
    result = run_validation(df, suite, context)

    print(result.success)
    print(result.statistics)
