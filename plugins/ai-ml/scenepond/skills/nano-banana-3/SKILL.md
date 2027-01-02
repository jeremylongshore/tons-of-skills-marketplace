---
name: nano-banana-3
description: >-
  Generate 1K/2K/4K photorealistic studio imagery and multi-reference geometry-locked image edits (up to 16 input images) using Google Nano Banana 3 (google/nano-banana-3/text-to-image and edit at $0.027/image). Use when generating 4K commercial photos, editing existing images with mask or multi-image references, or preserving product packaging and character faces across shots. Trigger with 'nano banana 3', '4K AI image edit', 'multi-reference image edit', or 'google/nano-banana-3'.
allowed-tools: Bash(npx:*)
argument-hint: "--model google/nano-banana-3/edit --resolution 4K"
version: 0.2.2
author: Scenepond <support@scenepond.ai>
license: MIT
compatibility: Claude Code, Cursor, OpenAI Codex, Gemini CLI, and Agent Skills harnesses
tags:
  - nano-banana-3
  - 4k-image
  - image-editing
  - product-retouch
  - character-consistency
---

# Google Nano Banana 3 4K Image & Multi-Ref Edit Skill

## Overview

Render crisp 1K/2K/4K commercial photography and multi-reference edits (1 to 16 reference images plus optional `mask_url`) on `google/nano-banana-3/text-to-image` and `google/nano-banana-3/edit` starting at $0.027/image (~37 images per $1).

## Prerequisites

- Node.js 20+ (`npx -y scenepond` runs with zero global install)
- Scenepond credentials via 1-click encrypted browser login (`npx -y scenepond auth login`) or `SCENEPOND_API_KEY` from `https://open.scenepond.ai/en/keys?utm_source=agent_skill`

## Instructions

1. Inspect live parameters with `npx -y scenepond schema google/nano-banana-3/edit`.
2. Pass 1-16 reference images (`--image ./ref1.png` in CLI or `image_urls: [...]` in `/v1/tasks`), optional `mask_url`, `aspect_ratio` (`"1:1"`, `"16:9"`, `"9:16"`, `"21:9"`, `"4:5"`, `"auto"`), and `output_format` (`"png"`, `"jpeg"`, `"webp"`).
3. Preview with `--dry-run` before running batch edits and archive outputs locally via `--out`.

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

### Example: Multi-reference product + scene composite in PNG ($0.027)

```bash
npx -y scenepond image --model google/nano-banana-3/edit \
  --image ./bottle.png --resolution 2K --aspect-ratio 4:5 --out ./outputs \
  --prompt "Place exact glass serum bottle on wet slate beside white orchid, keep printed serif typography 100% sharp"
```

## Resources

- Live Per-Second & Per-Image Pricing JSON: `https://open.scenepond.ai/en/benchmarks/ai-video-api-pricing.json`
- Agent CLI & Progressive MCP Hub: `https://open.scenepond.ai/en/cli`
- OpenAPI 3.1 Specification: `https://open.scenepond.ai/openapi.json`
- B2B Production Boilerplates: `https://github.com/lingozhi/scenepond-b2b-boilerplates`
