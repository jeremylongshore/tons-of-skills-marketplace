"""SYNTHETIC fixture: plain chat completion (ZDR-eligible endpoint, listed model)."""

from app.client import client


def answer(question: str) -> str:
    response = client.chat.complete(
        model="mistral-small-latest",
        messages=[{"role": "user", "content": question}],
    )
    return response.choices[0].message.content
