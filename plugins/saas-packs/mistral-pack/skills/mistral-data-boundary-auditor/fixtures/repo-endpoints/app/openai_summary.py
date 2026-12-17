"""SYNTHETIC fixture decoy: an OpenAI client on OpenAI's own host. Not a Mistral call path."""

from openai import OpenAI

openai_client = OpenAI()


def summarise(text: str) -> str:
    response = openai_client.chat.completions.create(
        model="gpt-synthetic-decoy",
        messages=[{"role": "user", "content": text}],
    )
    return response.choices[0].message.content
