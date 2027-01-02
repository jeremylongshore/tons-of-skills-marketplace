---
name: seedance-2-6
description: >-
  Generate native voiced lip-sync AI videos, multi-character reference-to-video scenes, and cheap motion drafts using ByteDance Seedance 2.6 ($0.0824/s), Seedance 2.6 Flash (from $0.0162/s 480p and $0.0265/s 720p), and Seedance 2.0 Fast ($0.0103/s). Use when calling Seedance 2.6, Seedance 2.6 Flash, or Seedance 2.0 Fast for text-to-video, image-to-video, or multi-character reference-to-video with synchronized dialogue and foley. Trigger with 'seedance 2.6', 'seedance-2.6-flash', 'seedancevoiced video', or 'seedance reference to video'.
allowed-tools: Bash(npx:*)
argument-hint: "--model scenepond-js/seedance-2.6-flash/text-to-video"
version: 0.2.2
author: Scenepond <support@scenepond.ai>
license: MIT
compatibility: Claude Code, Cursor, OpenAI Codex, Gemini CLI, and Agent Skills harnesses
tags:
  - seedance
  - seedance-2-6
  - voiced-video
  - lip-sync
  - reference-to-video
---

# Seedance 2.6 & 2.6 Flash Voiced AI Video Skill

## Overview

Call ByteDance Seedance 2.6 (`scenepond-js/seedance-2.6/*` from $0.0824/s), Seedance 2.6 Flash (`scenepond-js/seedance-2.6-flash/*` from $0.0162/s at 480p and $0.0265/s at 720p), and Seedance 2.0 Fast (`scenepond-js/seedance-2.0-fast/*` from $0.0103/s) on POST `/v1/tasks` with native dialogue lip-sync and environmental foley.

## Prerequisites

- Node.js 20+ (`npx -y scenepond` runs with zero global install)
- Scenepond credentials via 1-click encrypted browser login (`npx -y scenepond auth login`) or `SCENEPOND_API_KEY` from `https://open.scenepond.ai/en/keys?utm_source=agent_skill`

## Instructions

1. Inspect live parameters and allowed resolutions (`480p`, `720p`, `1080p`) before submitting:
   ```bash
   npx -y scenepond schema scenepond-js/seedance-2.6-flash/text-to-video
   ```
2. Keep `reference-to-video` (`scenepond-js/seedance-2.6-flash/reference-to-video`) within a single continuous physical space (`duration` 4-30s) and declare character left/center/right baseline coordinates to prevent character cloning.
3. Validate at $0.00 with `--dry-run`, starting at `480p` ($0.0162/s, ~$0.08 per 5s clip) to verify camera speed difference and lip-sync timing before rendering `720p` or `1080p`.
4. Poll any `in_progress` task via `npx -y scenepond task <task_id> --wait 120 --out ./outputs`.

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

### Example: 480p voiced dialogue verification ($0.097) -> 720p production cut ($0.159)

```bash
npx -y scenepond run scenepond-js/seedance-2.6-flash/text-to-video \
  --params '{"resolution":"480p","aspect_ratio":"16:9","duration":6}' \
  --prompt "Rain-streaked freight elevator close-up. Engineer speaks in crisp English: 'Both voice and foley rendered in one pass.' Heavy cable hum." \
  --out ./outputs

npx -y scenepond run scenepond-js/seedance-2.6-flash/image-to-video \
  --params '{"image_url":"./keyframe.png","resolution":"720p","aspect_ratio":"9:16","duration":6}' \
  --prompt "Rapid whip-pan tracking courier sprinting past foreground neon awning blur" --out ./outputs
```

## Resources

- Live Per-Second & Per-Image Pricing JSON: `https://open.scenepond.ai/en/benchmarks/ai-video-api-pricing.json`
- Agent CLI & Progressive MCP Hub: `https://open.scenepond.ai/en/cli`
- OpenAPI 3.1 Specification: `https://open.scenepond.ai/openapi.json`
- B2B Production Boilerplates: `https://github.com/lingozhi/scenepond-b2b-boilerplates`
