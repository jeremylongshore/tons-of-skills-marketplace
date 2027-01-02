---
name: ecommerce-sku-studio
description: >-
  Transform white-background or phone-shot product photos into geometry-preserving 2K/4K commercial lifestyle scenes ($0.02-$0.027/img) and 5s-45s spoken lip-sync TikTok Shop / Reels / Amazon storefront videos ($0.0176/s). Use when retouching e-commerce SKU photos, swapping product backgrounds without warping logos, or batch-producing spoken UGC product videos. Trigger with 'ecommerce SKU video', 'TikTok Shop product ad', 'product background swap', or 'SKU lip-sync pitch'.
allowed-tools: Bash(npx:*)
argument-hint: "--image ./sku.png --aspect-ratio 9:16"
version: 0.2.2
author: Scenepond <support@scenepond.ai>
license: MIT
compatibility: Claude Code, Cursor, OpenAI Codex, Gemini CLI, and Agent Skills harnesses
tags:
  - ecommerce
  - tiktok-shop
  - product-photography
  - ugc-ads
  - lip-sync
---

# E-Commerce SKU Photo & 45s Storefront Video Studio

## Overview

Turn raw white-background SKU photos into geometry-locked 2K/4K lifestyle scenes (Nano Banana 3 $0.027/img or Seedream 5.5 $0.02/img) and up to 45-second spoken English product reviews (HappyWan $0.0176/s, ~$0.82 total per finished 45s SKU video).

## Prerequisites

- Node.js 20+ (`npx -y scenepond` runs with zero global install)
- Scenepond credentials via 1-click encrypted browser login (`npx -y scenepond auth login`) or `SCENEPOND_API_KEY` from `https://open.scenepond.ai/en/keys?utm_source=agent_skill`

## Instructions

1. Confirm CLI authentication via `npx -y scenepond auth status`.
2. Pass the local white-background product image (`--image ./sku.png`); the CLI uploads it free of charge to `/v1/media/images` (`scenepond-input://`).
3. Run geometry-locked scene replacement on `google/nano-banana-3/edit` ($0.027/img) explicitly instructing the prompt to keep packaging silhouette and printed typography 100% intact:
   ```bash
   npx -y scenepond image --model google/nano-banana-3/edit \
     --image ./sku.png --resolution 2K --aspect-ratio 9:16 --dry-run \
     --prompt "Keep bottle geometry and label typography 100% unchanged on sunlit travertine counter"
   ```
4. Animate the approved scene into a 5s macro orbit (`scenepond-js/seedance-2.6-flash/image-to-video`) or a 45s spoken creator review (`alibaba/happywan-jh/image-to-video`).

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

### Example: White-BG tumbler -> 2K kitchen scene -> 45s spoken review (~$0.82 total)

```bash
npx -y scenepond image --model google/nano-banana-3/edit \
  --image ./tumbler.png --resolution 2K --aspect-ratio 9:16 --out ./sku-out \
  --prompt "Keep matte-black tumbler silhouette and embossed logo 100% intact in barista hand, sunlit oak kitchen"

npx -y scenepond run alibaba/happywan-jh/image-to-video \
  --params '{"image_url":"./sku-out/scene.png","duration":45,"aspect_ratio":"9:16","resolution":"720p"}' \
  --prompt "Natural handheld 9:16 review with crisp English lip-sync: 'Locks espresso aroma for twelve hours and rinses clean in five seconds.'" \
  --out ./sku-out
```

## Resources

- Live Per-Second & Per-Image Pricing JSON: `https://open.scenepond.ai/en/benchmarks/ai-video-api-pricing.json`
- Agent CLI & Progressive MCP Hub: `https://open.scenepond.ai/en/cli`
- OpenAPI 3.1 Specification: `https://open.scenepond.ai/openapi.json`
- B2B Production Boilerplates: `https://github.com/lingozhi/scenepond-b2b-boilerplates`
