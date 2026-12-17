"""SYNTHETIC fixture: embeddings (ZDR-eligible endpoint)."""

from app.client import client


def embed(texts: list[str]) -> list[list[float]]:
    response = client.embeddings.create(model="mistral-embed-2312", inputs=texts)
    return [item.embedding for item in response.data]
