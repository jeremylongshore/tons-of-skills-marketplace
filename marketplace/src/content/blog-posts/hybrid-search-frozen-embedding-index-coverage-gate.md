---
title: "Hybrid Search Health Check: Count Pending Embeddings"
description: "Count exported documents with no current embedding and gate the health canary on it. Keyword fallback hid our stale embedding index for 51 days."
date: "2026-12-13"
tags: ["architecture", "typescript", "testing", "automation"]
featured: false
canonical: "https://startaitools.com/posts/hybrid-search-frozen-embedding-index-coverage-gate/"
---
Hybrid search, which blends keyword matching with vector similarity, has a quiet failure mode. When the vector half breaks, the search returns keyword results instead, and nothing tells the user. This post shows how to add a pending-embedding count to a health check, so a frozen index fails loudly instead.

## What broke: the embedding index stopped updating

Our knowledge base keeps its data per tenant, meaning one isolated set of indexes. Each tenant has a keyword index and a dense vector index, which is the stored embedding vector for each document, used to match by meaning. Both indexes are built from the export, a folder of markdown files holding every approved document.

Dense search fails open. If the embedder is unreachable, the query falls back to keyword results. For users that is the right behavior. For operations it means a dead dense side looks exactly like a healthy one.

The problem surfaced during an upgrade of qmd, the open-source keyword search engine underneath, to version 2.9.0. I ran the upgrade with an AI coding agent on Claude Opus 5.5. The dense index held no embedding newer than 2026-10-23 17:12. Meanwhile the export kept growing. The full export holds 19,099 documents across all of its collections. The fix reported these three (curated memories, recorded decisions and reference guides):

| Collection | Exported | Embedded | Missing |
|---|---|---|---|
| curated | 1357 | 1089 | 268 |
| decisions | 316 | 177 | 139 |
| guides | 4556 | 4093 | 463 |
| Total | 6229 | 5359 | 870 |

The nightly retrieval eval (a scored test of search quality, run at 05:00) had already passed on the new version that morning. It runs against a frozen, prebuilt embedding index, so it could not see documents the index never received.

## Why the dense index never received new documents

Claude Opus 5.5 reasoned from the code, not the symptoms. Its key observation: "Dense is on whenever reindex() runs. So either no full reindex has run since October 23, or every one found the embedder down."

Reading the two write paths answered it. The API's promote path called the full reindex, which syncs dense. The plugin's govern refresh, the job that promotes new memories, ran only the keyword update and then marked the tenant indexed. Once a tenant is marked current, the nightly heal (the job that repairs stale indexes) never calls the full reindex. Before the fix, that full reindex was the only path that synced dense. Almost every promotion arrives through govern, so the dense index silently stopped taking new memories.

## The one-line fix

The fix belongs in the govern refresh, right after the keyword update succeeds:

```ts
// govern refresh, after update() succeeds
dense = (await binding.adapter.denseSync()) ?? undefined;
```

`denseSync()` never throws. It returns null when dense is off and `{ serviceDown: true, ... }` when the embedder is unreachable. In both cases the keyword index is still recorded as current, so the next govern pass catches dense up. The sync compares content hashes across the whole export, so it does not depend on remembering what it missed.

The trade is that a govern pass now waits for the embeddings of what it just exported. On a first run it embeds the backlog, about 5 documents a minute under heavy load. By that rate, the 870 missing documents in the three collections above would take roughly three hours. That is arithmetic from the figures, not a measured run.

## How do you detect a frozen embedding index?

Count the pending embeddings. For each exported document, compare its content hash with the hash of its stored embedding, and count the new or changed documents that have no current embedding. Alert above a small threshold, starting at 50. At about 18 new documents a day, a frozen index trips that gate within about three nights.

