# SYNTHETIC fixture: maxDepth and .extract( here belong to another library.
from synthetic_walker import walker

tree = walker.crawl_url("https://example.com", maxDepth=3)
rows = tree.extract("table")
