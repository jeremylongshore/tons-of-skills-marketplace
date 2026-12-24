"""SYNTHETIC fixture: the support bot. config/data-boundary.json marks this path ZDR-required.

It calls a Public Preview model, so ZDR cannot cover it.
"""

from app.client import client


def reply(ticket_text: str) -> str:
    response = client.chat.complete(
        model="mistral-large-latest",
        messages=[{"role": "user", "content": ticket_text}],
    )
    return response.choices[0].message.content
