"""SYNTHETIC fixture: traces sent to Studio Observability (ZDR-excluded).

The call shape is illustrative; the scanner matches it heuristically.
"""

from app.client import client


def enable_tracing(project: str) -> None:
    client.observability.traces.enable(project=project)
