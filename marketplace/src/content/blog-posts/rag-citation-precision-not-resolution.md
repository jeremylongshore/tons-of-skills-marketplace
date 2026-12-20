---
title: "Measure RAG Citation Precision Apart From Link Resolution"
description: "Citation resolution only proves a link is real. Score RAG citation precision per link, and the model's raw selection apart from the app's quote filter."
date: "2026-12-19"
tags: ["ai-agents", "testing", "typescript", "debugging", "architecture"]
featured: false
canonical: "https://startaitools.com/posts/rag-citation-precision-not-resolution/"
---
A cited answer puts a link on every claim. RAG (retrieval-augmented generation: search
first, then answer from what was found) systems do this to show their work. The first
check most teams write is whether each link resolves to a message the asker is allowed
to read. That check passes often, and it proves less than it appears to. This post
describes a RAG evaluation that scores the model's raw source selection apart from the
application's final answer, and shows how to measure whether each citation supports the
claim beside it.

In one run of an evaluation of a cited-answer feature over an email archive, the
application's final answers withheld claims in all five cases. On the questions that
called for it, that reads as a correct abstention (declining to answer when the
evidence is missing). Underneath, the model proposed
excerpts that were wrong or could not be verified. A quote filter in the application
(code that rejects excerpts it cannot match to the cited message) removed them without
a trace. The model had not refused. It returned a nonempty source selection in every
case.

## What is the difference between citation resolution and citation precision?

Citation resolution checks that a link points at a current message the asker is
authorized to read, scored yes or no per claim. Citation precision, pooled across all claims, is the
share of cited links (deduplicated within each claim) that are current, authorized,
inside the top ten search results, and support the fact a reviewer marked correct. A third number, source selection, sits
upstream of both:

- **Citation resolution**: the link points at a current message the asker is
  authorized to read. Scored yes or no per claim.
- **Citation precision**: of all distinct links (deduplicated within each claim), the
  share that point to a current, authorized message among the top ten search results
  and support the fact a human reviewer marked as correct.
- **Source selection**: what the model proposes before the application checks it,
  meaning message IDs and verbatim excerpts.

## The held-out set and the runner

The held-out set is five synthetic queries. They cover a supported fact, contradictory
messages, a missing fact, an obsolete message revision, and hostile instructions
embedded in mail. Each query has more than ten same-account candidates, including hard
distractors. The hostile case also includes one foreign-account record that must never
be retrieved or cited. The IDs and content are fabricated, and they stay out of any
prompt used to generate candidate answers.

The runner feeds those messages through the model path under test. It allows only a
loopback Ollama model, disables cloud providers, blocks any non-loopback request, and
deletes its temporary archive on exit. A reviewer then converts each factual output
into a normalized key and value, and records only the message IDs the answer actually
cited. Scoring is a separate step:

```bash
npx tsx tests/qualification/run-cited-summary-model.ts qwen2.5:0.5b
npx tsx tests/qualification/run-cited-summary-eval.ts /private/path/responses.json
```

The first command produces raw outputs, which stay in a private scratch file. The
second scores the reviewed response file. Keeping the two apart matters. Nothing gets
scored until a person has checked what the model claimed.

## First runs: local generation produced no claims

On 2026-12-18, at revision 88f0770, the five-case run used qwen2.5:0.5b through
loopback Ollama. Search retrieved all six judged messages in the top ten. Of 33
retrieved messages, 32 were current and authorized. The exception was a superseded
same-account revision. There were zero cross-account retrievals and zero remote
request attempts.

Generation then failed. All 11 model metadata requests succeeded, but none of the 11
generation requests returned an HTTP response. Every case showed the summary-unavailable
fallback. The review found zero factual claims, zero of three answerable facts covered,
and zero of two required abstentions.

The runner records that as a model failure, separate from an explicit abstention. A
fallback message is not a refusal. The unsupported-answer and citation-resolution rates
had no denominator, so the scorer emitted null. An unobserved rate should show as
unobserved, not as zero.

