import os
from pathlib import Path

import pymupdf
import pytesseract
from dotenv import load_dotenv
from langchain_community.document_loaders import (
    BSHTMLLoader,
    PyPDFLoader,
    TextLoader,
)
from langchain_openai import OpenAIEmbeddings
from langchain_pinecone import PineconeVectorStore
from langchain_text_splitters import RecursiveCharacterTextSplitter
from PIL import Image

from vector_store.vector import create_index

load_dotenv()


loaders = {
    ".pdf": PyPDFLoader,
    ".md": TextLoader,
    ".html": BSHTMLLoader,
}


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

    return documents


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


def ingest(corpus_path: Path):

    documents = load_documents(corpus_path)

    chunks = chunk_documents(documents, corpus_path)

    index = create_index()

    embeddings = OpenAIEmbeddings(
        model="text-embedding-3-small", api_key=os.getenv("OPENAI_API_KEY")
    )

    vector_store = PineconeVectorStore(
        index=index,
        embedding=embeddings,
    )

    vector_store.add_documents(chunks)


if __name__ == "__main__":
    ingest(Path("corpus"))
