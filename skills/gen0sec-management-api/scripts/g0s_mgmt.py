#!/usr/bin/env python3
"""Call the Gen0Sec Management API from the command line.

The API key is read only from the environment variable GEN0SEC_API_KEY.
GEN0SEC_API_URL sets the base URL (default https://api.gen0sec.com).

Exit codes: 0 success, 1 API or network error, 2 usage or environment error.
Standard library only.
"""

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

VERSION = "0.2.0"
DEFAULT_URL = "https://api.gen0sec.com"
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
MAX_PAGES = 100
MAX_RESPONSE = 16 * 1024 * 1024
MAX_BODY = 4 * 1024 * 1024
OPERATIONS_MD = Path(__file__).resolve().parent.parent / "references" / "operations.md"
OPERATION_ROW = re.compile(
    r"^\|\s*(GET|POST|PUT|DELETE)\s*\|\s*`([^`]+)`\s*\|\s*`([^`]+)`\s*\|"
    r"[^|]*\|\s*(yes|no)\s*\|([^|]*)\|"
)
SEGMENT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._~-]*$")
QUERY_KEY = re.compile(r"^[A-Za-z0-9_.\[\]-]+$")


class UsageError(Exception):
    """A mistake in the arguments or the environment (exit 2)."""


class ApiError(Exception):
    """A failure while talking to the API (exit 1)."""


class RedirectRefused(ApiError):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise RedirectRefused(
            f"the server answered with a redirect (HTTP {code}); redirects are refused"
        )


def redact(text, key):
    return text.replace(key, "[redacted]") if key else text


def read_key():
    key = os.environ.get("GEN0SEC_API_KEY", "").strip()
    if not key:
        raise UsageError(
            "GEN0SEC_API_KEY is not set. Set it in your shell; this script never "
            "takes the key as an argument or a prompt."
        )
    if not key.isascii() or not key.isprintable() or " " in key:
        raise UsageError("GEN0SEC_API_KEY holds characters that cannot go in a header.")
    return key


def base_url():
    url = os.environ.get("GEN0SEC_API_URL", "").strip() or DEFAULT_URL
    parts = urllib.parse.urlsplit(url)
    host = parts.hostname or ""
    secure = parts.scheme == "https" and host
    local = parts.scheme == "http" and host in LOCAL_HOSTS
    if not (secure or local):
        raise UsageError(
            "GEN0SEC_API_URL must be an https URL (http is allowed only for "
            "localhost, 127.0.0.1 and ::1)."
        )
    if parts.username or parts.password or parts.query or parts.fragment:
        raise UsageError(
            "GEN0SEC_API_URL must not hold credentials, a query or a fragment."
        )
    return url.rstrip("/"), host in LOCAL_HOSTS


def operations():
    """Return {method: [(path segments, facts)]} from references/operations.md.

    The facts are the operation id, whether it takes a body and the headers it
    declares.
    """
    try:
        text = OPERATIONS_MD.read_text(encoding="utf-8")
    except OSError as exc:
        raise UsageError(f"cannot read {OPERATIONS_MD}: {exc.strerror}") from None
    ops = {}
    for line in text.splitlines():
        match = OPERATION_ROW.match(line)
        if match:
            facts = {
                "operation": match.group(3),
                "body": match.group(4) == "yes",
                "headers": set(re.findall(r"`([^`]+)`", match.group(5))),
            }
            ops.setdefault(match.group(1), []).append(
                (match.group(2).split("/"), facts)
            )
    if not ops:
        raise UsageError(f"{OPERATIONS_MD} lists no operations")
    return ops


def check_path(path, method):
    """Return the facts of the documented operation that matches, or refuse."""
    if not path.startswith("/management/v1/") or path.endswith("/"):
        raise UsageError(
            "PATH must start with /management/v1/ and name an API resource."
        )
    segments = path.split("/")
    for seg in segments[1:]:
        if seg in (".", "..") or not SEGMENT.match(seg):
            raise UsageError(f"PATH has an invalid segment: {seg!r}")
    for template, facts in operations().get(method, []):
        if len(template) == len(segments) and all(
            t == s or (t.startswith("{") and t.endswith("}"))
            for t, s in zip(template, segments)
        ):
            return facts
    raise UsageError(
        f"{method} {path} is not an operation in references/operations.md."
    )


def parse_query(pairs):
    query = []
    for pair in pairs or []:
        name, sep, value = pair.partition("=")
        if not sep or not QUERY_KEY.match(name):
            raise UsageError(f"--query needs key=value, got {pair!r}")
        query.append((name, value))
    return query


def read_data(spec):
    try:
        if spec == "-":
            raw = sys.stdin.read(MAX_BODY + 1)
        elif spec.startswith("@") and len(spec) > 1:
            with open(spec[1:], encoding="utf-8") as fh:
                raw = fh.read(MAX_BODY + 1)
        else:
            raise UsageError("--data takes @file or - (standard input).")
    except OSError as exc:
        raise UsageError(f"cannot read the data: {exc.strerror}") from None
    if len(raw) > MAX_BODY:
        raise UsageError("the data is too large.")
    try:
        return json.loads(raw)
    except ValueError as exc:
        raise UsageError(f"the data is not valid JSON: {exc}") from None