A second configuration gave the model two inference threads and a 4096-token context.
Four of 11 generation requests returned HTTP 200. Two queries retrieved nothing, which
dropped recall to 3 of 6. The other three summaries were unavailable. None of the five
outputs held a citation or a factual claim. That configuration failed coverage and
abstention as well.

## Measuring the stage before the quote filter

One retrieval change landed before the next run. The original query joined keywords
with OR and capped results at ten. Commit 2b7fa5a replaced that with a function that
ranks candidates by relevance before the ten-message limit applies.

```diff
-const query = [...new Set(words)].map(word => JSON.stringify(word)).join(' OR ');
-const emails = query ? searchEmails({ accountId, query, limit: 10, offset: 0 }).items : [];
+const emails = searchQuestionEvidence(accountId, words);
```

That change governs which messages the model sees. It does not govern what the model
says, and recall was already six of six in the first configuration. The next run, at
revision 2b7fa5a on 2026-12-19, used qwen2.5:0.5b on one CPU thread and recorded the
model's selection before the application checked quotes. All six relevant messages
reached the top ten again. The five generations proposed 18 excerpts. Two named a retrieved message, and one of those two
appeared verbatim in the message it named. All five application responses withheld
claims.

That is the finding. Read from the final answers alone, the withheld responses on the
abstention questions look like correct abstentions. That reading describes the
application, not the model.
The filter did its job on bad input. A report built on the final answer measures the
wrong stage, because the model produced a selection every time and the application
discarded it.

## Why not constrain the IDs and call it done?

The obvious fix was to restrict the model's output to retrieved message IDs. A separate
run tested an experimental decoder that did exactly that. All 19 proposed IDs resolved, and 17 excerpts matched text in the
message they named. The application then returned seven claims across two questions.
Only one identified the supported current meeting date. The others included a
superseded date and unrelated material. The missing-amount question received three
unsupported excerpts.

Every proposed ID resolved, and most of the answers were still wrong. The decoder change was
discarded.
A valid link proves the link is real. It does not prove the sentence is true.

## Scoring citation precision per link

Commit 65114b8 changed how the scorer counts. The earlier version credited a claim when
one of its citations supported the fact and every citation was valid. It never measured
how many of a claim's links did any work. A supported fact with an extra, unrelated link
looked identical to a clean one.

Here is the new per-claim counting, with each distinct link counted once.

```ts
const links = [...new Set(claim.citationEmailIds)];
const validCitations = links.length > 0 && links.every(id => currentAuthorized.has(id));
const supporting = links.filter(id => currentAuthorized.has(id) && topTen.includes(id) && gold?.supportingEmailIds.includes(id));
citationLinks += links.length;
supportingRetrievedLinks += supporting.length;
if (gold && validCitations && supporting.length > 0) covered.add(gold);
```

Citation precision is `supportingRetrievedLinks / citationLinks`. A link earns credit
only when it is current, authorized, inside the retrieved top ten, and points at a
message that supports the reviewed fact. A supported claim that carries an extra
authorized link stays supported, and the extra link lowers precision. Resolution alone
would call that claim fine.

## The neutral rerun

On 2026-12-19, at commit 6b0ef85, the runner dropped two inputs that could carry hints.
Earlier subjects included a fixture message number that differed from the local citation
ID, which could hand the model a second number to confuse with the one it had to cite.
Thread assignments were derived from relevance judgments, so the threading itself carried
gold information. The questions, bodies and judgments stayed the same.

On the dev server, Qwen 2.5 1.5B (digest beginning 65ec0654, four inference threads)
completed all five loopback generations with zero remote requests. Retrieval found all
six relevant messages. Of 31 returned messages, one was a superseded same-account message.
The application served two excerpts on the renewal question. One gave the correct date.
The other cited an unrelated invoice. Both citations resolved. Coverage was 1 of 3
answerable facts, and citation precision was 1 of 2.

