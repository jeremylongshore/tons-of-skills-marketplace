---
name: gemini-omni-flash-video
description: >-
  Migrate deprecated Veo 3.1 Preview endpoints and high-cost Vertex AI video workloads to Google Gemini Omni Flash v1.2 ($0.0232/s, up to 4K, optional audio) and v1.1 ($0.0204/s) across text-to-video, image-to-video, and reference-to-video. Use when calling Google Gemini Omni Flash v1.2 or migrating broken Veo 3.1 preview video integrations to pay-per-second POST /v1/tasks without GCP Vertex quotas or monthly Flow credit tiers. Trigger with 'gemini omni flash video', 'veo 3.1 migration', 'google video API', or 'gemini-omni-flash/v1.2'.
allowed-tools: Bash(npx:*)
argument-hint: "--model google/gemini-omni-flash/v1.2/text-to-video"
version: 0.2.2
author: Scenepond <support@scenepond.ai>
license: MIT
compatibility: Claude Code, Cursor, OpenAI Codex, Gemini CLI, and Agent Skills harnesses
tags:
  - gemini-omni-flash
  - google-video
  - veo-migration
  - 4k-video
  - reference-to-video
---

# Google Gemini Omni Flash v1.2 Video & Veo Migration Skill

## Overview

Call `google/gemini-omni-flash/v1.2/{text-to-video,image-to-video,reference-to-video}` from $0.0232/s (~43s per $1) and `v1.1` from $0.0204/s on Scenepond `/v1/tasks` — replacing retired Veo 3.1 preview IDs and $19.99-$199.99/mo Flow credit plans.

## Prerequisites

- Node.js 20+ (`npx -y scenepond` runs with zero global install)
- Scenepond credentials via 1-click encrypted browser login (`npx -y scenepond auth login`) or `SCENEPOND_API_KEY` from `https://open.scenepond.ai/en/keys?utm_source=agent_skill`

## Instructions

1. Check the live schema for `google/gemini-omni-flash/v1.2/text-to-video`:
   ```bash
   npx -y scenepond schema google/gemini-omni-flash/v1.2/text-to-video
   ```
2. Note live field names: audio toggle on Gemini Omni Flash v1.2 is `audio: true` (boolean), `duration` accepts `3..15` seconds, `aspect_ratio` accepts `"16:9"` or `"9:16"`, and `resolution` supports `"360p"`, `"720p"`, `"1080p"`, and `"4k"`.
3. Validate payload with `--dry-run` at $0.00 before dispatching production renders.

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

### Example: Render a 5s 720p voiced clip on Gemini Omni Flash v1.2 (~$0.116)

```bash
npx -y scenepond run google/gemini-omni-flash/v1.2/text-to-video \
  --params '{"resolution":"720p","aspect_ratio":"16:9","duration":5,"audio":true}' \
  --prompt "Aerial coastal highway tracking shot at golden hour, ocean surf crashing against basalt cliffs below" \
  --out ./outputs
```

## Resources

- Live Per-Second & Per-Image Pricing JSON: `https://open.scenepond.ai/en/benchmarks/ai-video-api-pricing.json`
- Agent CLI & Progressive MCP Hub: `https://open.scenepond.ai/en/cli`
- OpenAPI 3.1 Specification: `https://open.scenepond.ai/openapi.json`
- B2B Production Boilerplates: `https://github.com/lingozhi/scenepond-b2b-boilerplates`
