---
title: "SMTP 4xx After the Body Is Sent: Duplicate Email Risk"
description: "The SMTP reply code does not decide if a retry is safe. The phase reached does. A 4xx after the final dot can mean a duplicate email. Check the Sent folder."
date: "2026-12-21"
tags: ["email", "smtp", "reliability", "debugging", "automation"]
featured: false
canonical: "https://startaitools.com/posts/smtp-phase-not-reply-code-decides-if-you-can-retry/"
---
A retry loop that trusts the reply code will eventually send the same email twice. A temporary failure reads as "try again later." But the mail provider may already have accepted the message before the error came back. The recipient then gets two copies, and the retry code has no way to know.

By the end, you will have a rule for sorting failed sends by how far the exchange got, and a check to run before any retry that reads every earlier attempt in the same send. The rule came out of a change to the transactional email path in our onboarding service, where three messages go out to applicants: the first clarification question, the reply a staff member sends, and the welcome message.

## Is it safe to retry a failed SMTP send?

Only when the mail provider provably never accepted the message. A temporary reply before the message body reaches the socket is safe to retry, because nothing was accepted. A temporary reply after the final dot, the period that ends the SMTP body, is not: the server may already hold the message, so check what the provider already accepted before you resend.

## Why the SMTP reply code misleads retry logic

SMTP is a conversation in phases. The client connects, greets the server, optionally starts TLS, authenticates, names a sender with MAIL FROM, names each recipient with RCPT TO, and sends the message body with DATA. The server answers each step. A 5yz reply (any 5xx code) is a permanent rejection. A 4yz reply (any 4xx code) is temporary.

Where a 4yz lands is what matters. A temporary SMTP reply at RCPT TO means the server turned away a recipient before any body was sent. Nothing was accepted. A temporary reply after the final dot, the period that ends the message body, is different. By then the whole body has gone over the wire. The server may have accepted the message and then failed to answer cleanly. A retry there can deliver a second copy.

The codebase had exactly that gap. Before this change, a temporary reply after the final dot was retried blind.

It had a second gap. A send can make several attempts, and the retry check looked at every attempt in the series, but it reconciled only the ones still in flight or unknown. An earlier attempt that may have been accepted slipped through.

## Classify SMTP failures by phase, not reply code

The fix is one shared predicate. It decides whether an attempt is a definitive refusal, meaning the provider certainly did not take the message. It reads the outcome, the phase and a hard-block flag. It never reads the reply code.

```python
def definitive_refusal(outcome: str, phase: str, *, hard: bool = False) -> bool:
    if outcome == TRANSPORT_BLOCKED:
        return not hard  # channel fault before MAIL FROM: nothing was sent
    if outcome == REJECTED_TEMPORARY:
        return phase in REFUSAL_PHASES  # ("rcpt", "data"): body not yet on the socket
    return False  # permanent, sending, unknown, accepted: never a refusal
```

Refusal, refused and definitive refusal are the same thing in this code: an attempt the provider provably did not accept.

The reply code is the server's report. The phase is the client's own record of how far it got and whether any body bytes left the socket. You control the second one, so the decision rests there.

"data" here means the body had not reached the socket yet. A temporary reply after the final dot is not a refusal. It is recorded as unknown and goes to reconciliation, which means checking the provider's own record of what it accepted, the record a mail client shows as the Sent folder.

