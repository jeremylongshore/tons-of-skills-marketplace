# Fonts served by this site

Both families are served from this directory. The site makes no request to a font host.

| File | Family | Axis | Source package | SHA-256 |
| --- | --- | --- | --- | --- |
| `ibm-plex-sans-latin-wght-normal.woff2` | IBM Plex Sans | weight 100 to 700 | `@fontsource-variable/ibm-plex-sans@5.3.1` | `e2291e842cf5af167122a22881a740c7f2dda7716f1e8cd76680264f4a859470` |
| `ibm-plex-sans-latin-wght-italic.woff2` | IBM Plex Sans Italic | weight 100 to 700 | `@fontsource-variable/ibm-plex-sans@5.3.1` | `4363757d2695c7633f98472855849f7c30528eba869d7968ee35b58c87cf14c1` |
| `jetbrains-mono-latin-wght-normal.woff2` | JetBrains Mono | weight 100 to 800 | `@fontsource-variable/jetbrains-mono@5.3.1` | `18be452724bfdc236c074ca94a249a7f41a86752c7d04ab258ce9ed5651f6a7e` |

Each file is the Latin subset, copied unmodified from the package's `files/` directory. Both
families are licensed under the SIL Open Font License 1.1; the licence texts shipped with the
packages are beside this file (`OFL-IBM-Plex-Sans.txt`, `OFL-JetBrains-Mono.txt`).

The `@font-face` rules and the metric-matched fallback faces are in `src/styles/tokens.css`.
`scripts/site-fonts.test.mjs` checks these hashes and that no page asks another host for a font.
