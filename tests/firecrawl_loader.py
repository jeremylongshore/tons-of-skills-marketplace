"""Load a Firecrawl skill script together with the client bundled beside it, when it has one."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

PACK = Path(__file__).resolve().parents[1] / "plugins/saas-packs/firecrawl-pack"
API = "firecrawl_api"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_script(skill: str, script: str):
    folder = PACK / "skills" / skill / "scripts"
    if not (folder / f"{API}.py").is_file():
        return _load(f"firecrawl_{script}", folder / f"{script}.py")
    # Scripts may import the client lazily, so it stays registered. Every copy is byte-identical.
    if API not in sys.modules:
        sys.modules[API] = _load(API, folder / f"{API}.py")
    return _load(f"firecrawl_{script}", folder / f"{script}.py")


def fixtures(skill: str) -> Path:
    return PACK / "skills" / skill / "fixtures"


def run_json(module, capsys, *args, **kwargs):
    code = module.main(["--json", *map(str, args)], **kwargs)
    return code, json.loads(capsys.readouterr().out)