The same classify-before-retry rule governs IMAP polling. See [Classify IMAP Errors Before a Retry Limit Blocks a Poller](https://startaitools.com/posts/retry-limit-should-ask-why-it-failed/).

Retries follow a fixed ladder:

```python
CATALYST_MAIL_REFUSAL_RETRY_SECONDS = _delays(
    "CATALYST_MAIL_REFUSAL_RETRY_SECONDS", "120,600,1800,7200"
)
```

Those four delays are 2 minutes, 10 minutes, 30 minutes and then 2 hours. Together with the first attempt, that is five attempts over about 2 hours 42 minutes. A refused attempt is refunded to the attempt ledger, so a refusal does not count toward the crash limit, and the ladder alone bounds refusals. When the ladder runs out, the send opens one item in the staff queue. The default is an engineering choice, and owner policy can change it.

## Check every earlier attempt before a retry

I call the numbered attempts of one approved message a series. Before the send handler sends anything, it asks whether any earlier attempt in that series could have reached the provider. The filter below returns every attempt still in flight or unknown, plus every earlier attempt that is not a proven refusal while the message is still active.

```python
pending = [
    pk
    for pk, status, phase, accepted, filing in OutboundMessage.objects.filter(
        approved_message=message, attempt_series=series
    ).values_list(
        "pk",
        "status",
        "protocol_phase_reached",
        "server_accepted_at",
        "filed_copy_state",
    )
    if status in (Attempt.SENDING, Attempt.UNKNOWN)
    or (
        message.disposition == Disposition.ACTIVE
        and not transport.refused_attempt(
            status, phase, accepted=accepted is not None, filing=filing
        )
    )
]
if pending:
    return Reconcile(tuple(pending))  # an exchange already happened: reconciling sends nothing
```

If anything is in `pending`, the handler reconciles against the Sent folder and sends nothing. The refusal test is strict in one direction. An attempt that was accepted, or whose copy was filed or is being filed, is never a refusal. A transport block counts only in a channel phase.

What counts as evidence for that reconciliation is covered in [SMTP 250 is not delivery](https://startaitools.com/posts/smtp-250-not-delivery-three-receipts/).

The history view matters too. Until the temporary v2_records history mode ends, and its last day can be no later than 2027-01-15, retries pass on the case's own records. After it ends, the correspondence capture, which checks that no earlier equivalent send exists, and the three publishers that send the messages read the attempt history, and any earlier attempt would count as an earlier send, so every retry would be held. The fix removes that. A refused attempt is left out of the outbound and uncertain sets, so it is not read as an earlier send or an uncertain one. It stays matchable, so a matching Sent entry still holds the send.

## Why not the obvious approaches

**Retry every temporary failure with backoff.** This is the obvious design, and it is what the code did before. The end-of-body case breaks it. A reply that reads as "try later" can arrive after the server already took the message. The trade is that this one case waits for reconciliation instead of a quick resend. For a message a person is waiting on, I would take that trade every time.

**Look only at attempts still in flight.** Take a hypothetical series, not a production record. The first attempt is an old-style row, one the pre-change code wrote, which recorded a temporary reply after the final dot as a refusal. The second attempt failed with a channel fault before any message content was sent, which is a safe refusal. A check that only reconciles attempts in flight or unknown sees nothing in the first row and sends again. The first attempt is the one that could have delivered the mail.

## What the reviews caught

The data review approved this change. Its one question was whether old refused attempts could interfere with the new retry count. The correspondence review asked for changes in two rounds before it approved the final head.

The first correspondence review found that the send handler reconciled only attempts that were sending or unknown, so an earlier old-style refused row fell through to a fresh send. The fix added the second clause shown above.

The second correspondence review found a defect the fix had created. A message can wait behind an open withdrawal, which is a recipient request that blocks sending until it closes. When that wait ran past the limit, the message was held and a staff item opened. Staff had no action they could take on that item, so the message would have sat there for good. That breaks the rule that no applicant is left stranded. The fix lets staff abandon the message or authorize a resend. A resend authorized while the withdrawal is still open is held again, and it sends only once the withdrawal closes. The first claim of a series numbered above zero now rechecks the withdrawal.

The final correspondence approval found no duplicate-send path. Its own record says it read the code only and ran no tests.

The builder's test runs failed in two lanes. An earlier lane over capture, the source role, decisions, outcomes and post-restore ran 771 passed and 1 failed on a test script, which was fixed. A later lane ran 1 failed and 1443 passed in about 44 minutes, and that failure was a new test trying to delete a withdrawal row, which the application's database role is not allowed to do. After that fix the affected modules ran again, and the last lane passed 804 tests in about 22 minutes. ruff and gitleaks were clean.

## Cost and rollout of the phase check

The main session records about four hours of end-to-end work, with no waits on a person. All 3 required checks passed before merge, every other CI check passed or was skipped as main-only, and the merged code matched the head the final review approved.

When the change was reviewed, the production database had no old-style refused attempts. The guard protects future rows rather than repairing current ones.

No deploy is part of this change. A migration grants the source role three more columns: phase, acceptance time and filing state. It ships with the next release, and the old transport-block limit and backoff settings are removed. The three sends (the first clarification question, the staff service reply and the welcome message) change behavior once released. Deferred work includes a partial unique index allowing one open attempt per message and series, and a separate follow-up for the credential welcome email, a different message from the welcome message above, which this change does not cover.

The change is in [PR #360](https://github.com/intent-solutions-io/catalyst-onboarding-v2/pull/360).

## Use this

- Sort every failed send by phase before you retry. Retry only a channel fault before MAIL FROM, or a temporary reply at RCPT TO or before the body reaches the socket. Treat a temporary reply after the final dot as unknown.
- Read every attempt in the series before resending, not just the latest failure. If any earlier attempt is not a proven refusal, reconcile against the Sent folder first.
- Write one test per phase. Simulate a temporary reply at RCPT TO, at DATA, and after the final dot, and assert that the last case reconciles and opens no second connection.

## Frequently asked questions

### What is the difference between a 4xx and a 5xx SMTP reply?

A 5xx reply is a permanent rejection. A 4xx reply is temporary, which is why retry code reads it as "try again later." The reply code alone does not say whether the message was accepted, because a server can accept a message and still return a temporary error after the final dot.

### Why can a retried SMTP send deliver the same email twice?

A temporary reply that arrives after the final dot can come after the provider already accepted the message. A retry that resends then delivers a second copy, and the retry code has no way to know. Check the phase the exchange reached before any retry, and reconcile against the Sent folder when the body had already left the socket.

<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "FAQPage",
  "mainEntity": [
    {
      "@type": "Question",
      "name": "What is the difference between a 4xx and a 5xx SMTP reply?",
      "acceptedAnswer": {
        "@type": "Answer",
        "text": "A 5xx reply is a permanent rejection. A 4xx reply is temporary, which is why retry code reads it as \"try again later.\" The reply code alone does not say whether the message was accepted, because a server can accept a message and still return a temporary error after the final dot."
      }
    },
    {
      "@type": "Question",
      "name": "Why can a retried SMTP send deliver the same email twice?",
      "acceptedAnswer": {
        "@type": "Answer",
        "text": "A temporary reply that arrives after the final dot can come after the provider already accepted the message. A retry that resends then delivers a second copy, and the retry code has no way to know. Check the phase the exchange reached before any retry, and reconcile against the Sent folder when the body had already left the socket."
      }
    }
  ]
}
</script>

## Related posts

- [SMTP 250 is not delivery](https://startaitools.com/posts/smtp-250-not-delivery-three-receipts/)
- [Classify IMAP Errors Before a Retry Limit Blocks a Poller](https://startaitools.com/posts/retry-limit-should-ask-why-it-failed/)
