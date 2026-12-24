"""SYNTHETIC fixture: batch job (ZDR-excluded). The endpoint argument is not a chat call."""

from app.client import client


def submit_nightly(input_file_id: str) -> str:
    job = client.batch.jobs.create(
        input_files=[input_file_id],
        model="mistral-small-latest",
        endpoint="/v1/chat/completions",
    )
    return job.id
