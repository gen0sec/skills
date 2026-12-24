import os
import re
import tempfile
import unittest
from pathlib import Path

import helpers
from helpers import REFERENCES, SKILL_DIR, SKILL_MD, SKILLS_DIR, doc_files, norm_path

import gen_operations  # isort: skip  (helpers puts scripts/ on sys.path)

# Documented in errors.md from the API's public behaviour. The spec names
# only some codes; TestProblemCodes keeps this list honest.
RUNTIME_CODES = {
    "bad_request",
    "unauthenticated",
    "payment_required",
    "forbidden",
    "missing_permission",
    "scope_mismatch",
    "plan_feature_missing",
    "plan_limit_reached",
    "not_found",
    "already_exists",
    "idempotency_key_reused",
    "rate_limited",
    "internal_error",
    "service_unavailable",
    "request_too_large",
    "unsupported_media_type",
    "method_not_allowed",
}
# Served by the API but not operations in the spec's path list.
SPEC_DOCUMENTS = {"/management/v1/openapi.yaml", "/management/v1/openapi.json"}
ALLOWED_HOSTS = {"api.gen0sec.com", "www.rfc-editor.org", "github.com", "gen0sec.com"}


def parse_frontmatter(text):
    match = re.match(r"---\n(.*?)\n---\n(.*)\Z", text, re.DOTALL)
    if not match:
        raise AssertionError("SKILL.md has no frontmatter")
    meta = {}
    for line in match.group(1).splitlines():
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip().strip("\"'")
    return meta, match.group(2)


class FrontmatterTest(unittest.TestCase):
    """Every skill under skills/ has valid frontmatter."""

    def skills(self):
        dirs = sorted(p for p in SKILLS_DIR.iterdir() if p.is_dir())
        self.assertTrue(dirs)
        return dirs

    def parsed(self, skill):
        md = skill / "SKILL.md"
        self.assertTrue(md.is_file(), f"missing {md}")
        return parse_frontmatter(md.read_text())

    def test_name_matches_directory(self):
        for skill in self.skills():
            meta, _ = self.parsed(skill)
            self.assertEqual(meta["name"], skill.name)
            self.assertRegex(meta["name"], r"^[a-z0-9-]{1,64}$")

    def test_description(self):
        for skill in self.skills():
            desc = self.parsed(skill)[0]["description"]
            self.assertTrue(desc, skill.name)
            self.assertLessEqual(len(desc), 1024, skill.name)
            self.assertNotIn("<", desc, skill.name)
            self.assertRegex(desc, r"(?i)\buse when\b|\bwhen\b", skill.name)

    def test_only_known_keys(self):
        for skill in self.skills():
            self.assertLessEqual(set(self.parsed(skill)[0]), {"name", "description"})

    def test_body_is_under_500_lines(self):
        for skill in self.skills():
            self.assertLess(len(self.parsed(skill)[1].splitlines()), 500, skill.name)

    def test_the_management_api_skill_keeps_its_name(self):
        self.assertEqual(self.parsed(SKILL_DIR)[0]["name"], "gen0sec-management-api")


class LinksTest(unittest.TestCase):
    def setUp(self):
        self.assertTrue(SKILL_MD.is_file(), f"missing {SKILL_MD}")

    def test_skill_links_resolve(self):
        links = re.findall(r"\]\((references/[^)#]+)", SKILL_MD.read_text())
        self.assertTrue(links)
        for link in links:
            self.assertTrue((SKILL_DIR / link).is_file(), link)

    def test_every_reference_is_linked_from_skill(self):
        text = SKILL_MD.read_text()
        for ref in REFERENCES.glob("*.md"):
            self.assertIn(f"references/{ref.name}", text, ref.name)

    def test_references_are_one_level_deep(self):
        for ref in REFERENCES.glob("*.md"):
            self.assertNotRegex(
                ref.read_text(), r"\]\([^)]*\.md", f"{ref.name} links to a file"
            )


