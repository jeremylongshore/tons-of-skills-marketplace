# DESIGN.md — Tons of Skills

> The design authority for tonsofskills.com. When this document and a component disagree, the component is wrong. Sections 1 to 9 describe the system as it is now; the changelog at the end records how it got here and is history, not instruction.

**Family:** Data-Dense Pro. A serious catalogue for people who work in a terminal: dense, square, one accent, no decoration.

**Rewritten 2026-12-11** as one consistent authority. Earlier text named a yellow accent and an all-monospace type system in some sections and an orange accent in others; those contradictions are gone.

---

## 1. Theme

A working catalogue, not a landing page. The visitor arrives with a task, and the page's job is to get them to the right skill or plugin and show them exactly how to install it.

- Near-black canvas in the dark theme; high-contrast off-white in the light theme. Both are first class. The site follows the visitor's saved or system preference.
- One accent: signal orange. It marks the single most important action on a page and nothing else.
- Square corners everywhere.
- Hairline rules separate things. Shadows do not, with one rationed exception (§ 6).
- Two typefaces with separate jobs: a sans for language, a mono for anything a person copies or compares (§ 3).
- Facts, not badges. Pages state source, licence, version, tools requested and what validation checked. The site shows no grade, score or self-awarded quality mark.

Sites this one should sit comfortably beside: Linear, Vercel, Stripe's documentation, the GitHub repository page. Sites it should never resemble: a rounded-card starter template, a gradient-and-glass AI landing page.

## 2. Palette

