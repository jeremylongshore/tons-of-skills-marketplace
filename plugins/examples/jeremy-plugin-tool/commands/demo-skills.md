---
name: demo-skills
description: Demonstrates the 4 plugin management Skills for creating, validating,...
model: sonnet
---
# Jeremy Plugin Tool Demo - Plugin Management Skills

This command demonstrates the 4 Agent Skills for managing plugins in the **claude-code-plugins** marketplace repository.

## What Is Jeremy Plugin Tool?

**Jeremy Plugin Tool is a "meta-plugin"** - it helps you BUILD, VALIDATE, AUDIT, and VERSION other plugins.

Unlike general development skills, these are **repository-specific** - they understand:

- Two-catalog system (marketplace.extended.json → marketplace.json)
- Repository structure and standards
- CLAUDE.md compliance requirements
- Validation and security requirements

---

## 4 Plugin Management Skills

### 1. 🛠️ Plugin Creator

**Auto-invokes when you mention:**

- "create plugin", "new plugin"
- "scaffold plugin"
- "add plugin to marketplace"

**Example request:** "Create a security plugin called 'owasp-scanner' with commands"

**What it does:**

1. Creates directory structure: `plugins/security/owasp-scanner/`
2. Generates plugin.json with proper schema
3. Creates README.md, LICENSE
4. Adds commands/ directory with example
5. Adds the entry to marketplace.extended.json
6. Runs `pnpm run sync-marketplace`
7. Validates the result
8. Reports what was created and any issues found

For a guided version of the same flow, run `/create-plugin`.

---

### 2. ✅ Plugin Validator

**Auto-invokes when you mention:**

- "validate plugin", "check plugin"
- "is plugin ready to commit"
- "plugin errors"

**Example request:** "Validate the jeremy-plugin-tool plugin"

**What it does:**

1. Checks required files exist
2. Validates plugin.json schema
3. Checks markdown frontmatter format
4. Verifies script permissions
5. Validates the marketplace entry
6. Runs security scans
7. Generates a validation report with fix commands

---

### 3. 🔍 Plugin Auditor

**Auto-invokes when you mention:**

- "audit plugin", "security review"
- "best practices check"
- "plugin quality"

**Example request:** "Security audit on the password-manager plugin"

**What it does:**

1. Scans for hardcoded secrets (passwords, API keys)
2. Checks for dangerous commands (rm -rf, eval)
3. Validates security patterns
4. Checks best practices compliance
5. Verifies CLAUDE.md standards
6. Generates a quality score
7. Provides recommendations

---

### 4. 🔢 Version Bumper

**Auto-invokes when you mention:**

- "bump version", "update version"
- "release", "new version"
- "major/minor/patch"

**Example request:** "Bump docker-optimizer to minor version"

**What it does:**

1. Reads current version from plugin.json
2. Calculates new version (1.0.0 → 1.1.0)
3. Updates plugin.json
4. Updates marketplace.extended.json
5. Runs `pnpm run sync-marketplace`
6. Confirms all three files carry the same version
7. Can prepare a git tag

---

## How Skills Work

**Skills are MODEL-INVOKED** - Claude decides when to use them.

**Example conversation:**

**You:** "I need a new DevOps plugin for Docker optimization with commands"

**Claude:**

1. Recognizes "new plugin" → Invokes Plugin Creator
2. Recognizes "DevOps" → Sets category
3. Recognizes "with commands" → Creates commands/ directory
4. Creates plugins/devops/docker-optimizer/
5. Generates the files
6. Adds the marketplace entry and syncs
7. Validates
8. Reports the result

---

## Skills vs Commands Comparison

| Feature | Skills (This Plugin) | Slash Commands |
|---------|---------------------|----------------|
| **Invocation** | Auto (Claude decides) | Manual (/command) |
| **Trigger** | Keywords in conversation | Explicit command |
| **Workflow** | Can chain several tasks | Single task |
| **Example** | "create and validate plugin" | /create-plugin |

---

## Real Workflow Examples

### Workflow 1: Create + Validate + Audit

**You:** "Create a security plugin called 'owasp-scanner', validate it, and run security audit"

**Skills chain:**

1. Plugin Creator → Creates plugin
2. Plugin Validator → Validates structure
3. Plugin Auditor → Security audit
4. Reports all results

### Workflow 2: Release

**You:** "Bump version to 1.2.0"

1. Version Bumper → Updates plugin.json and marketplace.extended.json to 1.2.0
2. Runs `pnpm run sync-marketplace` so marketplace.json matches
3. Reports the three files and the version they carry

### Workflow 3: Pre-Commit Check

**You:** "Is everything ready to commit?"

1. Plugin Validator → Full validation
2. Plugin Auditor → Security check
3. Reports PASSED, or the list of blocking issues with fixes

---

## Repository-Specific Knowledge

Jeremy Plugin Tool knows about claude-code-plugins:

**Two-Catalog System:**

- marketplace.extended.json (source - edit this)
- marketplace.json (generated - never edit)
- Sync with `pnpm run sync-marketplace`

**Directory Structure:**

- plugins/[category]/[plugin-name]/
- Required files: .claude-plugin/plugin.json, README.md, LICENSE

**Validation:**

- `python3 scripts/validate-skills-schema.py --marketplace plugins/[category]/[plugin-name]/`
- jq for JSON validation

**CLAUDE.md Compliance:**

- Follows repository conventions
- Uses correct marketplace slug
- Validates against standards

---

## Try It Out!

Test each skill by saying:

1. **"Create a new testing plugin called 'jest-generator'"**
   → Plugin Creator activates

2. **"Validate the jest-generator plugin"**
   → Plugin Validator activates

3. **"Security audit on jest-generator"**
   → Plugin Auditor activates

4. **"Bump jest-generator to version 1.1.0"**
   → Version Bumper activates

---

## Installation

```bash
/plugin install jeremy-plugin-tool@claude-code-plugins-plus
```

Once installed, all 4 skills are active and auto-invoke when relevant.

---

## Requirements

- Claude Code with Agent Skills support
- Working in a checkout of the claude-code-plugins repository
- Node.js and pnpm for marketplace sync
- Python 3 with PyYAML for validation
- jq for JSON validation

---

**Need help?** Just ask:

- "What skills do I have available?"
- "How do I create a plugin?"
- "Validate my current plugin"
