import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from helpers import SKILL_DIR

SCRIPT = SKILL_DIR / "scripts" / "g0s_mgmt.py"
KEY = "g0s_SENTINEL_key_9f3a1c7e"
WS = "11111111-2222-4333-8444-555555555555"
RULE = "66666666-7777-4888-8999-aaaaaaaaaaaa"
RULES = f"/management/v1/workspaces/{WS}/waf-rules"
ONE = f"{RULES}/{RULE}"
BATCH = f"/management/v1/workspaces/{WS}/batch"
APPROVE = f"/management/v1/workspaces/{WS}/lateral-detections/{RULE}/approve"


class Stub:
    """A local HTTP server that records requests and answers from a script."""

    def __init__(self, handler=None):
        self.requests = []
        self.handler = handler or self.default
        stub = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def serve(self):
                length = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(length) if length else b""
                split = urlsplit(self.path)
                req = {
                    "method": self.command,
                    "path": split.path,
                    "query": {k: v[0] for k, v in parse_qs(split.query).items()},
                    "headers": {k.lower(): v for k, v in self.headers.items()},
                    "body": body,
                }
                stub.requests.append(req)
                status, headers, payload = stub.handler(req)
                data = b"" if payload is None else json.dumps(payload).encode()
                self.send_response(status)
                for k, v in headers.items():
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            do_GET = do_POST = do_PUT = do_DELETE = serve

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    @staticmethod
    def default(req):
        return 200, {"ETag": '"v1"'}, {"id": RULE, "name": "r"}

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.server.shutdown()
        self.server.server_close()


def run(args, url=None, key=KEY, stdin=None, env=None):
    full_env = {"PATH": os.environ.get("PATH", ""), "HOME": "/nonexistent"}
    if key is not None:
        full_env["GEN0SEC_API_KEY"] = key
    if url is not None:
        full_env["GEN0SEC_API_URL"] = url
    full_env.update(env or {})
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        check=False,
        input=stdin,
        capture_output=True,
        text=True,
        env=full_env,
        timeout=60,
    )


def echoing(req):
    """An API that echoes the Authorization header back, in a problem body."""
    auth = req["headers"].get("authorization", "")
    return (
        422,
        {"Content-Type": "application/problem+json"},
        {
            "status": 422,
            "code": "validation_failed",
            "detail": f"bad request, auth was {auth}",
            "errors": [{"location": "body.name", "message": auth}],
        },
    )


