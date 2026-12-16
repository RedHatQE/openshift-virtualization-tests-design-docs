#!/usr/bin/env python3

import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

_TOOLS_DIR = str(Path(__file__).resolve().parent)
if _TOOLS_DIR not in sys.path:
    sys.path.insert(0, _TOOLS_DIR)

from check_stp_moves import fixture_git_env  # noqa: E402
from check_stp_structure import (  # noqa: E402
    BASE_REF_ENV,
    CHILD_TEMPLATE,
    PARENT_TEMPLATE,
    collect_targets,
    extract_headings,
    main,
    resolve_base_ref,
    validate,
)

REPO_ROOT = Path(__file__).resolve().parent.parent

EXPECTED_TEMPLATE_HEADINGS = [
    (1, "Openshift-virtualization-tests Test plan"),
    (2, "<Feature Title>"),
    (3, "Metadata & Tracking"),
    (3, "Feature Overview"),
    (3, "I. Motivation and Requirements Review (QE Review Guidelines)"),
    (4, "1. Requirement & User Story Review Checklist"),
    (4, "2. Feature Limitations"),
    (4, "3. Technology and Design Review"),
    (3, "II. Software Test Plan (STP)"),
    (4, "1. Scope of Testing"),
    (4, "2. Test Strategy"),
    (4, "3. Test Environment"),
    (4, "3.1. Testing Tools & Frameworks"),
    (4, "4. Entry Criteria"),
    (4, "5. Risks"),
    (3, "III. Test Scenarios & Traceability"),
    (3, "IV. Sign-off and Approval"),
]

PARENT_TMPL = (
    "# Openshift-virtualization-tests Test plan\n"
    "## **[Feature Title/Name] - Quality Engineering Plan**\n"
    "### **Metadata & Tracking**\n"
    "#### **2. Feature Limitations**\n"
    "### **III. Test Scenarios & Traceability**\n"
)
CHILD_TMPL = (
    "# Openshift-virtualization-tests Test plan\n"
    "## **[Feature Title — SIG-Specific Scope] - Quality Engineering Plan**\n"
    "### **Metadata & Tracking**\n"
    "### **Child-Only Scope**\n"
)
LEGACY_STP = (
    "# Openshift-virtualization-tests Test plan\n"
    "## **Legacy Feature - Quality Engineering Plan**\n"
    "### **Metadata & Tracking**\n"
    "#### **2. Known Limitations**\n"
    "Legacy limitation prose.\n"
    "### **Old Extra Section**\n"
    "### **III. Test Scenarios & Traceability**\n"
)
MOVED_STUB = "<!-- STP-MOVED-TO: stps/sig-virt/current.md -->\n\n# MOVED\n\nMoved to [current](current.md).\n"