Colours are OKLCH and live in `src/styles/tokens.css`. Components reference tokens, never raw values (the repository's `scripts/lint-design-tokens.mjs` enforces it). Hex values below are the sRGB equivalents, for reading only.

### Surfaces and text

| Token | Dark | Light | Use |
|---|---|---|---|
| `--bg` | `#0a0a0c` | `#fafaf9` | Page canvas. |
| `--panel` | `#181818` | `#ffffff` | Cards, raised surfaces. |
| `--panel-2` | `#1f1f23` | `#f5f5f4` | Hover and active state on panels; code blocks. |
| `--rule` | `#2a2a2e` | `#e5e5e3` | 1 px hairlines between pieces of content. Decorative. |
| `--rule-bright` | `#3a3a3f` | `#d4d4d2` | Hairline hover state. Decorative. |
| `--rule-control` | `#71717a` | `#71717a` | The boundary of an input, select, checkbox or unfilled button. |
| `--ink` | `#f4f4f5` | `#0a0a0c` | Primary text. |
| `--ink-2` | `#a1a1aa` | `#52525b` | Secondary text. |
| `--ink-3` | `#71717a` | `#71717a` | Separators, disabled states. Not running text. |

### Accent and states

| Token | Dark | Light | Use |
|---|---|---|---|
| `--signal` | `#ff9257` | `#ff9257` | The accent as a fill. Text on it is near-black. |
| `--signal-deep` | `#b44c00` | `#b44c00` | The accent where it must read against a light surface. |
| `--primary` | `--signal` | `--signal-deep` | What components reference for "the accent" in either theme. |
| `--focus-ring` | `--signal` | `--signal-deep` | Keyboard focus outline, 2 px, offset 2 px. |
| `--ink-link` | `#7dd3fc` | `#0369a1` | Inline links in prose. |
| `--alert` | `#ff3d6e` | `#b9133d` | Errors and destructive actions only. |
| `--positive` | `#6dffa1` | `#15803d` | Success states only. |

Older alias names (`--surface`, `--text`, `--border`, `--brand-*`) still resolve to these tokens so existing components keep working. New code uses the names above.

### Contrast, measured 2026-12-11

Computed from the token values with the WCAG 2 relative-luminance formula. The lowest ratio across `--bg`, `--panel` and `--panel-2` is the one shown.

| Pair | Dark | Light | Verdict |
|---|---|---|---|
| `--ink` on any surface | 14.94 | 18.13 | AAA. |
| `--ink-2` on any surface | 6.41 | 7.09 | AA at every size. Use for secondary running text. |
| `--ink-3` on any surface | 3.40 | 4.43 | Fails AA for normal text. Separators, disabled states and control boundaries only. |
| `--primary` as text | 7.43 | 4.83 | Passes in both themes on every surface. Light: 5.04 on `--bg`, 5.27 on `--panel`, 4.83 on `--panel-2`. |
| near-black on a `--signal` fill | 8.95 | 8.95 | AAA. The primary button. |
| `--ink-link` on any surface | 9.85 | 5.44 | AA. The light value was `#0284c7` (3.75) until this date. |
| `--focus-ring` against any surface | 7.43 | 4.83 | Above the 3:1 floor for a focus indicator. Raw `--signal` on the light canvas is 2.2 and is not used for the ring. |
| `--rule-control` against any surface | 3.40 | 4.43 | Above the 3:1 floor for a control boundary. |
| `--alert` / `--positive` as text | 4.81 / 12.88 | 5.98 / 4.60 | Lowest value across surfaces. The light theme has its own darker pair; the dark-theme pair is 3.4 and 1.2 on white. |
| `--rule`, `--rule-bright` | 1.15 to 1.75 | 1.16 to 1.48 | Decorative only. Never the sole boundary of a control. |

## 3. Typography

Two faces. Each has one job.

| Face | Job | Where |
|---|---|---|
| **IBM Plex Sans** | Language: anything read as a sentence or a label. | Headings, body copy, navigation, buttons, descriptions, form labels, prose. |
| **JetBrains Mono** | Things copied or compared character by character. | Commands, code, slugs and identifiers, keyboard keys, and metadata set as a table or readout. |

Why two: the site's users read long documentation and playbooks, where a proportional face is faster to read, and copy exact commands, where a monospace face prevents mistakes. Set entirely in mono, long posts were hard to read; that was the open risk the previous version of this section recorded, and reading the rendered pages settled it. Plex was drawn as the companion to a monospace and keeps the engineered character.

### Tokens

```css
--font-sans:    'IBM Plex Sans', 'IBM Plex Sans Fallback', system-ui, …, sans-serif;
--font-display: var(--font-sans);
--font-body:    var(--font-sans);
--font-mono:    'JetBrains Mono', 'JetBrains Mono Fallback', ui-monospace, …, monospace;
```

Components use `var(--font-display)`, `var(--font-body)` or `var(--font-mono)`. No component names a font family.

### Loading

Both families are served from this site (`public/fonts/`, Latin subsets of the variable fonts, SIL Open Font License 1.1, provenance and hashes in `public/fonts/README.md`). The site makes no request to a font host, and the Content-Security-Policy allows none. The two upright files are preloaded; the italic loads when a page uses it. `font-display: swap` with metric-matched fallback faces keeps the swap from moving the layout.

### Weights

| Use | Face | Weight |
|---|---|---|
| Page and section headings | Plex Sans | 600 or 700 |
| Body, descriptions | Plex Sans | 400 |
| Emphasis, navigation, buttons, labels | Plex Sans | 500 or 600 |
| Code, commands, metadata | JetBrains Mono | 400 or 500 |
| Small uppercase section labels | Plex Sans | 600, letter-spacing 0.08 em |

Nothing below 400. Plex Sans stops at 700; a declared 800 renders as 700.

### Scale

| Token | Range | Use |
|---|---|---|
| `--text-xs` | 12 to 12.8 px | Labels, tags. |
| `--text-sm` | 12.8 to 14 px | Card meta. |
| `--text-base` | 15.2 to 16.8 px | Body. |
| `--text-lg` | 18.4 to 21.6 px | Card titles. |
| `--text-xl` | 24 to 32 px | Section headings. |
| `--text-2xl` | 32 to 48 px | Page headings. |
| `--text-3xl` | 40 to 64 px | Homepage heading. |
| `--text-4xl` | 48 to 80 px | Reserved. |

Line height: 1.55 for body, 1.1 for headings, 1.45 for code. Long-form prose keeps lines to about 70 characters. Figures are tabular (`font-variant-numeric: tabular-nums` on `body`).

## 4. Components

### Buttons

| Tier | Background | Border | Text | When |
|---|---|---|---|---|
| **Primary** | `--primary` | none | `--bg` | One per page: the action the page exists for. |
| **Secondary** | transparent | 1 px `--rule-control` | `--ink` | Every other action. |
| **Ghost** | transparent | none | `--ink-2`, `--ink` on hover | Tertiary actions in context. |
| **Link** | n/a | n/a | `--ink-link`, underlined | Inline links in prose. |

No shadow, no gradient. Links to Intent Solutions services are outlined (secondary), never filled: the catalogue's own action stays the primary one.

### Cards

| Tier | Padding | Border | Use |
|---|---|---|---|
| **Compact** | 16 px | 1 px `--rule` on hover | Search results, dense grids. |
| **Standard** | 24 px | 1 px `--rule` | Plugin and skill cards. |
| **Featured** | 32 px | 1 px `--rule`, `--signal-edge` on hover | Curated picks. |

Cards are solid `--panel`. Hover is a border change, at most `translateY(-1px)`. Cards never carry a shadow.

### Install block

One component, `InstallSteps.astro`, with command text from `src/lib/install.js`. Numbered steps: add the marketplace once, install this artifact, check it, remove it. Each step says where it is typed (a Claude Code session or a terminal). Commands are mono on `--panel-2` with a copy button. No page builds an install command by hand.

### Facts strip

Plugin and skill pages state version, licence, who maintains it, what it installs, the tools its skills ask for, and a link to the source. Plain labelled values. No grade, score, tier or "verified" mark appears anywhere on the site.

### Tables

Hairline rules only, no stripes. Numeric columns right-aligned, mono.

### Inputs and selects

A visible label for every control. The boundary is 1 px `--rule-control`; focus shows the `--focus-ring` outline. Controls are at least 44 px tall on touch layouts and never wider than their container.

### Tags

Mono, `--text-xs`, 1 px `--rule` border, no fill. Selected: `--signal-tint` fill, `--signal-edge` border, `--ink` text.

## 5. Layout

| Token | Min width | Columns |
|---|---|---|
| `--breakpoint-mobile` | 0 | 1 |
| `--breakpoint-tablet` | 1024 px | 2 |
| `--breakpoint-desktop` | 1280 px | 3 |
| `--breakpoint-wide` | 1536 px | 4, Explore results only |

Spacing is a 4 px grid, `--space-1` (4 px) to `--space-12` (96 px). One container: `max-width: 1280px`, centred, `--space-5` side padding. Prose columns are narrower (about 70 characters).

Grid children that hold text use `minmax(0, 1fr)` and `min-width: 0`, so a long slug or option truncates with an ellipsis and never pushes the page sideways. No page scrolls horizontally at any width from 320 px up.

## 6. Depth and motion

Depth is a hairline first.

- Level 0: `--bg`.
- Level 1: `--panel` on `--bg`, 1 px `--rule`.
- Level 2: `--panel-2` on `--panel` (menus, code inside cards).
- Level 3: `box-shadow: var(--shadow-hard)`, which is `4px 4px 0 var(--ink)`. Blur radius 0.

**At most one hard shadow per page**, on the element that page exists to make you use. **The homepage has none** (owner, 2026-12-20: visitors read the offset shadow behind the search box as a generated-template look); its search box is a flat hairline field with an orange button. A page with no single such element has none. Blurred shadows are not used anywhere.

**Recorded media.** A product film or recording is not interface motion. It starts only when the visitor presses play (never autoplay), requests no media bytes before that press (`preload="none"`), carries captions when it has sound, and has its transcript on the page as text. A silent film carries its words on screen and a text account of what happens in it. A recording that claims to show a product working is a real recording of it, labelled with its date and with any speed-up or cut said on screen. The homepage film (2026-12-21) is the current example.

Motion: 100 ms for hover and press, 200 ms for expand and collapse, 300 ms for overlays, 0 ms under `prefers-reduced-motion: reduce` (wired in `tokens.css`). Easing is `--ease-out`. No springs, no scaling whole cards.

## 7. Do

- Use the accent once per page, on the primary action. The homepage is the exception: it fills orange on its two actions (Search and "Download skill packs") and uses it as a state colour for "Overdue" in the example result. Nothing else on it is orange.
- Show real output before describing it. A featured example states where its data comes from (test data, a recorded run with its date, or a live run with its date) and is built from that source at build time, never typed in. Beside it, in plain words: what it changes, what it needs, what was checked and what was not. An example generated from a run (the homepage gallery, `src/data/output-gallery.json`) is rerun by a test on every pull request; when the skill's output changes, the test fails until the example is regenerated or removed.
- Separate with hairlines.
- Set language in the sans and anything copied or compared in the mono.
- Keep figures tabular; right-align numeric columns.
- State facts with their source. If a count is shown, it comes from generated data and carries its cohort label.
- Give every control a visible label, a 3:1 boundary and a visible focus ring.
- Check both themes, and widths 320, 390, 768, 1024, 1366, 1440 and 1920 px.

## 8. Don't

| Reject | Why |
|---|---|
| Gradients on cards, sections or text | Generic template fingerprint. Use solid tokens. |
| Glass effects (`backdrop-filter: blur`) | Same. Solid panels with hairlines. |
| Any non-zero `border-radius` | Corners are square. The only exception is a true circle (`50%` on an avatar, status dot or step number). |
| Blurred shadows | Elevation is a hairline or the one hard shadow (§ 6). |
| A hard shadow on more than one element per page, or any on the homepage | Right device, wrong dose; on the homepage it read as a template. |
| Tracked, capital-letter section labels (`letter-spacing` plus `text-transform: uppercase`) on the homepage | Read as generated chrome. Headings are sentence case. |
| Autoplaying video, or media requested before the visitor asks | § 6, Recorded media. |
| A second accent colour | One accent. `--alert` and `--positive` are states, not accents. |
| Grades, scores, tiers, "verified" or "production-ready" marks | The site states facts and lets the reader judge. |
| A font family named in a component | Use the tokens. |
| A request to a third-party font host | Fonts are served here. |
| Mono for paragraphs; sans for commands | Each face has its job (§ 3). |
| `--ink-3` for running text; `--rule` as a control's only boundary | Both fail contrast (§ 2). |
| Icons beside every label | Use an icon only where it replaces a word. |
| `hover:scale` on whole cards | Reads cheap on desktop and breaks on touch. |
| Centre-aligned long-form copy | Prose is left-aligned. |
| Font weight below 400 | Washes out on the dark canvas. |
| Stock illustration, decorative blobs | Type and data are the illustration. |
| Raw hex, rgb or hsl in a component | OKLCH tokens only. |
| Hand-typed totals or install commands | Counts and commands come from generated data and the shared library. |

## 9. Mobile

- 0 to 768 px: one column, hero padding 2 rem.
- 768 to 1024 px: one column with wider padding.
- 1024 to 1280 px: two columns.
- 1280 px and up: three.

Every interactive element is at least 44 × 44 px on touch layouts; nothing interactive is smaller than 24 × 24 px at any width.

On Explore, filters collapse behind one "More filters" control on narrow screens. Search inputs set `inputmode="search"` and `enterkeyhint="search"`.

A card on a phone shows its title and a one-line description. Other metadata sits behind a tap. No horizontal scroll; body copy never below `--text-sm`.

Performance: `node scripts/check-performance.mjs` runs on every pull request (the required `marketplace-validation` job). It holds the whole-site budgets (`BUDGETS`) and, through `marketplace/scripts/check-page-weight.mjs`, the first-load weight of each landing page and the homepage's own rules: HTML at most 40 KB gzipped, at most 3 KB of JavaScript that only the homepage loads, and no image, video, audio or frame fetched before the visitor acts except the files on its media list (today, the film's poster). Those two files are the authority for the numbers. The gzipped HTML of `/explore/` and `/skills/` stays under 250 KB each (`--mobile`).

