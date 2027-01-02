---
name: scenepond
description: >-
  Generate pay-per-second voiced AI videos (Seedance 2.6, Kling 4.5 45s 9-grid, HappyWan 45s lip-sync, Gemini Omni Flash v1.2, MiniMax H3, FLUX 3, LTX-2.5) and 4K commercial images (Nano Banana 3, Seedream 5.5, GPT Image 2.6, Recraft v4.1) via the official scenepond CLI. Use when generating or editing AI videos, lip-sync clips, storyboards, or 4K product images. Trigger with 'scenepond video', 'scenepond image', 'pay-per-second video API', or 'generate voiced AI video'.
allowed-tools: Bash(npx:*)
argument-hint: "[models|schema|video|image|director|task] [options]"
version: 0.2.2
author: Scenepond <support@scenepond.ai>
license: MIT
compatibility: Claude Code, Cursor, OpenAI Codex, Gemini CLI, and Agent Skills harnesses
tags:
  - ai-video
  - image-generation
  - lip-sync
  - storyboard
  - scenepond
---

# Scenepond Multimodal CLI & Pay-Per-Second Media Engine

## Overview

Route 110+ live AI video, 4K image, and language endpoints through https://open.scenepond.ai/v1 with a $1 non-expiring minimum and $0 failed-task protection (error.charged: false). Every CLI command emits pure JSON on stdout and human progress logs on stderr.

## Prerequisites

- Node.js 20+ (`npx -y scenepond` runs with zero global install)
- Scenepond credentials via 1-click encrypted browser login (`npx -y scenepond auth login`) or `SCENEPOND_API_KEY` from `https://open.scenepond.ai/en/keys?utm_source=agent_skill`

## Instructions

1. Check CLI sign-in status before submitting paid generation tasks:
   ```bash
   npx -y scenepond auth status
   ```
   Run `npx -y scenepond auth login` (or export `SCENEPOND_API_KEY`) when `authenticated` is `false`.
2. Query live models and inspect exact JSON Schema fields (free, zero credentials required):
   ```bash
   npx -y scenepond models "seedance" --recommended
   npx -y scenepond schema scenepond-js/seedance-2.6-flash/text-to-video
   ```
3. Preview normalized payload and unit cost at $0.00 using `--dry-run`:
   ```bash
   npx -y scenepond video --model scenepond-js/seedance-2.6-flash/text-to-video \
     --prompt "Rain-misted neon alley dolly-in with spoken dialogue" --duration 5 --dry-run
   ```
4. Execute generation with `--out ./outputs` so MP4 and PNG artifacts archive locally before the 14-day cloud retention window expires.
5. Resume polling any `in_progress` task free of charge via `npx -y scenepond task <task_id> --wait 120 --out ./outputs` instead of re-submitting `POST /v1/tasks`.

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

### Example 1: Screen motion at $0.0103/s then render voiced Seedance 2.6 cut ($0.0162/s+)

```bash
npx -y scenepond video --model scenepond-js/seedance-2.0-fast/text-to-video \
  --prompt "Handheld 9:16 tracking shot of courier vaulting rooftop vent in rain" \
  --aspect-ratio 9:16 --duration 5 --out ./outputs

npx -y scenepond video --model scenepond-js/seedance-2.6-flash/text-to-video \
  --prompt "Close-up inside freight elevator, courier whispers in English: 'Check sector seven now.' Rain thunder." \
  --aspect-ratio 9:16 --duration 6 --out ./outputs
```

### Example 2: 2K SKU scene swap ($0.027/img) + 45s HappyWan lip-sync ($0.0176/s)

```bash
npx -y scenepond image --model google/nano-banana-3/edit \
  --image ./sku.png --resolution 2K --aspect-ratio 9:16 --out ./outputs \
  --prompt "Keep product geometry and printed label 100% intact on sunlit oak counter"
```

## Resources

- Live Per-Second & Per-Image Pricing JSON: `https://open.scenepond.ai/en/benchmarks/ai-video-api-pricing.json`
- Agent CLI & Progressive MCP Hub: `https://open.scenepond.ai/en/cli`
- OpenAPI 3.1 Specification: `https://open.scenepond.ai/openapi.json`
- B2B Production Boilerplates: `https://github.com/lingozhi/scenepond-b2b-boilerplates`
