---
title: "Microsoft Graph Id Migration Collides With Archived Mail"
description: "Microsoft Graph message id migration can make two archived messages claim the same immutable id. Recover with a hash-bound preview and apply."
date: "2026-12-08"
tags: ["architecture", "debugging", "email", "microsoft-graph"]
featured: false
canonical: "https://startaitools.com/posts/graph-id-migration-collides-with-archived-mail/"
---
Two archived messages that were distinct for years can start resolving to the same identity when Microsoft Graph swaps mutable message ids for immutable ones, and every fast repair destroys mail that cannot be reconstructed. Here is how the sync was made to stop and refuse the write, which engineers call failing closed, instead of guessing when two stored ids land on one, and how the archive was then repaired with a preview and an apply bound to a plan hash over the archive snapshot and the id mappings the preview was computed against, so both copies stay readable and exactly one row is left that the remote service can still update.

We archive mail from Outlook through Graph into a local SQLite store: every message body, every attachment, and the record of which folders a message appeared in. Part of that work was migrating stored provider ids from the old mutable scheme to the new immutable one. The translation runs in batches of at most 1000 ids per request, so a collision was never going to be a one-off.

## The collision

Two stored rows translated to the same immutable id. Both were archived messages that had already been captured. The migration was about to write that shared id onto one of them, and that is the moment an archive stops being an archive.

The check sits directly in front of the write:

```ts
const conflict = db.prepare(
  'SELECT id FROM emails WHERE account_id=? AND provider_message_id=? AND id<>?'
).get(this.accountId, target, item.localId);
if (conflict) fail('LEGACY_ID_CONFLICT');
```

A conflict fails that account's sync with the reason `LEGACY_ID_CONFLICT`, which surfaces as the diagnostic code `GRAPH_LEGACY_ID_CONFLICT`: "Stored Outlook message identities conflict; reconcile the existing archive before continuing." No row is merged and none is discarded.

The batch is written inside one transaction, so the refusal rolls back every id that pass had already rewritten. When the sync stops, no copy is left holding the shared id. That is what makes the refusal safe to retry.

That refusal is the point. Every obvious repair here costs something permanent. Merging the two rows collapses a body and an attachment set into one. Deleting one destroys a message. Letting the sync overwrite writes one message's bytes over the other and drops the lost one out of every folder it was filed in. A stopped sync costs a night. A merged archive costs mail that cannot be reconstructed.

## Preview and apply

The recovery is two phases, run through the tool that owns the archive (commit 771ce80). Preview first:

```bash
intentmail archive recover-graph 1 --emails 42,53 --canonical 42
```

Then apply, carrying the plan hash the preview returned:

```bash
intentmail archive recover-graph 1 --emails 42,53 --canonical 42 --apply-plan HASH_FROM_PREVIEW
```

The local email ids of the copies involved go in `--emails`. The row that should receive future provider updates goes in `--canonical`. The `1` in both commands is the account id.

The preconditions are deliberate. The account must be an active Microsoft Graph account, and the archive must still be in its legacy migration phase, so this path cannot be used after the migration has finished. The selection is two to a hundred distinct messages with the canonical among them. Preview and apply both require read and sync on the account plus that account's ingestion policy, the per-account disclosure rule that decides whether its archive may hold content at all. They share the sync lease, the per-account lock that keeps a normal sync and a recovery from running at once, the admission deadlines for picking an account up, and the provider cooldown, the wait a throttled account must serve before it is polled again.

Preview makes only read-only id-translation requests. It returns the selected copies, their current source ids, attachment counts, the canonical row, the verified immutable identity and the plan hash.

## The hash is the safety story

The plan hash binds three things: the local snapshot, the id mappings and the verified immutable id. That is the value `--apply-plan` carries back.

```ts
const planHash = hash({ before, mappings, immutableId });
```

Apply does not trust that preview. It repeats the provider translation and re-checks the local snapshot inside the write transaction:

```ts
const current = snapshot(accountId, input); current.job.revision--;
if (hash(current) !== hash(plan.before)) throw stale();
```

The snapshot covers the account and the canonical row you picked, the whole job record (its version counter and its migration state), the selected rows, their attachments, their folder sources and the alias records that already exist for them. Any change to those, whether a migration step, a different canonical row, a grouping revision, a new attachment, a folder source change or a new alias, rejects the plan. The recovery's own write bumps the job's version counter, so the re-read compensates for that one step before it compares. A different translation result is caught by the other comparison: apply rebuilds the plan hash from the new mappings and compares it with the plan hash the operator carried over from the preview, and that comparison happens before the write opens. Either way the operator runs preview again. A plan computed against a stale archive cannot be applied to a changed one.

