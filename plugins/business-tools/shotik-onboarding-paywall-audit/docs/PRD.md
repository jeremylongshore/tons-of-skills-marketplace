# PRD: shotik-onboarding-paywall-audit

**Author:** Shotik
**Date:** 2026-12-03
**Status:** Active

## Problem

Mobile app teams ship onboarding and paywall screens and then can't tell which parts make people quit. Shotik finds why people quit your mobile app's onboarding and paywall, then your coding agent fixes it in a branch. This skill is the free, code-reading entry point: it audits the onboarding and paywall code and lists findings.

## Target users

| User | Context | Primary need |
| ---- | ------- | ------------ |
| Indie mobile developer | Owns a Swift, Expo, React Native, Flutter or Android app with a paywall | A list of what in onboarding and paywall code loses conversion |
| Founder using a coding agent | Asks the agent to improve onboarding or paywall conversion | An audit the agent can run and then act on |

## Success criteria

1. Given a repository root, the skill fetches https://shotik.app/audit.md and follows it.
2. Each finding names why it loses money, a fix, and the file and line.
3. No file in the repository is changed and nothing is built, run or installed.
4. If shotik.app is unreachable, the skill says so and stops without improvising an audit.

## Functional requirements

- **FR-1:** Fetch the current instructions from https://shotik.app/audit.md on every run.
- **FR-2:** Follow them step by step, read-only.
- **FR-3:** Report findings with file and line.
- **FR-4:** Stop with a clear message when the fetch fails.

## Out of scope

- Building or running the app.
- Editing files in the audited repository.
- Sending source code, keys or user data off the machine.
