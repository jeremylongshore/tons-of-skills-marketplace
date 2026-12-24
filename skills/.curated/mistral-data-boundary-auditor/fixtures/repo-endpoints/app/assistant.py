"""SYNTHETIC fixture: stateful conversation (ZDR-excluded)."""

from app.client import client


def start_thread(text: str) -> str:
    conversation = client.beta.conversations.start(
        model="mistral-small-latest",
        inputs=text,
    )
    return conversation.conversation_id
