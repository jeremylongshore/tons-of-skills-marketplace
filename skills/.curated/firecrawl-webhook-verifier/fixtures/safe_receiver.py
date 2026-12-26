"""SYNTHETIC fixture: a Firecrawl webhook receiver with no planted fault."""

import hashlib
import hmac


def handle(headers, raw_body, secret, client, store, parse):
    expected = "sha256=" + hmac.new(secret, raw_body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(headers.get("X-Firecrawl-Signature", ""), expected):
        return 401
    event = parse(raw_body)
    if store.done(event.get("webhookId")):
        return 200
    if event["type"] == "crawl.completed":
        store.finish(client.get_crawl_status(event["id"]), client.get_crawl_errors(event["id"]))
    # Marked only after the work: if it fails above, Firecrawl's retry gets another chance.
    store.mark_done(event.get("webhookId"))
    return 200
