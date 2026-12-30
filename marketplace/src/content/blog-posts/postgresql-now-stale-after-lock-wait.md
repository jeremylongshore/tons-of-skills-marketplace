---
title: "PostgreSQL now() vs statement_timestamp() After a Lock Wait"
description: "Read statement_timestamp() after the last lock. PostgreSQL now() is fixed at transaction start, so a deadline check after a lock wait uses an old time."
date: "2026-12-29"
tags: ["python", "debugging", "testing", "automation"]
featured: false
canonical: "https://startaitools.com/posts/postgresql-now-stale-after-lock-wait/"
---
If a background worker waits for a PostgreSQL lock and then checks the time with `now()`, it gets the time from before the wait. It can then act after a deadline while its own check says there is still time. Reading `statement_timestamp()` after the last lock gives the time after the wait. If your job queue or worker takes locks and also has cutoffs, this shows which clock function to read, where to put the check, and how to test the case where the cutoff passes during the wait.

The example is a rule about not sending email at night. Code review caught the problem before any message went out.

## What the worker does

The system handles applications. The worker emails an applicant to say their application is still under review, using a message prepared earlier. Mail must not go out during quiet hours, a nightly window set in whole UTC hours.

In one database transaction the worker does this:

1. Locks the row for the application. This can wait if another process holds it.
2. Runs its checks, including quiet hours.
3. Takes one advisory lock per recipient address (a lock on a number the application chooses, not on a row). This can wait too.
4. Records a send attempt.

Then it commits and talks to the mail server. If a check says wait, the message stays queued with a new due time and no attempt is recorded.

The quiet-hours check got its time from a small helper that ran `SELECT now()`.

## The gap

GPT-6.3 Astra, running in Codex, wrote the change. Two separate read-only sessions of the same model reviewed it. Both reported the same gap from reading the code: a worker that starts at 01:59:59 UTC and gets the lock at 02:00:01 can reserve a send during quiet hours, which start at 02:00 in that example.

The existing test did not cover this. It only started the worker when quiet hours had already begun.

`now()` was doing what its documentation says. The [PostgreSQL 16 manual](https://www.postgresql.org/docs/16/functions-datetime.html#FUNCTIONS-DATETIME-CURRENT) says it returns the start time of the current transaction, and calls that a feature: every change in one transaction can carry the same time stamp. The same page lists two other clocks. `statement_timestamp()` returns the time the server received the latest command from the client. `clock_timestamp()` returns the actual time at the moment it is called.

Django's own [`Now()` function](https://docs.djangoproject.com/en/5.2/ref/models/database-functions/#now) uses `STATEMENT_TIMESTAMP` on PostgreSQL, to behave the same across databases. That helps only in a query sent after the last lock. The project uses Django, but the helper sent raw SQL and got the transaction time.

## The first fix was in the wrong place

The first fix read `statement_timestamp()` after the application row lock. One reviewer closed the finding. The other blocked it again, because the time was still read before step 3. A wait for a recipient lock could cross the same cutoff.

The second fix moved the same check to just before the attempt is recorded, after every lock. Both reviewers passed it. The three commits span a little over four minutes.

As plain SQL, with each statement sent as a separate command, the order that works is:

```sql
begin;
select id from jobs where id = 1 for update;   -- may wait
select pg_advisory_xact_lock(42);              -- may wait too
select statement_timestamp();                  -- its own command, after the last lock
-- compare that time with the cutoff here, then record the attempt or stop
commit;
```

## What a real lock wait shows

I ran the case on PostgreSQL 16.11 in a throwaway local cluster, at the default isolation level. One session locked a row and held it for 3 seconds. A second session began a transaction about half a second later and asked for the same row with `FOR UPDATE`.

| Clock | Read inside the locking `SELECT` | Read in the next statement |
|---|---|---|
| `now()` | 06:18:07.053 | 06:18:07.053 |
| `statement_timestamp()` | 06:18:07.053 | 06:18:09.515 |
| `clock_timestamp()` | 06:18:07.055 | 06:18:09.515 |

The left column is the surprise. `clock_timestamp()` is supposed to be the actual time, but inside the locking `SELECT` it also showed the time before the wait. `EXPLAIN VERBOSE` shows why: PostgreSQL computes the clock value in the index scan, and the step that waits for the lock runs above it.

In a second run the first session also updated the row. This time `clock_timestamp()` in the locking `SELECT` returned the time after the wait. The answer depends on what the other session did, so read the clock in a separate statement.

`statement_timestamp()` has a limit of its own. It moves only when the client sends a new command. I repeated the wait inside a PL/pgSQL function, and again with the whole transaction sent as one string of several statements. Both times, `statement_timestamp()` read after the lock still showed the time from before the wait. `clock_timestamp()` in a statement after the lock was about 2.5 seconds later, which is correct. If your locking code lives in a database function, use that one.

Two more runs checked the decision itself:

- **One lock.** The cutoff was one second after the second session began, and the wait was about 2.5 seconds. After the lock, the check with `now()` said send. The check with `statement_timestamp()` said wait.
- **Two locks.** The cutoff fell between the release of the first lock and the release of the second. `statement_timestamp()` read between the locks said send. Read after both, it said wait. This is the mistake in the first fix.

## What is not proven

The three commits are on a branch and are not merged. The full hosted test suite was not run on them, and there is no recorded test run after the second fix. The feature is switched off.

The new regression test starts quiet hours at the moment the recipient lock is taken, by changing a setting. It requires a queued message, no recorded attempt and nothing at the test mail server. It does not make two real sessions compete for a lock.

Only this kind of message changed. Others still use the old helper, and nobody has established whether any of them check the time after a lock.

A small gap also remains. The worker commits and then contacts the mail server, so the cutoff can still pass between the two. The check makes the window smaller. It does not close it.

## Use this

- Search your code for `now()` and `CURRENT_TIMESTAMP` in transactions that take a lock. Where the value decides whether to act, switch to `statement_timestamp()`, or to `clock_timestamp()` inside a database function. Where it only stamps rows, leave it alone.
- List every lock the transaction can wait on, advisory locks included. Send the time check as its own command after the last one, right before the write that depends on it.
- Test it with two sessions. Hold the lock in one, set a cutoff one second ahead in the other, release the lock after the cutoff, and require the second session to stop.

## Related Posts

- [SMTP 4xx After the Body Is Sent: Duplicate Email Risk](https://startaitools.com/posts/smtp-phase-not-reply-code-decides-if-you-can-retry/)
- [Freshness Tests: Generate Fixture Timestamps at Run Time](https://startaitools.com/posts/hardcoded-fixture-timestamp-breaks-freshness-test/)
- [Fail-Closed Multi-Tenant Search Makes Negative Checks Pass](https://startaitools.com/posts/fail-closed-search-empty-result-negative-check/)
