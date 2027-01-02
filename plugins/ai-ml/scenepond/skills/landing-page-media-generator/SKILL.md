---
name: landing-page-media-generator
description: >-
  Generate production 2K/4K hero visuals, feature bento cards, Open Graph social banners, and 5-10s ambient background motion videos directly into public/ for Next.js, React, Astro, and SaaS landing pages. Use when building or redesigning a website or web app that needs real bespoke imagery or ambient motion loops instead of placeholder boxes. Trigger with 'generate hero image', 'landing page visuals', 'create OG banner', or 'ambient background video'.
allowed-tools: Bash(npx:*)
argument-hint: "[image|video] --out ./public/media"
version: 0.2.2
author: Scenepond <support@scenepond.ai>
license: MIT
compatibility: Claude Code, Cursor, OpenAI Codex, Gemini CLI, and Agent Skills harnesses
tags:
  - landing-page
  - hero-image
  - web-design
  - 4k-image
  - ambient-video
---

# Landing Page & Web App Media Generator

## Overview

Generate palette-matched 2K/4K hero artwork, bento feature renders, 16:9 Open Graph cards, and subtle ambient video loops directly into a frontend project public/ directory via `npx -y scenepond`.

## Prerequisites

- Node.js 20+ (`npx -y scenepond` runs with zero global install)
- Scenepond credentials via 1-click encrypted browser login (`npx -y scenepond auth login`) or `SCENEPOND_API_KEY` from `https://open.scenepond.ai/en/keys?utm_source=agent_skill`

## Instructions

1. Check authentication with `npx -y scenepond auth status` (or sign in via `npx -y scenepond auth login`).
2. Inspect the frontend repository CSS tokens or Tailwind palette so prompt lighting, surface materials, and negative space match typography contrast.
3. Validate the image request at $0.00 using `--dry-run`, then render 2K/4K assets into `./public/media`:
   ```bash
   npx -y scenepond image --model google/nano-banana-3/text-to-image \
     --prompt "Dark-slate architectural studio render, emerald glass prism refracting soft caustic light on matte stone, clean left negative space" \
     --resolution 2K --aspect-ratio 16:9 --dry-run
   ```
4. Animate the approved hero still into a seamless 5s ambient loop using `scenepond-js/seedance-2.0-fast/image-to-video` ($0.0103/s) or `scenepond-js/seedance-2.6-flash/image-to-video`.

## Output

Commands emit pure JSON on `stdout`:
- `task_id` (`string`): asynchronous task identifier on `POST /v1/tasks`
- `status` (`"succeeded" | "in_progress" | "failed"`): lifecycle state
- `artifacts` (`Array<{ url: string, local_path?: string }>`): generated MP4 or PNG media
- `error.charged` (`boolean`): automatic `$0` settlement guarantee (`false`) whenever an upstream task fails

## Error Handling

- **HTTP 400 (`invalid_parameters`)**: Run `npx -y scenepond schema <model_id>` to verify exact allowed resolutions, durations, and parameter names.
- **HTTP 401 (`unauthorized`)**: Run `npx -y scenepond auth login` or set `SCENEPOND_API_KEY`.
- **Poll timeout while `in_progress`**: Never re-run `video`, `image`, or `run` (which creates a second billable task). Poll free of charge with `npx -y scenepond task <task_id> --wait 120 --out ./outputs`.
- **Task `failed`**: Confirm `error.charged === false` (`$0` deducted) before adjusting parameters.

## Examples

### Example: Render a 2K SaaS hero banner and animate a 5s ambient loop

```bash
npx -y scenepond image --model google/nano-banana-3/text-to-image \
  --prompt "Minimalist obsidian studio desk with warm brass rim light and negative space on left third" \
  --resolution 2K --aspect-ratio 16:9 --out ./public/media

npx -y scenepond video --model scenepond-js/seedance-2.0-fast/image-to-video \
  --first-frame ./public/media/hero.png \
  --prompt "Subtle slow caustic light drift across matte obsidian surface, locked tripod frame" \
  --duration 5 --aspect-ratio 16:9 --out ./public/media
```

## Resources

- Live Per-Second & Per-Image Pricing JSON: `https://open.scenepond.ai/en/benchmarks/ai-video-api-pricing.json`
- Agent CLI & Progressive MCP Hub: `https://open.scenepond.ai/en/cli`
- OpenAPI 3.1 Specification: `https://open.scenepond.ai/openapi.json`
- B2B Production Boilerplates: `https://github.com/lingozhi/scenepond-b2b-boilerplates`
