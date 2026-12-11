#!/usr/bin/env node
/** Keep installed Skill Creator document templates aligned with their canonical source. */
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const COPIES = [
  ['PRD.md', 'prd-template.md'],
  ['ADR.md', 'ard-template.md'],
];
const DESTINATION = 'plugins/skill-enhancers/skill-creator/skills/skill-creator/references';

export function syncTemplates(root, { check = false } = {}) {
  // Read both sources before writing anything: a missing canonical input is an error.
  const entries = COPIES.map(([source, destination]) => {
    const canonical = `templates/skill-docs/${source}`;
    return {
      destination: path.join(root, DESTINATION, destination),
      content:
        `<!-- Generated from ${canonical}; edit that source, then run scripts/sync-skill-doc-templates.mjs. -->\n\n` +
        fs.readFileSync(path.join(root, canonical), 'utf8'),
    };
  });
  const drift = entries.filter(
    ({ destination, content }) =>
      !fs.existsSync(destination) || fs.readFileSync(destination, 'utf8') !== content,
  );
  if (!check) {
    for (const { destination, content } of drift) {
      fs.mkdirSync(path.dirname(destination), { recursive: true });
      fs.writeFileSync(destination, content);
    }
  }
  return drift.map(({ destination }) => path.relative(root, destination));
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const args = process.argv.slice(2);
  if (args.some((arg) => arg !== '--check')) {
    console.error('Usage: node scripts/sync-skill-doc-templates.mjs [--check]');
    process.exitCode = 2;
  } else {
    try {
      const check = args.includes('--check');
      const drift = syncTemplates(ROOT, { check });
      for (const filename of drift) console.log(`${check ? 'DRIFT' : 'UPDATED'}: ${filename}`);
      if (check && drift.length) process.exitCode = 1;
      else console.log('Skill Creator PRD/architecture templates match canonical sources.');
    } catch (error) {
      console.error(`Document template sync failed: ${error.message}`);
      process.exitCode = 1;
    }
  }
}
