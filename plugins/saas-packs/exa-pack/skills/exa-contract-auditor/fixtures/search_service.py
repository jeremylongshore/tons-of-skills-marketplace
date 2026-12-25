"""SYNTHETIC fixture. Planted answers are in ground-truth.json."""

import re

import requests
from exa_py import Exa

exa = Exa()


def find_pages(query):
    # includeText in a comment is not a finding.
    re.search("livecrawl", query)
    return exa.search(query, type="instant", include_text=["cost"], start_crawl_date="2026-01-01")


def with_contents(query):
    result = exa.search_and_contents(query, type="auto", subpages=2, highlights={"num_sentences": 3})
    return result.resolved_search_type


def raw(query):
    payload = {"query": query, "useAutoprompt": True, "category": "tweet"}
    return requests.post("https://api.exa.ai/search", headers={"x-api-key": "from-env"}, json=payload)


def current(urls, **options):
    exa.get_contents(urls, subpages=2, max_age_hours=0)
    return exa.search("valid request", type="deep", **options)