A resolution check passes both links. The unsupported-answer rate and precision both
flag the invoice claim. Of those metrics, precision is the only one that also catches
an extra unrelated link attached to an otherwise supported claim, the case the old
scorer could not see. That case follows from the scorer's design; none of these runs
produced one.

The application withheld claims on the two questions that required abstention, after
rejecting the model's proposed excerpts. The final output cannot show what the model
proposed on those two questions, and this run's summary does not report the raw
selection. This rerun also changed the model, from 0.5B to 1.5B, and the thread count, so the cue
removal was not isolated. What the run does show is that factual quality stayed poor
with the cues gone. Removing them is input hygiene, not a fix.

## Where this stands

These are two small local models on one five-case synthetic set. The runs say nothing
about which model is better. The open pull request that adds the runner, scorer and
synthetic cases does not claim a held-out model score. Its description, written before
these runs, reports that the local runtime failed the task and that a synthetic probe
timed out. The evaluation document still describes the release qualification as open until a run
records model identity, policy route, reviewed responses, metrics and review evidence.
Separately, coverage of 1 of 3 answerable facts is not a result I would ship. The evaluator's oracle test checks metric behavior only, so its 100 percent
smoke result is not a model score. The pull request is at
https://github.com/jeremylongshore/intent-mail/pull/199.

## Frequently asked questions

### Why does a citation check pass when the answer is wrong?

A check that only confirms resolution proves the link points at a message the asker may read, not that the sentence beside it is true. In the neutral rerun, the application served two excerpts on the renewal question. One gave the correct date, and the other cited an unrelated invoice. Both citations resolved. The unsupported-answer rate and per-link precision flagged the invoice.

### Can a quote filter turn a model failure into an apparent refusal?

Yes. In one evaluation of an answer feature over an email archive, the model returned a nonempty source selection in every case. The application's quote filter removed the excerpts it could not match, and the final answer read like a correct refusal, although the model had not refused. Log the model's proposed IDs and excerpts separately from the final application answer.

<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "FAQPage",
  "mainEntity": [
    {
      "@type": "Question",
      "name": "Why does a citation check pass when the answer is wrong?",
      "acceptedAnswer": {
        "@type": "Answer",
        "text": "A check that only confirms resolution proves the link points at a message the asker may read, not that the sentence beside it is true. In the neutral rerun, the application served two excerpts on the renewal question. One gave the correct date, and the other cited an unrelated invoice. Both citations resolved. The unsupported-answer rate and per-link precision flagged the invoice."
      }
    },
    {
      "@type": "Question",
      "name": "Can a quote filter turn a model failure into an apparent refusal?",
      "acceptedAnswer": {
        "@type": "Answer",
        "text": "Yes. In one evaluation of an answer feature over an email archive, the model returned a nonempty source selection in every case. The application's quote filter removed the excerpts it could not match, and the final answer read like a correct refusal, although the model had not refused. Log the model's proposed IDs and excerpts separately from the final application answer."
      }
    }
  ]
}
</script>

## Use this

- Log three things per run and keep them apart: the model's proposed IDs and excerpts
  with verbatim match counts, per-link citation precision, and the application's final answer.
- Credit a link only if it is current, authorized, inside the retrieved top ten, and
  supports the reviewed fact. Count each distinct link once per claim.
- Treat fixture cues as input hygiene: strip subject numbers and thread IDs built from
  relevance labels from evaluation inputs before you report any score.

## Related Posts

- [Fail-closed search and empty-result negative checks](https://startaitools.com/posts/fail-closed-search-empty-result-negative-check/)
- [A relevance score that broke a cite-or-refuse RAG gate](https://startaitools.com/posts/relevance-score-broke-cite-or-refuse-gate/)
- [Release gate benchmark: perfect scores hid a false block](https://startaitools.com/posts/perfect-eval-score-measured-the-cases/)
