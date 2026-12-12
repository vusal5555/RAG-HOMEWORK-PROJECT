from typing import Literal

from pydantic import BaseModel


class RAGResponse(BaseModel):
    answer: str
    sources: list[str]
    confidence: Literal["low", "medium", "high"]