The fix stops this cause. The gate catches the next one. It counts instead of embedding. It is the same failure shape as [Reachability Is Not Freshness](https://startaitools.com/posts/reachability-is-not-freshness/): a check that passes while the data underneath has stopped moving.

```ts
// DenseIndexer.pending(): counts, never embeds or removes
const onDisk = this.scanDisk();
const stored = new Map(this.index.entries().map((e) => [e.docId, e.contentHash]));
let pending = 0;
for (const [docId, info] of onDisk) {
  if (stored.get(docId) !== info.contentHash) pending++;
}
return { pending, totalDocs: onDisk.size };
```

`pending()` counts exported documents that a sync would embed: new ones, or ones whose text changed. A vanished document is not removed. The code comment states the key constraint: documents the embedder refuses as data-poison stay pending, so callers gate on a threshold rather than zero.

```ts
function runDenseGate(adapter, maxPending) {
  if (maxPending === undefined || !adapter.denseEnabled) return undefined;
  const report = adapter.densePending();
  const pending = report?.pending ?? null;
  return { pending, totalDocs: report?.totalDocs ?? null, maxPending,
    passed: pending === null || pending <= maxPending };
}
```

The gate is skipped when no maximum is requested or dense is off. If the count cannot be measured, the gate passes, the same rule used for unmeasured staleness. Over the threshold, the search canary (a health check that runs known queries against the index) reports unhealthy, even when every keyword control hits. With heal enabled, an unhealthy canary runs the reindex, which already syncs dense, and then measures the count again.

The opt-in configuration looks like this:

```sh
# opt in per tenant; the list is empty by default
BBB_REINDEX_DENSE_TENANTS="<tenant-id>"
BBB_REINDEX_MAX_DENSE_PENDING=50

# direct check with the canary command; an invalid value exits 2
canary --max-dense-pending 50
```

Fifty is sized against the freeze. The freeze accumulated about 18 new documents a day, so a frozen dense side trips the gate within about three nights.

## Why not the obvious approaches

**Gate every tenant.** A tenant whose dense index was never built would fail the gate, and the nightly heal would start a full embedding run on it. Our local tenant has 0 dense rows over the same 19,099-document export that the main tenant's backfill covered. So the list is opt-in.

**Gate on zero.** Documents the embedder refuses stay pending by design. A zero threshold would sit red on healthy indexes, and a gate that is always red gets ignored.

**Rely on the eval.** The governed eval measures a frozen, prebuilt index. It cannot see documents that never reached it.

**Make the heal always run a full reindex.** That would repair the gap every night instead of closing it. Govern is where new memories arrive, so the sync belongs at that step. The registrar's own reindex() already pairs the keyword update and the dense sync the same way, and the API's promote path, which uses it, was never affected.

## Result and remaining risks

- The backfill on the main tenant embedded the full 19,099-document export, every collection rather than only the three in the table, and the embedder refused none. That run had no refusals. The threshold still allows for them, because a refused document stays pending by design.
- The plugin fix added 4 tests. In the registrar, 69 tests pass across the four touched suites, including the new pending() test, 7 canary gate tests and 6 CLI tests. The full pre-push run passed 5,476 tests and skipped 5.

Three risks remain.

- The gate is opt-in. A tenant that is not on the list is not checked.
- Once a tenant is named, a failing gate triggers a reindex, and a large backlog makes that reindex slow.
- The gate measures coverage, not retrieval quality. Vectors can be present and still be poor.

## Use this

- Count pending embeddings in your health check: for each exported document, compare its content hash with the stored embedding's hash, and alert above a small threshold. Start with 50 and adjust to your write rate.
- Enable the gate only on indexes that should have vectors, through an explicit opt-in list. Leave it empty by default so an unbuilt index does not start a full embedding run.
- Read the change in the registrar at https://github.com/jeremylongshore/bobs-big-brain-registrar (start with the dense indexer and the search canary), then run the canary's dense check against your own index before you trust it.

## Frequently asked questions

### Why does hybrid search hide a failed vector search?

Dense search fails open. If the embedder is unreachable, the query still returns keyword results, which is the right behavior for users. For operations, a dead dense side looks exactly like a healthy one, and the coverage gate is what makes that failure loud.

### Does a retrieval eval catch a stale vector index?

Not if it runs against a prebuilt index. Our nightly retrieval eval measures a frozen, prebuilt dense index, so it cannot see documents the index never received. It passed on the new search engine version the same morning the freeze was found. A pending-embedding count is what catches the gap.

### Why is the gate threshold 50 and not zero?

Documents the embedder refuses stay pending by design, so a zero threshold would sit red on healthy indexes. Start with 50 and adjust to your write rate.

<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "FAQPage",
  "mainEntity": [
    {
      "@type": "Question",
      "name": "Why does hybrid search hide a failed vector search?",
      "acceptedAnswer": {
        "@type": "Answer",
        "text": "Dense search fails open. If the embedder is unreachable, the query still returns keyword results, which is the right behavior for users. For operations, a dead dense side looks exactly like a healthy one, and the coverage gate is what makes that failure loud."
      }
    },
    {
      "@type": "Question",
      "name": "Does a retrieval eval catch a stale vector index?",
      "acceptedAnswer": {
        "@type": "Answer",
        "text": "Not if it runs against a prebuilt index. Our nightly retrieval eval measures a frozen, prebuilt dense index, so it cannot see documents the index never received. It passed on the new search engine version the same morning the freeze was found. A pending-embedding count is what catches the gap."
      }
    },
    {
      "@type": "Question",
      "name": "Why is the gate threshold 50 and not zero?",
      "acceptedAnswer": {
        "@type": "Answer",
        "text": "Documents the embedder refuses stay pending by design, so a zero threshold would sit red on healthy indexes. Start with 50 and adjust to your write rate."
      }
    }
  ]
}
</script>

## Related Posts

- [A retrieval test caught a live relevance score of -1.83 that silently broke a cite-or-refuse RAG gate.](https://startaitools.com/posts/relevance-score-broke-cite-or-refuse-gate/)
- [Promoted Is Not Findable: a sensitivity label hid released notes from search and export.](https://startaitools.com/posts/promoted-is-not-findable/)
- [BM25 Before Vectors: an eval-gated retrieval decision for the same kind of plugin.](https://startaitools.com/posts/bm25-before-vectors-retrieval-backend-adr/)
