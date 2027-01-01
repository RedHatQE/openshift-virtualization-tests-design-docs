#!/usr/bin/env python3

import contextlib
import io
import os
import posixpath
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
import check_stp_structure  # noqa: E402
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
LEGACY_CHILD_STP = (
    "# Openshift-virtualization-tests Test plan\n"
    "## **Legacy Child Feature - Quality Engineering Plan**\n"
    "### **Metadata & Tracking**\n"
    "### **Old Child Extra**\n"
)
MOVED_STUB = "<!-- STP-MOVED-TO: stps/sig-virt/current.md -->\n\n# MOVED\n\nMoved to [current](current.md).\n"


def _moved_stub(old_path: str, target: str) -> str:
    link = posixpath.relpath(target, posixpath.dirname(old_path))
    return f"<!-- STP-MOVED-TO: {target} -->\n\n# MOVED\n\nMoved to [{target}]({link}).\n"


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
        for var in (BASE_REF_ENV, "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_QUARANTINE_PATH"):
            os.environ.pop(var, None)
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
            ("midline_unclosed_comment", "### Real <!-- open\nhidden\n--> ### Ignored\n### Next\n", [(3, "Real <!-- open"), (3, "Next")]),
            ("midline_unclosed_comment_cannot_hide_heading", "### Real <!-- open\n### Still Visible\n-->\n### Next\n", [(3, "Real <!-- open"), (3, "Still Visible"), (3, "Next")]),
            ("inline_comment_then_unterminated_opener", "### Real <!-- ok --> tail <!-- open\n### Next\n", [(3, "Real tail <!-- open"), (3, "Next")]),
            ("indented_code_comment_after_blank", "Intro\n\n    <!-- example\n### Required\n", [(3, "Required")]),
            ("indented_code_comment_in_list_item", "- item\n\n      <!-- example\n### Required\n", [(3, "Required")]),
            ("indented_paragraph_continuation_comment", "Paragraph\n    <!-- comment\n### Hidden\n-->\n### Visible\n", [(3, "Hidden"), (3, "Visible")]),
            ("block_comment_interrupts_paragraph", "Paragraph\n<!-- comment\n### Hidden\n-->\n### Visible\n", [(3, "Visible")]),
        ):
            with self.subTest(case=name):
                self.assertEqual(extract_headings(text), expected)

    def test_extract_headings_ignores_raw_html_blocks(self):
        for name, text, expected in (
            ("multiline_pre", "<pre>\n### Fake\n</pre>\n### Real\n", [(3, "Real")]),
            ("single_line_pre", "<pre>### Fake</pre>\n### Real\n", [(3, "Real")]),
            ("type1_mismatched_closing_tag", "<pre>\n<script>x</script>\n### Real\n</pre>\n", [(3, "Real")]),
            ("type1_single_line_mismatched_closing_tag", "<pre>x</script>\n### Real\n", [(3, "Real")]),
            ("case_insensitive_pre", "<PRE class='x'>\n### Fake\n</PRE>\n### Real\n", [(3, "Real")]),
            ("script_and_style", "<script>\n### Fake Script\n</script>\n<style>\n### Fake Style\n</style>\n### Real\n", [(3, "Real")]),
            ("textarea", "<textarea>\n### Fake Area\n</textarea>\n### Real\n", [(3, "Real")]),
            ("processing_instruction", "<?xml\n### Fake PI\n?>\n### Real\n", [(3, "Real")]),
            ("declaration", "<!DOCTYPE\n### Fake Decl\n>\n### Real\n", [(3, "Real")]),
            ("cdata", "<![CDATA[\n### Fake CDATA\n]]>\n### Real\n", [(3, "Real")]),
            ("div_without_blank_line", "<div>\n### Fake\n</div>\n", []),
            ("div_with_blank_line", "<div>\n### Fake\n</div>\n\n### Real\n", [(3, "Real")]),
            ("details_without_blank_line", "<details>\n<summary>More</summary>\n### Fake\n</details>\n", []),
            ("details_with_blank_line", "<details>\n<summary>More</summary>\n\n### Real Inside Details\n\n</details>\n", [(3, "Real Inside Details")]),
            ("source_tag_with_trailing_text_not_type6", '<source src="a.png"> caption\n### Real\n', [(3, "Real")]),
            ("type7_standalone_source_tag", '<source src="a.png">\n### Ignored\n\n### Real\n', [(3, "Real")]),
            ("type7_custom_tag_without_blank_line", "<my-widget>\n### Fake\n</my-widget>\n", []),
            ("type7_custom_tag_with_blank_line", "<my-widget data-x='1'>\n### Fake\n</my-widget>\n\n### Real\n", [(3, "Real")]),
            ("type7_closing_pre_allowed", "</pre>\n### Fake\n\n### Real\n", [(3, "Real")]),
            ("self_closing_pre_starts_no_block", "<pre/>\n### Real\n", [(3, "Real")]),
            ("self_closing_pre_uppercase_starts_no_block", "<PRE/>\n### Real\n", [(3, "Real")]),
            ("type7_does_not_interrupt_paragraph_br", "Some text\n<br>\n### Real Heading\n", [(3, "Real Heading")]),
            ("type7_does_not_interrupt_paragraph_img", 'See diagram:\n<img src="x.png" alt="x">\n### Real Heading\n', [(3, "Real Heading")]),
            ("type7_after_atx_heading_starts_block", "### Real Heading\n<my-widget>\n### Fake\n", [(3, "Real Heading")]),
            ("type7_after_thematic_break", "---\n<my-widget>\n### Fake\n</my-widget>\n", []),
            ("type7_after_asterisk_thematic_break", "***\n<my-widget>\n### Fake\n</my-widget>\n", []),
            ("type7_after_underscore_thematic_break", "___\n<my-widget>\n### Fake\n</my-widget>\n", []),
            ("type7_after_spaced_thematic_break", "* * *\n<my-widget>\n### Fake\n</my-widget>\n", []),
            ("top_level_div_suppresses_following_heading", "<div>\n### Fake\n</div>\n### Still Ignored\n", []),
            ("empty_sibling_item_then_type7", "1. a\n2.\n<my-widget>\n## X\n</my-widget>\n", []),
            ("thematic_break_after_blank_not_setext", "text\n\n---\n<my-widget>\n### Fake\n</my-widget>\n", []),
            ("blockquote_closed_by_type7_html", "> Note\n<br>\n### Real\n", []),
            ("empty_blockquote_then_type7_html", ">\n<my-widget>\n### Fake\n</my-widget>\n", []),
            ("table_closed_by_type7_html", "| a |\n| --- |\n<br>\n### Real\n", []),
            ("list_item_closed_by_type7_html", "- item\n<br>\n### Real\n", []),
            ("paragraph_not_interrupted_by_type7_html", "text\n<br>\n### Real\n", [(3, "Real")]),
        ):
            with self.subTest(case=name):
                self.assertEqual(extract_headings(text), expected)

    def test_extract_headings_list_enclosed_html_blocks(self):
        for name, text, expected in (
            ("list_div_no_blank_before_heading", "- item\n\n  <div>\n  example\n  </div>\n### Required\n", [(3, "Required")]),
            ("list_div_with_blank_before_heading", "- item\n\n  <div>\n  example\n  </div>\n\n### Required\n", [(3, "Required")]),
            ("list_div_suppresses_indented_fake_heading", "- item\n\n  <div>\n  ### Fake\n  </div>\n### Required\n", [(3, "Required")]),
            ("ordered_list_div", "1. item\n\n   <div>\n   ### Fake\n   </div>\n### Required\n", [(3, "Required")]),
            ("list_type1_closed", "- item\n\n  <pre>\n  ### Fake\n  </pre>\n### Required\n", [(3, "Required")]),
            ("list_type1_unclosed", "- item\n  <pre>\n  text\n### Required\n", [(3, "Required")]),
            ("list_type7", "- item\n\n  <my-widget>\n  ### Fake\n  </my-widget>\n### Required\n", [(3, "Required")]),
            ("list_comment_unclosed", "- item\n\n  <!--\n  ### Fake\n### Required\n", [(3, "Required")]),
            ("indented_list_div", "  - item\n\n    <div>\n    ### Fake\n    </div>\n### Required\n", [(3, "Required")]),
            ("nested_list_div", "- outer\n  - inner\n\n    <div>\n    ### Fake\n    </div>\n### Required\n", [(3, "Required")]),
            ("bare_list_marker_type7", "-\n  <my-widget>\n  ### Fake\n  </my-widget>\n### Required\n", [(3, "Required")]),
            ("same_line_list_div", "- <div>\n  ### Fake\n  </div>\n### Required\n", [(3, "Required")]),
            ("tab_indented_list_div", "- item\n\n\t<div>\n\t### Fake\n\t</div>\n### Required\n", [(3, "Required")]),
            ("top_level_div_after_list_still_suppresses", "- item\n<div>\n### Fake\n</div>\n### Still Ignored\n", []),
            ("setext_h2_then_type7", "text\n-\n<my-widget>\n### H\n", [(2, "<Feature Title>")]),
            ("unicode_digit_ordered_marker_not_list", "١. <div>\n   ### Required\n   </div>\n", [(3, "Required")]),
            ("empty_ordered_marker_after_para", "text\n1.\n<my-widget>\n### H\n", [(3, "H")]),
            ("ordered_2_after_para_not_list", "The version is\n2. item text\n   <div>\n   ### Fake\n   </div>\n### Not A Heading\n", []),
            ("empty_list_item_ends_at_blank_line", "-\n\n  <div>\n  ### Fake\n  </div>\n### Still Ignored\n", []),
            ("same_line_list_fence", "- ```\n  ### Fake\n  ```\n### Real\n", [(3, "Real")]),
            ("unclosed_list_fence_ended_by_heading", "- item\n  ```\n  code\n### Real\n", [(3, "Real")]),
            ("ordered_list_fence_relative_indent_close", "1. item\n   ```\n   code\n    ```\n\n### Real\n", [(3, "Real")]),
        ):
            with self.subTest(case=name):
                self.assertEqual(extract_headings(text), expected)

    def test_extract_headings_setext(self):
        for name, text, expected in (
            ("h1_equals", "Title\n===\n### Real\n", [(1, "Title"), (3, "Real")]),
            ("h2_dashes", "Title\n---\n### Real\n", [(2, "<Feature Title>"), (3, "Real")]),
            ("h2_single_dash", "Title\n-\n### Real\n", [(2, "<Feature Title>"), (3, "Real")]),
            ("multiline_paragraph", "Foo\nBar\n---\n", [(2, "<Feature Title>")]),
            ("underline_trailing_spaces", "Title\n---   \n### Real\n", [(2, "<Feature Title>"), (3, "Real")]),
            ("setext_inside_list_item", "- item\n  ---\n### Real\n", [(2, "<Feature Title>"), (3, "Real")]),
            ("underline_not_lazy_after_list_item", "- item\n---\n<my-widget>\n### Fake\n</my-widget>\n", []),
            ("spaced_dashes_are_thematic_break", "text\n- - -\n<my-widget>\n### Fake\n</my-widget>\n", []),
            ("blockquote_then_thematic_break", "> Note\n---\n### Real\n", [(3, "Real")]),
            ("blockquote_lazy_continuation_then_thematic_break", "> Note\nlazy line\n---\n### Real\n", [(3, "Real")]),
            ("paragraph_blockquote_then_thematic_break", "para\n> Note\n---\n### Real\n", [(3, "Real")]),
            ("empty_blockquote_then_setext", ">\nReal heading\n---\n", [(2, "<Feature Title>")]),
            ("heading_blockquote_then_setext", "> ### Quoted\nReal heading\n---\n", [(2, "<Feature Title>")]),
            ("quoted_setext_ends_blockquote_paragraph", "> Title\n> ===\nExtra notes\n---\n", [(2, "<Feature Title>")]),
            ("standalone_quoted_equals_opens_blockquote_paragraph", "> ===\nlazy\n---\n### Real\n", [(3, "Real")]),
            ("nested_blockquote_equals_opens_nested_paragraph", "> Title\n>> ===\nlazy\n---\n### Real\n", [(3, "Real")]),
            ("nested_blockquote_setext_ends_nested_paragraph", ">> Title\n>> ===\nExtra notes\n---\n", [(2, "<Feature Title>")]),
            ("partially_quoted_lazy_equals_stays_blockquote", ">> Title\n> ===\n> ===\nExtra\n---\n### Real\n", [(3, "Real")]),
            ("partially_quoted_lazy_indented_stays_blockquote", ">> Title\n>     lazy\nExtra\n---\n### Real\n", [(3, "Real")]),
            ("partially_quoted_ordered_list_item_stays_blockquote", ">> para\n> 2. item\nlazy\n---\n### Real\n", [(3, "Real")]),
            ("partially_quoted_empty_list_item_ends_blockquote", ">> para\n> -\nExtra\n---\n", [(2, "<Feature Title>")]),
            ("partially_quoted_type7_html_stays_blockquote", ">> para\n> <mytag>\nlazy\n---\n### Real\n", [(3, "Real")]),
            ("deeper_quoted_type7_html_ends_blockquote", "> para\n>> <mytag>\nExtra\n---\n", [(2, "<Feature Title>")]),
            ("quoted_list_unindented_equals_stays_blockquote", "> - item\n> ===\nExtra\n---\n### Real\n", [(3, "Real")]),
            ("quoted_list_indented_equals_ends_blockquote", "> - item\n>   ===\nExtra\n---\n", [(2, "<Feature Title>")]),
            ("quoted_list_indented_3sp_equals_ends_blockquote", "> - item\n>      ===\nExtra\n---\n", [(2, "<Feature Title>")]),
            ("quoted_list_indented_4sp_equals_stays_blockquote", "> - item\n>       ===\nExtra\n---\n### Real\n", [(3, "Real")]),
            ("quoted_list_html_comment_ends_blockquote", "> - <!-- note -->\nExtra\n---\n", [(2, "<Feature Title>")]),
            ("quoted_list_fence_ends_blockquote", "> - ```\nExtra\n---\n", [(2, "<Feature Title>")]),
            ("quoted_list_type7_html_ends_blockquote", "> - <mytag>\nExtra\n---\n", [(2, "<Feature Title>")]),
            ("quoted_list_indented_code_ends_blockquote", "> -     code\nExtra\n---\n", [(2, "<Feature Title>")]),
            ("quoted_list_nested_list_unindented_equals_stays_blockquote", "> - item\n>   - sub\n>   ===\nExtra\n---\n### Real\n", [(3, "Real")]),
            ("quoted_list_nested_list_indented_equals_ends_blockquote", "> - item\n>   - sub\n>     ===\nExtra\n---\n", [(2, "<Feature Title>")]),
            ("quoted_list_tab_indent_equals_ends_blockquote", "> -\titem\n>\t===\nExtra\n---\n", [(2, "<Feature Title>")]),
            ("quoted_list_sibling_empty_item_ends_blockquote", "> - item\n> -\nExtra\n---\n", [(2, "<Feature Title>")]),
            ("quoted_list_nested_blockquote_comment_ends_blockquote", "> - > <!-- note -->\nExtra\n---\n", [(2, "<Feature Title>")]),
            ("quoted_list_nested_bq_double_gt_equals_stays_blockquote", "> - > quote\n>> ===\nExtra\n---\n### Real\n", [(3, "Real")]),
            ("quoted_list_nested_bq_double_gt_comment_ends_blockquote", "> - > quote\n>> <!-- c -->\nExtra\n---\n", [(2, "<Feature Title>")]),
            ("quoted_list_nested_bq_indented_gt_equals_ends_blockquote", "> - > quote\n>   > ===\nExtra\n---\n", [(2, "<Feature Title>")]),
            ("wide_quoted_list_nested_bq_indented_gt_equals_ends_blockquote", "> 100. > item\n>      > ===\nExtra\n---\n", [(2, "<Feature Title>")]),
            ("list_item_tab_blockquote_tab_equals_stays_blockquote", "- > -\titem\n  >\t===\nExtra\n---\n### Real\n", [(3, "Real")]),
            ("quoted_list_indented_code_then_4sp_equals_stays_blockquote", "> -     item\n  >     ===\nExtra\n---\n### Real\n", [(3, "Real")]),
            ("quoted_list_indented_code_then_4sp_text_stays_blockquote", "> -     code\n>     x\nExtra\n---\n### Real\n", [(3, "Real")]),
            ("quoted_list_indented_code_then_6sp_equals_ends_blockquote", "> -     code\n>       ===\nExtra\n---\n", [(2, "<Feature Title>")]),
            ("quoted_list_closed_comment_then_4sp_equals_stays_blockquote", "> - <!-- c -->\n>     ===\nExtra\n---\n### Real\n", [(3, "Real")]),
            ("quoted_list_unclosed_comment_then_4sp_ends_blockquote", "> - <!-- open\n>     x\nExtra\n---\n", [(2, "<Feature Title>")]),
            ("quoted_list_indented_code_blank_then_4sp_stays_blockquote", "> -     code\n>\n>     x\nExtra\n---\n### Real\n", [(3, "Real")]),
            ("nbsp_after_three_spaces_is_not_indented_code", "   \u00a0Title\n---\n", [(2, "<Feature Title>")]),
            ("nbsp_only_line_is_not_blank", "Title\n\u00a0\n---\n", [(2, "<Feature Title>")]),
            ("gfm_table_body_then_thematic_break", "| a | b |\n| --- | --- |\n| 1 | 2 |\n---\n### Real\n", [(3, "Real")]),
            ("gfm_table_header_delim_then_thematic_break", "| a | b |\n| --- | --- |\n---\n### Real\n", [(3, "Real")]),
            ("gfm_table_unpiped_outer_then_thematic_break", "a | b\n--- | ---\n---\n### Real\n", [(3, "Real")]),
            ("gfm_table_single_col_piped_then_thematic_break", "| a |\n| --- |\n---\n### Real\n", [(3, "Real")]),
            ("gfm_table_single_col_colon_then_thematic_break", "| a |\n:---\n---\n### Real\n", [(3, "Real")]),
            ("gfm_table_escaped_pipe_cells", "| a \\| b | c |\n| --- | --- |\n---\n### Real\n", [(3, "Real")]),
            ("gfm_table_escaped_backslash_pipe_cells", "| a \\\\| b |\n| --- | --- |\n---\n### Real\n", [(3, "Real")]),
            ("leading_pipe_alone_still_setext", "| foo\n---\n### Real\n", [(2, "<Feature Title>"), (3, "Real")]),
            ("mismatched_table_cols_still_setext", "| a | b |\n| --- |\n---\n### Real\n", [(2, "<Feature Title>"), (3, "Real")]),
            ("paragraph_after_table_blank_line_still_setext", "| a | b |\n| --- | --- |\n| 1 | 2 |\n\nReal heading\n---\n", [(2, "<Feature Title>")]),
        ):
            with self.subTest(case=name):
                self.assertEqual(extract_headings(text), expected)

    def test_html_wrapped_stp_reports_missing_section(self):
        root, base = self.make_repo()
        rel = "stps/sig-virt/html-wrapped.md"
        wrapped = PARENT_TMPL.replace(
            "### **III. Test Scenarios & Traceability**\n",
            "<pre>\n### **III. Test Scenarios & Traceability**\n</pre>\n",
        )
        self.write_file(root, rel, wrapped)
        self.git(root, "add", rel)
        errors = validate(root, base)
        self.assertTrue(any("missing template section '### III. Test Scenarios & Traceability'" in e for e in errors), errors)

        self.write_file(root, rel, PARENT_TMPL)
        self.assertEqual(validate(root, base), [])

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
            ("extra_setext_section", PARENT_TMPL + "Extra Notes\n-----------\n", "duplicate template section"),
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
            ("add_setext_duplicate", LEGACY_STP + "Extra\n---\n", "added duplicate template section"),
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

    def test_moved_legacy_parent_stp_preserves_baseline(self):
        old_rel = "stps/sig-virt/legacy.md"
        new_rel = "stps/sig-virt/renamed.md"
        root, base = self.make_repo({old_rel: LEGACY_STP})
        self.write_file(root, old_rel, _moved_stub(old_rel, new_rel))
        self.write_file(root, new_rel, LEGACY_STP)
        self.git(root, "add", old_rel, new_rel)

        self.assertEqual(validate(root, base), [])
        # Single-file CLI validation still discovers the move stub at the old path.
        self.assertEqual(validate(root, base, [Path(new_rel)]), [])

        # Adding an unexpected heading or removing a template heading after a move still fails.
        self.write_file(root, new_rel, LEGACY_STP + "### **Brand New Section**\n")
        errors = validate(root, base)
        self.assertTrue(any(e.startswith(f"{new_rel}:") and "added non-template section" in e for e in errors), errors)

        self.write_file(root, new_rel, LEGACY_STP.replace("### **Metadata & Tracking**\n", ""))
        errors = validate(root, base)
        self.assertTrue(any(e.startswith(f"{new_rel}:") and "removed template section" in e for e in errors), errors)

    def test_moved_legacy_stp_onto_old_stub_path_preserves_baseline(self):
        old_rel = "stps/sig-virt/legacy.md"
        dest_rel = "stps/sig-virt/reused-slot.md"
        root, base = self.make_repo({
            old_rel: LEGACY_STP,
            dest_rel: _moved_stub(dest_rel, "stps/sig-virt/elsewhere.md"),
        })
        self.write_file(root, old_rel, _moved_stub(old_rel, dest_rel))
        self.write_file(root, dest_rel, LEGACY_STP)
        self.git(root, "add", old_rel, dest_rel)

        self.assertEqual(validate(root, base), [])
        self.write_file(root, dest_rel, LEGACY_STP + "### **Brand New Section**\n")
        errors = validate(root, base)
        self.assertTrue(any(e.startswith(f"{dest_rel}:") and "added non-template section" in e for e in errors), errors)

    def test_chain_move_preserves_canonical_baseline_ignoring_historical_stub(self):
        a_rel = "stps/sig-virt/a.md"
        b_rel = "stps/sig-virt/b.md"
        c_rel = "stps/sig-virt/c.md"
        root, base = self.make_repo({
            a_rel: _moved_stub(a_rel, b_rel),
            b_rel: LEGACY_STP,
        })
        self.write_file(root, a_rel, _moved_stub(a_rel, c_rel))
        self.write_file(root, b_rel, _moved_stub(b_rel, c_rel))
        self.write_file(root, c_rel, LEGACY_STP)
        self.git(root, "add", a_rel, b_rel, c_rel)

        self.assertEqual(validate(root, base), [])
        self.write_file(root, c_rel, LEGACY_STP + "### **Brand New Section**\n")
        errors = validate(root, base)
        self.assertTrue(any(e.startswith(f"{c_rel}:") and "added non-template section" in e for e in errors), errors)

    def test_moved_legacy_child_and_cross_kind_moves(self):
        # Child -> child preserves baseline.
        root, base = self.make_repo({
            "stps/sig-virt/feat/stp.md": PARENT_TMPL,
            "stps/sig-virt/feat/old-child.md": LEGACY_CHILD_STP,
            "stps/sig-virt/other/stp.md": PARENT_TMPL,
        })
        new_child = "stps/sig-virt/other/new-child.md"
        self.write_file(root, "stps/sig-virt/feat/old-child.md", _moved_stub("stps/sig-virt/feat/old-child.md", new_child))
        self.write_file(root, new_child, LEGACY_CHILD_STP)
        self.git(root, "add", "stps")
        self.assertEqual(validate(root, base), [])

        # Parent -> child triggers strict child validation.
        root2, base2 = self.make_repo({
            "stps/sig-virt/legacy.md": LEGACY_STP,
            "stps/sig-virt/feat/stp.md": PARENT_TMPL,
        })
        parent_as_child = "stps/sig-virt/feat/child.md"
        self.write_file(root2, "stps/sig-virt/legacy.md", _moved_stub("stps/sig-virt/legacy.md", parent_as_child))
        self.write_file(root2, parent_as_child, LEGACY_STP)
        self.git(root2, "add", "stps")
        errors = validate(root2, base2)
        self.assertTrue(
            any(e.startswith(f"{parent_as_child}:") and "missing template section '### Child-Only Scope'" in e for e in errors),
            errors,
        )

        # Child -> parent triggers strict parent validation.
        root3, base3 = self.make_repo({
            "stps/sig-virt/feat/stp.md": PARENT_TMPL,
            "stps/sig-virt/feat/old-child.md": LEGACY_CHILD_STP,
        })
        child_as_parent = "stps/sig-virt/promoted.md"
        self.write_file(root3, "stps/sig-virt/feat/old-child.md", _moved_stub("stps/sig-virt/feat/old-child.md", child_as_parent))
        self.write_file(root3, child_as_parent, LEGACY_CHILD_STP)
        self.git(root3, "add", "stps")
        errors = validate(root3, base3)
        self.assertTrue(
            any(e.startswith(f"{child_as_parent}:") and "missing template section '#### 2. Feature Limitations'" in e for e in errors),
            errors,
        )

    def test_leftover_stp_md_move_stub_does_not_classify_sibling_as_child(self):
        stub_parent = "stps/sig-virt/feat/stp.md"
        sibling = "stps/sig-virt/feat/standalone.md"
        root, base = self.make_repo({stub_parent: _moved_stub(stub_parent, "stps/sig-virt/new-feat/stp.md")})
        self.write_file(root, sibling, PARENT_TMPL)
        self.git(root, "add", sibling)
        self.assertEqual(validate(root, base), [])

        # Child template headings must fail because stp.md is only a moved stub.
        self.write_file(root, sibling, CHILD_TMPL)
        errors = validate(root, base)
        self.assertTrue(any(e.startswith(f"{sibling}:") and "missing template section '#### 2. Feature Limitations'" in e for e in errors), errors)

        # Moving a legacy sibling from a folder with a base stp.md stub preserves parent kind (not child).
        old_sib = "stps/sig-virt/feat/legacy-sibling.md"
        moved_sib = "stps/sig-virt/moved-parent.md"
        root2, base2 = self.make_repo({
            stub_parent: _moved_stub(stub_parent, "stps/sig-virt/new-feat/stp.md"),
            old_sib: LEGACY_STP,
        })
        self.write_file(root2, old_sib, _moved_stub(old_sib, moved_sib))
        self.write_file(root2, moved_sib, LEGACY_STP)
        self.git(root2, "add", "stps")
        self.assertEqual(validate(root2, base2), [])

        # Multi-marker parent in working tree and at base is also treated as a move stub (not a parent STP).
        multi_stub = "<!-- STP-MOVED-TO: stps/sig-virt/a.md -->\n<!-- STP-MOVED-TO: stps/sig-virt/b.md -->\n"
        root3, base3 = self.make_repo({stub_parent: multi_stub, old_sib: LEGACY_STP})
        self.assertFalse(check_stp_structure._is_child_stp(root3, Path(old_sib)))
        self.assertFalse(check_stp_structure._is_child_stp_at_base(root3, base3, Path(old_sib)))

        # Unreadable sibling stp.md logs a warning to stderr and returns False.
        (root3 / stub_parent).write_bytes(b"\xff\xfe")
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            self.assertFalse(check_stp_structure._is_child_stp(root3, Path(old_sib)))
        self.assertIn("warning:", stderr.getvalue())

    def test_preexisting_stub_does_not_spoof_moved_baseline(self):
        dest = "stps/sig-virt/new.md"
        old_stub = "stps/sig-virt/old-stub.md"
        root, base = self.make_repo({old_stub: _moved_stub(old_stub, dest)})
        self.write_file(root, dest, LEGACY_STP)
        self.git(root, "add", dest)
        errors = validate(root, base)
        self.assertTrue(any(e.startswith(f"{dest}:") and "missing template section" in e for e in errors), errors)
        self.assertTrue(any(e.startswith(f"{dest}:") and "unexpected non-template section" in e for e in errors), errors)

    def test_multi_marker_file_not_exempt_and_grants_no_baseline(self):
        dest = "stps/sig-virt/dest.md"
        multi = (
            f"<!-- STP-MOVED-TO: {dest} -->\n"
            "<!-- STP-MOVED-TO: stps/sig-virt/other.md -->\n\n"
            "# MOVED\n"
        )
        # Current multi-marker file is not exempted, and does not grant a move baseline to dest.
        old_rel = "stps/sig-virt/legacy.md"
        root, base = self.make_repo({old_rel: LEGACY_STP})
        self.write_file(root, old_rel, multi)
        self.write_file(root, dest, LEGACY_STP)
        self.git(root, "add", old_rel, dest)
        errors = validate(root, base)
        self.assertTrue(any(e.startswith(f"{old_rel}:") and "removed template section" in e for e in errors), errors)
        self.assertTrue(any(e.startswith(f"{dest}:") and "missing template section" in e for e in errors), errors)

        # Malformed multi-marker stub at base cannot spoof a baseline either.
        malformed_base = "stps/sig-virt/malformed-stub.md"
        root2, base2 = self.make_repo({malformed_base: multi})
        self.write_file(root2, malformed_base, _moved_stub(malformed_base, dest))
        self.write_file(root2, dest, LEGACY_STP)
        self.git(root2, "add", malformed_base, dest)
        errors2 = validate(root2, base2)
        self.assertTrue(any(e.startswith(f"{dest}:") and "missing template section" in e for e in errors2), errors2)

    def test_ambiguous_move_sources_do_not_guess_baseline(self):
        dest = "stps/sig-virt/merged.md"
        root, base = self.make_repo({
            "stps/sig-virt/old-a.md": LEGACY_STP,
            "stps/sig-virt/old-b.md": LEGACY_STP,
        })
        self.write_file(root, "stps/sig-virt/old-a.md", _moved_stub("stps/sig-virt/old-a.md", dest))
        self.write_file(root, "stps/sig-virt/old-b.md", _moved_stub("stps/sig-virt/old-b.md", dest))
        self.write_file(root, dest, LEGACY_STP)
        self.git(root, "add", "stps")
        errors = validate(root, base)
        self.assertTrue(any(e.startswith(f"{dest}:") and "missing template section" in e for e in errors), errors)
        self.assertTrue(any(e.startswith(f"{dest}:") and "unexpected non-template section" in e for e in errors), errors)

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

    def test_git_ls_files_failure_surfaces_error(self):
        root, base = self.make_repo({"stps/sig-virt/a.md": PARENT_TMPL})
        new_rel = "stps/sig-virt/new.md"
        self.write_file(root, new_rel, PARENT_TMPL)
        real_run_git = check_stp_structure._run_git

        for case, failure, expected_detail in (
            ("nonzero_exit", subprocess.CompletedProcess(["git", "ls-files"], 128, "", "fatal: index corrupt"), "fatal: index corrupt"),
            ("os_error", None, "git failed to execute"),
        ):
            def fake_run_git(r: Path, *args: str, _failure=failure):
                if args and args[0] == "ls-files":
                    return _failure
                return real_run_git(r, *args)

            expected_msg = f"cannot list tracked STP files via git ls-files: {expected_detail}"
            with self.subTest(case=case), mock.patch.object(check_stp_structure, "_run_git", side_effect=fake_run_git):
                with self.assertRaisesRegex(RuntimeError, expected_msg):
                    collect_targets(root, None)
                self.assertEqual(validate(root, base), [expected_msg])
                # Explicit paths skip collect_targets' ls-files, so _moved_baselines still surfaces the error for a new STP.
                self.assertEqual(validate(root, base, [Path(new_rel)]), [expected_msg])

    def test_make_repo_isolates_ambient_git_object_directory(self):
        empty_objects = tempfile.TemporaryDirectory()
        self.addCleanup(empty_objects.cleanup)
        ambient = {
            "GIT_OBJECT_DIRECTORY": empty_objects.name,
            "GIT_ALTERNATE_OBJECT_DIRECTORIES": empty_objects.name,
            "GIT_QUARANTINE_PATH": empty_objects.name,
        }
        outer = mock.patch.dict(os.environ, ambient)
        outer.start()
        self.addCleanup(outer.stop)
        root, base_oid = self.make_repo({"stps/sig-virt/legacy.md": LEGACY_STP})
        for var in ambient:
            self.assertNotIn(var, os.environ)
        self.git(root, "branch", "-M", "main")
        self.assertEqual(resolve_base_ref(root, None), (base_oid, None))
        self.assertEqual(validate(root), [])

    def test_live_repo_passes(self):
        self.assertEqual(validate(REPO_ROOT), [])


if __name__ == "__main__":
    unittest.main()
