# Scenepond CLI, Agent Skills & Progressive MCP (`scenepond`)

[![scenepond-mcp MCP server](https://glama.ai/mcp/servers/lingozhi/scenepond-mcp/badges/score.svg)](https://glama.ai/mcp/servers/lingozhi/scenepond-mcp)

Official **Agent-First CLI**, **Agent Skills (`SKILL.md`)**, and **Progressive-Disclosure MCP Server (`ai.scenepond/mcp` `v0.2.2`)** for **[Scenepond](https://open.scenepond.ai?utm_source=mcp_registry&utm_medium=readme&utm_campaign=scenepond_mcp)** — **110 live multimodal endpoints**:
- **Pay-Per-Second Voiced & Lip-Sync AI Video**: `Seedance 2.6 Flash · JS` from **`$0.0162/s` (480p)** / `$0.0265/s` (720p), `Seedance 2.6 · JS` `$0.0824/s`, **`Seedance 2.0 Fast · JS` `$0.0103/s` & `Seedance 2.0 Mini · JS` `$0.0132/s` silent motion drafts**, `Kling 4.5 Preview · KS` `$0.0353/s` (3–45s & `3×3` 9-grid multi-shot action), `HappyWan · JH` `$0.0176/s` (up to 45s continuous spoken lip-sync), `Muse Video 2 · NS` `$0.0096/s`
- **4K Product & Storyboard Image Engines**: `Nano Banana 3` (`$0.027/img`), `Seedream 5.5` (`$0.02/img`), `GPT Image 2.6`
- **OpenAI/Anthropic-Compatible LLMs**: `DeepSeek Flash` `$0.099/1M` off-peak, `GPT-6 Luna` `$0.10/1M`
- **B2B & Developer Billing Guarantees**: **`$1` non-expiring balance** (zero 30-day credit wipeouts), **automatic `$0` settlement (`error.charged: false`) on failed tasks**, **1-click B2B Commercial Receipt / Paid Invoice PDF** in Wallet, **[1-Click Pre-Filled Studio Trial](https://open.scenepond.ai/en/studio?mode=videos&model=scenepond-js%2Fseedance-2.6-flash%2Ftext-to-video&remix=1&clip=seedance-dialogue&utm_source=mcp_registry&utm_medium=readme&utm_campaign=scenepond_mcp)** · **[Get API Key (`$1` Start)](https://open.scenepond.ai/en/keys?utm_source=mcp_registry&utm_medium=readme&utm_campaign=scenepond_mcp)**.

---

## 0. One-Click Install in Cursor, Claude Code, Codex & Gemini CLI

- **Cursor 1-Click MCP Deeplink (`stdio`, zero config)**:
  `cursor://anysphere.cursor-deeplink/mcp/install?name=scenepond&config=eyJjb21tYW5kIjoibnB4IiwiYXJncyI6WyIteSIsInNjZW5lcG9uZCIsIm1jcCJdfQ%3D%3D`
- **Claude Code (`stdio` or Streamable HTTP)**:
  ```bash
  claude mcp add scenepond -- npx -y scenepond mcp
  # or remote HTTP without Node.js:
  claude mcp add --transport http scenepond https://mcp.scenepond.ai/mcp \
    --header "Authorization: Bearer YOUR_SCENEPOND_API_KEY"
  ```
- **OpenAI Codex**:
  ```bash
  codex mcp add scenepond -- npx -y scenepond mcp
  ```
- **Official MCP Registry Manifest**: `https://open.scenepond.ai/.well-known/mcp/server.json` (`ai.scenepond/mcp`)
- **Production B2B Starter Pipelines**: [`lingozhi/scenepond-b2b-boilerplates`](https://github.com/lingozhi/scenepond-b2b-boilerplates) (AI Short-Drama Draft→45s Master Pipeline & Cross-Border E-Commerce SKU→45s Lip-Sync Pipeline)

---

## 1. Quick Start: Agent Skills + CLI (Recommended, Zero Context Bloat)

### Install Official Agent Skills (Claude Code, Cursor, Codex, Antigravity, Windsurf, OpenCode)

```bash
npx skills add https://open.scenepond.ai
# or directly from GitHub:
npx skills add lingozhi/scenepond-mcp
```

### Install as Claude Code Plugin Marketplace Bundle (Skills + MCP in 1 Command)

```text
/plugin marketplace add lingozhi/scenepond-mcp
/plugin install scenepond@scenepond-marketplace
```

### Install as Google Gemini CLI Extension

```bash
gemini extensions install https://github.com/lingozhi/scenepond-mcp
```

Includes **12 Grade-A specialized Agent Skills** auto-discovered by `skills.sh` (`skills.sh.json`), Context7 (`context7.json`), Cursor (`.cursor-plugin`), Codex (`.codex-plugin`), and Claude Code (`.claude-plugin`):
- **Core Workflows (`4`)**:
  - **`scenepond`** — Unified multimodal CLI workflow (`models` → `schema` → `--dry-run` → `video` / `image` / `director` / `task`).
  - **`landing-page-media-generator`** — Generates palette-matched 2K/4K hero visuals, bento cards, OG banners, and 5s ambient background videos directly into `public/`.
  - **`ai-short-drama-director`** — Two-stage episode pipeline (`Seedance 2.0 Fast $0.0103/s` motion drafts → `Kling 4.5 3×3 9-grid` / `Seedance 2.6` voiced episodes).
  - **`ecommerce-sku-studio`** — Geometry-locked 2K/4K product scene swaps (`$0.02–$0.027/img`) + `45s` spoken lip-sync storefront videos (`$0.0176/s`).
- **Model-Slug Direct Skills (`8`)**:
  - **`seedance-2-6`** — `Seedance 2.6` (`$0.0824/s`), `Seedance 2.6 Flash` (from `$0.0162/s` 480p / `$0.0265/s` 720p), and `Seedance 2.0 Fast` (`$0.0103/s`).
  - **`kling-4-5`** — `Kling 4.5 Preview` (`$0.0353/s` 480p) `3–45s` continuous cinema & borderless `3×3` 9-grid multi-shot storyboards.
  - **`happywan-45s-lipsync`** — `HappyWan · JH` (`$0.0176/s`, `~$0.79` per full `45s` spoken take) & `HappyWan Prime · JH` (`$0.0235/s`).
  - **`gemini-omni-flash-video`** — `Google Gemini Omni Flash v1.2` (`$0.0232/s`, up to 4K, `audio: true`) & Veo 3.1 Preview deprecation migration.
  - **`minimax-h3`** — `MiniMax Hailuo H3 Max Turbo` (`$0.017/s` with native audio) & `H3 Max` (`$0.034/s`).
  - **`flux-3-ltx-2-5-video`** — `FLUX 3 Video Draft` (`$0.0408/s`), `LTX-2.5 Fast/Pro` (`$0.0612–$0.0816/s`, `50fps` camera control), and `Muse Video 2` (`$0.0096/s`).
  - **`nano-banana-3`** — `Google Nano Banana 3` (`$0.027/img`) 1K/2K/4K studio photos & 16-reference geometry-locked edits.
  - **`gpt-image-2-6-recraft-v4`** — `GPT Image 2.6` (`$0.02/img` transparent PNG), `Seedream 5.5` (`$0.02/img`), `Grok Imagine v2.0` (`$0.0272/img`), and `Recraft v4.1 Flash` (`$0.0048/img`, ~210 images/`$1`).

### Install CLI & 1-Click Encrypted Browser Sign-In

```bash
npm install -g scenepond
scenepond auth login
```

`scenepond auth login` generates an ephemeral RSA-2048 OAEP keypair + PKCE `S256` verifier locally, opens `https://open.scenepond.ai/cli/auth`, and decrypts your dedicated revocable API key end-to-end into `~/.config/scenepond/credentials.json` (`0600`). Over SSH/containers, pass `--no-browser` or create a key at [`open.scenepond.ai/en/keys`](https://open.scenepond.ai/en/keys?utm_source=mcp_registry&utm_medium=readme&utm_campaign=scenepond_mcp) and set `SCENEPOND_API_KEY="sk-..."`.

### Progressive CLI Workflow (`models` → `schema` → `--dry-run` → `run`)

Results are pure JSON on `stdout`; progress logs go to `stderr` (pipe directly to `jq`).

```bash
# 1. Discover live models & inspect exact JSON Schema (free, no credentials required)
scenepond models "seedance" --recommended
scenepond schema scenepond-js/seedance-2.6-flash/image-to-video

# 2. Preview normalized request payload with zero charge (--dry-run)
scenepond video --prompt "Neon rainy alley slow dolly-in" --first-frame ./shot1.png --dry-run

# 3. Generate 2K/4K e-commerce lifestyle image (auto-uploads local image for free)
scenepond image --prompt "Place perfume bottle on sunlit marble vanity, keep label 100% intact" \
  --image ./sku.png --resolution 2K --aspect-ratio 9:16 --out ./outputs

# 4. Render voiced 9:16 video & auto-save MP4 locally
scenepond video --prompt "Camera slowly orbits bottle as warm sunlight shifts" \
  --first-frame ./outputs/hero.png --duration 5 --aspect-ratio 9:16 --out ./outputs

# 5. Free task polling / receipt recovery (never re-submit in_progress tasks!)
scenepond task <task_id> --wait 90 --out ./outputs
```

---

## 2. Progressive-Disclosure MCP Server (`v0.2.2`)

Exposes **5 compact, orthogonal tools** (`scenepond_search`, `scenepond_schema`, `scenepond_execute`, `scenepond_task`, `scenepond_account`) with typed **`outputSchema` + `structuredContent`** and `dry_run: true` preview — cutting upfront tool token footprint by ~87% vs monolithic per-model schemas.

### Universal Agent Installer (`npx add-mcp`)

```bash
npx add-mcp https://mcp.scenepond.ai/mcp
```

### OpenAI Codex (`~/.codex/config.toml`)

```toml
[mcp_servers.scenepond]
url = "https://mcp.scenepond.ai/mcp"
bearer_token_env_var = "SCENEPOND_API_KEY"
```

### Claude Desktop / Cursor (`.cursor/mcp.json`)

```json
{
  "mcpServers": {
    "scenepond": {
      "command": "npx",
      "args": ["-y", "scenepond", "mcp"]
    }
  }
}
```

*(Pass `--legacy-tools` or connect to `https://mcp.scenepond.ai/mcp?toolset=legacy` if an existing workflow relies on the v0.1 10-tool names.)*

### Try Online on Glama

Browse the MCP server tools, check its quality score, or test the server online using the [MCP Inspector](https://glama.ai/mcp/inspector) on the [Glama MCP server listing](https://glama.ai/mcp/servers/lingozhi/scenepond-mcp).

---

## 3. Official Zero-Dependency Python SDK & CLI (`python/`)

For Python applications, ComfyUI custom nodes ([`lingozhi/ComfyUI-Scenepond`](https://github.com/lingozhi/ComfyUI-Scenepond)), data pipelines, and `uvx` agent toolchains, use the zero-dependency Python 3.9+ package in [`python/`](./python/README.md):

```bash
pip install scenepond
# or run without installing:
uvx scenepond models seedance
```

```python
from scenepond import ScenepondClient

client = ScenepondClient()  # Reads SCENEPOND_API_KEY or ~/.config/scenepond/credentials.json
preview = client.create_task(
    "scenepond-js/seedance-2.6-flash/text-to-video",
    {"prompt": "Rain-soaked neon street dolly-in with ambient thunder", "duration": 5, "resolution": "480p"},
    dry_run=True,
)
```

- **OpenAPI 3.1 Specification**: `https://open.scenepond.ai/openapi.json`
- **Live Video API Pricing Benchmark Dataset**: `https://open.scenepond.ai/en/benchmarks/ai-video-api-pricing`
- **Subscription Expiry vs Pay-Per-Second Calculator**: `https://open.scenepond.ai/en/benchmarks/subscription-vs-pay-per-second`
- **LLM Documentation Index (`llms.txt`)**: `https://open.scenepond.ai/en/llms.txt`

---

## License

MIT
