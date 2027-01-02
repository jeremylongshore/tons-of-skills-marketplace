---
name: gpt-image-2-6-recraft-v4
description: >-
  Generate typography-accurate posters, UI mockups, transparent-background assets, and ultra-cheap $0.0048 illustrations using OpenAI GPT Image 2.6 ($0.02/img), Seedream 5.5 ($0.02/img), Grok Imagine v2.0 ($0.0272/img), Meta Muse Image ($0.0068/img), and Recraft v4.1 Flash ($0.0048/img, ~210 images per $1). Use when generating text-heavy posters, transparent PNG stickers/icons, high-volume thumbnail batches (~210 images per $1), or comparing 2027 image APIs. Trigger with 'gpt image 2.6', 'recraft v4.1', 'seedream 5.5', 'grok imagine 2.0', or 'transparent PNG AI image'.
allowed-tools: Bash(npx:*)
argument-hint: "--model openai/gpt-image-2.6/flare/text-to-image"
version: 0.2.2
author: Scenepond <support@scenepond.ai>
license: MIT
compatibility: Claude Code, Cursor, OpenAI Codex, Gemini CLI, and Agent Skills harnesses
tags:
  - gpt-image-2-6
  - recraft-v4
  - seedream-5-5
  - grok-imagine
  - transparent-png
---

# GPT Image 2.6, Seedream 5.5, Grok Imagine 2.0 & Recraft v4.1 Skill

## Overview

Choose the optimal 2027 image engine per task on one Scenepond balance: `recraft/v4.1/flash/text-to-image` ($0.0048/img, ~210 images/$1), `meta/muse-image/text-to-image` ($0.0068/img), `openai/gpt-image-2.6/{flare,sunburst}/*` ($0.02/img with `background: "transparent"`), `bytedance/seedream/v5.5/*` ($0.02/img), and `xai/grok-imagine-image/v2.0/*` ($0.0272/img).

## Prerequisites

- Node.js 20+ (`npx -y scenepond` runs with zero global install)
- Scenepond credentials via 1-click encrypted browser login (`npx -y scenepond auth login`) or `SCENEPOND_API_KEY` from `https://open.scenepond.ai/en/keys?utm_source=agent_skill`

## Instructions

1. Run `npx -y scenepond schema <model_id>` to confirm model-specific fields (`background: "transparent"` on GPT Image 2.6 & Seedream 5.5; RGB `background_color` on Recraft v4.1 Flash; ultra-wide `20:9` / `19.5:9` aspect ratios on Grok Imagine v2.0).
2. Use `recraft/v4.1/flash/text-to-image` ($0.0048/img) for high-volume blog/catalog illustrations and `openai/gpt-image-2.6/flare/text-to-image` ($0.02/img) when exact multi-line embedded typography or transparent alpha channels are required.
3. Validate batch payloads at $0.00 with `--dry-run`.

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

### Example: Transparent UI sticker on GPT Image 2.6 ($0.02) & batch cover on Recraft v4.1 ($0.0048)

```bash
npx -y scenepond run openai/gpt-image-2.6/flare/text-to-image \
  --params '{"aspect_ratio":"1:1","background":"transparent","complexity":"high"}' \
  --prompt "Isometric brushed-titanium API gateway cube icon with crisp 'v1' badge, transparent background" \
  --out ./outputs

npx -y scenepond run recraft/v4.1/flash/text-to-image \
  --params '{"background_color":{"r":15,"g":23,"b":42}}' \
  --prompt "Clean editorial vector illustration of autonomous coding agents routing video frames" \
  --out ./outputs
```

## Resources

- Live Per-Second & Per-Image Pricing JSON: `https://open.scenepond.ai/en/benchmarks/ai-video-api-pricing.json`
- Agent CLI & Progressive MCP Hub: `https://open.scenepond.ai/en/cli`
- OpenAPI 3.1 Specification: `https://open.scenepond.ai/openapi.json`
- B2B Production Boilerplates: `https://github.com/lingozhi/scenepond-b2b-boilerplates`
