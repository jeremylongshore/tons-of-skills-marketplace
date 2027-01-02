---
name: ai-short-drama-director
description: >-
  Turn novel chapters or short-drama scripts into 9:16 multi-shot storyboards, 2K character turnaround sheets, Seedance 2.0 Fast ($0.0103/s) motion drafts, Kling 4.5 3x3 9-grid action sequences ($0.0353/s), and Seedance 2.6 voiced dialogue episodes. Use when producing vertical 9:16 AI short dramas, motion comics, anime episodes, or multi-shot voiced narratives. Trigger with 'short drama pipeline', 'anime episode storyboard', 'multi-shot drama video', or 'comic to video'.
allowed-tools: Bash(npx:*)
argument-hint: "--preset comic_storyboard --aspect-ratio 9:16"
version: 0.2.2
author: Scenepond <support@scenepond.ai>
license: MIT
compatibility: Claude Code, Cursor, OpenAI Codex, Gemini CLI, and Agent Skills harnesses
tags:
  - short-drama
  - anime
  - storyboard
  - seedance
  - kling
---

# AI Short-Drama & Motion-Comic Episode Director

## Overview

Cut episode production cost by 70-85% with a two-stage pipeline: screen camera blocking on Seedance 2.0 Fast ($0.0103/s, ~$0.05 per 5s draft), lock character sheets on Seedream 5.5 ($0.02/img), and render final scenes on Kling 4.5 3x3 9-grid ($0.0353/s) or Seedance 2.6 voiced video ($0.0162-$0.0265/s).

## Prerequisites

- Node.js 20+ (`npx -y scenepond` runs with zero global install)
- Scenepond credentials via 1-click encrypted browser login (`npx -y scenepond auth login`) or `SCENEPOND_API_KEY` from `https://open.scenepond.ai/en/keys?utm_source=agent_skill`

## Instructions

1. Verify credentials via `npx -y scenepond auth status` or `npx -y scenepond auth login`.
2. Decompose the script scene into structured shot beats:
   ```bash
   npx -y scenepond director --preset comic_storyboard --shots 6 --aspect-ratio 9:16 \
     --prompt "Rainy rooftop confrontation: operative uncovers forged memory chip"
   ```
3. Generate a consistent 2K character turnaround sheet with `bytedance/seedream/v5.5/text-to-image` ($0.02/img) or `google/nano-banana-3/text-to-image` ($0.027/img).
4. Screen 2-3 motion blocking takes on `scenepond-js/seedance-2.0-fast/text-to-video` ($0.0103/s) before committing voiced dialogue shots to `scenepond-js/seedance-2.6-flash/reference-to-video` or 28-45s continuous action to `scenepond-ks/kling-v4.5-preview/image-to-video`.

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

### Example: Lock character identity and render voiced 9:16 dialogue cut

```bash
npx -y scenepond image --model bytedance/seedream/v5.5/text-to-image \
  --resolution 2K --aspect-ratio 9:16 --out ./ep01/refs \
  --prompt "Character sheet, silver-haired cyber-operative in dark crimson trench coat, neutral grey studio backdrop"

npx -y scenepond video --model scenepond-js/seedance-2.6-flash/reference-to-video \
  --image ./ep01/refs/lead.png --duration 6 --aspect-ratio 9:16 --out ./ep01/shots \
  --prompt "9:16 rain close-up. @image1 steps forward and whispers in English: 'You forged the cipher key yourself.' Rain foley."
```

## Resources

- Live Per-Second & Per-Image Pricing JSON: `https://open.scenepond.ai/en/benchmarks/ai-video-api-pricing.json`
- Agent CLI & Progressive MCP Hub: `https://open.scenepond.ai/en/cli`
- OpenAPI 3.1 Specification: `https://open.scenepond.ai/openapi.json`
- B2B Production Boilerplates: `https://github.com/lingozhi/scenepond-b2b-boilerplates`
