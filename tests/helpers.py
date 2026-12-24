"""Shared test helpers: paths, the spec loader and the doc scanners."""

import os
import re
import sys
import unittest
import urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import gen_operations

SKILLS_DIR = ROOT / "skills"
SKILL_DIR = SKILLS_DIR / "gen0sec-management-api"
SKILL_MD = SKILL_DIR / "SKILL.md"
REFERENCES = SKILL_DIR / "references"
OPERATIONS_MD = REFERENCES / "operations.md"

_cache = {}


def load_spec():
    """Return the spec, or raise SkipTest offline outside CI.

    In CI (CI=true) a spec that cannot be loaded is an error, never a skip.
    Locally only a network failure skips; an HTTP error or a bad document fails.
    """
    if "spec" not in _cache:
        try:
            _cache["spec"] = gen_operations.load_spec(gen_operations.spec_source())
        except Exception as exc:  # noqa: BLE001
            _cache["spec"] = exc
    spec = _cache["spec"]
    if isinstance(spec, Exception):
        if os.environ.get("CI") == "true":
            raise AssertionError(f"cannot load the spec in CI: {spec}")
        offline = isinstance(spec, OSError) and not isinstance(
            spec, urllib.error.HTTPError
        )
        if not offline:
            raise AssertionError(f"cannot load the spec: {spec}")
        raise unittest.SkipTest(f"offline, spec unavailable: {spec}")
    return spec


def doc_files():
    """SKILL.md and the hand-written references (operations.md is generated)."""
    files = [SKILL_MD]
    files += sorted(p for p in REFERENCES.glob("*.md") if p.name != "operations.md")
    return files


def norm_path(path):
    """Replace every {placeholder} and $VARIABLE so paths compare by shape."""
    return re.sub(r"\{[^}]*\}|\$[A-Z_]+", "{}", path.rstrip("/"))


PATH_RE = re.compile(r"/management/v1/[A-Za-z0-9_\-./{}$]*")
PERMISSION_RE = re.compile(r"\b([a-z_]+:(?:read|write|delete))\b")
STATUS_CODE_RE = re.compile(r"\b[45]\d\d\s+`?([a-z]+(?:_[a-z]+)+)`?")
