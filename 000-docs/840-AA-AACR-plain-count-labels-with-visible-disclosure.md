<!-- doc-class: record -->

# Plain Count Labels With a Visible Disclosure — After-Action Review

- **Date:** 2026-12-11
- **Authority:** owner decision, 2026-12-11; amends how Blueprint 727 §2 ("every published
  count appears with its cohort name and the command that produces it") is met on the site
- **Follows:** [769-AA-AACR-epic-1-count-cohort-closure.md](769-AA-AACR-epic-1-count-cohort-closure.md)
- **Status:** merged with the pull request that introduces this record

## Decision

Visible count labels on tonsofskills.com read as plain words ("2,411 skills", "Plugins",
"12 skills") instead of the internal cohort names ("marketplace-visible skills",
"Cowork-package-local plugins", "entity-local skills"). The owner chose this on 2026-12-11
after reviewing the site, on one condition: each count keeps its cohort tag, and a visible
"What does this count?" disclosure that names the cohort sits beside it.

The cohort name and its command are still published with every count. They moved from the
label into the disclosure (`marketplace/src/components/CountProvenance.astro`), which shows
the name, a one-line description and the reproducing command. The Blueprint 727 rule is met;
only its placement changed.

## What the gate now enforces

`scripts/check-published-count-cohorts.mjs` keeps every earlier check and accepts a plain
label only under these conditions:

| Count kind                      | A plain label passes when                                                                                                                                                                 | Finding when it does not                                      |
| ------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------- |
| Corpus total (enforced surface) | the surface's provenance is the visible `<CountProvenance cohort="…" />`, and every occurrence of the count either sits within 12 lines of it or names the cohort in its own visible text | `COHORT_LABEL_MISMATCH`, `COHORT_DISCLOSURE_NOT_BESIDE_COUNT` |
| Local count (page)              | the classification is registered under `classifications` and the page renders `<CountProvenance classification="…" />` outside any conditional expression                                 | `LOCAL_LABEL_MISMATCH`, `LOCAL_LABEL_UNDISCLOSED`             |
| Local count (component)         | the claim lists `disclosedBy` pages that each render the disclosure, and no other page renders the component                                                                              | `LOCAL_DISCLOSURE_MISSING`, `LOCAL_DISCLOSURE_NOT_COVERED`    |

A label that names its cohort still passes as before. The share image
(`scripts/generate-og-image.mjs`) keeps "marketplace-visible skills", because an image
cannot carry a disclosure. `PluginCard`'s count is not rendered on any page (no caller
passes `skillCount`), so its label is unchanged.

## Verification

- Published-count suite: 41 tests pass, including new tests for every finding above. Each new
  rule was broken deliberately (window widened, coverage check removed, registration check
  removed, disclosure check removed) and a test failed each time.
- Live registry: `ALLOW`, 7 enforced surfaces, 33 deferred claims.
- Seven local classifications are registered with a plain description each.

## Not changed

Count values, cohort definitions and the corpus resolver are unchanged. A count with no
disclosure beside it still has to name its cohort.
