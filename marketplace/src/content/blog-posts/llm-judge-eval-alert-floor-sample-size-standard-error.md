---
title: "LLM Judge Eval Alert Threshold: Set It at Your Sample Size"
description: "Set an LLM judge eval alert threshold as the mean of repeated runs minus two standard errors at your sample size. Why a 10-page floor paged every week."
date: "2026-12-11"
tags: ["evals", "llm-as-judge", "testing", "automation", "ai-agents"]
featured: false
canonical: "https://startaitools.com/posts/llm-judge-eval-alert-floor-sample-size-standard-error/"
---
If you run a scheduled LLM-as-judge eval and page someone when its score drops below a fixed threshold, the eval alert threshold has to come from runs at the sample size you actually use. Mine was copied from a single 10-page run, so after a real defect was fixed, healthy runs still landed under it and the alert kept firing. This post shows how I told judge noise (the grader scoring the same item differently on reruns) from sampling noise (the score moving because different items were drawn), picked a sample size, and derived a threshold that fires on a drop larger than the sample's own two-SE band.

The eval in question is a faithfulness check: does each summary say only what its source says? A pipeline writes AI-generated summary pages of source documents. Each week the eval samples some of those pages and has an LLM judge (a second model that grades output against a rubric) check every claim on a page against the document it summarizes. The mean score is compared with a floor, a minimum score stored in a config file in the repo. A weekly mean under the floor makes the script exit nonzero, and that alerts a person.

## How do you set an LLM-judge eval alert floor?

Set the floor at the mean of repeated runs minus two standard errors of the page mean. The standard error is the page standard deviation divided by the square root of the sample size. The measured page standard deviation was 0.0698, and at 30 pages the floor came to 0.9373.

## What broke in the weekly faithfulness eval

Groundedness here means the share of a page's claims that the judge finds supported by its source document. Before the fix, the weekly eval read 0.90 to 0.94 against a 0.9714 floor. Part of that was a real defect. When a source document was ingested again, its old summary stayed in use next to the new one, so the judge compared an October summary (a stale summary, one that no longer matches its document) with the December version of the document. Per-page output then showed one such page at 0.64.

The judge also had a budget problem. MiniMax-M3 spends thinking tokens from the same budget as its JSON output, and a claim-dense page was cut off mid-JSON. The token budget went from 1,024 to 4,096.

The floor was the other problem. It came from one 10-page run over the page population as it stood in July, so it sat inside the noise of a single run. One 5-claim page moves a 10-page mean by about two points. Once the judge could run again, N=10 runs on 2026-12-10 scored between 0.904 and 0.956. After the stale-summary repair, a run scored 0.956. That is still below 0.9714, so the alert would keep firing on a system that was now working.

## Standard error of an eval score

A run's score is a sample mean. Its spread is the standard error of the mean (SE): the page-to-page standard deviation divided by the square root of the sample size. The measured page standard deviation is 0.0698. At 10 pages the SE is about 0.022, so mean minus two SE sits about 4.4 points under the mean. At 30 pages the SE is 0.0127 and that band is about 2.5 points.

The floor should come from that arithmetic, not from one observation. This is the calculation in the evidence file, written as a function. It is my restatement, not the repo's script:

```python
import math

def floor_from_runs(run_scores, page_sd, n_pages):
    mean = sum(run_scores) / len(run_scores)   # average over repeated runs
    se = page_sd / math.sqrt(n_pages)          # spread of an n_pages-page mean
    return mean - 2 * se

print(round(floor_from_runs([0.9652, 0.9630, 0.9603], 0.0698, 30), 4))  # 0.9373
```

The mean comes from the runs. The SE comes from the pages. Keep those two sources of spread separate, or the floor inherits the wrong width.

## Judge noise vs sampling noise in LLM evals