---

## Prompt block for agents

```
Follow marketplace/DESIGN.md. In short:
- One accent, signal orange, via var(--primary); one primary action per page.
- Solid panels separated by 1px hairlines (var(--rule)). Controls use var(--rule-control).
- IBM Plex Sans for language via var(--font-body) / var(--font-display); JetBrains Mono for commands,
  code, identifiers and tabular metadata via var(--font-mono). Never name a font family.
- border-radius is 0, except 50% on a true circle.
- No gradients, no glass, no blurred shadows. At most one var(--shadow-hard) per page; none on the homepage.
- Media plays only when pressed; preload="none"; captions when it has sound and an on-page text account.
- No grades, scores or verification badges. State facts with their source.
- Colours are OKLCH tokens from src/styles/tokens.css; never raw hex.
- Every control has a visible label, a 3:1 boundary and a var(--focus-ring) outline.
- Works in both themes and from 320px wide with no horizontal scroll.
```

---

## Changelog

Entries below are a record of past decisions. Where an entry disagrees with sections 1 to 9, the sections are current.

- **2026-12-22, evening** — Homepage limits in CI, and three more events.
  1. **The landing-page budgets now block a merge.** `check-page-weight.mjs` existed but ran only in `npm run validate:dist`, which no CI job calls. `check-performance.mjs`, already a step of the required job, now runs it. No workflow file changed.
  2. **Homepage rules** (§ 9): HTML 40 KB gzipped (measured 12.2 KB), JavaScript only the homepage loads 3 KB (0.9 KB), and a media list for anything fetched before a click. The film's poster is the one entry (80 KB cap, 70.8 KB): a browser fetches a poster on load, so it is listed, not hidden. Anything else that loads media up front fails, and so does a list entry the page no longer uses.
  3. **Events:** `demo_expand` {demo} when a visitor opens an example's "How we know this is right" or "How this was produced" (once per example per visit), and `install_copied` {source: home, step} on the homepage's two copy buttons, which sent nothing before. `task_shortcut` was already there. `tests/homepage-events.spec.ts` checks all three against a stubbed Umami.

