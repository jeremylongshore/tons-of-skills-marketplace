---
name: flux-3-ltx-2-5-video
description: >-
  Generate stylized motion drafts, high-frame-rate 24-50 fps camera choreography, and ultra-low-cost $0.0096/s video clips using Black Forest Labs FLUX 3 Video Draft ($0.0408/s), Lightricks LTX-2.5 Fast/Pro ($0.0612-$0.0816/s), and Meta Muse Video 2 ($0.0096/s). Use when calling FLUX 3 Video, LTX-2.5 50fps camera-controlled video, Wan 3.0 Prime, MAGI-2, or ultra-cheap Muse Video 2 ($0.0096/s, ~104s per $1). Trigger with 'flux 3 video', 'ltx 2.5 video', 'muse video 2', or '50fps AI video API'.
allowed-tools: Bash(npx:*)
argument-hint: "--model blackforestlabs/flux-3/text-to-video/draft"
version: 0.2.2
author: Scenepond <support@scenepond.ai>
license: MIT
compatibility: Claude Code, Cursor, OpenAI Codex, Gemini CLI, and Agent Skills harnesses
tags:
  - flux-3
  - ltx-2-5
  - muse-video-2
  - high-fps-video
  - camera-control
---

# FLUX 3 Video, LTX-2.5 (50fps) & Muse Video 2 Skill

## Overview

Access specialized 2027 motion engines on one API key: `scenepond-ns/muse-video-2/*` ($0.0096/s, ~104s per $1), `blackforestlabs/flux-3/*/draft` ($0.0408/s, 5-20s with `generate_audio`), and `lightricks/ltx-2.5/*/{fast,pro}` ($0.0612-$0.0816/s, explicit `camera_motion` and `24/25/48/50 fps`).

## Prerequisites

- Node.js 20+ (`npx -y scenepond` runs with zero global install)
- Scenepond credentials via 1-click encrypted browser login (`npx -y scenepond auth login`) or `SCENEPOND_API_KEY` from `https://open.scenepond.ai/en/keys?utm_source=agent_skill`

## Instructions

1. Query the exact model schema via `npx -y scenepond schema <model_id>` before passing model-specific fields.
2. For `lightricks/ltx-2.5/text-to-video/fast`, use explicit `camera_motion` enums (`"dolly_in"`, `"dolly_out"`, `"dolly_left"`, `"dolly_right"`, `"jib_up"`, `"jib_down"`, `"static"`, `"focus_shift"`), `fps` (`24`, `25`, `48`, `50`), and even-integer `duration` (`6..20`).
3. For `blackforestlabs/flux-3/text-to-video/draft`, pass `duration` (`5..20`), `aspect_ratio`, and `generate_audio` (`true`/`false`).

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

### Example: 8s 50fps dolly-in on LTX-2.5 Fast & $0.048 B-roll on Muse Video 2

```bash
npx -y scenepond run lightricks/ltx-2.5/text-to-video/fast \
  --params '{"aspect_ratio":"16:9","duration":8,"fps":50,"camera_motion":"dolly_in"}' \
  --prompt "Macro clockwork tourbillon gears spinning in warm studio rim lighting" --dry-run

npx -y scenepond run scenepond-ns/muse-video-2/text-to-video \
  --params '{"aspect_ratio":"9:16","duration":5}' \
  --prompt "Timelapse clouds racing above alpine ridge at sunrise" --out ./outputs
```

## Resources

- Live Per-Second & Per-Image Pricing JSON: `https://open.scenepond.ai/en/benchmarks/ai-video-api-pricing.json`
- Agent CLI & Progressive MCP Hub: `https://open.scenepond.ai/en/cli`
- OpenAPI 3.1 Specification: `https://open.scenepond.ai/openapi.json`
- B2B Production Boilerplates: `https://github.com/lingozhi/scenepond-b2b-boilerplates`
