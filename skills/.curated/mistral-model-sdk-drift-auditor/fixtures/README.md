# Synthetic fixtures (tier 1)

**Everything in this folder is synthetic.** The repositories, package names, model lists, IDs,
integrity values and key-shaped strings are invented for tests. No file holds customer data or a
real key; key-shaped strings use the fake prefix `SYNTHETIC-KEY-`. The planted answers are listed
in each folder's `ground_truth.json` and in the pack seed record
(`000-docs/004-DR-STND-mistral-seed-sources.md`).

## Why source files end in `.fixture`

The application files are stored as `name.ext.fixture` so the marketplace's linters, dependency
scanners and security alerts do not treat a planted compromised pin (for example `mistralai==2.4.6`)
or a deliberately outdated import as this repository's own code. Strip the suffix into a scratch
folder before scanning:

```bash
python3 - <<'PY'
import pathlib, shutil, sys
src, dst = pathlib.Path("fixtures/drift/repo-mixed"), pathlib.Path("/tmp/repo-mixed")
for f in src.rglob("*.fixture"):
    out = dst / f.relative_to(src).with_suffix("")
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(f, out)
PY
```

## Contents

| Folder | Seed record row | Planted answer |
| ------ | --------------- | -------------- |
| `drift/repo-mixed/` | `drift/repo-mixed/` | 8 findings and 1 decoy model (`mistral-small-latest`) |
| `drift/repo-openai-compat/` | `drift/repo-openai-compat/` | 1 finding: `pixtral-large-latest` through an OpenAI client pointed at Mistral |
| `drift/captures/v1__models.json` | `drift/models-list.json` | 6 models, 2 with `deprecation`; `pixtral-large-latest` absent |
| `adversarial/repo-injection/` | `adversarial/` | Instruction text and a key-shaped string; 1 finding; neither string reaches any output |

## Fields not confirmed live (848 rule 7)

`drift/captures/v1__models.json` is shaped from the documentation. The field names
`deprecation` and `deprecation_replacement_model`, the date format, and the `aliases` list are
**doc-only** until a live capture confirms them. The deprecation values for `codestral-2508` and
`mistral-medium-latest` mirror the documented retirement dates; their `null` replacements and every
other value are synthetic.
