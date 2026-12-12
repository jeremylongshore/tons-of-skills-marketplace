---
name: spec-probe
description: |
  Report the fixture plugin name. Use when a validator test needs a minimal
  skill. Trigger with "run the spec probe".
allowed-tools: Read, ListSkills, mcp__fixture-server__*, Agent(model:haiku)
version: 1.0.0
author: Fixture Author <fixture@example.com>
license: MIT
compatibility: Designed for Claude Code
tags: [fixture]
---

# Spec probe

## Overview

Reports the fixture plugin name.

## Instructions

1. Read `.claude-plugin/plugin.json`.
2. Report the `name` value.

## Output

One line holding the plugin name.
