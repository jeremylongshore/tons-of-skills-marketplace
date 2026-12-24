"""SYNTHETIC fixture: file upload (ZDR-excluded store) followed by OCR (ZDR-eligible endpoint)."""

from app.client import client


def read_invoice(path: str, name: str) -> str:
    with open(path, "rb") as handle:
        uploaded = client.files.upload(file={"file_name": name, "content": handle}, purpose="ocr")
    url = client.files.get_signed_url(file_id=uploaded.id).url
    result = client.ocr.process(
        model="mistral-ocr-latest",
        document={"type": "document_url", "document_url": url},
    )
    return "\n".join(page.markdown for page in result.pages)
