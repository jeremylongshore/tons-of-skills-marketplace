---
name: kling-4-5
description: >-
  Render 3-45s continuous single-pass cinema and 3x3 9-grid multi-shot storyboard action videos with Kling 4.5 Preview (scenepond-ks/kling-v4.5-preview/text-to-video and image-to-video at $0.0353/s 480p). Use when generating Kling 4.5 Preview videos, 15-45s continuous action sequences, or animating a borderless 3x3 9-grid storyboard contact sheet in one pass. Trigger with 'kling 4.5', 'kling-v4.5-preview', '3x3 storyboard video', or '45s multi-shot action'.
allowed-tools: Bash(npx:*)
argument-hint: "--model scenepond-ks/kling-v4.5-preview/image-to-video"
version: 0.2.2
author: Scenepond <support@scenepond.ai>
license: MIT
compatibility: Claude Code, Cursor, OpenAI Codex, Gemini CLI, and Agent Skills harnesses
tags:
  - kling
  - kling-4-5
  - multi-shot
  - storyboard
  - action-video
---

# Kling 4.5 Preview 3-45s & 3x3 Storyboard Video Skill

## Overview

Render 3 to 45 seconds of continuous multi-shot cinema on `scenepond-ks/kling-v4.5-preview/image-to-video` and `text-to-video` starting at $0.0353/s (`480p`, ~$0.99 for a 28s 9-shot sequence) with native combat/ambient audio.

## Prerequisites

- Node.js 20+ (`npx -y scenepond` runs with zero global install)
- Scenepond credentials via 1-click encrypted browser login (`npx -y scenepond auth login`) or `SCENEPOND_API_KEY` from `https://open.scenepond.ai/en/keys?utm_source=agent_skill`

## Instructions

1. Inspect the live Kling 4.5 schema first:
   ```bash
   npx -y scenepond schema scenepond-ks/kling-v4.5-preview/image-to-video
   ```
2. IMPORTANT schema invariant: do NOT pass `aspect_ratio` to `scenepond-ks/kling-v4.5-preview/image-to-video`; output aspect ratio is inherited natively from the `16:9` or `9:16` `image_url` storyboard sheet (`duration`: `3..45`, `resolution`: `"480p"` or `"1080p"`, `remove_watermark`: `true`).
3. For multi-shot 28-45s sequences, supply a borderless `3x3` (9-panel) in-motion storyboard as `image_url` and write a 3-5 chapter continuous physical cause-and-effect story-flow prompt rather than isolated `#01 cut` cards.
4. Run `480p` first to verify motion continuity before upgrading to `1080p`.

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

### Example: 28s 3x3 9-grid multi-shot rooftop pursuit (~$0.99 at 480p)

```bash
npx -y scenepond run scenepond-ks/kling-v4.5-preview/image-to-video \
  --params '{"image_url":"./rooftop-3x3-grid.png","duration":28,"resolution":"480p","remove_watermark":true}' \
  --prompt "Chapter 1 (0-9s): Mid-leap 1.5m above wet rooftop gap, courier slams boots onto steel and slides under piping in one unbroken tracking take. Chapter 2 (9-19s): Carrying slide momentum, courier pivots 180 degrees as spotlight sweeps rain mist. Chapter 3 (19-28s): Camera whip-tilts down neon canyon as courier sprints off-frame." \
  --dry-run
```

## Resources

- Live Per-Second & Per-Image Pricing JSON: `https://open.scenepond.ai/en/benchmarks/ai-video-api-pricing.json`
- Agent CLI & Progressive MCP Hub: `https://open.scenepond.ai/en/cli`
- OpenAPI 3.1 Specification: `https://open.scenepond.ai/openapi.json`
- B2B Production Boilerplates: `https://github.com/lingozhi/scenepond-b2b-boilerplates`
