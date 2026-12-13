---
title: "Canonical JSON Throws on undefined: Normalize Before Hashing"
description: "A canonical JSON hasher throws on undefined while JSON.stringify drops it. In a fire-and-forget audit writer, that gap silently loses events."
date: "2026-12-06"
tags: ["typescript", "debugging", "testing", "architecture"]
featured: false
canonical: "https://startaitools.com/posts/normalize-undefined-before-hashing-audit-events/"
---
If your audit log hashes each event with a strict canonical JSON function and writes it without waiting for the result, an event with an unset optional field can vanish with nothing but a line on stderr. By the end of this post you will know how to find that gap in your own TypeScript or JavaScript writer and close it without weakening the hash.

The case here is an open-source plugin that connects Claude Code to Slack. Its journal (an append-only, tamper-evident, hash-chained audit log of message deliveries and policy decisions) lost real events for about eight months, including the delivery record for every message posted outside a thread. The hash step threw on a missing value, and the caller only logged the error, so the event was never written.

## Why does JSON.stringify drop undefined but canonical JSON throw?

`JSON.stringify` omits object properties whose value is `undefined` and turns `undefined` array items into `null`, so the line it writes never contains an `undefined`. A strict canonical JSON function encodes only the types it knows and throws on `undefined`. Hashing runs before the write, so the throw happens first, and in a fire-and-forget writer the event is lost.

Each record's hash is a SHA-256 over the previous record's hash plus the canonical JSON form of the event. Canonical JSON gives one fixed byte string per value: sorted keys, fixed encoding. The journal's canonicalizer is a strict subset of the [JSON Canonicalization Scheme (JCS, RFC 8785)](https://www.rfc-editor.org/rfc/rfc8785). It encodes the types it knows and throws on anything else, `undefined` included.

