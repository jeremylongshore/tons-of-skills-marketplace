---
name: happywan-45s-lipsync
description: >-
  Generate up to 45-second continuous spoken lip-sync product pitches, founder explainers, and character monologues using HappyWan JH ($0.0176/s, ~$0.79 per 45s video) and HappyWan Prime JH ($0.0235/s). Use when producing long-take talking-head videos, 15-45s spoken UGC ads, avatar explainers, or HeyGen/Synthesia replacements without monthly seat fees. Trigger with 'happywan 45s', '45s lip-sync video', 'spoken avatar API', or 'long-take talking video'.
allowed-tools: Bash(npx:*)
argument-hint: "--model alibaba/happywan-jh/image-to-video --duration 45"
version: 0.2.2
author: Scenepond <support@scenepond.ai>
license: MIT
compatibility: Claude Code, Cursor, OpenAI Codex, Gemini CLI, and Agent Skills harnesses
tags:
  - happywan
  - lip-sync
  - talking-avatar
  - ugc-video
  - spokesperson
---

# HappyWan 45-Second Continuous Lip-Sync Video Skill

## Overview

Replace $29-$99/mo expiring avatar subscriptions with `alibaba/happywan-jh/image-to-video` ($0.0176/s — ~$0.79 for an entire 45-second uninterrupted spoken monologue) and `alibaba/happywan-prime-jh/*` ($0.0235/s) on POST `/v1/tasks`.

## Prerequisites

- Node.js 20+ (`npx -y scenepond` runs with zero global install)
- Scenepond credentials via 1-click encrypted browser login (`npx -y scenepond auth login`) or `SCENEPOND_API_KEY` from `https://open.scenepond.ai/en/keys?utm_source=agent_skill`

## Instructions

1. Inspect live HappyWan parameters (`duration` `4..45`, `resolution` `"480p" | "720p" | "1080p"`, `aspect_ratio` `"9:16" | "16:9" | "1:1"`):
   ```bash
   npx -y scenepond schema alibaba/happywan-jh/image-to-video
   ```
2. Provide a clean presenter or presenter-holding-SKU keyframe via `image_url` (local files upload automatically to `scenepond-input://`).
3. Place the exact spoken script inside quotation marks in `prompt` (~95-110 English words fits a natural 45-second cadence) alongside room acoustics cues.
4. Preview with `--dry-run`, submit, and poll `task_id` via `npx -y scenepond task <task_id> --wait 180 --out ./outputs`.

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

### Example: 45s 9:16 spoken English product pitch (~$0.792 total)

```bash
npx -y scenepond run alibaba/happywan-jh/image-to-video \
  --params '{"image_url":"./presenter-sku.png","duration":45,"aspect_ratio":"9:16","resolution":"720p"}' \
  --prompt "Natural handheld 9:16 review with crisp synchronized English lip-sync and warm kitchen acoustics. Creator speaks clearly: 'Stop letting iced espresso water down on your commute. This ceramic-lined tumbler locks aroma for twelve hours without metallic aftertaste and rinses clean in five seconds.'" \
  --out ./outputs
```

## Resources

- Live Per-Second & Per-Image Pricing JSON: `https://open.scenepond.ai/en/benchmarks/ai-video-api-pricing.json`
- Agent CLI & Progressive MCP Hub: `https://open.scenepond.ai/en/cli`
- OpenAPI 3.1 Specification: `https://open.scenepond.ai/openapi.json`
- B2B Production Boilerplates: `https://github.com/lingozhi/scenepond-b2b-boilerplates`