- **2026-12-22, later** — "See what the skills produce" replaces "Picks we run".
  1. **Three real outputs on made-up data**, each from the skill's own scripts: which customer meetings never reached the CRM (`granola-crm-sync-auditor` on the Granola pack's fixtures and a made-up HubSpot export), a buyout model whose 247 formulas were recalculated outside Excel (`excel-lbo-modeler` on its example inputs), and the AI-vendor changes that will break a sample app (`mistral-model-sdk-drift-auditor` on its fixture repository). Each card shows the result table, a summary, and four facts: Changes, Needs, Checked, Not checked. "How this was produced" lists the exact commands, links the scripts and test data, and gives the SHA-256 of the output.
  2. **Generated, never typed.** `scripts/generate-output-gallery.mjs` runs the scripts in a throwaway folder, refuses a result that differs from the skill's answer key, and writes `src/data/output-gallery.json`. The required `marketplace-validation` job runs it with `--check` and fails if the file is stale; `scripts/homepage-proof.test.mjs` checks every row, fact and hash appears on the built page. The step is in `validate-plugins.yml` because the Epic 1 scorecard counts a generated data file as gated only when a workflow runs its `--check`. An example whose plugin has no page is left out.
  3. **Picked because a script can rebuild them exactly.** Langfuse was left out: its tests build their data in code, so there is no committed run to show. A skill whose answer comes from the model, not a script, needs a recorded run with its date instead.