Two things vary between runs. The judge can score the same page differently on different calls. An un-seeded judge flipping between runs is the failure measured in [Noise-Robust LLM-Judge Evals: Don't Sign a Coin Flip](https://startaitools.com/posts/noise-robust-signed-llm-judge-evals/). The sample can contain different pages. You need a number for each.

A fixed sampling seed removes the sample from the comparison. Every run draws the same 30 pages, so what remains between runs is judge noise. The three N=30 runs were taken that way. Their sample standard deviation was 0.0024, about a quarter of a point on a 100-point scale. The standard error of a 30-page mean is 0.0127, about five times larger. The fixed-seed runs were taken at 30 pages, so they do not explain every swing seen at 10 pages; part of that was the defect above. What they show is that the judge is not the main source. The rest is the sample: at 10 pages one bad page moves the mean about two points, and as the page population grows, a fixed seed draws different pages from week to week.

The caveat is that three runs give two degrees of freedom. That is enough to say the judge is not the main source of variance here. It is not enough to pin the judge's noise to a precise value.

## Choosing the eval sample size and its token cost

I chose 30 pages. At that size the two-SE band narrows from about 4.4 points to about 2.5, and a run costs about $0.02 to $0.05 in judge tokens. The three measured runs cost:

- Run 1: 118,189 judge tokens, about $0.053
- Run 2: 22,197 judge tokens, about $0.024
- Run 3: 19,978 judge tokens, about $0.023

Together that is about $0.10. The first run used roughly five times the tokens of the next two, and the evidence file does not say why. The July floor came from an N=10 run that the old floor file priced at about $0.13 for 23,312 judge tokens. That is a very different rate per token from the December runs, and nothing on file says why, so I will not compare per-run costs across the two sizes.

## Setting the eval alert threshold

The floor is the mean of the three runs, 0.9628, minus two SE at 30 pages. That gives 0.9373, the value now committed (an excerpt of the floor file; the spec file name says nightly, but the job runs weekly):

```json
{"floor": 0.9373, "measured_at": "2026-12-12T04:27:08Z", "judge_model": "MiniMax-M3", "sample_size": 30, "spec": "evals/faithfulness/nightly-compile-faithfulness.eval.yaml"}
```

The wrapper script exits 1 when the weekly mean falls below the floor, and the caller pages on that exit. The config change is one line in the eval spec: `sample_size: 10` becomes `sample_size: 30`.

The new floor is lower than 0.9714. That means the alert now tolerates a worse score before it pages, and that is the trade. The floor file requires new measured runs and a written rationale for any change. Because this one moved down, the Claude Code session that did the measuring held it for my sign-off before merging.

During the measurement, the background command reported exit 1. That was expected, because all three runs scored under the old floor. The exit code was the alert firing on the exact symptom this work was meant to fix.

## Alternatives to the old floor and why they lost

**Keep 0.9714.** Every healthy N=30 run in the measurement scored below it. It would page every week, which is the problem this change solves.

**Use the lowest observed run.** Three runs on one fixed sample say nothing about week-to-week page drift. The lowest of three is one draw of pages scored three times. It is not a bound on next week's pages. The mean of those runs is also one draw. In the chosen floor, the two-SE term is what accounts for page drift, and the lowest-run option has no such term.

**Pick a round number.** A round number has no measurement behind it, so the next person has nothing to check it against.

## What the floor does not catch

The floor watches the mean, and one bad page barely moves a 30-page mean. Hypothetically, if 29 pages average 0.963 and one scores 0.64, the mean is about 0.952, still above 0.9373. It takes about three pages that bad to push the mean under the floor. The stale summary was located by per-page output. The mean alone could not say which page was wrong.

So keep per-page output next to the aggregate. The floor is for a systemic drop. Per-item output is for the defect that averages away.

## Result

The committed floor is 0.9373 at 30 pages, and the next scheduled Sunday run uses it. The alert now fires on a mean drop larger than the two-SE band around the measured mean. The judge's own spread is small against the page spread. The alert does not catch a single bad page, and the judge-noise estimate rests on three runs. The derivation, the three run logs and the lowest-scoring pages are in the [evidence file for the re-derived floor](https://github.com/jeremylongshore/bobs-big-brain-compiler/blob/main/evals/faithfulness/evidence/2026-12-12-sample-30-floor-rederivation.md).

## Frequently asked questions

### What is the standard error of an LLM eval score?

A run's score is a sample mean, and its spread is the standard error: the page-to-page standard deviation divided by the square root of the sample size. With the measured page standard deviation of 0.0698, the SE is about 0.022 at 10 pages and 0.0127 at 30 pages.

### What is the difference between judge noise and sampling noise?

Judge noise is the grader scoring the same item differently on reruns. Sampling noise is the score moving because different items were drawn. A fixed sampling seed removes the sample from the comparison, so what remains between runs is judge noise. In this eval the judge's run-to-run standard deviation was 0.0024, against a standard error of 0.0127 for a 30-page mean, but that rests on three runs, which is not enough to pin the judge's noise to a precise value.

## Use this

- Before you commit an eval floor, run the same fixed-seed sample three or more times. Compare the spread across those runs (judge noise) with the standard error of the sample mean (the SE used for the floor below).
- Set the alert threshold at mean minus two times page standard deviation divided by the square root of your sample size. Use a page standard deviation you measured, not a guess, and check that two SE is smaller than the drop you need to catch.
- Keep per-item scores beside the aggregate in every eval output. The mean will not show one bad page.

## Related Posts

- [Noise-Robust LLM-Judge Evals: Don't Sign a Coin Flip](https://startaitools.com/posts/noise-robust-signed-llm-judge-evals/): An unseeded judge is a coin flip even at temperature 0, so sign a fold over N recorded votes.
- [CLAUDE.md Ablation: Measure LLM Judge Noise Before Pruning](https://startaitools.com/posts/prune-agent-instructions-judge-noise-margin/): An A/B test can justify deleting instruction text only when re-grade noise is below the winning margin.
- [Release Gate Benchmark: Perfect Scores Hid a False Block](https://startaitools.com/posts/perfect-eval-score-measured-the-cases/): A perfect score on a release-gate benchmark hid a false block, because it measures the cases someone wrote.

<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "FAQPage",
  "mainEntity": [
    {
      "@type": "Question",
      "name": "What is the standard error of an LLM eval score?",
      "acceptedAnswer": {
        "@type": "Answer",
        "text": "A run's score is a sample mean, and its spread is the standard error: the page-to-page standard deviation divided by the square root of the sample size. With the measured page standard deviation of 0.0698, the SE is about 0.022 at 10 pages and 0.0127 at 30 pages."
      }
    },
    {
      "@type": "Question",
      "name": "What is the difference between judge noise and sampling noise?",
      "acceptedAnswer": {
        "@type": "Answer",
        "text": "Judge noise is the grader scoring the same item differently on reruns. Sampling noise is the score moving because different items were drawn. A fixed sampling seed removes the sample from the comparison, so what remains between runs is judge noise. In this eval the judge's run-to-run standard deviation was 0.0024, against a standard error of 0.0127 for a 30-page mean, but that rests on three runs, which is not enough to pin the judge's noise to a precise value."
      }
    }
  ]
}
</script>
