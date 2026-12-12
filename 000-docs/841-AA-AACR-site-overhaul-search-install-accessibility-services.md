<!-- doc-class: record -->

# Site Overhaul: Search, Install, Accessibility and the Services Handoff — After-Action Review

- **Date:** 2026-12-11
- **Authority:** owner brief of 2026-12-11 (sixteen findings, TOS-01 to TOS-16) and the approved
  implementation plan of the same date
- **Tracking:** GitHub issue 1975
- **Status:** written with the last marketplace pull request of the programme; items still open
  are listed under "Not done", and what a second pull request closed on 2026-12-12 is under
  "Follow-up"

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

## Follow-up, 2026-12-12

A second pull request took four items off the list above and fixed two things found on the way.
The list above is left as written on 2026-12-11.

- **Search index size: target met for browsers that accept brotli.** The index is now stored by
  column instead of as a list of objects, and the build writes two compressed copies beside it.
  Nothing was removed from it. Measured on the build: 217.7 KB under brotli (target 250 KB) and
  301.2 KB under gzip, against 338 KB transferred by the live site before the change. The smaller
  number is what a visitor downloads only when the web server is set to send the pre-compressed
  copies (`precompressed br gzip` on the site's file server, a host setting). Without that
  setting the server compresses the file itself and the transfer is larger. The budgets are now
  250 KB on the brotli copy and 330 KB on the gzip copy, and the check fails if either copy does
  not decompress to the file it sits beside.
- **Homepage example added.** Below the install command: one real plugin, the command that
  installs it, the command it adds, and one sentence on what that does. It shows no output,
  because output would be invented.
- **Share image uses the site's own font.** The generator embeds the font file and refuses every
  network request while it renders. The committed image was also out of date (3,068 skills; the
  catalog has 2,721) and was regenerated.
- **Lighthouse lab numbers recorded** (table below).
- **Found on the way: skipped heading levels.** Lighthouse marked every page down for a heading
  that skipped a level (footer column titles on every page; result cards on Explore and Skills;
  cards on Learn; steps on Cowork). The accessibility test selects rules by WCAG tag and this
  rule carries none, so it had passed. The headings are fixed and the rule is now in the test
  with the same zero allowance.
- **Found on the way: the header installer's check failed on the server.** It checked a copy of
  the server configuration from a temporary directory, where another site's relative
  `import` could not be found. The check now resolves relative imports against the real
  configuration directory. Run in check mode against the live configuration on 2026-12-12: valid.

### Lighthouse, live site, 2026-12-12

Lighthouse 12.8.2 run from the development machine against https://tonsofskills.com, three runs
per page per form, median shown. These are lab numbers from one machine, taken while it was also
running builds and tests, which inflates blocking time. They were taken before this follow-up
deployed, so the accessibility column still includes the heading finding above. None is a field
measurement.

| Page                                  | Form    | Performance | Accessibility | Best practices | SEO | Largest paint | Blocking time | Layout shift |
| ------------------------------------- | ------- | ----------- | ------------- | -------------- | --- | ------------- | ------------- | ------------ |
| `/`                                   | mobile  | 99          | 98            | 100            | 100 | 1.8 s         | 74 ms         | 0.000        |
| `/explore/`                           | mobile  | 96          | 99            | 100            | 100 | 1.9 s         | 196 ms        | 0.000        |
| `/skills/`                            | mobile  | 94          | 99            | 100            | 100 | 2.1 s         | 236 ms        | 0.000        |
| `/plugins/git-commit-smart/`          | mobile  | 97          | 98            | 100            | 100 | 2.2 s         | 130 ms        | 0.000        |
| `/docs/getting-started/installation/` | mobile  | 88          | 98            | 100            | 100 | 2.2 s         | 419 ms        | 0.000        |
| `/`                                   | desktop | 100         | 98            | 100            | 100 | 0.6 s         | 0 ms          | 0.000        |
| `/explore/`                           | desktop | 99          | 99            | 100            | 100 | 0.6 s         | 1 ms          | 0.000        |
| `/skills/`                            | desktop | 100         | 99            | 100            | 100 | 0.6 s         | 0 ms          | 0.000        |
| `/plugins/git-commit-smart/`          | desktop | 99          | 98            | 100            | 100 | 0.8 s         | 12 ms         | 0.000        |
| `/docs/getting-started/installation/` | desktop | 100         | 98            | 100            | 100 | 0.6 s         | 13 ms         | 0.000        |

Still not done after this follow-up: the per-surface visual redesign pass, the owner review round
with the development-only review panel, and a screen-reader session with assistive technology.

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
