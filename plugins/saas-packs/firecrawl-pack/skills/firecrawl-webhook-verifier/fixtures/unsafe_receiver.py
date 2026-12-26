"""SYNTHETIC fixture: a Firecrawl webhook receiver with planted faults. Do not deploy."""


def handle(event, store):
    if event["type"] == "crawl.completed":
        store.mark_done(event["id"])
    elif event["type"] == "crawl.failed":
        store.mark_failed(event["id"])
    elif event["type"] == "extract.completed":
        store.save(event["data"])