## What survives

The canonical row adopts the immutable provider id. Everything else about it stays.

Every other selected row keeps its own local email id, its body, its provider-era id, its attachment ids and its cache paths (where the stored bytes live on disk). Its folder sources keep their old keys and become non-current, so the message stays attached to the folders it was filed in without claiming to be the current copy there. Original byte versions and parts are never renamed and never deleted.

Per-copy aliases are recorded so a shared old attachment id cannot overwrite another copy's provenance.

The migration also records an alias for every id it translates, the old mutable id pointing at the new immutable one. That is what makes the canonical row's superseded mutable id still resolve to that row, and it is what lets the guard below reject a write aimed at the old id.

Then a guard goes in at the network boundary. `guardGraphMessageIdentity` fails every provider read, attachment fetch and write that goes through a historical message id, or through a canonical mutable id the provider has superseded, with `GRAPH_HISTORICAL_COPY`: "This is a preserved historical copy; provider operations require its canonical email." Retries and streaming reads hit the same guard.

The result is that exactly one row is left that the remote service can still update, and every other copy is still independently readable from the archive, not from the provider.

A few rules keep that shape from drifting. A historical row cannot become canonical, which is what stops reference chains, where one preserved copy points at another preserved copy. The canonical row cannot be deleted while historical bindings, the records that point a preserved copy at its canonical, still reference it. Recovery writes the job's migration state back unchanged, so the migration checkpoint, the watermark that says how far the id rewrite has got, does not advance.

Normal sync resumes afterward and skips the resolved historical copies. A row that already has a historical copy record, or an alias to that immutable id, is not pending again, so the migration does not re-translate it and the loop never closes on itself.

## The part that is not reversible

Recovery cannot reconstruct original bytes or attachments that were never captured. Null source ids and missing parts stay explicit in the record instead of being filled in with a placeholder. Identity recovery writes a verified migration fact, and it has no automatic undo. The plan is meant to be safe to apply because the losing copy is kept whole, not because it can be rolled back.

## The translation reply is untrusted input

One more thing got hardened alongside it. The translation endpoint is a POST, so its reply is untrusted input. A later fix (4e0681f) validates the whole reply instead of believing part of it. The batch must hold between 1 and 1000 ids, every row must carry a string source id, a target id is optional but must be a string when present, and both are length-capped. A malformed reply is rejected outright. That matters more than it looks, because the plan hash is computed over a translation result. A half-believed reply would make the hash a hash of nothing.

## Also shipped

- intent-mail 75c15fc and b18bf8e: original mail and attachments preserved atomically, immutable SHA-256 originals and parts, fenced write transactions so a crash cannot publish half a message
- Bounded provider retries in the same repo, a5c5b20: four retries (five dispatches in all) with a 500 ms exponential base, full jitter, a 30 second local backoff ceiling and a 60 second dispatch budget, and the ceilings bind when a server asks for a wait longer than the local backoff would take; sends, moves, updates and deletes no longer replay after an ambiguous failure
- Archive retention and a recoverable preview-bound purge, 2baff26 and f18872d: archives survive an account disconnect, and the purge requires explicit account-scoped authority, an unchanged fingerprint and a ten minute validity window
- catalyst-onboarding-v2: OR03.1 to OR03.3 recover the clarification handoff, bind staff intervention to authenticated evidence and delivery receipts (proof a message reached the applicant), and run an authenticated admission
- claude-code-plugins: mirrored plugin manifests can no longer run install scripts (#1921); marketplace release v4.34.0 (#1920)

## Use this

- Make a provider id migration fail closed on a collision, and never merge or delete a stored row to make the error go away. A stopped sync costs you a night. A merged archive costs mail you cannot reconstruct.
- Bind a multi-step recovery to a plan hash over the snapshot and the id mappings it was computed against. Compare the rebuilt plan hash with the one you carried over before you open the write, and re-check the snapshot hash inside the write transaction. If anything moved between the plan and the write, reject the plan and run preview again.
- Keep the losing copy's local ids, body, attachments and folder sources intact, and make every provider read through a historical id fail with a named diagnostic. One row stays writable. The rest stay readable from the archive.

## Related Posts

- [The 35-Commit Day That Built the Mail Platform](https://startaitools.com/posts/intent-mail-full-platform-gmail-outlook-rules-engine/)
- [A Path Is Not Proof of Identity](https://startaitools.com/posts/a-path-is-not-proof-of-identity/)
- [The Day the Mail Project Grew an IMAP and SMTP Connector](https://startaitools.com/posts/christmas-day-dream-gym-mvp-intent-mail-imap/)