class DisclosureTest(unittest.TestCase):
    def test_hosts_are_public(self):
        for path in doc_files() + [helpers.OPERATIONS_MD]:
            self.assertTrue(path.is_file(), f"missing {path}")
            for host in re.findall(r"https?://([A-Za-z0-9.\-]+)", path.read_text()):
                self.assertIn(host, ALLOWED_HOSTS, f"{path.name}: {host}")

    def test_no_inline_credentials(self):
        for path in doc_files():
            text = path.read_text()
            for match in re.findall(r"Bearer\s+(\S+)", text):
                self.assertTrue(
                    match.startswith(("$", "<")) or match == "<key>",
                    f"{path.name}: Bearer {match}",
                )

    def test_skill_never_asks_for_the_key(self):
        text = SKILL_MD.read_text()
        self.assertIn("GEN0SEC_API_KEY", text)
        self.assertRegex(text, r"(?i)never ask")


class SpecTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec = helpers.load_spec()

    def spec_paths(self):
        return {norm_path(p) for p in self.spec["paths"]}

    def named_paths(self, files=None):
        found = []
        for path in files or doc_files():
            for match in helpers.PATH_RE.findall(path.read_text()):
                found.append((path.name, match.rstrip(".,;:")))
        return found

    def test_every_path_exists_in_the_spec(self):
        known = self.spec_paths()
        named = self.named_paths()
        self.assertTrue(named)
        for name, path in named:
            if path in SPEC_DOCUMENTS or path.rstrip("/") == "/management/v1":
                continue
            self.assertIn(norm_path(path), known, f"{name}: {path}")

    def test_paths_check_catches_a_fake_path(self):
        self.assertNotIn(
            norm_path("/management/v1/workspaces/{workspace_id}/nope"),
            self.spec_paths(),
        )

    def test_every_permission_exists_in_the_spec(self):
        known = set()
        for item in self.spec["paths"].values():
            for op in item.values():
                if isinstance(op, dict) and op.get("x-required-permission"):
                    known.add(op["x-required-permission"])
        self.assertTrue(known)
        for path in doc_files():
            for perm in helpers.PERMISSION_RE.findall(path.read_text()):
                self.assertIn(perm, known, f"{path.name}: {perm}")

    def test_operations_are_current(self):
        rendered = gen_operations.render(self.spec)
        if os.environ.get("UPDATE_SKILL_OPS") == "1":
            helpers.OPERATIONS_MD.write_text(rendered)
        self.assertTrue(helpers.OPERATIONS_MD.is_file(), "missing operations.md")
        self.assertEqual(
            helpers.OPERATIONS_MD.read_text(),
            rendered,
            "operations.md is stale; run UPDATE_SKILL_OPS=1 make test",
        )


class ProblemCodesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec_text = gen_operations.dump(helpers.load_spec())

    def named_codes(self):
        codes = set()
        for path in doc_files():
            text = path.read_text()
            codes |= set(helpers.STATUS_CODE_RE.findall(text))
            if path.name == "errors.md":
                codes |= set(
                    re.findall(r"^\|\s*`([a-z]+(?:_[a-z]+)+)`", text, re.MULTILINE)
                )
        return codes

    def test_every_code_is_in_the_spec_or_documented_as_runtime(self):
        codes = self.named_codes()
        self.assertIn("version_conflict", codes)
        for code in codes:
            in_spec = re.search(rf"\b{code}\b", self.spec_text) is not None
            self.assertTrue(in_spec or code in RUNTIME_CODES, f"unknown code {code}")

    def test_runtime_list_has_no_code_the_spec_now_names(self):
        for code in RUNTIME_CODES:
            self.assertIsNone(
                re.search(rf"\b{code}\b", self.spec_text),
                f"{code} is in the spec now: move it out of RUNTIME_CODES",
            )

    def test_errors_md_lists_every_runtime_code(self):
        text = (REFERENCES / "errors.md").read_text()
        for code in RUNTIME_CODES | {
            "version_conflict",
            "validation_failed",
            "conflict",
        }:
            self.assertIn(f"`{code}`", text, code)

    def test_a_fake_code_is_caught(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "x.md"
            fake.write_text("Expect 418 fake_teapot here.")
            codes = set(helpers.STATUS_CODE_RE.findall(fake.read_text()))
        self.assertEqual(codes, {"fake_teapot"})
        self.assertNotIn("fake_teapot", RUNTIME_CODES)


if __name__ == "__main__":
    unittest.main()
