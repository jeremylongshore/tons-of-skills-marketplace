---
title: "Novelty Check with AI Search Agents: Disprove It First"
description: "Novelty check with AI search agents: agents tried to disprove five claims. All came back partly done, so we claim only the combination."
date: "2026-11-29"
tags: ["ai-agents", "research", "prior-art", "verification", "claude-code"]
featured: false
canonical: "https://startaitools.com/posts/brief-search-agents-to-disprove-novelty/"
---
If you use AI agents to check whether your idea is new before you publish it, the check is biased toward yes. Hand a search agent a hypothesis and it tends to hand it back confirmed. If the agent reads web pages through a fetch tool that answers with a model's summary instead of the page, as ours did, the quotes it brings back can drift from the source. A novelty check run the obvious way overstates what is new and can misquote the work it cites.

By the end you will have a search method that tries to falsify your claim, a rule for which sources to reopen yourself, and a way to scope what you publish to what survives.

## The setup

A research article we are writing had five claims we hoped to state first, things we believed no one had published. None had been searched for. Before stating any of them as new, the main Claude Code session (the lead, running Claude Sonnet 5.5) dispatched five helper agents in parallel, one per claim. Each could search and read but not edit files.

Each agent was told to find prior work and to try to show its claim was not new. It was not asked to confirm it. Each ran 24 to 41 queries across web search, arXiv, Semantic Scholar, Hacker News, dev.to, GitHub, and vendor and practitioner sites.

Then the lead session opened the closest sources for every claim itself and rechecked quotes and numbers. The agents' fetch tool answers through a summarizing model, so no quote or number from those closest sources was taken on trust.

## What came back

None of the five was already done. None was wholly open. Each was partly done: the pieces were published, and the combination was not found.

- **Break-even in expert-hours.** Practitioner writing already treats review time as the benefit of tuning. The tuning decision stated as expert-hours saved a month was not found.
- **Correction type.** "Retrieval for facts, tuning for behavior" is standard guidance, and a clinical study built an edit taxonomy. The measured table by correction type and route was not found.
- **Same-base comparison.** A four-route study on real clinician messages (January 2026) and a blinded-expert comparison (July 2026) exist. A five-route comparison in a business workflow, with a held-back, time-ordered test set and blind grading, was not found.
- **Update round.** UpgradeBench benchmarks the upgrade decision across four releases, and one paper measures deletion at the adapter level. A single protocol with a base-model swap and a deletion comparison was not found.
- **Protocol before results.** Pre-registration of LLM experiments is already proposed and templated. A fine-tuning-versus-retrieval pilot, in an appendix to a May 2026 preprint on three note vaults, declared its kill criterion in advance: the retrieval side won 59%, 40% and 56%, and none cleared the 60% bar the authors set beforehand. A public three-way protocol published before any arm runs was not found.

## What the reopening caught

Reopening sources caught two errors. One was an agent's: the title it gave for a BioPortal paper did not match the page, so the lead session read the real title before putting it in the reference key.

The other was the lead's own. Its first description of UpgradeBench covered only a half-life measurement. The abstract also covers the upgrade decision, so our swap drill is partly prior art.

The closest work is also recent, 1 to 10 months old. The field is moving, so the search has to be re-run just before publishing.

Fifteen sources joined the reference key. The agents' full reports, query logs included, were extracted by script, so none of it was retyped.

## What the search did not cover

OSF and AsPredicted could not be searched. Legal, finance and customer-support settings returned only vendor material. Sources the agents opened but the lead session did not reopen are recorded, not cited. The new sources have had no separate fact-check. The record has no timing or cost figures for the run, so none are given here.

## What we claim now

The public claim is the combination, stated as a search result: in the search described here, each of the five pieces had published precedent, and the combination was not found.

Nothing broader. We do not claim the topic is unexplored, and we do not claim the search was exhaustive, because the gaps above are real.

## Also shipped

- The Intent Solutions homepage now introduces the whole demos site instead of featuring one demo, with no demo count in the copy because the catalog changes.

## Use this

- Brief each search agent to falsify your claim, and keep its query log so someone else can rerun the search.
- For each claim, reopen the two or three closest sources yourself, and check each quote and number against the page, not against a summary.
- Before you publish, re-run the search and state in the article what you did not search.

## Related Posts

- [Working is not proven](https://startaitools.com/posts/working-is-not-proven/): Every claim needs a shipped source and an executable proof.
- [Adversarial review before team rollout](https://startaitools.com/posts/adversarial-review-before-team-rollout/): An adversarial review run before a team rollout.
- [Governed second brain, local-first MCP](https://startaitools.com/posts/governed-second-brain-local-first-mcp/): A second brain you can audit beats one you must trust.