- **2026-12-22** — The header has one button, outlined.
  1. **"Get help setting up"** replaces the "Get help" link and the filled orange "Get Started" button. It links to the services page with the same `nav_teams` placement, so `services_click` counts carry on. It is outlined (`--ink` text and border; filled with `--ink` on hover) because § 4 allows one filled action per page and says services links are never filled; the filled header button broke both rules on every page.
  2. **"Getting started"** moved to the footer's Resources column, so `/getting-started/` keeps an internal link.
  3. **The homepage services band** is titled "Want this running in your business?" (`TeamsFit` takes an optional `title`; other pages keep "Want AI doing real work for you?").

- **2026-12-21, later** — The film is back, remade from real runs.
  1. **One skill, three agents.** `granola-commitment-ledger` installed with the same skills.sh command into Claude Code (`-a claude-code`), Codex (`-a codex`) and Grok (`-a universal`; Grok also needs `--trust` to load folder skills), each asked "As of 17 December, which promises from my meetings are overdue?" on the made-up Larkspur notes. Each run ends with `sha256sum out/*.csv` and all three print the same hash. Terminal recordings (VHS) composed in HyperFrames; waits cut or sped up and labelled so; no voice and no music, the words are on screen.
  2. **Player as before**: round play button over the poster, `preload="none"`, chapters, Umami video events (video id `one-skill-any-agent`). "What happens in the video" replaces the transcript because there is no speech. Files: `public/media/one-skill-any-agent.mp4` (about 0.8 MB, 1280×720) and `-poster.jpg`. § 6 now says how a silent film and a product recording meet the rule.

- **2026-12-21** — The homepage speaks to every agent, not only Claude; the film is off.
  1. **Agent skills, not Claude skills** (owner). The skills are SKILL.md files in the open Agent Skills format and install into Codex, Cursor, Gemini CLI, GitHub Copilot, Claude Code and other agents through skills.sh. Headline "Skills that make your AI agent do real work, and show it."; the subhead names those agents; title and description say "AI agents".
  2. **Three ways to start**, any agent first: `npx skills add jeremylongshore/tons-of-skills-marketplace --skill granola-commitment-ledger` (skills.sh reads the root `skills/.curated` mirror; a test checks the named skill is in it), then Claude Code plugins (which add commands, agents and hooks), then the Claude app download. Small print says skills are built and tested in Claude Code first.
  3. **The 48-second film is removed** with its files, source and Playwright spec (owner rejected it; its narration was Claude-only). The § 6 recorded-media rule stays for its replacement. The Umami video events go with it; `task_shortcut` stays.

