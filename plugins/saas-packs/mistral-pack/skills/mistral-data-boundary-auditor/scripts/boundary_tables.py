"""Dated reference tables for the Mistral data-boundary auditor.

Every fact here comes from Mistral's documentation as read on ``RETRIEVED`` (pack research 002,
sections 2 and 4). Facts only are recorded, with source URLs; no documentation prose is copied.
The scripts warn when the tables are more than ``STALE_AFTER_DAYS`` old on the review date.
"""

from __future__ import annotations

import datetime as dt

RETRIEVED = "2026-12-16"
STALE_AFTER_DAYS = 30

SOURCES = {
    "zdr": "https://docs.mistral.ai/admin/monitor-comply/zero-data-retention",
    "models": "https://docs.mistral.ai/models",
    "lifecycle": "https://docs.mistral.ai/inference/model-lifecycle",
    "known_limitations": "https://docs.mistral.ai/resources/known-limitations",
    "files": "https://docs.mistral.ai/api/endpoint/files",
    "admin_api": "https://docs.mistral.ai/admin/admin-api/usage-metrics",
}

# Surface -> (ZDR scope, reason). "eligible" means the endpoint is one ZDR covers when Mistral has
# approved ZDR for the account; approval itself is account state this skill cannot see.
SURFACE_ZDR: dict[str, tuple[str, str]] = {
    "chat": ("eligible", "chat completions are a stateless endpoint ZDR covers"),
    "responses": ("eligible", "responses and input_tokens are stateless endpoints ZDR covers"),
    "fim": ("eligible", "FIM completions are a stateless endpoint ZDR covers"),
    "embeddings": ("eligible", "embeddings are a stateless endpoint ZDR covers"),
    "moderation": ("eligible", "moderations and chat moderations are covered"),
    "classification": ("eligible", "classifications and chat classifications are covered"),
    "ocr": ("eligible", "OCR is a stateless endpoint ZDR covers"),
    "audio_speech": ("eligible", "audio speech is covered"),
    "audio_transcription": ("eligible", "audio transcriptions are covered"),
    "agents": ("excluded", "agents are not covered by ZDR"),
    "conversations": ("excluded", "conversations are not covered by ZDR"),
    "libraries": ("excluded", "libraries are not covered by ZDR"),
    "batch": ("excluded", "batch input and output files are not covered by ZDR"),
    "files_upload": ("excluded", "/v1/files storage is not covered by ZDR"),
    "observability": ("excluded", "traces sent to Studio Observability are not covered by ZDR"),
}

# Models whose stage excludes them from ZDR (Labs and Public Preview models are excluded).
PUBLIC_PREVIEW_MODELS: dict[str, str] = {
    "mistral-large-latest": (
        "Mistral Large 4, Public Preview since 2026-10-06; GA status Unknown (research Q8), treated as Public Preview"
    ),
}

# Model-ID prefixes whose family is Public Preview. Research 002 section 4 records the Voxtral 3
# family as Public Preview since 2026-10-20 but does not record its exact IDs, so every voxtral-*
# ID is treated as Public Preview. That also catches Voxtral v2 IDs (retiring 2027-04-30), whose
# stage the research does not record: the reviewer confirms those on the models page.
PUBLIC_PREVIEW_PREFIXES: dict[str, str] = {
    "voxtral-": (
        "Voxtral family ID; the Voxtral 3 family is Public Preview since 2026-10-20 and its exact IDs are "
        "not recorded, so every voxtral-* ID is treated as Public Preview"
    ),
}

# Current models the models page read on RETRIEVED lists without a Public Preview label.
LISTED_WITHOUT_PREVIEW_LABEL: dict[str, str] = {
    "mistral-small-latest": "Mistral Small 4",
    "mistral-small-2603": "Mistral Small 4",
    "mistral-ocr-latest": "OCR 4.1",
    "mistral-embed-2312": "Mistral Embed",
    "codestral-embed-2505": "Codestral Embed",
    "mistral-moderation-2603": "Moderation 2603",
}


def public_preview_reason(model: str | None) -> str | None:
    """Why ``model`` is treated as Public Preview, or None when it is not."""
    if model is None:
        return None
    if model in PUBLIC_PREVIEW_MODELS:
        return PUBLIC_PREVIEW_MODELS[model]
    if model in LISTED_WITHOUT_PREVIEW_LABEL:
        return None
    for prefix, reason in PUBLIC_PREVIEW_PREFIXES.items():
        if model.startswith(prefix):
            return reason
    return None


# Base host -> region. The global host gives no guarantee where inference runs.
HOST_REGION = {
    "api.mistral.ai": "global",
    "api.eu.mistral.ai": "eu",
    "api.us.mistral.ai": "us",
}

# Region -> models documented as not working there.
REGION_UNAVAILABLE: dict[str, dict[str, str]] = {
    "us": {"mistral-ocr-4": "the mistral-ocr-4 alias does not work on api.us.mistral.ai"},
}


def table_age(as_of: dt.date) -> dict[str, object]:
    """Age of the tables on ``as_of`` and whether they are stale."""
    retrieved = dt.date.fromisoformat(RETRIEVED)
    age = (as_of - retrieved).days
    return {
        "retrieved": RETRIEVED,
        "age_days": age,
        "stale": age > STALE_AFTER_DAYS,
        "sources": dict(SOURCES),
    }


def stale_warning(as_of: dt.date) -> str | None:
    age = table_age(as_of)
    if age["stale"]:
        return (
            f"reference tables retrieved {RETRIEVED} are {age['age_days']} days old "
            f"(over {STALE_AFTER_DAYS}); re-read the ZDR, models and known-limitations pages"
        )
    return None