class CheckStpStructureTest(unittest.TestCase):
    @staticmethod
    def git(root: Path, *args: str) -> str:
        env = {**fixture_git_env(), "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"}
        cmd = ["git", *(["-c", "commit.gpgSign=false", *args] if args and args[0] == "commit" else args)]
        return subprocess.run(cmd, cwd=root, check=True, capture_output=True, text=True, env=env).stdout.strip()

    def write_file(self, root: Path, rel: str, text: str) -> Path:
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def make_repo(self, files=None, *, parent_tmpl=PARENT_TMPL, child_tmpl=CHILD_TMPL) -> tuple[Path, str]:
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop(BASE_REF_ENV, None)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        if parent_tmpl is not None:
            self.write_file(root, PARENT_TEMPLATE.as_posix(), parent_tmpl)
        if child_tmpl is not None:
            self.write_file(root, CHILD_TEMPLATE.as_posix(), child_tmpl)
        for rel, content in (files or {}).items():
            self.write_file(root, rel, content)
        self.git(root, "init")
        self.git(root, "config", "user.email", "test@example.com")
        self.git(root, "config", "user.name", "Test")
        self.git(root, "add", ".")
        self.git(root, "commit", "--allow-empty", "-m", "base")
        return root, self.git(root, "rev-parse", "HEAD")

    # 1. Heading extraction
    def test_real_templates_have_expected_headings(self):
        for rel in (PARENT_TEMPLATE, CHILD_TEMPLATE):
            with self.subTest(template=rel.as_posix()):
                self.assertEqual(extract_headings((REPO_ROOT / rel).read_text(encoding="utf-8")), EXPECTED_TEMPLATE_HEADINGS)

    def test_extract_headings_ignores_fences_and_html_comments(self):
        text = (
            "# Real H1\n```markdown\n## Ignored Backtick Fence\n```\n"
            "~~~\n### Ignored Tilde Fence\n~~~\n"
            "<!-- ### Ignored Single-Line Comment -->\n"
            "<!--\n#### Ignored Multi-Line Comment\n-->\n"
            "## **Custom Feature Title**\n### **Real H3**\n"
        )
        self.assertEqual(extract_headings(text), [(1, "Real H1"), (2, "<Feature Title>"), (3, "Real H3")])

    def test_extract_headings_trailing_hashes_and_spacing(self):
        self.assertEqual(extract_headings("### C#\n### **Closed Heading** ###\n#NoSpace\n"), [(3, "C#"), (3, "Closed Heading")])

    def test_extract_headings_inline_code_and_unclosed_comment(self):
        for name, text, expected in (
            ("same_line_inline_code", "Use `<!--` to start and `-->` to end\n### Real Heading\n", [(3, "Real Heading")]),
            ("spanning_inline_code", "Use `<!--` to start\n### Real Heading\nUse `-->` to end\n", [(3, "Real Heading")]),
            ("inline_code_opener_only", "Use `<!--` to start\n### Real Heading\n", [(3, "Real Heading")]),
            ("unclosed_comment", "# Visible\n<!-- unclosed comment\n### Hidden\n#### Also Hidden\n", [(1, "Visible")]),
            ("unclosed_comment_only", "<!-- unclosed comment\n### Real Heading\n", []),
            ("stray_backtick_before_comment", "Some ` stray note.\n<!--\n### Fake\n-->\nLater `code span` line\n### Real Heading\n", [(3, "Real Heading")]),
            ("stray_backtick_blank_line_before_comment", "Some ` stray note.\n\n<!--\n### Fake\n-->\n\nLater `code span`\n### Real Heading\n", [(3, "Real Heading")]),
            ("fence_inside_comment", "<!--\n```\n-->\n### Real Heading\n", [(3, "Real Heading")]),
            ("comment_inside_fence", "```\n<!--\n```\n### Real Heading\n", [(3, "Real Heading")]),
            ("backtick_run_length_matching", "Use ``foo```bar <!-- baz`` end\n### Real Heading\n", [(3, "Real Heading")]),
            ("multiline_comment_closing_trailing_heading", "<!--\ncomment\n--> ### **IV. Sign-off and Approval**\n", []),
            ("single_line_comment_trailing_heading", "<!-- comment --> ### **IV. Sign-off and Approval**\n", []),
            ("midline_inline_comment", "### Real <!-- inline -->\n", [(3, "Real")]),
            ("midline_unclosed_comment", "### Real <!-- open\nhidden\n--> ### Ignored\n### Next\n", [(3, "Real"), (3, "Next")]),
        ):
            with self.subTest(case=name):
                self.assertEqual(extract_headings(text), expected)

    def test_empty_h2_heading_rejected(self):
        self.assertEqual(extract_headings("##\n##   \n## ***\n## ###\n"), [(2, "")] * 4)

        root, base = self.make_repo()
        rel = "stps/sig-virt/empty-h2.md"
        self.write_file(root, rel, PARENT_TMPL.replace("## **[Feature Title/Name] - Quality Engineering Plan**", "##"))
        self.git(root, "add", rel)
        errors = validate(root, base)
        self.assertTrue(any("missing template section '## <Feature Title>'" in e for e in errors), errors)
        self.assertTrue(any("unexpected non-template section '##'" in e for e in errors), errors)

        self.write_file(root, rel, PARENT_TMPL.replace("## **[Feature Title/Name] - Quality Engineering Plan**", "## My Feature"))
        self.assertEqual(validate(root, base), [])

    # 2. New STPs
    def test_new_parent_and_child_stps_select_matching_template(self):
        root, base = self.make_repo()
        self.write_file(root, "stps/sig-virt/feat/stp.md", PARENT_TMPL.replace("[Feature Title/Name]", "Custom Feature"))
        self.write_file(root, "stps/sig-virt/feat/net.md", CHILD_TMPL.replace("[Feature Title — SIG-Specific Scope]", "Custom — Network"))
        self.git(root, "add", "stps")
        self.assertEqual(validate(root, base), [])

        # Child STP using parent headings must fail because child-stp.md differs from stp.md.
        self.write_file(root, "stps/sig-virt/feat/net.md", PARENT_TMPL)
        errors = validate(root, base)
        self.assertTrue(any("missing template section '### Child-Only Scope'" in e for e in errors), errors)
        self.assertTrue(any("unexpected non-template section" in e for e in errors), errors)

    def test_new_stp_structure_violations(self):
        reordered = PARENT_TMPL.replace(
            "#### **2. Feature Limitations**\n### **III. Test Scenarios & Traceability**",
            "### **III. Test Scenarios & Traceability**\n#### **2. Feature Limitations**",
        )
        hidden_final = PARENT_TMPL.replace(
            "### **III. Test Scenarios & Traceability**\n",
            "<!-- unclosed comment\n### **III. Test Scenarios & Traceability**\n",
        )
        trailing_after_comment = PARENT_TMPL.replace(
            "### **III. Test Scenarios & Traceability**\n",
            "<!--\ncomment\n--> ### **III. Test Scenarios & Traceability**\n",
        )
        for name, content, expected in (
            ("missing", PARENT_TMPL.replace("#### **2. Feature Limitations**\n", ""), "missing template section"),
            ("hidden_by_unclosed_comment", hidden_final, "missing template section '### III. Test Scenarios & Traceability'"),
            ("trailing_after_comment_close", trailing_after_comment, "missing template section '### III. Test Scenarios & Traceability'"),
            ("extra", PARENT_TMPL + "### **Unplanned Section**\n", "unexpected non-template section"),
            ("dup_h3", PARENT_TMPL + "### **Metadata & Tracking**\n", "duplicate template section"),
            ("dup_h2", PARENT_TMPL + "## **Second H2 Title**\n", "duplicate template section"),
            ("reordered", reordered, "out of order"),
        ):
            with self.subTest(case=name):
                root, base = self.make_repo()
                self.write_file(root, "stps/sig-virt/new.md", content)
                self.git(root, "add", "stps/sig-virt/new.md")
                errors = validate(root, base)
                self.assertTrue(any(expected in e for e in errors), errors)

    def test_new_moved_stub_is_exempt(self):
        root, base = self.make_repo()
        self.write_file(root, "stps/sig-virt/moved.md", MOVED_STUB)
        self.git(root, "add", "stps/sig-virt/moved.md")
        self.assertEqual(validate(root, base), [])

    def test_inline_code_moved_marker_does_not_exempt_broken_stp(self):
        root, base = self.make_repo()
        self.write_file(
            root,
            "stps/sig-virt/not-moved.md",
            "# Openshift-virtualization-tests Test plan\nUse `<!-- STP-MOVED-TO: stps/sig-virt/x.md -->` when moving.\n",
        )
        self.git(root, "add", "stps/sig-virt/not-moved.md")
        errors = validate(root, base)
        self.assertTrue(any("missing template section" in e for e in errors), errors)

    # 3. Existing STPs
    def test_existing_legacy_stp_untouched_and_prose_edits_pass(self):
        rel = "stps/sig-virt/legacy.md"
        root, base = self.make_repo({rel: LEGACY_STP})
        self.assertEqual(validate(root, base), [])
        self.write_file(root, rel, LEGACY_STP.replace("Legacy limitation prose.", "Updated prose only."))
        self.assertEqual(validate(root, base), [])

    def test_existing_stp_heading_violations(self):
        rel = "stps/sig-virt/legacy.md"
        for name, updated, expected in (
            ("add_non_template", LEGACY_STP + "### **Brand New Section**\n", "added non-template section"),
            ("add_duplicate", LEGACY_STP + "### **Metadata & Tracking**\n", "added duplicate template section"),
            ("remove_template", LEGACY_STP.replace("### **Metadata & Tracking**\n", ""), "removed template section"),
        ):
            with self.subTest(case=name):
                root, base = self.make_repo({rel: LEGACY_STP})
                self.write_file(root, rel, updated)
                errors = validate(root, base)
                self.assertTrue(any(expected in e for e in errors), errors)

    def test_existing_legacy_stp_migration_and_cleanup_pass(self):
        rel = "stps/sig-virt/legacy.md"
        root, base = self.make_repo({rel: LEGACY_STP})
        migrated = LEGACY_STP.replace("#### **2. Known Limitations**", "#### **2. Feature Limitations**")
        self.write_file(root, rel, migrated)
        self.assertEqual(validate(root, base), [])
        self.write_file(root, rel, migrated.replace("### **Old Extra Section**\n", ""))
        self.assertEqual(validate(root, base), [])

    def test_replacing_moved_stub_validates_strictly_as_new_stp(self):
        rel = "stps/sig-virt/reused.md"
        root, base = self.make_repo({rel: MOVED_STUB})
        self.write_file(root, rel, LEGACY_STP)
        errors = validate(root, base)
        self.assertTrue(any("missing template section" in e for e in errors), errors)
        self.assertTrue(any("unexpected non-template section" in e for e in errors), errors)
        self.write_file(root, rel, PARENT_TMPL)
        self.assertEqual(validate(root, base), [])

    # 4. CLI & error handling
    def test_invalid_base_ref_returns_error(self):
        root, _ = self.make_repo()
        for bad_ref, expected in (
            ("", "must not be empty"),
            ("-flag", "must not start with '-'"),
            ("bad\nref", "control characters"),
            ("nonexistent-ref", "cannot resolve base ref"),
        ):
            with self.subTest(base_ref=bad_ref):
                self.assertIn(expected, validate(root, bad_ref)[0])
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    self.assertEqual(main(["--root", str(root), f"--base-ref={bad_ref}"]), 1)
                self.assertIn(expected, out.getvalue())

    def test_missing_template_returns_error(self):
        for kwargs, missing in (({"parent_tmpl": None}, PARENT_TEMPLATE), ({"child_tmpl": None}, CHILD_TEMPLATE)):
            with self.subTest(missing=missing.as_posix()):
                root, base = self.make_repo(**kwargs)
                errors = validate(root, base)
                self.assertTrue(any(missing.as_posix() in e and "missing" in e for e in errors), errors)

    def test_positional_paths_filter_targets(self):
        root, base = self.make_repo()
        self.write_file(root, "stps/sig-virt/good.md", PARENT_TMPL)
        self.write_file(root, "stps/sig-virt/bad.md", "# Broken\n")
        self.write_file(root, "docs/other.md", "# Not an STP\n")
        with contextlib.redirect_stdout(io.StringIO()):
            rc = main(["--root", str(root), "--base-ref", base, "stps/sig-virt/good.md", PARENT_TEMPLATE.as_posix(), "docs/other.md"])
        self.assertEqual(rc, 0)
        errors = validate(root, base, [Path("stps/sig-virt/bad.md")])
        self.assertTrue(errors and all(e.startswith("stps/sig-virt/bad.md:") for e in errors), errors)

    def test_default_base_ref_autodetection(self):
        rel = "stps/sig-virt/legacy.md"
        root, main_oid = self.make_repo({rel: LEGACY_STP})
        self.git(root, "branch", "-M", "main")
        self.git(root, "checkout", "-b", "feature")
        self.write_file(root, rel, LEGACY_STP.replace("### **Metadata & Tracking**\n", ""))
        self.write_file(root, "stps/sig-virt/broken-new.md", "# Broken\n")
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "feature changes")
        self.assertEqual(resolve_base_ref(root, None), (main_oid, None))
        errors = validate(root)
        self.assertTrue(any(e.startswith(f"{rel}:") and "removed template section" in e for e in errors), errors)
        self.assertTrue(any(e.startswith("stps/sig-virt/broken-new.md:") and "missing template section" in e for e in errors), errors)

        # Single-branch repo with commits and no default base ref fails loud instead of diffing against HEAD.
        single_root, parent_oid = self.make_repo()
        self.git(single_root, "branch", "-M", "feature")
        self.write_file(single_root, "stps/sig-virt/broken-new.md", "# Broken\n")
        self.git(single_root, "add", ".")
        self.git(single_root, "commit", "-m", "add broken new stp")
        oid, err = resolve_base_ref(single_root, None)
        self.assertIsNone(oid)
        self.assertIsNotNone(err)
        self.assertIn("--base-ref", err)
        self.assertEqual(validate(single_root), [err])

        # Explicit --base-ref <parent> still works and catches the committed broken new STP.
        self.assertEqual(resolve_base_ref(single_root, parent_oid), (parent_oid, None))
        explicit_errors = validate(single_root, parent_oid)
        self.assertTrue(
            any(e.startswith("stps/sig-virt/broken-new.md:") and "missing template section" in e for e in explicit_errors),
            explicit_errors,
        )

        # Unborn-HEAD repo and non-git directory treat all STPs as new STPs.
        for kind, init_git in (("unborn_head", True), ("non_git", False)):
            with self.subTest(kind=kind):
                tmp = tempfile.TemporaryDirectory()
                self.addCleanup(tmp.cleanup)
                dir_root = Path(tmp.name)
                self.write_file(dir_root, PARENT_TEMPLATE.as_posix(), PARENT_TMPL)
                self.write_file(dir_root, CHILD_TEMPLATE.as_posix(), CHILD_TMPL)
                self.write_file(dir_root, "stps/sig-virt/broken.md", "# Broken\n")
                if init_git:
                    self.git(dir_root, "init")
                    self.git(dir_root, "add", ".")
                self.assertEqual(resolve_base_ref(dir_root, None), (None, None))
                dir_errors = validate(dir_root)
                self.assertTrue(
                    any(e.startswith("stps/sig-virt/broken.md:") and "missing template section" in e for e in dir_errors),
                    dir_errors,
                )

    def test_base_ref_env_var(self):
        root, base_oid = self.make_repo()
        self.git(root, "branch", "-M", "feature")
        self.write_file(root, "stps/sig-virt/broken-new.md", "# Broken\n")
        self.git(root, "add", "stps/sig-virt/broken-new.md")
        self.git(root, "commit", "-m", "add broken new stp")
        head_oid = self.git(root, "rev-parse", "HEAD")

        with mock.patch.dict(os.environ, {BASE_REF_ENV: base_oid}):
            self.assertEqual(resolve_base_ref(root, None), (base_oid, None))
            errors = validate(root)
        self.assertTrue(
            any(e.startswith("stps/sig-virt/broken-new.md:") and "missing template section" in e for e in errors),
            errors,
        )

        # Explicit base_ref takes precedence over STP_STRUCTURE_BASE_REF.
        with mock.patch.dict(os.environ, {BASE_REF_ENV: head_oid}):
            self.assertEqual(resolve_base_ref(root, base_oid), (base_oid, None))

        for bad_ref, expected in (("-bad", "must not start with '-'"), ("nonexistent", "cannot resolve base ref")):
            with self.subTest(env_base_ref=bad_ref), mock.patch.dict(os.environ, {BASE_REF_ENV: bad_ref}):
                oid, err = resolve_base_ref(root, None)
                self.assertIsNone(oid)
                self.assertIsNotNone(err)
                self.assertIn(expected, err)
                self.assertEqual(validate(root), [err])

        # Empty STP_STRUCTURE_BASE_REF falls back to default base refs.
        self.git(root, "branch", "main", base_oid)
        with mock.patch.dict(os.environ, {BASE_REF_ENV: ""}):
            self.assertEqual(resolve_base_ref(root, None), (base_oid, None))

    def test_merge_commit_without_default_base_ref_fails(self):
        legacy_rel = "stps/sig-virt/legacy.md"
        broken_rel = "stps/sig-virt/broken-new.md"
        root, _ = self.make_repo({legacy_rel: LEGACY_STP})
        self.git(root, "branch", "-M", "base-branch")
        self.git(root, "checkout", "-b", "feature")
        self.write_file(root, broken_rel, "# Broken\n")
        self.git(root, "add", broken_rel)
        self.git(root, "commit", "-m", "add broken new stp")
        self.git(root, "checkout", "base-branch")
        self.git(root, "commit", "--allow-empty", "-m", "advance base")
        base_head = self.git(root, "rev-parse", "HEAD")
        self.git(root, "checkout", "feature")
        self.git(root, "merge", "--no-ff", "-m", "merge base into feature", "base-branch")
        self.git(root, "branch", "-D", "base-branch")

        self.assertEqual(self.git(root, "rev-parse", "HEAD^2"), base_head)
        oid, err = resolve_base_ref(root, None)
        self.assertIsNone(oid)
        self.assertIsNotNone(err)
        self.assertIn("cannot resolve a default base ref", err)
        self.assertEqual(validate(root), [err])

        for mode, env_val, arg_val in (("arg", None, base_head), ("env", base_head, None)):
            with self.subTest(mode=mode), mock.patch.dict(os.environ, {BASE_REF_ENV: env_val} if env_val else {}):
                self.assertEqual(resolve_base_ref(root, arg_val), (base_head, None))
                errors = validate(root, arg_val)
                self.assertTrue(
                    any(e.startswith(f"{broken_rel}:") and "missing template section" in e for e in errors),
                    errors,
                )
                self.assertFalse(any(e.startswith(f"{legacy_rel}:") for e in errors), errors)

    def test_default_base_ref_prefers_newest_merge_base(self):
        legacy_rel = "stps/sig-virt/legacy.md"
        root, older_oid = self.make_repo()
        self.git(root, "branch", "-M", "feature")
        self.write_file(root, legacy_rel, LEGACY_STP)
        self.git(root, "add", legacy_rel)
        self.git(root, "commit", "-m", "add legacy stp")
        newer_oid = self.git(root, "rev-parse", "HEAD")
        self.write_file(root, "stps/sig-virt/new.md", PARENT_TMPL)
        self.git(root, "add", "stps/sig-virt/new.md")
        self.git(root, "commit", "-m", "add valid new stp")

        for case, upstream_oid, origin_oid in (
            ("upstream_stale", older_oid, newer_oid),
            ("origin_stale", newer_oid, older_oid),
        ):
            with self.subTest(case=case):
                self.git(root, "update-ref", "refs/remotes/upstream/main", upstream_oid)
                self.git(root, "update-ref", "refs/remotes/origin/main", origin_oid)
                self.assertEqual(resolve_base_ref(root, None), (newer_oid, None))
                self.assertEqual(validate(root), [])

    def test_local_main_ahead_of_remote_uses_remote_base_ref(self):
        broken_rel = "stps/sig-virt/broken-on-main.md"
        root, base_oid = self.make_repo()
        self.git(root, "branch", "-M", "main")
        self.git(root, "update-ref", "refs/remotes/origin/main", base_oid)
        self.write_file(root, broken_rel, "# Broken\n")
        self.git(root, "add", broken_rel)
        self.git(root, "commit", "-m", "commit broken stp on main")

        self.assertEqual(resolve_base_ref(root, None), (base_oid, None))
        errors = validate(root)
        self.assertTrue(
            any(e.startswith(f"{broken_rel}:") and "missing template section" in e for e in errors),
            errors,
        )

    def test_untracked_draft_ignored_until_staged(self):
        root, _ = self.make_repo()
        self.git(root, "branch", "-M", "main")
        draft = "stps/sig-virt/draft.md"
        self.write_file(root, draft, "# Work in progress\n")
        self.assertEqual(validate(root), [])

        self.git(root, "add", draft)
        errors = validate(root)
        self.assertTrue(any(e.startswith(f"{draft}:") and "missing template section" in e for e in errors), errors)

    def test_collect_targets_accepts_relative_root(self):
        root, _ = self.make_repo({"stps/sig-virt/a.md": PARENT_TMPL, "stps/sig-virt/feat/b.md": CHILD_TMPL})
        prev_cwd = os.getcwd()
        self.addCleanup(os.chdir, prev_cwd)
        os.chdir(root)
        self.assertEqual(collect_targets(Path("."), None), [Path("stps/sig-virt/a.md"), Path("stps/sig-virt/feat/b.md")])

    def test_live_repo_passes(self):
        self.assertEqual(validate(REPO_ROOT), [])


if __name__ == "__main__":
    unittest.main()
