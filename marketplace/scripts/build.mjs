#!/usr/bin/env node
import { spawnSync } from 'node:child_process';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = dirname(fileURLToPath(import.meta.url));
const repoRoot = resolve(__dirname, '..', '..');

function run(label, command, args) {
  const result = spawnSync(command, args, {
    stdio: 'inherit',
    env: process.env
  });

  if (result.error) {
    console.error(`[${label}] Failed to spawn: ${result.error.message}`);
    process.exit(1);
  }

  if (result.status !== 0) {
    process.exit(result.status ?? 1);
  }
}

run('skills:generate', 'node', ['scripts/discover-skills.mjs']);
run('readme:extract', 'node', ['scripts/extract-readme-sections.mjs']);
run('catalog:sync', 'node', ['scripts/sync-catalog.mjs']);
run('search:generate', 'node', ['scripts/generate-unified-search.mjs']);
run('cowork:zips', 'node', [resolve(repoRoot, 'scripts/build-cowork-zips.mjs')]);
run('cowork:validate', 'node', [resolve(repoRoot, 'scripts/validate-cowork-manifest.mjs')]);
run('cowork:sboms', 'node', [resolve(repoRoot, 'scripts/validate-cowork-sboms.mjs')]);
run('cowork:receipt', 'node', [resolve(repoRoot, 'scripts/build-cowork-receipt.mjs')]);

// Project the large generated data files into public/data/ so Astro serves them
// as static assets at runtime. src/data/ stays canonical; public/data/ is an
// untracked, deterministically-regenerated projection (see copy-public-data.mjs).
run('data:copy', 'node', [resolve(__dirname, 'copy-public-data.mjs')]);

run('astro build', 'astro', ['build']);

// The sitemap lists the pages that were just built and declare themselves
// canonical, so it runs last and reads dist/.
run('sitemap:build', 'node', [resolve(__dirname, 'build-sitemap.mjs')]);
