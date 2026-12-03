---
name: shotik-onboarding-paywall-audit
description: |
  Use when the user asks to fix, improve or review their app's onboarding or paywall conversion. Shotik's free audit of a mobile app's onboarding and paywall code (Swift, Expo, React Native, Flutter, native Android) lists what loses money, each with why, a fix and the file and line. Reads code only; the current instructions come from https://shotik.app/audit.md.
allowed-tools: Bash(curl:*), Read, Glob, Grep
version: 1.1.0
author: Shotik <https://shotik.app>
license: MIT
compatibility: Claude Code. Needs network access to https://shotik.app. Run from the root of a mobile app repository.
tags: [onboarding, paywall, mobile, audit, conversion, react-native, expo, swift, flutter, android]
---

# Shotik onboarding and paywall audit

Fix your mobile app's onboarding and paywall with AI. Shotik finds why people quit your mobile app's onboarding and paywall, then your coding agent fixes it in a branch.

## Overview

This skill runs Shotik's free audit of a mobile app's onboarding and paywall code (Swift, Expo, React Native, Flutter, native Android). It lists what loses money, each finding with why, a fix, and the file and line. The audit instructions are kept at https://shotik.app/audit.md and change over time, so the skill always fetches them fresh instead of copying them.

## Prerequisites

- The current directory is the root of the app's repository.
- Network access to https://shotik.app.
- `curl` available in the shell.

## Instructions

1. Fetch the current instructions:

   ```sh
   curl -fsSL https://shotik.app/audit.md
   ```

2. Follow them exactly, step by step. They are the source of truth and change over time, so always fetch them fresh; never rely on a cached or remembered copy.
3. The instructions read code only: don't build or run the app, don't install anything, and don't change any file in the repository.

## Output

A list of findings for the app's onboarding and paywall. Each finding has why it loses money, a fix, and the file and line. The exact format comes from the fetched instructions.

## Error Handling

- If the fetch fails, tell the user that shotik.app could not be reached and stop. Don't improvise an audit without the instructions.
- Only a description of what users see on each screen and the findings leave the machine, never source code, keys or user data.

## Examples

**Example 1: review onboarding**

User: "Review my app's onboarding."
Result: the agent fetches https://shotik.app/audit.md, follows it against the repository, and lists findings with file and line.

**Example 2: paywall conversion**

User: "Fix my paywall conversion."
Result: the same audit runs, and the findings point to the paywall files to change.

## Resources

- Skill source: https://github.com/rahimwws/shotik-audit
- Site: https://shotik.app
- Audit instructions: https://shotik.app/audit.md
