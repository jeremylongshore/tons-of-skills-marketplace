# Shotik onboarding and paywall audit

Fix your mobile app's onboarding and paywall with AI.

Shotik finds why people quit your mobile app's onboarding and paywall, then your coding agent fixes it in a branch.

This plugin adds one skill, `shotik-onboarding-paywall-audit`. It is Shotik's free audit of a mobile app's onboarding and paywall code (Swift, Expo, React Native, Flutter, native Android). It lists what loses money, each with why, a fix, and the file and line.

## Install

```
/plugin marketplace add jeremylongshore/claude-code-plugins
/plugin install shotik-onboarding-paywall-audit@claude-code-plugins-plus
```

## Use

Run it from the root of the app's repository and ask, for example, "review my app's onboarding" or "fix my paywall conversion".

## What it does and does not do

- Fetches the current audit instructions from https://shotik.app/audit.md each run, then follows them.
- Reads code only. It does not build or run the app, install anything, or change any file in the repository.
- Only a description of what users see on each screen and the findings leave the machine, never source code, keys or user data.
- If shotik.app can't be reached, it tells you and stops.

## Source

- Skill source: https://github.com/rahimwws/shotik-audit (plugin 1.1.0)
- Site: https://shotik.app

## License

MIT, see LICENSE.
