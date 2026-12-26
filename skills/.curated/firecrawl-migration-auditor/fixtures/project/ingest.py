"""SYNTHETIC fixture: a Firecrawl v1 integration with planted faults. Not real code."""

from firecrawl import FirecrawlApp

# Old note: we used to call scrape_url( here. A comment is not a finding.
app = FirecrawlApp(api_key="fc-SYNTHETIC")
page = app.scrape_url("https://docs.example.com", params={"formats": ["markdown"], "parsePDF": False})
site = app.crawl_url("https://docs.example.com", params={"maxDepth": 2, "ignoreSitemap": True})
facts = app.extract(["https://docs.example.com/*"], prompt="List the products")
