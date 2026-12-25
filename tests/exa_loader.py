"""Load an Exa skill script together with the client bundled beside it."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

PACK = Path(__file__).resolve().parents[1] / "plugins/saas-packs/exa-pack"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_script(skill: str, script: str):
    folder = PACK / "skills" / skill / "scripts"
    before = sys.modules.get("exa_api")
    sys.modules["exa_api"] = _load("exa_api", folder / "exa_api.py")
    try:
        return _load(f"exa_{script}", folder / f"{script}.py")
    finally:
        if before is None:
            del sys.modules["exa_api"]
        else:
            sys.modules["exa_api"] = before