class KeyHandlingTest(unittest.TestCase):
    def test_key_is_sent_as_bearer_and_never_printed(self):
        with Stub() as s:
            r = run(["get", ONE], s.url)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(s.requests[0]["headers"]["authorization"], f"Bearer {KEY}")
        self.assertNotIn(KEY, r.stdout + r.stderr)

    def test_key_never_in_an_error_even_when_the_server_echoes_it(self):
        with Stub(echoing) as s:
            r = run(["get", ONE], s.url)
        self.assertEqual(r.returncode, 1)
        self.assertIn("validation_failed", r.stderr)
        self.assertNotIn(KEY, r.stdout + r.stderr)

    def test_key_never_in_a_successful_body_the_server_echoes(self):
        def echo_ok(req):
            return 200, {}, {"seen": req["headers"].get("authorization")}

        with Stub(echo_ok) as s:
            r = run(["get", ONE], s.url)
        self.assertEqual(r.returncode, 0)
        self.assertNotIn(KEY, r.stdout + r.stderr)

    def test_key_never_in_dry_run_and_nothing_is_sent(self):
        with Stub() as s:
            r = run(
                ["create", RULES, "--data", "-", "--dry-run"],
                s.url,
                stdin='{"name": "x"}',
            )
            sent = len(s.requests)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(sent, 0)
        self.assertNotIn(KEY, r.stdout + r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(out["method"], "POST")
        self.assertTrue(out["url"].endswith(RULES))
        self.assertEqual(out["body"], {"name": "x"})
        self.assertIn("Idempotency-Key", out["headers"])
        self.assertNotIn(KEY, out["headers"]["Authorization"])

    def test_key_never_in_a_usage_error(self):
        r = run(["get", "/management/v1/nope"], "http://127.0.0.1:9")
        self.assertEqual(r.returncode, 2)
        self.assertIn("is not an operation in references/operations.md", r.stderr)
        self.assertNotIn(KEY, r.stdout + r.stderr)

    def test_key_never_in_a_connection_error(self):
        r = run(["get", ONE], "http://127.0.0.1:9")
        self.assertEqual(r.returncode, 1)
        self.assertNotIn(KEY, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_no_key_flag_exists(self):
        r = run(["get", ONE, "--api-key", KEY], "http://127.0.0.1:9")
        self.assertEqual(r.returncode, 2)
        self.assertNotIn(KEY, r.stdout + r.stderr.replace("--api-key", ""))

    def test_missing_key_exits_2(self):
        with Stub() as s:
            r = run(["get", ONE], s.url, key=None)
            self.assertEqual(len(s.requests), 0)
        self.assertEqual(r.returncode, 2)
        self.assertIn("GEN0SEC_API_KEY", r.stderr)

    def test_empty_key_exits_2(self):
        r = run(["get", ONE], "http://127.0.0.1:9", key="  ")
        self.assertEqual(r.returncode, 2)
        self.assertIn("GEN0SEC_API_KEY is not set", r.stderr)


class TransportTest(unittest.TestCase):
    def test_localhost_requests_bypass_a_configured_proxy(self):
        captured = []
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        listener.listen(5)
        listener.settimeout(0.2)
        stop = threading.Event()

        def capture():
            while not stop.is_set():
                try:
                    conn, _ = listener.accept()
                except OSError:
                    continue
                captured.append(conn.recv(4096))
                conn.close()

        thread = threading.Thread(target=capture, daemon=True)
        thread.start()
        proxy = f"http://127.0.0.1:{listener.getsockname()[1]}"
        try:
            with Stub() as s:
                r = run(
                    ["get", ONE, "--timeout", "5"],
                    s.url,
                    env={"http_proxy": proxy, "HTTP_PROXY": proxy},
                )
                seen = len(s.requests)
        finally:
            stop.set()
            thread.join()
            listener.close()
        self.assertEqual(captured, [])
        self.assertEqual(seen, 1)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_redirect_is_refused_and_the_key_is_not_forwarded(self):
        with Stub() as target:

            def redirect(req):
                return 302, {"Location": target.url + "/captured"}, None

            with Stub(redirect) as s:
                r = run(["get", ONE], s.url)
            self.assertEqual(len(target.requests), 0)
        self.assertEqual(r.returncode, 1)
        self.assertIn("redirect", r.stderr.lower())
        self.assertNotIn(KEY, r.stdout + r.stderr)

    def test_redirect_on_a_write_is_refused(self):
        with Stub() as target:

            def redirect(req):
                return 307, {"Location": target.url + "/captured"}, None

            with Stub(redirect) as s:
                r = run(["delete", ONE, "--force"], s.url)
            self.assertEqual(len(target.requests), 0)
        self.assertEqual(r.returncode, 1)

    def test_plain_http_to_a_remote_host_is_refused(self):
        for url in (
            "http://api.gen0sec.com",
            "http://localhost.example.com",
            "http://127.0.0.1.example.com",
            "ftp://127.0.0.1",
            "api.gen0sec.com",
        ):
            r = run(["get", ONE, "--dry-run"], url)
            self.assertEqual(r.returncode, 2, url)
            self.assertNotIn(KEY, r.stdout + r.stderr)

    def test_https_and_localhost_urls_are_accepted(self):
        for url in (
            "https://api.gen0sec.com",
            "http://localhost:8080",
            "http://127.0.0.1:8080",
            "http://[::1]:8080",
        ):
            r = run(["get", ONE, "--dry-run"], url)
            self.assertEqual(r.returncode, 0, f"{url}: {r.stderr}")

    def test_default_base_url(self):
        r = run(["get", ONE, "--dry-run"])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["url"], "https://api.gen0sec.com" + ONE)

    def test_a_path_cannot_change_the_host(self):
        for bad in (
            "https://evil.example.com/management/v1/x",
            "//evil.example.com" + ONE,
            "@evil.example.com" + ONE,
            ONE + "/../../x",
            ONE.replace(RULE, ".."),
            ONE + "/%2e%2e",
            ONE + "?x=1",
            ONE + "#f",
            ONE + "\\x",
            "management/v1/workspaces",
            "/management/v1/workspaces/not-a-path-in-the-spec",
            "/management/v1/workspaces/" + WS + "/unknown-kind",
        ):
            r = run(["get", bad, "--dry-run"])
            self.assertEqual(r.returncode, 2, bad)
            self.assertNotIn(KEY, r.stdout + r.stderr)

    def test_a_path_must_exist_for_the_method(self):
        r = run(["delete", RULES, "--force", "--dry-run"])
        self.assertEqual(r.returncode, 2)
        r = run(["replace", RULES, "--force", "--data", "-", "--dry-run"], stdin="{}")
        self.assertEqual(r.returncode, 2)


class ErrorTest(unittest.TestCase):
    def test_412_is_reported_with_its_code(self):
        def stale(req):
            return (
                412,
                {"Content-Type": "application/problem+json"},
                {"status": 412, "code": "version_conflict", "detail": "stale"},
            )

        with Stub(stale) as s:
            r = run(
                ["replace", ONE, "--data", "-", "--if-match", '"v1"'],
                s.url,
                stdin="{}",
            )
        self.assertEqual(r.returncode, 1)
        self.assertIn("412", r.stderr)
        self.assertIn("version_conflict", r.stderr)

    def test_api_error_prints_the_field_errors(self):
        with Stub(echoing) as s:
            r = run(["get", ONE], s.url)
        self.assertIn("422", r.stderr)
        self.assertIn("body.name", r.stderr)

    def test_a_non_json_error_body_still_reports_the_status(self):
        def html(req):
            return 502, {"Content-Type": "text/html"}, None

        with Stub(html) as s:
            r = run(["get", ONE], s.url)
        self.assertEqual(r.returncode, 1)
        self.assertIn("502", r.stderr)


class ReadTest(unittest.TestCase):
    def test_get_prints_the_body_and_the_etag(self):
        with Stub() as s:
            r = run(["get", ONE, "--query", "a=1", "--query", "b=x y"], s.url)
        out = json.loads(r.stdout)
        self.assertEqual(out["status"], 200)
        self.assertEqual(out["etag"], '"v1"')
        self.assertEqual(out["body"]["id"], RULE)
        self.assertEqual(s.requests[0]["query"], {"a": "1", "b": "x y"})
        self.assertEqual(s.requests[0]["method"], "GET")

    def test_a_bad_query_is_a_usage_error(self):
        r = run(["get", ONE, "--query", "novalue", "--dry-run"])
        self.assertEqual(r.returncode, 2)

    def test_list_follows_the_token_and_keeps_the_filters(self):
        def pages(req):
            tok = req["query"].get("page_token")
            if tok is None:
                return 200, {}, {"items": [1, 2], "next_page_token": "t2"}
            return 200, {}, {"items": [3], "next_page_token": ""}

        with Stub(pages) as s:
            r = run(["list", RULES, "--query", "enabled=true"], s.url)
        out = json.loads(r.stdout)
        self.assertEqual(out["body"]["items"], [1, 2, 3])
        self.assertFalse(out["body"]["truncated"])
        self.assertEqual(len(s.requests), 2)
        self.assertEqual(s.requests[1]["query"]["page_token"], "t2")
        self.assertEqual(s.requests[1]["query"]["enabled"], "true")

    def test_list_stops_at_100_pages(self):
        counter = iter(range(10_000))

        def endless(req):
            return 200, {}, {"items": [0], "next_page_token": f"t{next(counter)}"}

        with Stub(endless) as s:
            r = run(["list", RULES], s.url)
        self.assertEqual(len(s.requests), 100)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertTrue(out["body"]["truncated"])
        self.assertEqual(len(out["body"]["items"]), 100)
        self.assertTrue(out["body"]["next_page_token"])

    def test_list_stops_on_a_repeated_token(self):
        def loop(req):
            return 200, {}, {"items": [0], "next_page_token": "same"}

        with Stub(loop) as s:
            r = run(["list", RULES], s.url)
        self.assertEqual(len(s.requests), 2)
        self.assertEqual(r.returncode, 1)
        self.assertIn("repeat", r.stderr.lower())
        self.assertEqual(len(json.loads(r.stdout)["body"]["items"]), 2)


class WriteTest(unittest.TestCase):
    def test_create_sends_a_fresh_idempotency_key(self):
        with Stub() as s:
            run(["create", RULES, "--data", "-"], s.url, stdin='{"a": 1}')
            run(["create", RULES, "--data", "-"], s.url, stdin='{"a": 1}')
        keys = [q["headers"]["idempotency-key"] for q in s.requests]
        self.assertEqual(len(set(keys)), 2)
        self.assertRegex(keys[0], r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-")
        req = s.requests[0]
        self.assertEqual(req["method"], "POST")
        self.assertEqual(json.loads(req["body"]), {"a": 1})
        self.assertEqual(req["headers"]["content-type"], "application/json")

    def test_create_takes_an_explicit_idempotency_key(self):
        with Stub() as s:
            run(
                ["create", RULES, "--data", "-", "--idempotency-key", "my-key-1"],
                s.url,
                stdin="{}",
            )
        self.assertEqual(s.requests[0]["headers"]["idempotency-key"], "my-key-1")

    def test_create_prints_etag_and_location(self):
        def created(req):
            return 201, {"ETag": '"v7"', "Location": "/x"}, {"id": RULE}

        with Stub(created) as s:
            r = run(["create", RULES, "--data", "-"], s.url, stdin="{}")
        out = json.loads(r.stdout)
        self.assertEqual(
            (out["status"], out["etag"], out["location"]), (201, '"v7"', "/x")
        )

    def test_batch_gets_no_idempotency_key(self):
        batch = f"/management/v1/workspaces/{WS}/batch"
        with Stub() as s:
            run(
                ["create", batch, "--data", "-"],
                s.url,
                stdin='{"operations": [{"method": "POST", "path": "waf-rules"}]}',
            )
        self.assertNotIn("idempotency-key", s.requests[0]["headers"])

    def test_batch_with_put_or_delete_needs_an_if_match_on_each(self):
        bad = (
            {"method": "PUT", "path": f"waf-rules/{RULE}", "body": {}},
            {"method": "DELETE", "path": f"waf-rules/{RULE}"},
            {"method": "DELETE", "path": f"waf-rules/{RULE}", "if_match": ""},
            {"method": "put", "path": f"waf-rules/{RULE}", "body": {}},
        )
        for op in bad:
            good = {"method": "DELETE", "path": "x", "if_match": '"v1"'}
            payload = json.dumps({"operations": [good, op]})
            with Stub() as s:
                r = run(["create", BATCH, "--data", "-"], s.url, stdin=payload)
                self.assertEqual(len(s.requests), 0, op)
            self.assertEqual(r.returncode, 2, op)
            self.assertIn("if_match", r.stderr)

    def test_batch_refuses_blank_wildcard_and_non_string_if_match(self):
        for etag in (" ", "   ", "*", " * ", "\t*", "*\n", "\u3000*\u00a0", 1):
            for method in ("PUT", "DELETE"):
                op = {"method": method, "path": f"waf-rules/{RULE}", "if_match": etag}
                with Stub() as s:
                    r = run(
                        ["create", BATCH, "--data", "-"],
                        s.url,
                        stdin=json.dumps({"operations": [op]}),
                    )
                    self.assertEqual(len(s.requests), 0, (method, etag))
                self.assertEqual(r.returncode, 2, (method, etag))
                self.assertIn("if_match", r.stderr)

    def test_batch_sends_a_real_quoted_etag(self):
        op = {"method": "DELETE", "path": f"waf-rules/{RULE}", "if_match": '"3"'}
        with Stub() as s:
            r = run(
                ["create", BATCH, "--data", "-"],
                s.url,
                stdin=json.dumps({"operations": [op]}),
            )
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(s.requests), 1)

    def test_batch_that_is_not_an_operations_list_is_refused(self):
        for payload in ("{}", "[]", '{"operations": [1]}', '{"operations": {}}'):
            with Stub() as s:
                r = run(["create", BATCH, "--data", "-"], s.url, stdin=payload)
                self.assertEqual(len(s.requests), 0, payload)
            self.assertEqual(r.returncode, 2, payload)

    def test_batch_is_sent_when_every_write_has_an_if_match(self):
        ops = [
            {"method": "POST", "path": "waf-rules", "body": {}},
            {
                "method": "PUT",
                "path": f"waf-rules/{RULE}",
                "if_match": '"a"',
                "body": {},
            },
            {"method": "DELETE", "path": f"waf-rules/{RULE}", "if_match": '"b"'},
        ]
        with Stub() as s:
            r = run(
                ["create", BATCH, "--data", "-"],
                s.url,
                stdin=json.dumps({"operations": ops}),
            )
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(s.requests[0]["body"])["operations"], ops)

    def test_batch_force_allows_writes_without_if_match(self):
        ops = [{"method": "DELETE", "path": f"waf-rules/{RULE}"}]
        with Stub() as s:
            r = run(
                ["create", BATCH, "--data", "-", "--force"],
                s.url,
                stdin=json.dumps({"operations": ops}),
            )
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(s.requests), 1)

    def test_force_is_only_for_the_batch_endpoint(self):
        with Stub() as s:
            r = run(["create", RULES, "--data", "-", "--force"], s.url, stdin="{}")
            self.assertEqual(len(s.requests), 0)
        self.assertEqual(r.returncode, 2)

    def test_an_action_without_a_body_sends_no_body_and_no_idempotency_key(self):
        with Stub() as s:
            r = run(["create", APPROVE], s.url)
        self.assertEqual(r.returncode, 0, r.stderr)
        req = s.requests[0]
        self.assertEqual(req["method"], "POST")
        self.assertEqual(req["body"], b"")
        self.assertNotIn("idempotency-key", req["headers"])
        self.assertNotIn("content-type", req["headers"])

    def test_an_action_refuses_an_idempotency_key(self):
        r = run(["create", APPROVE, "--idempotency-key", "k", "--dry-run"])
        self.assertEqual(r.returncode, 2)

    def test_create_without_data_is_refused_where_a_body_is_needed(self):
        with Stub() as s:
            r = run(["create", RULES], s.url)
            self.assertEqual(len(s.requests), 0)
        self.assertEqual(r.returncode, 2)
        self.assertIn("--data", r.stderr)

    def test_data_from_a_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "b.json"
            f.write_text('{"name": "from-file"}')
            with Stub() as s:
                r = run(["create", RULES, "--data", f"@{f}"], s.url)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(s.requests[0]["body"]), {"name": "from-file"})

    def test_data_must_be_json(self):
        with Stub() as s:
            r = run(["create", RULES, "--data", "-"], s.url, stdin="{not json")
            self.assertEqual(len(s.requests), 0)
        self.assertEqual(r.returncode, 2)

    def test_replace_sends_if_match(self):
        with Stub() as s:
            r = run(
                ["replace", ONE, "--data", "-", "--if-match", '"v1"'], s.url, stdin="{}"
            )
        self.assertEqual(r.returncode, 0, r.stderr)
        req = s.requests[0]
        self.assertEqual(req["method"], "PUT")
        self.assertEqual(req["headers"]["if-match"], '"v1"')

    def test_delete_sends_if_match_and_handles_204(self):
        def gone(req):
            return 204, {}, None

        with Stub(gone) as s:
            r = run(["delete", ONE, "--if-match", '"v1"'], s.url)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(s.requests[0]["method"], "DELETE")
        self.assertEqual(s.requests[0]["headers"]["if-match"], '"v1"')
        self.assertEqual(json.loads(r.stdout)["status"], 204)

    def test_force_sends_no_if_match(self):
        with Stub() as s:
            run(["delete", ONE, "--force"], s.url)
        self.assertNotIn("if-match", s.requests[0]["headers"])

    def test_replace_and_delete_are_refused_without_if_match_or_force(self):
        with Stub() as s:
            r1 = run(["replace", ONE, "--data", "-"], s.url, stdin="{}")
            r2 = run(["delete", ONE], s.url)
            self.assertEqual(len(s.requests), 0)
        self.assertEqual((r1.returncode, r2.returncode), (2, 2))

    def test_a_blank_or_wildcard_if_match_is_refused_and_nothing_is_sent(self):
        for etag in ("", " ", "   ", "\t", "*", " * "):
            with Stub() as s:
                r1 = run(["delete", ONE, "--if-match", etag], s.url)
                r2 = run(
                    ["replace", ONE, "--data", "-", "--if-match", etag],
                    s.url,
                    stdin="{}",
                )
                self.assertEqual(len(s.requests), 0, repr(etag))
            self.assertEqual((r1.returncode, r2.returncode), (2, 2), repr(etag))
            self.assertIn("ETag", r1.stderr)
            self.assertIn("--force", r1.stderr)

    def test_data_on_a_bodiless_action_is_refused(self):
        with Stub() as s:
            r = run(["create", APPROVE, "--data", "-"], s.url, stdin="{}")
            self.assertEqual(len(s.requests), 0)
        self.assertEqual(r.returncode, 2)

    def test_if_match_and_force_together_are_refused(self):
        r = run(["delete", ONE, "--force", "--if-match", '"v1"', "--dry-run"])
        self.assertEqual(r.returncode, 2)

    def test_dry_run_of_a_write_sends_nothing(self):
        with Stub() as s:
            r = run(["delete", ONE, "--if-match", '"v1"', "--dry-run"], s.url)
            self.assertEqual(len(s.requests), 0)
        out = json.loads(r.stdout)
        self.assertEqual(out["method"], "DELETE")
        self.assertEqual(out["headers"]["If-Match"], '"v1"')


if __name__ == "__main__":
    unittest.main()