- **2026-12-20** — The homepage speaks to business owners first and shows a real result.
  1. **Plain language.** Headline "AI that does real work in your business, and shows its work."; the search box has a visible label ("What do you want help with?") and four task shortcuts in plain words, each dropped from the build if its search finds nothing. The version line and the six topic chips left the page.
  2. **A real result on the first screen.** The meeting follow-up list from the Granola pack's commitment-ledger skill, built at build time from the pack's answer key (`plugins/saas-packs/granola-pack/fixtures/ground-truth.json`), which the skill's tests require it to reproduce. Rows follow a rule (every overdue promise, the open one due soonest, the latest kept one), counts come from the same file, the as-of date is the test data's date, and a "How we know this is right" note says the companies are made up. If the file or the plugin page is missing, the panel is omitted.
  3. **No offset shadow on the homepage** (§ 6). The owner called the shadow behind the search box an AI-template look. Section labels are sentence-case headings, not tracked capitals.
  4. **A 48-second explainer film**, made from HTML with HyperFrames (Apache-2.0, rendered offline; nothing from it ships in the site bundle), narrated with an on-device voice model and captioned. A large round play button over the poster starts it; nothing downloads before the press. Chapters jump within it; the transcript is on the page. Files: `public/media/homepage-tour.mp4` (about 0.9 MB), `-poster.jpg`, `.en.vtt`. A new § 6 rule covers recorded media.
  5. **Two ways to start**, side by side: the Claude app (download a pack, no terminal; the orange action) and Claude Code (the shared install block plus one plugin command).
  6. **Umami events** through `window.trackEvent`: `video_play` (source: poster, controls or chapter), `video_progress` (25, 50, 75, once each), `video_complete`, `video_chapter`, `video_transcript_open`, `task_shortcut`. No personal data.
  7. **Accent on the homepage** (§ 7): Search, play and "Download skill packs" are filled with `--primary`; "Overdue" uses the accent as a state. Primary buttons use `--primary` on `--bg`, the measured pair, in both themes.

- **2026-12-11** — One authority, two typefaces, fonts served here.
  1. **Typography.** IBM Plex Sans carries language; JetBrains Mono carries commands, code and metadata. This uses the exception the 2026-08-02 entry pre-authorised (restore a sans if long-form mono read badly) and extends it to headings and interface text so the page has one reading voice. `--font-display`, `--font-body` and `--font-sans` resolve to Plex; `--font-mono` is unchanged, so components needed no edits.
  2. **Fonts are self-hosted.** Three woff2 files in `public/fonts/` (about 136 KB together), with licence texts and hashes. The Google Fonts links in `BaseLayout`, `ResearchTemplate` and `tools`, and the Poppins and Lora import on `sponsor` (also used by `chats`), are removed. The Content-Security-Policy no longer allows `fonts.googleapis.com` or `fonts.gstatic.com`.
  3. **This document was rewritten.** Sections 1 to 9 no longer name the retired yellow accent, Inter, or an all-mono system, and no longer disagree about the homepage's shadowed element (it is the search box). The card-on-mobile rule no longer mentions a grade.
  4. **Contrast re-measured in both themes** (§ 2). Three fixes: the light-theme inline link colour moved from `#0284c7` (3.75:1 on `--panel-2`) to `#0369a1` (5.44:1); the focus ring has its own token, `--focus-ring`, because raw signal orange is 2.2:1 on the light canvas; and `--rule-control` exists for control boundaries, because hairline `--rule` is below 3:1.
  5. **Second pass, same day, when the axe gate went to zero allowances.** `--signal-deep` darkened from `#be5300` to `#b44c00` so the light-theme accent passes as text on all three surfaces (it was 4.35 on `--panel-2`); the light theme got its own `--alert` and `--positive`; per-vendor colours were removed from the learn pages (one accent); form controls moved to the `--rule-control` boundary. Scrollable code blocks and tables are keyboard-reachable.

