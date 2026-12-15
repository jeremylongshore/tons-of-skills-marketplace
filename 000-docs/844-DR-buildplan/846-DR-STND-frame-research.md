<!-- doc-class: canonical -->

# 846-DR-STND — Step 1, Frame: Research

**Status:** Active — step 1 of the skill build method ([845](845-DR-GUID-skill-build-method.md))
**Date:** 2026-12-15
**Template:** [`templates/operator-pack/research.md`](../../templates/operator-pack/research.md)
**Model:** `plugins/saas-packs/snowflake-pack/000-docs/`, record `002-RL-RSRC-operator-pain-research.md`
(the Granola research record becomes the second model when the Granola build lands)

## Purpose

Find the decisions a real operator of this product has to make, and the evidence those decisions
need, before any skill is proposed. Research decides how many skills a pack has; a slot count never
does.

## Rules

1. **Primary sources first.** Product claims that drive a design decision cite the vendor's own
   documentation, API reference, changelog, pricing page or help centre. Community, press and
   forum sources may be used to find pain; they never establish how the product behaves.
2. **Dated.** The record states the retrieval date of every source, or one date for all of them.
3. **Official versus unofficial access.** List every access path (REST API, official MCP server,
   CLI, SDK, export, webhook, UI-only) and mark each as official, community or undocumented. A skill
   may depend only on an official path unless the PRD records why not.
4. **Plans and permissions.** Record which plan, role, key type or scope each access path needs. This
   becomes the probe in step 4.
5. **Pain clusters.** Group what operators struggle with into clusters, each with its sources. A
   cluster with no source is a guess and is marked as one.
6. **Open questions only a live account answers.** List them explicitly (for example: exact tool
   names, rate-limit headers, whether a field is returned). Step 3 chooses a seed that can answer
   them; step 5 records the answers.
7. **No sentiment from searches that returned nothing.** If a community search found no usable
   primary threads, say so instead of paraphrasing general impressions.
8. **No customer data.** Research never quotes a customer's account, workspace or records.

## Required sections

Method · access paths · API or product surface · data model · plans, admin and compliance · pain
clusters · competitive context (scoping only) · open questions that need a live account. The
template carries these headings.

## Where it is filed

As the next numbered `RL-RSRC` record in the pack's own `000-docs/`, listed in that folder's
`000-INDEX.md`. Nested pack `000-docs/` folders are gitignored by the root policy: add the record
with `git add -f`.

## Exit criteria

- Every design-driving claim cites a primary source with a date.
- Every access path is classified and its permission needs are written down.
- Pain clusters are listed with sources.
- The open-questions list exists, even if it is short.
