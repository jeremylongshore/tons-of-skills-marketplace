<!-- doc-class: record -->

# Site Overhaul: Search, Install, Accessibility and the Services Handoff — After-Action Review

- **Date:** 2026-12-11
- **Authority:** owner brief of 2026-12-11 (sixteen findings, TOS-01 to TOS-16) and the approved
  implementation plan of the same date
- **Tracking:** GitHub issue 1975
- **Status:** written with the last marketplace pull request of the programme; items still open
  are listed under "Not done"

## What this was

A review of tonsofskills.com found sixteen problems across search, install instructions, content
accuracy, routes, design consistency, accessibility, tests and the path from the site to Intent
Solutions services. The work shipped as eight pull requests in this repository and one each in
the forms service and the company site.

## Disposition of each finding

| Finding | Subject                         | Disposition | Where                       | What changed                                                                                                                                                                      |
| ------- | ------------------------------- | ----------- | --------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| TOS-01  | Filter lists and overflow       | Fixed       | 1976                        | Tool lists split correctly; filters contained at every width.                                                                                                                     |
| TOS-02  | Search states                   | Fixed       | 1976                        | Labelled search box; filters and paging in the URL; back and forward restore them; result count announced.                                                                        |
| TOS-03  | Install instructions            | Fixed       | 1977, 1980                  | One install component on every page; the command-line tool prints the same guidance and no longer names flags that do not exist.                                                  |
| TOS-04  | Counts and stale totals         | Fixed       | 1978                        | Bookkeeping text removed from visitor pages; totals generated.                                                                                                                    |
| TOS-05  | Playbooks                       | Fixed       | 1978                        | Reading time computed from the text; index built from the collection (14, not 11); the stub playbook republished as a short introduction.                                         |
| TOS-06  | Routes and search-engine files  | Fixed       | 1979                        | Sitemap generated from the built routes (3,287 URLs); a non-existent route removed; canonical and share URLs agree.                                                               |
| TOS-07  | Search payload                  | Partly      | 1976                        | Explore index 513 KB to 314 KB gzipped; the Skills page no longer downloads the full catalog. The 250 KB target is not met.                                                       |
| TOS-08  | Design authority                | Fixed       | 1981, 1982                  | `marketplace/DESIGN.md` is one consistent document; fonts are served by the site; one accent colour.                                                                              |
| TOS-09  | Trust information               | Fixed       | 1977                        | Plugin and skill pages show plain facts (version, licence, origin, tools requested, source). No grade or badge.                                                                   |
| TOS-10  | Services relevance              | Fixed       | this pull request           | The block after a plugin or skill names the one service closest to its category.                                                                                                  |
| TOS-11  | Lead context                    | Fixed       | forms service, company site | The contact form shows what the visitor was looking at, lets them remove it, and sends it with the request.                                                                       |
| TOS-12  | Services events                 | Fixed       | this pull request           | `services_click` records the matched service and page kind; `result_opened` is new.                                                                                               |
| TOS-13  | Tests that could not fail       | Fixed       | 1979, 1982                  | Canonical, robots and sitemap tests fail on a missing value; the accessibility test has no allowance.                                                                             |
| TOS-14  | Navigation and learn pages      | Fixed       | 1978                        | Vendor learn pages linked; navigation reconciled; no URL removed.                                                                                                                 |
| TOS-15  | Templates and responsive layout | Partly      | 1982                        | Every page family passes the accessibility scan in both themes and holds its controls inside the viewport from 320 to 1920 px. No per-surface redesign pass was done (see below). |
| TOS-16  | Close-out                       | This record | this pull request           |                                                                                                                                                                                   |

## Measurements

All are from the production build on the development machine on 2026-12-11. None is a field
measurement.

| What                                                       | Before             | After                         |
| ---------------------------------------------------------- | ------------------ | ----------------------------- |
| Explore search index, gzipped                              | 513 KB             | 314 KB                        |
| Accessibility failures, 35 routes in two themes            | 211 nodes          | 0                             |
| Pages allowed one failure each by the test                 | 8 pages, one theme | none; 35 routes, both themes  |
| Widest page on a 320 px screen (research, playbook detail) | 573 px, 687 px     | 320 px                        |
| First-load weight of seven landing pages, gzipped          | not measured       | 101 to 122 KB (budget 150 KB) |
| Font requests to another company's servers                 | two hosts          | none                          |

## How to tell whether it worked

These events exist on the site after this programme. None records what a visitor typed.

| Event            | Sent when                                    | Fields                                                                          |
| ---------------- | -------------------------------------------- | ------------------------------------------------------------------------------- |
| `result_opened`  | a result card is opened on Explore or Skills | `item_type`, `category`, `position`, `searched`, `page_type`                    |
| `install_copied` | an install command is copied                 | `plugin_name`, `source`, `step`                                                 |
| `services_click` | any link to Intent Solutions is followed     | `placement`, `page_type`, and `service`, `artifact_type` when the page had them |

Read them as a sequence: result opened, install copied, services link followed. On the company
site, an inquiry that began here carries the source site, the plugin or skill, and the service,
visible to the person who receives it. There is no baseline for conversion and none is claimed;
the first month of these events is the baseline.

## Not done

- The search index is 314 KB gzipped against a 250 KB target. A budget of 340 KB stops it
  growing.
- No per-surface visual redesign pass was made. The design skills named in the brief were not
  installed because the revisions it pinned could not be found; template work was driven by
  measured contrast, overflow and keyboard failures instead.
- The homepage workflow example was not added.
- Lighthouse medians were not recorded.
- The owner review round with the development-only review panel was not held. The panel is
  wired and proven absent from the production build.
- The share-image generator still requests fonts from another company's servers. It is run by
  hand and is not part of the site.
- Screen-reader review was automated scanning plus keyboard checks, not a session with assistive
  technology.

## Decisions worth keeping

- Typography is IBM Plex Sans for language and JetBrains Mono for commands and metadata, both
  served by the site. The earlier "monospace for everything" rule is retired.
- Trust information is shown as facts. The site awards itself no badge.
- Install commands keep the long-standing public install name; the repository's current name is
  shown as the source.
- Services copy speaks to anyone who wants AI doing real work, not only to teams (owner,
  2026-12-11).
- The services link carries four short fixed values (`src`, `art`, `slug`, `svc`). It never
  carries a page URL, a search term or free text, and the receiving form cleans them again.

## Verification

Each pull request lists its own evidence. For this one: `node --test
marketplace/scripts/services-match.test.mjs` (7 pass) and `marketplace/tests/services-handoff.spec.ts`
(14 pass, desktop and mobile).
