import os

from dotenv import load_dotenv
from langchain_openai import OpenAIEmbeddings
from langchain_pinecone import PineconeVectorStore
from pinecone import Pinecone, ServerlessSpec

load_dotenv()


PINECONE_NAMESPACE = os.getenv("PINECONE_NAMESPACE")
pc = Pinecone(api_key=os.getenv("PINECONE_API_KEY"))


def create_index():

    if "rag-homework" not in pc.list_indexes().names():
        pc.create_index(
            name="rag-homework",
            dimension=1536,
            metric="cosine",
            spec=ServerlessSpec(cloud="aws", region="us-east-1"),
        )

    return pc.Index("rag-homework")


index = create_index()

embeddings = OpenAIEmbeddings(
    model="text-embedding-3-small", api_key=os.getenv("OPENAI_API_KEY")
)

vector_store = PineconeVectorStore(
    index=index,
    embedding=embeddings,
    namespace=PINECONE_NAMESPACE,
)
