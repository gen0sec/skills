#!/usr/bin/env python3
"""Generate references/operations.md from the public Management API spec.

Usage: gen_operations.py [--spec URL_OR_FILE] [--out PATH]

The spec is the JSON document at /management/v1/openapi.json. GEN0SEC_SPEC_FILE
names a local copy and GEN0SEC_SPEC_URL overrides the URL.
"""

import argparse
import json
import os
import sys
import urllib.request
from pathlib import Path

DEFAULT_SPEC_URL = "https://api.gen0sec.com/management/v1/openapi.json"
DEFAULT_OUT = (
    Path(__file__).resolve().parent.parent
    / "skills"
    / "gen0sec-management-api"
    / "references"
    / "operations.md"
)
METHODS = ("get", "post", "put", "delete", "patch")
HEADER = """\
# Operations

Generated from the public specification by `scripts/gen_operations.py`. Do not
edit by hand. The specification is the source of truth:
https://api.gen0sec.com/management/v1/openapi.json

Every path starts with `/management/v1`. `{workspace_id}` is the workspace UUID
and `{id}` the resource UUID.

`Body` says whether the operation takes a request body. `Headers` lists the
headers it declares (`Idempotency-Key`, `If-Match`). The helper script reads
both columns.
"""


def spec_source():
    return os.environ.get("GEN0SEC_SPEC_FILE") or os.environ.get(
        "GEN0SEC_SPEC_URL", DEFAULT_SPEC_URL
    )


def load_spec(source):
    if source.startswith(("http://", "https://")):
        if not source.startswith("https://"):
            raise ValueError("the spec URL must be https")
        req = urllib.request.Request(source, headers={"User-Agent": "gen0sec-skills"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = resp.read()
    else:
        data = Path(source).read_bytes()
    return json.loads(data)


def dump(spec):
    return json.dumps(spec, sort_keys=True)


def _cell(text):
    return " ".join(str(text).split()).replace("|", "\\|")


def header_names(spec, item, op):
    """The header parameters an operation declares, sorted."""
    names = []
    for param in item.get("parameters", []) + op.get("parameters", []):
        if "$ref" in param:
            node = spec
            for part in param["$ref"].lstrip("#/").split("/"):
                node = node[part]
            param = node
        if param.get("in") == "header":
            names.append(param["name"])
    return sorted(names)


def render(spec):
    groups = {}
    for path, item in spec["paths"].items():
        for method in METHODS:
            op = item.get(method)
            if not op:
                continue
            tag = (op.get("tags") or ["Other"])[0]
            groups.setdefault(tag, []).append((path, method, op))

    out = [HEADER]
    for tag in sorted(groups):
        out.append(f"\n## {tag}\n")
        out.append(
            "| Method | Path | Operation | Permission | Body | Headers | Summary |"
        )
        out.append("|---|---|---|---|---|---|---|")
        rows = sorted(groups[tag], key=lambda r: (r[0], METHODS.index(r[1])))
        for path, method, op in rows:
            perm = op.get("x-required-permission")
            headers = header_names(spec, spec["paths"][path], op)
            out.append(
                "| {} | `{}` | `{}` | {} | {} | {} | {} |".format(
                    method.upper(),
                    path,
                    op.get("operationId", ""),
                    f"`{perm}`" if perm else "see description",
                    "yes" if op.get("requestBody") else "no",
                    ", ".join(f"`{h}`" for h in headers) or "none",
                    _cell(op.get("summary", "")),
                )
            )
    return "\n".join(out) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--spec", default=spec_source())
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    args = parser.parse_args(argv)
    Path(args.out).write_text(render(load_spec(args.spec)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