def header_value(value, what):
    if not value or not value.isascii() or not value.isprintable():
        raise UsageError(f"{what} must be printable ASCII.")
    return value


def usable_etag(value):
    """The server treats a blank or `*` If-Match as unconditional, so refuse both."""
    return isinstance(value, str) and value.strip() not in ("", "*")


class Client:
    def __init__(self, args, need_key):
        self.base, local = base_url()
        self.key = read_key() if need_key else None
        self.timeout = args.timeout
        handlers = [NoRedirect()]
        if local:
            handlers.append(urllib.request.ProxyHandler({}))
        self.opener = urllib.request.build_opener(*handlers)

    def url(self, path, query):
        url = self.base + path
        return url + "?" + urllib.parse.urlencode(query) if query else url

    def headers(self, extra, body):
        headers = {"Accept": "application/json", "User-Agent": f"g0s-mgmt/{VERSION}"}
        if body is not None:
            headers["Content-Type"] = "application/json"
        headers.update(extra)
        return headers

    def send(self, method, path, query, body, extra):
        data = None if body is None else json.dumps(body).encode()
        headers = self.headers(extra, body)
        headers["Authorization"] = f"Bearer {self.key}"
        req = urllib.request.Request(
            self.url(path, query), data=data, method=method, headers=headers
        )
        try:
            with self.opener.open(req, timeout=self.timeout) as resp:
                return resp.status, resp.headers, resp.read(MAX_RESPONSE)
        except urllib.error.HTTPError as exc:
            return exc.code, exc.headers, exc.read(MAX_RESPONSE)
        except RedirectRefused:
            raise
        except urllib.error.URLError as exc:
            raise ApiError(f"cannot reach the API: {exc.reason}") from None
        except OSError as exc:
            raise ApiError(f"cannot reach the API: {exc}") from None


def parse_json(raw):
    if not raw:
        return None
    try:
        return json.loads(raw)
    except ValueError:
        return None


def problem_text(status, raw):
    body = parse_json(raw)
    if not isinstance(body, dict):
        return f"HTTP {status}"
    lines = [
        f"HTTP {status} {body.get('code', 'unknown')}: {body.get('detail', '')}".rstrip(
            ": "
        )
    ]
    errors = body.get("errors")
    if isinstance(errors, list):
        for item in errors:
            if isinstance(item, dict):
                lines.append(f"  {item.get('location', '')}: {item.get('message', '')}")
    return "\n".join(lines)


def call(client, method, path, query=(), body=None, extra=None):
    """Send one request; return the envelope. Raise ApiError on HTTP >= 400."""
    status, headers, raw = client.send(method, path, query, body, extra or {})
    if status >= 400:
        raise ApiError(problem_text(status, raw))
    envelope = {"status": status}
    for name in ("etag", "location"):
        if headers.get(name):
            envelope[name] = headers[name]
    parsed = parse_json(raw)
    if raw and parsed is None:
        raise ApiError(f"HTTP {status}: the response is not JSON")
    envelope["body"] = parsed
    return envelope


def dry_run(client, method, path, query, body, extra):
    headers = client.headers(extra, body)
    headers["Authorization"] = "Bearer [redacted]"
    return {
        "method": method,
        "url": client.url(path, query),
        "headers": headers,
        "body": body,
    }


def do_list(client, path, query):
    items, seen, token, pages = [], set(), None, 0
    stopped_on_repeat = False
    while True:
        page_query = list(query) + ([("page_token", token)] if token else [])
        env = call(client, "GET", path, page_query)
        pages += 1
        body = env["body"]
        if not isinstance(body, dict) or not isinstance(body.get("items"), list):
            return env, False
        items.extend(body["items"])
        token = body.get("next_page_token") or None
        if not token:
            break
        if token in seen:
            stopped_on_repeat = True
            sys.stderr.write("error: the API repeated a page token; stopping\n")
            break
        seen.add(token)
        if pages >= MAX_PAGES:
            sys.stderr.write(f"warning: stopped after {MAX_PAGES} pages; more remain\n")
            break
    out = {
        "status": 200,
        "body": {"items": items, "next_page_token": token, "truncated": bool(token)},
    }
    return out, stopped_on_repeat


class Parser(argparse.ArgumentParser):
    """An argument parser whose errors never echo the key, if it was typed."""

    def error(self, message):
        key = os.environ.get("GEN0SEC_API_KEY", "").strip()
        self.print_usage(sys.stderr)
        self.exit(2, redact(f"{self.prog}: error: {message}", key) + "\n")


def emit(value):
    key = os.environ.get("GEN0SEC_API_KEY", "").strip()
    print(redact(json.dumps(value, indent=2), key))