- **2026-12-11** — Secondary pages read the semantic tokens the right way round. Cowork, research, skill-enhancers, learning, playbooks, collections, compare, changelog, community, docs, chats, sponsor and tools had used `--brand-light` as a card background and `--brand-dark` as text, which on the dark canvas drew a light page with dark text, or white text on the orange hero. Each rule now names the token it means. Text on an orange fill is `--bg`; small orange text and light-theme links on light surfaces are `--ink` with a `--primary` underline. Sponsor and tools import `tokens.css` and follow the saved theme. Community contributor cards toggle through a real `<button aria-expanded>` instead of an interactive wrapper around links. Standalone controls are at least 24px tall on phones (WCAG 2.5.8). Token values are unchanged. Axe (wcag2a/aa) is at zero on 16 pages in both themes at 1440 and 390.
- **2026-12-11** — Find first; the company asks only after the content. Owner verdict on the live site: the top-of-page "hire us" treatment was wrong. A go-to-market review, a design review and outside research on open-source catalogues run by service companies (Spatie, thoughtbot, Tailwind, shadcn, Datasette) agreed.
  1. **Homepage leads with search.** A plain GET form to `/explore/?q=` takes the single `--shadow-hard` (it was the install block's since 2026-08-02; that call is reversed on purpose). Topic shortcuts, then "Picks we run" (four plugins from `heat-check.json` that have pages), then the install command (flat, hairline), then one TeamsFit band. The count left the headline; it sits in one line under the search box, next to its cohort label (the count gate refuses unregistered counts, so the placeholder carries none).
  2. **The "Built by Intent Solutions" strip and partner artwork are gone from every page.** `main` takes the fixed-nav offset again (72px; 64px on phones), as before PR #1657. The Select Services Partner artwork appears once, in the footer's Intent Solutions column, and on `/about/` with the personal Claude Partner Badge, which left the homepage footer.
  3. **Nav:** Explore, Skills, Docs, Learn, Cowork, Community, "For teams" (links to the AI coding agent enablement service), Get Started. Work Diary moved to the footer.
  4. **One end-of-content block, `TeamsFit`,** replaces `DetailCta` on plugin and skill pages and the services line on docs and blog pages: what Intent Solutions takes on, what is not a fit, "Request an outcome" (outlined, never filled) and the readiness assessment. Browse pages (`/explore/`, `/skills/`) carry no services button; `CrossProperty` keeps only its blog links. `Hero.astro` (unused, old yellow) and `DetailCta.astro` deleted; the plugin repository link moved beside the install box.

- **2026-08-02** — Neobrutalist pass. The audit that triggered it: 516 `border-radius` declarations lived in `marketplace/src`, of which **391 (75 %) were hardcoded pixel values bypassing the token** and 332 were visibly rounded (≥ 4 px). The constitution already said squared corners since 2026-05-31; the components had simply never been made to obey it. So this pass is two-thirds enforcement of a brand that already existed and one-third three new decisions.

  1. **Radius to zero.** `--radius-sm/md/lg/xl` all `2px → 0`. A scripted single-property sweep over `.astro`/`.css` under `src` flattened **373** hardcoded declarations, tokenised 7 `var(--radius-*, 8px)` fallbacks and 1 page-local `--radius`, and **preserved 9 `border-radius: 50%`** after individual audit — 3 avatars, 1 status dot, 5 numbered step badges, all genuine circles. `src/content/**` (176 published blog posts) and `src/data/**` were excluded from the sweep by construction: a CSS sample inside a published post is historical record, not live styling, and rewriting it would falsify the post.
  2. **Mono as the primary typeface** (§ 3). Inter Tight and Inter removed; JetBrains Mono at 400/500/700/800 carries display, body and code. 261 hardcoded family references across 82 files were replaced with `var(--font-*)`. The Google Fonts request drops from three families to one, so the perf budget improves. Long-form blog readability is the known open risk and has a pre-authorised escape hatch documented in § 3.
  3. **Hard offset shadow as the elevation language** (§ 6). `--shadow-hard: 4px 4px 0 var(--ink)`. Blur radius 0, one shadowed element per page. § 8's shadow row was rewritten to ban **blurred** shadows specifically rather than shadows generally — as written, the old row banned the thing being adopted, and editing components against an unamended constitution would have put the code in violation of its own rules. `--card-hover-shadow` (the vestigial `0 8px 24px` overlay token, referenced nowhere) was re-pointed at the hard offset rather than left as a loaded gun.
  4. **Homepage cut to one job** (`pages/index.astro`, 1,742 lines → ~9 elements). The install block — leading with `/plugin marketplace add …`, the Claude-Code-native slash command, styled as a prompt rather than a `$` terminal — is the single hard-shadowed element on an otherwise flat canvas. Killer Skill of the Week, heat-check, Jeremy's Stash, Cowork downloads, SaaS packs, Level Up, both feature grids, hero search, the sponsor marquee and the stat block all left the homepage. **None were deleted**: every one keeps its route and is reachable from the nav, and `promote-spotlight.mjs` still drives `spotlights.json` unchanged.
  5. **Partner badge in the footer**, self-hosted from `public/claude-partner-badge.png`, carrying the same `--shadow-hard`. Self-hosted rather than embedded via Credly's script: no third-party request, no tracking vector, no rounded-corner widget fighting the design, and it survives any change to their embed. Homepage only — no partner wording in hero, subhead, meta description or `og:` tags, and it does not propagate to the README or catalog.
  6. **§ 8 reject table** gains "any non-zero border-radius" and "a hard shadow on *every* card" (correct device, wrong dosage) and loses the by-tier radius row, which no longer means anything.

- **2026-07-02** — Backlog Zero Wave 1: VibeCheck residuals settled.
  1. **Yellow-token sweep beyond the hero (Signal 4).** All remaining `var(--gold)` / `var(--brand-orange[-dark|-light])` usages (~330 across 60 files) migrated to the canonical theme-aware tokens (`--primary`, `--primary-dark`, `--primary-light`). The BaseLayout/global.css alias definitions stay as a compat layer; `sponsor.astro` keeps its page-scoped terracotta palette; blog-post prose untouched.
  2. **Contrast repair riding the sweep**: every `color: white`/light-token text sitting on what is now a signal-yellow background normalized to the house pairing `color: #0a0a0c` (§4 primary button spec) — 20+ rules across compare, collections, community, chats, explore, getting-started, skills detail, playbooks, learning guides, docs hub, homepage CTAs, CompareBar, CollectionsGrid, CoworkGrid, sponsor final-CTA.
  3. **Glassmorphism residual re-verified as already resolved**: `DocsTemplate.astro` carried only vestigial `backdrop-filter: none` resets from the 2026-05-31 de-glassing (no other stylesheet targets those classes); the dead declarations were removed.
  4. **`/learn/` vendor-page card chrome (31 pages)**: re-verified gradient- and glass-free since 2026-05-31. The residual is structural card chrome (rounded logo boxes, uniform card wrappers) duplicated **per page** — the templates drifted from each other and share no component beyond `BaseLayout`, so there is no shared piece to fix in place. Residue stands as documented in the 2026-06-03 entry item 4; consolidation into a shared vendor-pack layout remains the follow-up.

- **2026-06-03** — VibeCheck PR 1 follow-up. The 2026-05-31 pass flattened radii, removed gradients/blur, and added `lint-design-tells.mjs`. This pass targets the residual AI-tell layouts on the highest-visibility page (homepage `/`):
  1. **Rules over boxes — operative on the homepage feature list.** The 6-tile 3-column emoji-icon `.feature-card` grid (Signals 1, 6, 7 from the VibeCheck audit: card chrome + icon-in-colored-box + equal-column grid) is replaced with a numbered horizontal-rule list (`<ol class="features-list">`). Each row: mono numeric kicker (`01`–`06`), title, single-line description. No box wrappers, no decorative icons, no equal-column grid. Hairline rules carry the structure.
  2. **Dead `--purple` token removed from `pages/tools.astro`.** The 2026-05-06 redesign left an unused `--purple: #8b5cf6` declaration. The accent palette is intentionally yellow-only (`--signal`); secondary `--blue` and `--orange` remain because they're actually referenced.
  3. Existing `lint-design-tells.mjs` gates continue to pass (em-dash density in visible chrome: 1 / threshold 12). Mass em-dash hand-editing across `pages/` (346 raw hits) deferred — the lint's narrow scope already catches the ones that affect render.
  4. **Follow-up PR scope:** 31 vendor `/learn/<vendor>/` templates and ~20 secondary pages still carry card-chrome wrappers. They're already gradient-stripped from the 2026-05-31 pass, so the residual is structural (not visual) and can land incrementally without breaking the visual constitution.

- **2026-05-31** — VibeCheck audit (vibecheck.fail) returned 25/100 on the deployed site. Investigation found constitution drift: ~190 `linear-gradient` declarations and ~230 large-radius card chrome surfaces across components and pages, in direct contradiction of §1 and §8. Enforcement actions:
  1. Border-radius scale flattened to 2 px across all tiers (`--radius-sm/md/lg/xl`). Square corners are the anti-default; pills and tags still get the small radius. Circles (`50%`) and 1 px hairlines untouched.
  2. All chrome `linear-gradient` declarations replaced with solid tokens. Allowlist: `mask-image: linear-gradient(...)` for progressive scroll fades.
  3. `backdrop-filter: blur()` removed from `BaseLayout` nav and elsewhere; nav now sits on solid `--bg` with `border-bottom: 1px solid var(--rule)`.
  4. Vendor `/learn/<vendor>/` template (31 pages) had its orange-gradient hero and four metallic tier-badge gradients replaced with solid tokens.
  5. **New CI gate**: `scripts/lint-design-tells.mjs` runs every build. Blocks on any `linear-gradient` in chrome paths, any `backdrop-blur|backdrop-filter` (except explicit `: none` resets), any `(bg|from|via|to|text|border)-(purple|indigo|violet)-N` utility, and em-dash density >12 in visible-chrome files (Hero / components / index / explore / getting-started). Run `--strict` to tighten thresholds.
  6. Hero copy stripped of "Production-Ready / definitive / Supercharge / battle-tested" — that vocabulary is the linguistic equivalent of glassmorphism.

  Rule reinforced: **Rules over boxes.** A 1 px hairline above a section heading is the canonical separator. A rounded panel is the anti-pattern, not the default. The 2026-05-06 design family was correct; the components had drifted from it.

- **2026-05-06** — Constitution authored. Family locked to Data-Dense Pro. Warm-terracotta + Instrument Sans / Source Sans 3 / DM Mono retired. Token *names* preserved (downstream-compatible swap); values replaced wholesale.