The gap in miniature, using a delivery event whose Slack thread id (`thread_ts`) is unset because the message was not in a thread (an illustration, not the project's test):

```ts
JSON.stringify({ thread_ts: undefined, kind: 'gate.inbound.deliver' })
// '{"kind":"gate.inbound.deliver"}'

canonicalJson({ thread_ts: undefined, kind: 'gate.inbound.deliver' })
// Error: canonicalJson: unsupported value type: undefined
```

The stored line would simply omit the field, but the write never gets that far. The hash step runs first, and it is the one that fails.

The failure then hits a caller that does not wait for the result. The writer is fire-and-forget:

```ts
function journalWrite(input) {
  if (journal === null) return
  journal.writeEvent(input).catch((err: unknown) => {
    console.error('[slack] journal.writeEvent failed', {
      kind: input.kind,
      error: err instanceof Error ? err.message : String(err),
    })
  })
}
```

The caller does not await the write. The rejection goes to stderr, and nothing else happens. The request that produced the event carries on, and the authoritative log has no record of it.

Two groups of events were affected:

- Every top-level message has no `thread_ts`, so its `gate.inbound.deliver` record threw.
- Any `gate.outbound.*` or `policy.*` record written while no thread was active has no `sessionKey`, so it threw too.

The gap dates to 2026-04-19. Nothing failed loudly enough to notice, because the only signal was a line on stderr.

## How a bundled-server test caught the missing record

Nobody went looking for this one. A bundled-server test written for a different purpose sent two direct messages through the built plugin, with Slack's side of the connection played in memory.

The unlisted sender was dropped, and the journal recorded `gate.inbound.drop`, as designed. The allowlisted sender got its notification. The journal had no `gate.inbound.deliver` record for it.

The test caught the gap because it checked the log, not only the reply. A reply that arrives proves the bot acted. It does not prove the audit trail saw the action.

## Why not a lenient canonicalizer or per-caller defaults

Two fixes look reasonable on first read. Both were rejected for reasons that hold up. Any fix also has to meet one constraint: the hash must cover exactly the value that is stored. The normalization has to change the value before it is hashed, so that the hash covers what gets written.

### Make canonicalJson lenient

Skipping `undefined` inside the canonicalizer would stop the throw. It would also move a `JSON.stringify` compatibility rule into the hash primitive, which is meant to stay a strict JCS subset where every value has exactly one encoding. Once the canonicalizer starts forgiving one type, the line between forgiven and rejected types (functions and symbols still throw today) becomes a judgment call inside the code that defines the hash. Keeping it strict means a bad value in any future event still throws instead of being hashed as something other than what is stored. In this writer that throw still lands in the log-only `.catch`, which the fix left as it was, so strictness guards the hash, not the delivery of the event.

### Fix each call site

Passing a default for `thread_ts` or `sessionKey` at each caller closes the two known paths. It also leaves every future optional field free to reopen the gap, and it depends on every new caller remembering the rule.

The fix that shipped puts one normalization step at the writer boundary, so every event passes through it.

## Normalizing undefined with dropUndefined before hashing

The writer already runs in a fixed order. It validates the input, redacts secrets, truncates long fields, builds the partial record, hashes it, sanity-parses the result and writes the line. The new step goes between validation and redaction, so redaction and hashing both see the normalized value.

```ts
export function dropUndefined(value: unknown): unknown {
  if (Array.isArray(value)) {
    return value.map((item) => (item === undefined ? null : dropUndefined(item)))
  }
  if (isRecord(value)) {
    // Object.fromEntries defines own properties. Plain assignment into `{}`
    // would hit the inherited `__proto__` setter and lose an own
    // `__proto__` field that JSON.parse can produce.
    return Object.fromEntries(
      Object.entries(value)
        .filter(([, item]) => item !== undefined)
        .map(([key, item]) => [key, dropUndefined(item)]),
    )
  }
  return value
}
```

The function mirrors what `JSON.stringify` does at write time. An `undefined` array item becomes `null`. An object member whose value is `undefined` is omitted. Everything else passes through unchanged, so `canonicalJson` never sees an `undefined`.

The first draft of this function had its own bug, and the Greptile review bot on the pull request caught it, not the author of the change. The first draft assigned keys into a plain `{}`. `JSON.parse` can produce an own property named `__proto__`. Assignment into a plain object calls the inherited `__proto__` setter instead of creating the field, so the field would have vanished from the audit record. It was the same class of silent loss, one layer down, caught before merge.

The follow-up commit switched to `Object.fromEntries`. It also extended the `dropUndefined` unit test to parse `{"__proto__":"keep",...}` and check that the field survives as own data. That assertion fails on the first draft and passes on the fix.

## How the new tests prove the fix

The fix's pull request adds three new tests to the server test file:

- Unit behavior of `dropUndefined`, including the `__proto__` case.
- An unsigned top-level delivery that verifies.
- A signed v2 chain that verifies under its key.

The two writer tests fail on the old `journal.ts` with `canonicalJson: unsupported value type: undefined`. All three pass with the fix. The full local run had the bundle check and all nine gates green, with 1,422 tests, 96.67% line coverage and 98.49% function coverage.

The most useful assertion is in the bundled-server test described earlier, which the same pull request tightened. It now asserts exactly one `gate.inbound.deliver` record for the allowlisted sender, with no `thread_ts` key present. It passes on the fixed bundle and fails when the previous bundle is swapped in. It checks that the record exists, not merely that the call did not crash.

Two production effects follow from the change:

- Existing chains still verify. No stored line could ever have held an `undefined`, because `JSON.stringify` drops it before the line is written.
- Events that used to vanish are now written. Log volume rises by one record per top-level delivered message, plus the outbound and policy records written while no thread is active.

The contract change is recorded as a rule in the architecture document, so the next optional field is covered by the boundary rather than by each caller.

The work ran in two sessions on Claude Fable 5.2, about 270 tool calls, with no human course corrections. The model split the journal change into its own pull request because it changed a contract, separate from the pull request that added the test that exposed it. It did not catch the `__proto__` bug in its first draft. Greptile did.

The merged change is at https://github.com/jeremylongshore/claude-code-slack-channel/pull/325.

## Frequently asked questions

### Why not make the canonical JSON function skip undefined?

It would move a `JSON.stringify` compatibility rule into the hash primitive, which is meant to stay a strict JCS subset. Normalizing at the writer boundary keeps the canonicalizer strict, so functions and symbols still throw, while the hash still covers exactly the value that is stored.

### How should you normalize undefined before hashing an event?

Run one normalization step at the writer boundary, after validation and before redaction and hashing. Map `undefined` array items to `null`, omit object members whose value is `undefined`, and build the result with `Object.fromEntries` so an own `__proto__` field survives. Keep the canonicalizer strict.

## Use this

- Search your writers for fire-and-forget calls. Any `.catch` that only logs, sitting next to a hash or signature step, is a silent loss path.
- Normalize `undefined` once, at the boundary, before hashing. Map `undefined` array items to `null`, omit object members whose value is `undefined`, and build the result with `Object.fromEntries`. Keep the canonicalizer strict so functions and symbols still throw.
- Write the end-to-end test to assert the record exists in the store. Run it against a top-level event with no thread or session key, the case that failed silently here.

## Related posts

[Four Releases in One Day: How the claude-code-slack-channel Security Sprint Actually Shipped](https://startaitools.com/posts/ccsc-five-releases-one-day-security-sprint/): the release day the hash-chained journal landed. This writer came from that work.

[Empty Is Not Clean: Five Fail-Open Bugs in an AI Agent](https://startaitools.com/posts/empty-is-not-clean/): the later hardening of the same journal verifier and the same canonicalJson chain formula.

[Making a Fire-and-Forget Writer Safe Under Failure](https://startaitools.com/posts/making-fire-and-forget-capture-safe-under-failure/): a different codebase with the same failure shape, where a write's error reached only a log line.

<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "FAQPage",
  "mainEntity": [
    {
      "@type": "Question",
      "name": "Why not make the canonical JSON function skip undefined?",
      "acceptedAnswer": {
        "@type": "Answer",
        "text": "It would move a JSON.stringify compatibility rule into the hash primitive, which is meant to stay a strict JCS subset. Normalizing at the writer boundary keeps the canonicalizer strict, so functions and symbols still throw, while the hash still covers exactly the value that is stored."
      }
    },
    {
      "@type": "Question",
      "name": "How should you normalize undefined before hashing an event?",
      "acceptedAnswer": {
        "@type": "Answer",
        "text": "Run one normalization step at the writer boundary, after validation and before redaction and hashing. Map undefined array items to null, omit object members whose value is undefined, and build the result with Object.fromEntries so an own __proto__ field survives. Keep the canonicalizer strict."
      }
    }
  ]
}
</script>
