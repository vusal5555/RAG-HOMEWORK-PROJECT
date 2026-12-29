import os
import re
from collections import defaultdict
from pathlib import Path

import great_expectations as gx
import pymupdf
import pytesseract
from dotenv import load_dotenv
from langchain_community.document_loaders import (
    BSHTMLLoader,
    PyPDFLoader,
    TextLoader,
)
from langchain_openai import OpenAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langsmith import traceable
from PIL import Image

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
from vector_store.vector import PINECONE_NAMESPACE, create_index

load_dotenv()


loaders = {
    ".pdf": PyPDFLoader,
    ".md": TextLoader,
    ".html": BSHTMLLoader,
}


def redact_pii(text: str) -> str:
    email_pattern = r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
    ssn_pattern = r"\b\d{3}-\d{2}-\d{4}\b"
    credit_card_pattern = r"\b(?:\d[ -]?){12,18}\d\b"
    us_phone_pattern = r"(?<!\d)(?:\+?1[ .-]?)?\(?\d{3}\)?[ .-]?\d{3}[ .-]?\d{4}(?!\d)"

    regex_patterns = {
        email_pattern: "[EMAIL]",
        ssn_pattern: "[SSN]",
        credit_card_pattern: "[CREDIT_CARD]",
        us_phone_pattern: "[US_PHONE]",
    }

    for pattern, replacement in regex_patterns.items():
        text = re.sub(pattern, replacement, text)

    return text


def generate_chunk_ids(chunks: list) -> list[str]:
    counters = defaultdict(int)
    ids = []

    for chunk in chunks:
        doc_id = chunk.metadata["doc_id"]
        chunk_index = counters[doc_id]

        chunk_id = f"{doc_id}:{chunk_index}"

        ids.append(chunk_id)
        counters[doc_id] += 1

    return ids


@traceable(
    name="OCR Extraction",
    run_type="chain",
    process_outputs=lambda text: {"character_count": len(text)},
)
def extract_with_ocr(file_path, page_number):
    with pymupdf.open(file_path) as pdf:
        pages = pdf[page_number]

        pixmap = pages.get_pixmap(dpi=300)

        images = Image.frombytes(
            "RGB",
            (pixmap.width, pixmap.height),
            pixmap.samples,
        )

        text = pytesseract.image_to_string(images)

        return text


@traceable(
    name="Load Documents",
    run_type="chain",
    process_outputs=lambda docs: {
        "document_count": len(docs),
        "ocr_count": sum(
            doc.metadata.get("extraction_method") == "ocr" for doc in docs
        ),
    },
)
def load_documents(corpus_path: Path) -> list:
    documents = []

    for file in corpus_path.glob("**/*"):
        ext = file.suffix.lower()
        if ext not in loaders or not file.is_file():
            continue

        loader_class = loaders[ext]
        loader = loader_class(str(file))
        documents.extend(loader.load())

    for doc in documents:
        if not doc.page_content.strip():
            if doc.metadata["source"].endswith(".pdf"):
                doc.page_content = extract_with_ocr(
                    doc.metadata["source"], doc.metadata["page"]
                )

                doc.metadata["extraction_method"] = "ocr"
    for doc in documents:
        doc.page_content = redact_pii(doc.page_content)

    return documents


@traceable(
    name="Chunk Documents",
    run_type="chain",
    process_inputs=lambda inputs: {
        "document_count": len(inputs["documents"]),
        "chunk_size": 1000,
        "chunk_overlap": 200,
    },
    process_outputs=lambda chunks: {
        "chunk_count": len(chunks),
    },
)
def chunk_documents(documents: list, corpus_path: Path) -> list:

    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=200,
    )

    chunks = text_splitter.split_documents(documents)

    for chunk in chunks:
        chunk.metadata["doc_id"] = str(
            Path(chunk.metadata["source"]).relative_to(corpus_path)
        )

    return chunks


@traceable(
    name="Embed and Store Documents",
    run_type="chain",
    process_inputs=lambda inputs: {
        "chunk_count": len(inputs["chunks"]),
        "embedding_model": "text-embedding-3-small",
    },
)
def embed_and_store(chunks: list, chunk_ids: list[str], context):

    namespace = PINECONE_NAMESPACE

    embeddings_model = OpenAIEmbeddings(
        model="text-embedding-3-small", api_key=os.getenv("OPENAI_API_KEY")
    )

    texts = [chunk.page_content for chunk in chunks]

    embeddings = embeddings_model.embed_documents(texts)

    embeddings_df = prepare_embedding_dataframe(chunk_ids, embeddings)

    suite = create_embeddings_suite()
    response = run_validation(embeddings_df, suite, context)

    save_validation_result(response, "embedding_validation")

    if not response.success:
        raise ValueError("Embedding validation failed")

    index = create_index()

    vectors = []

    for chunk, chunk_id, embedding in zip(chunks, chunk_ids, embeddings, strict=True):
        vector = {
            "id": chunk_id,
            "values": embedding,
            "metadata": {
                **chunk.metadata,
                "text": chunk.page_content,
            },
        }
        vectors.append(vector)

    result = index.upsert(
        vectors=vectors,
        namespace=namespace,
        batch_size=100,
    )

    return {"indexed_chunks": result.upserted_count}


@traceable(name="Ingestion Pipeline", run_type="chain")
def ingest(corpus_path: Path):

    documents = load_documents(corpus_path)

    chunks = chunk_documents(documents, corpus_path)

    chunk_ids = generate_chunk_ids(chunks)

    context = gx.get_context(mode="ephemeral")

    df = prepare_dataframe(chunks, chunk_ids)

    suite = create_expectation_suite()
    response = run_validation(df, suite, context)

    save_validation_result(response, "chunk_validation")

    if not response.success:
        raise ValueError("Chunk validation failed")

    result = embed_and_store(chunks, chunk_ids, context)

    return {
        "documents": len(documents),
        "chunks": len(chunks),
        "indexed_chunks": result["indexed_chunks"],
    }


if __name__ == "__main__":
    result = ingest(Path("corpus"))
    print(result)
