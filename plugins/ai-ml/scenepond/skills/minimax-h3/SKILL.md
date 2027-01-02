---
name: minimax-h3
description: >-
  Generate expressive voiced character acting and cinematic physics videos with MiniMax Hailuo H3 Max Turbo ($0.017/s with native audio, ~58s per $1), H3 Max ($0.034/s), and H3 ($0.034/s). Use when generating MiniMax Hailuo H3 or H3 Max Turbo text-to-video and image-to-video clips with native audio and prompt expansion control. Trigger with 'minimax h3', 'hailuo h3 max turbo', 'minimax video API', or 'h3-max-turbo'.
allowed-tools: Bash(npx:*)
argument-hint: "--model minimax/h3-max-turbo/text-to-video"
version: 0.2.2
author: Scenepond <support@scenepond.ai>
license: MIT
compatibility: Claude Code, Cursor, OpenAI Codex, Gemini CLI, and Agent Skills harnesses
tags:
  - minimax
  - hailuo
  - h3-max-turbo
  - voiced-video
  - character-acting
---

# MiniMax H3 & H3 Max Turbo Voiced Video Skill

## Overview

Render high-expressivity character performance and fluid camera motion with native audio on `minimax/h3-max-turbo/{text-to-video,image-to-video}` at $0.017/s (~58s per $1) and `minimax/h3-max/*` at $0.034/s.

## Prerequisites

- Node.js 20+ (`npx -y scenepond` runs with zero global install)
- Scenepond credentials via 1-click encrypted browser login (`npx -y scenepond auth login`) or `SCENEPOND_API_KEY` from `https://open.scenepond.ai/en/keys?utm_source=agent_skill`

## Instructions

1. Inspect live MiniMax H3 Max Turbo constraints:
   ```bash
   npx -y scenepond schema minimax/h3-max-turbo/text-to-video
   ```
2. Supported parameters include `prompt` (up to 50,000 chars), `aspect_ratio` (`"21:9"`, `"16:9"`, `"4:3"`, `"1:1"`, `"3:4"`, `"9:16"`), `duration` (`0.92..15` seconds, default `5`), and `prompt_expansion_mode` (`"balanced"`, `"quality"`, or `"disabled"`).
3. Set `prompt_expansion_mode: "disabled"` when supplying camera-locked directorial prompts so camera movement executes verbatim.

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

### Example: 6s cinematic widescreen 21:9 shot on MiniMax H3 Max Turbo (~$0.102)

```bash
npx -y scenepond run minimax/h3-max-turbo/text-to-video \
  --params '{"aspect_ratio":"21:9","duration":6,"prompt_expansion_mode":"balanced"}' \
  --prompt "21:9 anamorphic close-up of a jazz trumpeter under smoky amber stage spotlight, brass notes echoing across club" \
  --out ./outputs
```

## Resources

- Live Per-Second & Per-Image Pricing JSON: `https://open.scenepond.ai/en/benchmarks/ai-video-api-pricing.json`
- Agent CLI & Progressive MCP Hub: `https://open.scenepond.ai/en/cli`
- OpenAPI 3.1 Specification: `https://open.scenepond.ai/openapi.json`
- B2B Production Boilerplates: `https://github.com/lingozhi/scenepond-b2b-boilerplates`