def build_parser():
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--dry-run", action="store_true", help="print the request, send nothing"
    )
    common.add_argument(
        "--timeout", type=float, default=30.0, help="seconds (default 30)"
    )

    parser = Parser(
        prog="g0s_mgmt.py",
        description=(
            "Gen0Sec Management API helper. Key: GEN0SEC_API_KEY. "
            f"Base URL: GEN0SEC_API_URL (default {DEFAULT_URL}). "
            "Exit codes: 0 ok, 1 API or network error, 2 usage or environment error."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    def add(name, help_text, data=False, guard=False, query=False):
        p = sub.add_parser(name, parents=[common], help=help_text)
        p.add_argument("path", metavar="PATH", help="API path, /management/v1/...")
        if query:
            p.add_argument(
                "--query", action="append", metavar="K=V", help="query parameter"
            )
        if data:
            p.add_argument(
                "--data",
                required=data == "required",
                metavar="@FILE|-",
                help="JSON body",
            )
        if guard:
            g = p.add_mutually_exclusive_group(required=True)
            g.add_argument("--if-match", metavar="ETAG", help="the ETag you read")
            g.add_argument(
                "--force", action="store_true", help="write without If-Match"
            )
        return p

    add("get", "read one resource or a collection page", query=True)
    add("list", "read every page of a collection", query=True)
    create = add("create", "create a resource or run an action (POST)", data="optional")
    create.add_argument("--idempotency-key", metavar="KEY", help="default: a new UUID")
    create.add_argument(
        "--force",
        action="store_true",
        help="batch only: allow PUT and DELETE operations without if_match",
    )
    add("replace", "replace a resource (PUT)", data="required", guard=True)
    add("delete", "delete a resource", guard=True)
    return parser


METHODS = {
    "get": "GET",
    "list": "GET",
    "create": "POST",
    "replace": "PUT",
    "delete": "DELETE",
}


def check_batch(body):
    """Refuse a batch whose PUT or DELETE operations lack a non-empty if_match."""
    operations = body.get("operations") if isinstance(body, dict) else None
    if not isinstance(operations, list):
        raise UsageError(
            "the batch body must be an object with an operations list "
            "(use --force to send it anyway)."
        )
    for index, op in enumerate(operations):
        if not isinstance(op, dict):
            raise UsageError(
                f"batch operation {index} is not an object (use --force to send it anyway)."
            )
        method = str(op.get("method", "")).upper()
        if method in ("PUT", "DELETE") and not usable_etag(op.get("if_match")):
            raise UsageError(
                f"batch operation {index} ({method}) has no usable if_match "
                "(missing, blank or *). GET the resource and send its ETag as "
                "if_match, or pass --force to overwrite on purpose."
            )


def run(args):
    method = METHODS[args.command]
    facts = check_path(args.path, method)
    query = parse_query(getattr(args, "query", None))
    data = getattr(args, "data", None)
    if args.command == "create" and facts["body"] and data is None:
        raise UsageError("this operation needs a body: pass --data @FILE or -.")
    if args.command == "create" and data is not None and not facts["body"]:
        raise UsageError("this operation takes no body: drop --data.")
    body = read_data(data) if data is not None else None
    extra = {}
    if args.command == "create":
        is_batch = facts["operation"] == "apply-batch"
        if args.force and not is_batch:
            raise UsageError("--force on create is only for the batch endpoint.")
        if is_batch and not args.force:
            check_batch(body)
        if "Idempotency-Key" in facts["headers"]:
            extra["Idempotency-Key"] = header_value(
                args.idempotency_key or str(uuid.uuid4()), "the Idempotency-Key"
            )
            if len(extra["Idempotency-Key"]) > 255:
                raise UsageError("the Idempotency-Key is longer than 255 characters.")
        elif args.idempotency_key:
            raise UsageError("this operation does not accept an Idempotency-Key.")
    if getattr(args, "if_match", None) is not None:
        if not usable_etag(args.if_match):
            raise UsageError(
                "the ETag is blank or *, which the server treats as no check. GET "
                "the resource for its ETag, or use --force to overwrite on purpose."
            )
        extra["If-Match"] = header_value(args.if_match, "the ETag")

    client = Client(args, need_key=not args.dry_run)
    if args.dry_run:
        print(
            json.dumps(dry_run(client, method, args.path, query, body, extra), indent=2)
        )
        return 0, client
    if args.command == "list":
        env, failed = do_list(client, args.path, query)
        emit(env)
        return (1 if failed else 0), client
    env = call(client, method, args.path, query, body, extra)
    emit(env)
    return 0, client


def main(argv=None):
    args = build_parser().parse_args(argv)
    key = os.environ.get("GEN0SEC_API_KEY", "").strip()
    try:
        code, _ = run(args)
        return code
    except UsageError as exc:
        sys.stderr.write(redact(f"error: {exc}", key) + "\n")
        return 2
    except ApiError as exc:
        sys.stderr.write(redact(f"error: {exc}", key) + "\n")
        return 1
    except Exception as exc:  # noqa: BLE001
        sys.stderr.write(redact(f"error: unexpected {type(exc).__name__}", key) + "\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
