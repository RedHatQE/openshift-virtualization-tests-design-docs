#!/usr/bin/env python3
"""Validate STP Markdown structure against rules derived from the STP templates."""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from bisect import bisect_left
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from markdown_it import MarkdownIt
from markdown_it.token import Token

_TOOLS_DIR = str(Path(__file__).resolve().parent)
if _TOOLS_DIR not in sys.path:
    sys.path.insert(0, _TOOLS_DIR)

from check_stp_moves import (
    MARKER,
    MOVED_HEADING,
    fixture_git_env,  # noqa: F401 (re-exported for tests)
    git_env,
    valid_status,
    visible_markdown,
    without_fenced_blocks,
    without_html_tags,
    without_inline_code,
)

Style = Literal["bold", "italic", "plain"]

PARENT_TEMPLATE_REL = Path("stps/stp-template/stp.md")
CHILD_TEMPLATE_REL = Path("stps/stp-template/child-stp.md")
LEGACY_STPS_PATH = "tools/legacy_stps.txt"
SECTION_III_SCENARIO_KEY = "Test Scenario"
SECTION_III_PRIORITY_KEY = "Priority"

GOVERNANCE_EXACT_PATHS = frozenset(
    {
        "README.md",
        "docs/stp-guide.md",
        "docs/testing-tiers.md",
        "AGENTS.md",
        "CLAUDE.md",
        ".coderabbit.yaml",
        ".pr_agent.toml",
        "tools/check_stp_moves.py",
        "tools/test_check_stp_moves.py",
        "tools/check_stp_structure.py",
        "tools/test_check_stp_structure.py",
        "tools/requirements-stp-structure.txt",
        ".github/workflows/check-stp-structure.yml",
        ".pre-commit-config.yaml",
    }
)

# Enable GFM tables only for is_pipe_table_text(); _md_parser() keeps tables off so pipe tables stay paragraph tokens.
_TABLE_PARSER = MarkdownIt("commonmark").enable("table")
HUNK_HEADER_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
CHECKBOX_PREFIX_RE = re.compile(r"^\[([ xX])\]\s*")
JIRA_KEY_RE = re.compile(r"^[A-Z][A-Z0-9]+-\d+(?:\s*,\s*[A-Z][A-Z0-9]+-\d+)*$")
SCENARIO_JIRA_KEY_RE = re.compile(r"^[A-Za-z][A-Za-z0-9]+-\d+(?:\s*,\s*[A-Za-z][A-Za-z0-9]+-\d+)*$")
GENERIC_PLACEHOLDER_RE = re.compile(r"^(?:tbd|todo|tba|wip|fixme|placeholder)(?:\b|$)")
NONE_START_RE = re.compile(r"^none(?:\s*[—–]|\s+-|$)", re.IGNORECASE)
NO_RISK_RE = re.compile(r"^none(?:\s*[—–]\s*|\s+-\s+)\S", re.IGNORECASE)
BARE_NA_RE = re.compile(
    r"^(?:n/?a|n\.a\.|not\s+applicable)(?:[\s.,/:;—–-]+(?:n/?a|n\.a\.|not\s+applicable))*[\s.,/:;—–-]*$",
    re.IGNORECASE,
)
PLAIN_KEY_RE = re.compile(r"^([^:\n]+?):\s*(.*)$")
EM_DASH_SPLIT_RE = re.compile(r"^\s*[—–-]\s+(.+)$")
OID_RE = re.compile(r"[0-9a-f]{40,64}")
INDENTED_BULLET_RE = re.compile(r"^\s+-\s+\S")


@dataclass(frozen=True)
class Diagnostic:
    relpath: str
    line: int
    start_line: int
    end_line: int
    message: str

    def format(self) -> str:
        return f"{self.relpath}:{self.line}: {self.message}"


@dataclass(frozen=True)
class KeySpec:
    name: str
    style: Style
    sub_keys: tuple[KeySpec, ...] = ()
    allow_flat_children: bool = False


@dataclass(frozen=True)
class ChecklistItemSpec:
    label: str
    sub_keys: tuple[KeySpec, ...]
    allow_plain_bullets: bool
    has_italic_note: bool
    nfr_categories: tuple[str, ...] = ()
    nfr_applicable_key: str | None = None
    nfr_non_applicable_key: str | None = None


@dataclass(frozen=True)
class ScopeSubSpec:
    heading: str
    kind: Literal["goals", "keyed_items"]
    priority_tags: tuple[str, ...] = ()
    sub_keys: tuple[KeySpec, ...] = ()


@dataclass(frozen=True)
class StrategyGroupSpec:
    heading: str
    items: tuple[ChecklistItemSpec, ...]


@dataclass(frozen=True)
class RiskCategorySpec:
    heading: str
    top_key: KeySpec
    mitigation_key: KeySpec
    supplemental_keys: tuple[KeySpec, ...]
    signoff_key: KeySpec


@dataclass(frozen=True)
class TemplateSchema:
    kind: Literal["parent", "child"]
    h1_title: str
    h2_suffix: str
    headings: tuple[tuple[int, str], ...]
    metadata_fields: tuple[KeySpec, ...]
    conventions_heading: str
    maturity_phases: tuple[str, ...]
    section_i1_items: tuple[ChecklistItemSpec, ...]
    section_i2_sub_keys: tuple[KeySpec, ...]
    section_i3_items: tuple[ChecklistItemSpec, ...]
    section_ii1_subs: tuple[ScopeSubSpec, ...]
    section_ii2_groups: tuple[StrategyGroupSpec, ...]
    section_ii3_mode: Literal["keyed", "plain_bullets"]
    section_ii3_fields: tuple[KeySpec, ...]
    section_ii3_1_fields: tuple[KeySpec, ...]
    section_ii5_categories: tuple[RiskCategorySpec, ...]
    section_iii_sub_keys: tuple[KeySpec, ...]
    section_iv_roles: tuple[KeySpec, ...]
    placeholders: frozenset[str]
    allowed_bracket_tokens: frozenset[str]


@dataclass
class ListItem:
    inline: Token
    start_line: int
    end_line: int
    children: list[ListItem]
    has_table: bool = False
    has_ordered_sublist: bool = False
    continuation_inlines: tuple[tuple[Token, int, int], ...] = ()


@dataclass
class Block:
    kind: Literal["bold_heading", "paragraph", "bullet_list", "ordered_list", "table", "hr", "other"]
    start_line: int
    end_line: int
    text: str = ""
    inline: Token | None = None
    items: list[ListItem] | None = None


@dataclass
class SectionSlice:
    level: int
    title: str
    line: int
    end_line: int
    blocks: list[Block]


# ---------------------------------------------------------------------------
# Legacy STP registry
# ---------------------------------------------------------------------------


def _parse_legacy_stps_text(text: str) -> frozenset[str]:
    entries: set[str] = set()
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        entries.add(line)
    return frozenset(entries)


def load_legacy_stps(root: Path) -> frozenset[str]:
    """Load pre-template legacy STP paths from tools/legacy_stps.txt (missing -> empty set)."""
    path = root / LEGACY_STPS_PATH
    if _has_symlink_component(path, root):
        raise ValueError(f"{LEGACY_STPS_PATH}: symlinked legacy list is not allowed")
    if not path.exists():
        return frozenset()
    try:
        path.resolve().relative_to(root.resolve())
    except (OSError, RuntimeError, ValueError) as error:
        raise ValueError(f"{LEGACY_STPS_PATH}: legacy list must remain inside the repository") from error
    if not path.is_file():
        raise ValueError(f"{LEGACY_STPS_PATH}: expected a regular file")
    return _parse_legacy_stps_text(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Token-stream HTML comment scanner & moved-STP stub detection
# ---------------------------------------------------------------------------


def _md_parser() -> MarkdownIt:
    return MarkdownIt("commonmark")


def _find_line_starts(lines: list[str]) -> list[int]:
    starts: list[int] = []
    offset = 0
    for line in lines:
        starts.append(offset)
        offset += len(line)
    return starts


def _offset_to_line(line_starts: list[int], pos: int) -> int:
    lo, hi = 0, len(line_starts) - 1
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if line_starts[mid] <= pos:
            lo = mid
        else:
            hi = mid - 1
    return lo + 1


def _advance_past_code_span(raw: str, pos: int) -> tuple[int, int]:
    """Advance past the next CommonMark backtick code span at/after pos.

    Returns (new_pos, newline_count_inside_code_span).
    """
    n = len(raw)
    i = pos
    while i < n:
        if raw[i] == "\\":
            i += 2
            continue
        if raw[i] == "`":
            j = i
            while j < n and raw[j] == "`":
                j += 1
            ticks = j - i
            k = j
            while k < n:
                if raw[k] == "`":
                    m = k
                    while m < n and raw[m] == "`":
                        m += 1
                    if m - k == ticks:
                        return m, raw[i:m].count("\n")
                    k = m
                    continue
                k += 1
            i = j
            continue
        i += 1
    return pos, 0


def scan_html_comments(text: str) -> tuple[list[tuple[int, int]], str]:
    """Find HTML comments outside code blocks, fences, and inline code spans using markdown-it-py tokens.

    Returns (list of 1-based (start_line, end_line) spans, comment-stripped text with
    identical line numbers).
    """
    lines = text.splitlines(keepends=True)
    if not lines:
        return [], text
    tokens = _md_parser().parse(text)
    line_starts = _find_line_starts(lines)

    char_ranges: list[tuple[int, int]] = []
    line_spans: list[tuple[int, int]] = []
    covered_until = 0

    for tok in tokens:
        if tok.type in ("code_block", "fence"):
            continue
        if tok.type == "html_block" and tok.map:
            block_start = line_starts[tok.map[0]]
            block_end = line_starts[tok.map[1]] if tok.map[1] < len(line_starts) else len(text)
            if block_end <= covered_until:
                continue
            search_from = max(block_start, covered_until)
            while search_from < block_end:
                open_idx = text.find("<!--", search_from, block_end)
                if open_idx == -1:
                    break
                if text.startswith("<!-->", open_idx):
                    c_end = open_idx + 5
                    end_pos = c_end - 1
                elif text.startswith("<!--->", open_idx):
                    c_end = open_idx + 6
                    end_pos = c_end - 1
                else:
                    close_idx = text.find("-->", open_idx + 4)
                    if close_idx == -1:
                        c_end = len(text)
                        end_pos = max(open_idx, c_end - 1)
                        if text[c_end - 1 : c_end] == "\n" and c_end - 1 > open_idx:
                            end_pos = c_end - 2
                    else:
                        c_end = close_idx + 3
                        end_pos = c_end - 1
                char_ranges.append((open_idx, c_end))
                line_spans.append((_offset_to_line(line_starts, open_idx), _offset_to_line(line_starts, end_pos)))
                covered_until = max(covered_until, c_end)
                search_from = c_end
        elif tok.type == "inline" and tok.map and tok.children:
            slice_start = line_starts[tok.map[0]]
            slice_end = line_starts[tok.map[1]] if tok.map[1] < len(line_starts) else len(text)
            if slice_end <= covered_until:
                continue
            raw_slice = text[slice_start:slice_end]
            if "<!--" not in raw_slice:
                continue
            cursor = max(0, covered_until - slice_start)
            flat_children: list[Token] = []
            for ch in tok.children:
                if ch.type == "image" and ch.children:
                    flat_children.extend(ch.children)
                else:
                    flat_children.append(ch)
            for ch in flat_children:
                if ch.type == "code_inline":
                    cursor, _ = _advance_past_code_span(raw_slice, cursor)
                elif ch.type in ("softbreak", "hardbreak"):
                    nl = raw_slice.find("\n", cursor)
                    if nl != -1:
                        cursor = nl + 1
                elif ch.type == "html_inline":
                    found = raw_slice.find(ch.content, cursor)
                    if found == -1:
                        continue
                    cursor = found + len(ch.content)
                    if ch.content.startswith("<!--"):
                        c_start = slice_start + found
                        c_end = c_start + len(ch.content)
                        if c_start < covered_until:
                            continue
                        char_ranges.append((c_start, c_end))
                        line_spans.append(
                            (_offset_to_line(line_starts, c_start), _offset_to_line(line_starts, max(c_start, c_end - 1)))
                        )
                        covered_until = max(covered_until, c_end)
                elif ch.type == "text" and "<!--" in ch.content:
                    for _ in range(ch.content.count("<!--")):
                        found = raw_slice.find("<!--", cursor)
                        if found == -1:
                            break
                        c_start = slice_start + found
                        cursor = found + 4
                        if c_start < covered_until or any(s <= c_start < e for s, e in char_ranges):
                            continue
                        line_no = _offset_to_line(line_starts, c_start)
                        line_spans.append((line_no, line_no))

    if not char_ranges:
        return line_spans, text

    parts: list[str] = []
    pos = 0
    for start, end in sorted(char_ranges):
        if start < pos:
            continue
        parts.append(text[pos:start])
        parts.append("\n" * text[start:end].count("\n"))
        pos = end
    parts.append(text[pos:])
    return line_spans, "".join(parts)


def is_moved_stub(text: str) -> bool:
    """Return True iff text is strictly a minimal permanent STP move stub.

    Requires exactly one STP-MOVED-TO marker, '# MOVED' as the sole Markdown heading,
    and no extra STP structure (no lists, tables, code blocks, quotes, rules, or bold subheadings).
    """
    content = without_fenced_blocks(text)
    marker_content = without_html_tags(without_inline_code(content))
    if len(MARKER.findall(marker_content)) != 1:
        return False
    visible = visible_markdown(content)
    if not MOVED_HEADING.search(visible):
        return False

    _, stripped = scan_html_comments(text)
    tokens = _md_parser().parse(stripped)
    headings: list[tuple[int, str]] = []
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok.type == "heading_open":
            level = int(tok.tag[1])
            title = inline_plain_text(tokens[i + 1]).strip()
            headings.append((level, title))
            i += 3
        elif tok.type == "paragraph_open":
            inl = tokens[i + 1]
            if is_pipe_table_text(inl.content) or is_standalone_bold(inl) is not None:
                return False
            i += 3
        else:
            # Disallow lists, code blocks, fences, blockquotes, horizontal rules, or extra HTML blocks.
            return False
    return headings == [(1, "MOVED")]


# ---------------------------------------------------------------------------
# AST helpers (markdown-it-py CommonMark)
# ---------------------------------------------------------------------------


def _span(token: Token, fallback: int = 1) -> tuple[int, int]:
    if token.map:
        start = token.map[0] + 1
        end = max(start, token.map[1])
        return start, end
    return fallback, fallback


def inline_plain_text(token: Token) -> str:
    if not token.children:
        return token.content
    out: list[str] = []
    for child in token.children:
        if child.type in ("text", "code_inline", "html_inline"):
            out.append(child.content)
        elif child.type in ("softbreak", "hardbreak"):
            out.append(" ")
    return "".join(out)


def _strip_empty_text(children: list[Token]) -> list[Token]:
    return [c for c in children if not (c.type == "text" and c.content == "")]


def _extract_leading_styled(token: Token, open_type: str, close_type: str) -> tuple[str, str] | None:
    """If inline starts with a styled span (strong/em), return (styled_text, rest_text)."""
    children = _strip_empty_text(token.children or [])
    if not children or children[0].type != open_type:
        return None
    depth = 0
    styled_parts: list[str] = []
    close_idx = -1
    for idx, child in enumerate(children):
        if child.type == open_type:
            depth += 1
        elif child.type == close_type:
            depth -= 1
            if depth == 0:
                close_idx = idx
                break
        elif child.type in ("text", "code_inline", "html_inline"):
            styled_parts.append(child.content)
        elif child.type in ("softbreak", "hardbreak"):
            styled_parts.append(" ")
    if close_idx == -1:
        return None
    rest_parts: list[str] = []
    for child in children[close_idx + 1 :]:
        if child.type in ("text", "code_inline", "html_inline"):
            rest_parts.append(child.content)
        elif child.type in ("softbreak", "hardbreak"):
            rest_parts.append(" ")
    return "".join(styled_parts).strip(), "".join(rest_parts).strip()


def parse_styled_key(token: Token) -> tuple[Style, str, str] | None:
    """Parse a leading `**Key:** rest` or `*Key:* rest` from an inline token."""
    for style, open_t, close_t in (("bold", "strong_open", "strong_close"), ("italic", "em_open", "em_close")):
        extracted = _extract_leading_styled(token, open_t, close_t)
        if extracted is None:
            continue
        label, rest = extracted
        if label.endswith(":"):
            return style, label[:-1].strip(), rest
    return None


def parse_colon_outside_styled_key(token: Token) -> tuple[Style, str, str] | None:
    """Detect a leading `**Key**: rest` or `*Key*: rest` where the colon sits outside emphasis."""
    for style, open_t, close_t in (("bold", "strong_open", "strong_close"), ("italic", "em_open", "em_close")):
        extracted = _extract_leading_styled(token, open_t, close_t)
        if extracted is None:
            continue
        label, rest = extracted
        if label and not label.endswith(":") and rest.startswith(":"):
            return style, label.strip(), rest[1:].strip()
    return None


def parse_any_key(token: Token) -> tuple[Style, str, str] | None:
    """Parse bold `**Key:** rest`, italic `*Key:* rest`, or plain `Key: rest`."""
    styled = parse_styled_key(token)
    if styled is not None:
        return styled
    plain = inline_plain_text(token).strip()
    match = PLAIN_KEY_RE.match(plain)
    if match:
        return "plain", match.group(1).strip(), match.group(2).strip()
    return None


@dataclass
class _EmphasisFrame:
    open_type: str
    open_idx: int
    has_link: bool = False
    has_non_code_text: bool = False
    has_any_non_ws: bool = False
    ends_with_prose_colon: bool = False
    child_matched: bool = False


def _find_embedded_field_labels(token: Token, *, skip_leading: bool = False) -> list[str]:
    """Return bold/italic field labels (e.g. `**Implementation PR:**` or `*Extra:*`) embedded in a value.

    Spans made solely of inline code (`code_inline`) and markdown links (`link_open`..`link_close`)
    are excluded; nested emphasis spans are inspected independently.
    """
    children = _strip_empty_text(token.children or [])
    if not children:
        return []

    idx = 0
    if skip_leading and children[0].type in ("strong_open", "em_open"):
        open_t = children[0].type
        close_t = "strong_close" if open_t == "strong_open" else "em_close"
        depth = 0
        while idx < len(children):
            if children[idx].type == open_t:
                depth += 1
            elif children[idx].type == close_t:
                depth -= 1
                if depth == 0:
                    idx += 1
                    break
            idx += 1

    labels: list[str] = []
    link_depth = 0
    stack: list[_EmphasisFrame] = []
    for pos in range(idx, len(children)):
        tok = children[pos]
        if tok.type == "link_open":
            link_depth += 1
            if stack:
                stack[-1].has_link = True
        elif tok.type == "link_close":
            link_depth = max(0, link_depth - 1)
        elif link_depth > 0:
            continue
        elif tok.type in ("strong_open", "em_open"):
            stack.append(_EmphasisFrame(tok.type, pos))
        elif tok.type in ("strong_close", "em_close"):
            expected_open = "strong_open" if tok.type == "strong_close" else "em_open"
            if not stack or stack[-1].open_type != expected_open:
                continue
            frame = stack.pop()
            matched_here = False
            if not frame.has_link and frame.has_non_code_text and not frame.child_matched:
                ends_colon = frame.ends_with_prose_colon
                next_colon = (
                    not ends_colon
                    and pos + 1 < len(children)
                    and children[pos + 1].type == "text"
                    and children[pos + 1].content.startswith(":")
                )
                if ends_colon or next_colon:
                    parts: list[str] = []
                    for inner in children[frame.open_idx + 1 : pos]:
                        if inner.type in ("text", "code_inline", "html_inline"):
                            parts.append(inner.content)
                        elif inner.type in ("softbreak", "hardbreak"):
                            parts.append(" ")
                    styled_text = "".join(parts).strip()
                    label = styled_text[:-1].strip() if ends_colon else styled_text
                    if label:
                        labels.append(label)
                        matched_here = True
            if stack:
                parent = stack[-1]
                if frame.has_link:
                    parent.has_link = True
                if frame.has_non_code_text:
                    parent.has_non_code_text = True
                if frame.has_any_non_ws:
                    parent.has_any_non_ws = True
                    parent.ends_with_prose_colon = frame.ends_with_prose_colon
                if matched_here or frame.child_matched:
                    parent.child_matched = True
        elif stack:
            if tok.type in ("text", "html_inline"):
                stripped = tok.content.strip()
                if stripped:
                    stack[-1].has_any_non_ws = True
                    if stripped.strip(":"):
                        stack[-1].has_non_code_text = True
                    stack[-1].ends_with_prose_colon = stripped.endswith(":")
            elif tok.type == "code_inline":
                stripped = tok.content.strip()
                if stripped:
                    stack[-1].has_any_non_ws = True
                    stack[-1].ends_with_prose_colon = False
    return labels


def _check_embedded_field_labels(
    relpath: str,
    token: Token,
    start_line: int,
    end_line: int,
    diags: list[Diagnostic],
    context: str,
    *,
    skip_leading: bool = False,
    span_anchor: tuple[int, int] | None = None,
) -> None:
    s_line, e_line = span_anchor if span_anchor is not None else (start_line, end_line)
    for emb in _find_embedded_field_labels(token, skip_leading=skip_leading):
        diags.append(
            Diagnostic(
                relpath,
                start_line,
                s_line,
                e_line,
                f"{context}: embedded field label '{emb}' is not allowed inside field value",
            )
        )


def _check_item_embedded_field_labels(
    relpath: str,
    item: ListItem,
    diags: list[Diagnostic],
    context: str,
    *,
    skip_leading: bool = False,
    span_anchor: tuple[int, int] | None = None,
) -> None:
    anchor = span_anchor if span_anchor is not None else (item.start_line, item.end_line)
    _check_embedded_field_labels(
        relpath,
        item.inline,
        item.start_line,
        item.end_line,
        diags,
        context,
        skip_leading=skip_leading,
        span_anchor=anchor,
    )
    for cont_inline, cont_start, cont_end in item.continuation_inlines:
        _check_embedded_field_labels(
            relpath,
            cont_inline,
            cont_start,
            cont_end,
            diags,
            context,
            skip_leading=False,
            span_anchor=anchor,
        )


def _check_item_embedded_labels_recursive(
    relpath: str,
    item: ListItem,
    diags: list[Diagnostic],
    context: str,
) -> None:
    _check_item_embedded_field_labels(relpath, item, diags, context)
    for child in item.children:
        _check_item_embedded_labels_recursive(relpath, child, diags, context)


def is_standalone_bold(token: Token) -> str | None:
    extracted = _extract_leading_styled(token, "strong_open", "strong_close")
    if extracted is None:
        return None
    label, rest = extracted
    if rest == "" and label:
        return label
    return None


def is_standalone_italic(token: Token) -> str | None:
    extracted = _extract_leading_styled(token, "em_open", "em_close")
    if extracted is None:
        return None
    label, rest = extracted
    if rest == "" and label:
        return label
    return None


def is_pipe_table_text(text: str) -> bool:
    if "|" not in text or "\n" not in text:
        return False
    return any(tok.type == "table_open" for tok in _TABLE_PARSER.parse(text))


def parse_checkbox_item(token: Token) -> tuple[bool, str | None, str] | None:
    """Parse `- [ ] ...` / `- [x] ...` inline token.

    Returns (checked, leading_bold_label_or_None, full_text_after_checkbox).
    """
    children = _strip_empty_text(token.children or [])
    if not children or children[0].type != "text":
        return None
    match = CHECKBOX_PREFIX_RE.match(children[0].content)
    if not match:
        return None
    checked = match.group(1).lower() == "x"
    after_prefix = children[0].content[match.end() :]
    bold_label: str | None = None
    if after_prefix == "" and len(children) >= 3 and children[1].type == "strong_open":
        parts: list[str] = []
        depth = 0
        for child in children[1:]:
            if child.type == "strong_open":
                depth += 1
            elif child.type == "strong_close":
                depth -= 1
                if depth == 0:
                    bold_label = "".join(parts).strip()
                    break
            elif child.type in ("text", "code_inline"):
                parts.append(child.content)
            elif child.type in ("softbreak", "hardbreak"):
                parts.append(" ")
    full_after = inline_plain_text(token)[match.end() :].strip()
    return checked, bold_label, full_after


def _parse_list_items(tokens: list[Token], open_idx: int) -> tuple[list[ListItem], int]:
    """Parse a bullet_list_open ... bullet_list_close block into ListItem trees."""
    items: list[ListItem] = []
    i = open_idx + 1
    while i < len(tokens) and tokens[i].type != "bullet_list_close":
        if tokens[i].type == "list_item_open":
            start_line, end_line = _span(tokens[i])
            first_inline: Token | None = None
            continuation_inlines: list[tuple[Token, int, int]] = []
            children: list[ListItem] = []
            has_table = False
            has_ordered = False
            j = i + 1
            while j < len(tokens) and tokens[j].type != "list_item_close":
                tok = tokens[j]
                if tok.type == "paragraph_open":
                    inl = tokens[j + 1]
                    if first_inline is None:
                        first_inline = inl
                    else:
                        p_start, p_end = _span(tok, start_line)
                        continuation_inlines.append((inl, p_start, p_end))
                    if is_pipe_table_text(inl.content):
                        has_table = True
                    j += 3
                elif tok.type == "bullet_list_open":
                    sub_items, j = _parse_list_items(tokens, j)
                    children.extend(sub_items)
                elif tok.type == "ordered_list_open":
                    has_ordered = True
                    depth = 1
                    j += 1
                    while j < len(tokens) and depth > 0:
                        if tokens[j].type == "ordered_list_open":
                            depth += 1
                        elif tokens[j].type == "ordered_list_close":
                            depth -= 1
                        j += 1
                else:
                    j += 1
            if first_inline is None:
                first_inline = Token("inline", "", 0)
                first_inline.children = []
            items.append(
                ListItem(
                    inline=first_inline,
                    start_line=start_line,
                    end_line=end_line,
                    children=children,
                    has_table=has_table,
                    has_ordered_sublist=has_ordered,
                    continuation_inlines=tuple(continuation_inlines),
                )
            )
            i = j + 1
        else:
            i += 1
    return items, i + 1


def parse_document(
    stripped_text: str,
    tokens: list[Token] | None = None,
) -> tuple[list[tuple[int, str, int]], list[SectionSlice]]:
    """Parse comment-stripped Markdown into (all headings, h3/h4 section slices)."""
    if tokens is None:
        tokens = _md_parser().parse(stripped_text)
    total_lines = max(1, len(stripped_text.splitlines()))

    all_headings: list[tuple[int, str, int]] = []
    heading_positions: list[tuple[int, int, str, int]] = []

    i = 0
    while i < len(tokens):
        if tokens[i].type == "heading_open":
            level = int(tokens[i].tag[1])
            line, _ = _span(tokens[i])
            title = inline_plain_text(tokens[i + 1]).strip()
            all_headings.append((level, title, line))
            if level in (3, 4):
                heading_positions.append((i, level, title, line))
            i += 3
        else:
            i += 1

    slices: list[SectionSlice] = []
    for idx, (tok_idx, level, title, line) in enumerate(heading_positions):
        end_tok = heading_positions[idx + 1][0] if idx + 1 < len(heading_positions) else len(tokens)
        end_line = (heading_positions[idx + 1][3] - 1) if idx + 1 < len(heading_positions) else total_lines
        blocks: list[Block] = []
        k = tok_idx + 3
        while k < end_tok:
            tok = tokens[k]
            if tok.type == "heading_open":
                k += 3
            elif tok.type == "paragraph_open":
                s_line, e_line = _span(tok, line)
                inl = tokens[k + 1]
                bold = is_standalone_bold(inl)
                if bold is not None:
                    blocks.append(Block("bold_heading", s_line, e_line, text=bold, inline=inl))
                elif is_pipe_table_text(inl.content):
                    blocks.append(Block("table", s_line, e_line, text=inl.content, inline=inl))
                else:
                    blocks.append(Block("paragraph", s_line, e_line, text=inline_plain_text(inl).strip(), inline=inl))
                k += 3
            elif tok.type == "bullet_list_open":
                s_line, e_line = _span(tok, line)
                items, k = _parse_list_items(tokens, k)
                blocks.append(Block("bullet_list", s_line, e_line, items=items))
            elif tok.type == "ordered_list_open":
                s_line, e_line = _span(tok, line)
                depth = 1
                k += 1
                while k < end_tok and depth > 0:
                    if tokens[k].type == "ordered_list_open":
                        depth += 1
                    elif tokens[k].type == "ordered_list_close":
                        depth -= 1
                    k += 1
                blocks.append(Block("ordered_list", s_line, e_line))
            elif tok.type == "hr":
                s_line, e_line = _span(tok, line)
                blocks.append(Block("hr", s_line, e_line))
                k += 1
            elif tok.type == "blockquote_open":
                s_line, e_line = _span(tok, line)
                depth = 1
                ol_depth = 0
                found_disallowed = False
                k += 1
                while k < end_tok and depth > 0:
                    inner = tokens[k]
                    if inner.type == "blockquote_open":
                        depth += 1
                    elif inner.type == "blockquote_close":
                        depth -= 1
                    elif inner.type == "ordered_list_open":
                        if ol_depth == 0:
                            ol_s, ol_e = _span(inner, s_line)
                            blocks.append(Block("ordered_list", ol_s, ol_e))
                            found_disallowed = True
                        ol_depth += 1
                    elif inner.type == "ordered_list_close":
                        ol_depth = max(0, ol_depth - 1)
                    elif inner.type == "paragraph_open" and k + 1 < end_tok and tokens[k + 1].type == "inline":
                        inl = tokens[k + 1]
                        if is_pipe_table_text(inl.content):
                            tb_s, tb_e = _span(inner, s_line)
                            blocks.append(Block("table", tb_s, tb_e, text=inl.content, inline=inl))
                            found_disallowed = True
                    k += 1
                if not found_disallowed:
                    blocks.append(Block("other", s_line, e_line))
            else:
                s_line, e_line = _span(tok, line)
                if tok.nesting == 1:
                    depth = 1
                    k += 1
                    while k < end_tok and depth > 0:
                        depth += tokens[k].nesting
                        k += 1
                else:
                    k += 1
                blocks.append(Block("other", s_line, e_line))
        slices.append(SectionSlice(level=level, title=title, line=line, end_line=end_line, blocks=blocks))

    return all_headings, slices


# ---------------------------------------------------------------------------
# Bracket / placeholder extraction (markdown-it-py token stream)
# ---------------------------------------------------------------------------


def _normalize_bracket(inner: str) -> str:
    return " ".join(inner.split()).lower()


def _extract_balanced_brackets_from_segments(
    segments: list[tuple[str, bool, int]],
) -> list[tuple[int, str, str]]:
    """Extract balanced `[inner]` segments from (text, is_code, line_no) triples without splitting code spans."""
    results: list[tuple[int, str, str]] = []
    # Flatten to a character stream tagging which positions are structural text (not code_inline) and their line.
    chars: list[str] = []
    is_text: list[bool] = []
    char_lines: list[int] = []
    for piece, is_code, seg_line in segments:
        line = seg_line
        for ch in piece:
            chars.append(ch)
            is_text.append(not is_code)
            char_lines.append(line)
            if ch == "\n":
                line += 1

    n = len(chars)
    i = 0
    while i < n:
        if is_text[i] and chars[i] == "[":
            depth = 1
            j = i + 1
            while j < n and depth > 0:
                if is_text[j]:
                    if chars[j] == "[":
                        depth += 1
                    elif chars[j] == "]":
                        depth -= 1
                j += 1
            if depth == 0:
                raw = "".join(chars[i:j])
                inner = "".join(chars[i + 1 : j - 1])
                results.append((char_lines[i], raw, inner))
                # Recurse into non-code text inside the outer bracket (e.g. `[..., or "None — [why]"]`).
                inner_segs: list[tuple[str, bool, int]] = []
                k = i + 1
                while k < j - 1:
                    flag = is_text[k]
                    seg_l = char_lines[k]
                    start = k
                    while k < j - 1 and is_text[k] == flag and char_lines[k] == seg_l:
                        k += 1
                    inner_segs.append(("".join(chars[start:k]), not flag, seg_l))
                if any(not is_code and "[" in txt for txt, is_code, _ in inner_segs):
                    results.extend(_extract_balanced_brackets_from_segments(inner_segs))
                i = j
                continue
        i += 1
    return results


def _iter_non_link_brackets(text: str, tokens: list[Token] | None = None) -> list[tuple[int, str, str]]:
    """Return list of (1-based line, raw_bracket_text, inner_text) from non-code, non-link text tokens."""
    if tokens is None:
        tokens = _md_parser().parse(text)
    results: list[tuple[int, str, str]] = []
    in_list_item_first_para = False

    for tok in tokens:
        if tok.type == "list_item_open":
            in_list_item_first_para = True
            continue
        if tok.type in ("code_block", "fence", "html_block"):
            in_list_item_first_para = False
            continue
        if tok.type != "inline" or not tok.children:
            if tok.type != "paragraph_open":
                in_list_item_first_para = False
            continue

        cur_line = (tok.map[0] + 1) if tok.map else 1
        raw_content = tok.content
        raw_cursor = 0
        link_depth = 0
        buf: list[tuple[str, bool, int]] = []
        open_brackets = 0

        def flush_buf() -> None:
            nonlocal buf, open_brackets
            if buf:
                results.extend(_extract_balanced_brackets_from_segments(buf))
                buf = []
                open_brackets = 0

        for c_idx, ch in enumerate(tok.children):
            if ch.type == "link_open":
                flush_buf()
                link_depth += 1
                continue
            if ch.type == "link_close":
                link_depth = max(0, link_depth - 1)
                continue
            if ch.type == "image":
                flush_buf()
                continue
            if ch.type in ("softbreak", "hardbreak"):
                if open_brackets == 0:
                    flush_buf()
                elif link_depth == 0:
                    buf.append((" ", False, cur_line))
                cur_line += 1
                nl = raw_content.find("\n", raw_cursor)
                if nl != -1:
                    raw_cursor = nl + 1
                continue
            if ch.type == "code_inline":
                raw_cursor, nl_count = _advance_past_code_span(raw_content, raw_cursor)
                if link_depth == 0 and open_brackets > 0:
                    buf.append((f"`{ch.content}`", True, cur_line))
                cur_line += nl_count
                continue
            if ch.type == "html_inline":
                cur_line += ch.content.count("\n")
                continue
            if ch.type == "text" and link_depth == 0:
                piece = ch.content
                if in_list_item_first_para and c_idx == 0:
                    m = CHECKBOX_PREFIX_RE.match(piece)
                    if m:
                        piece = piece[m.end() :]
                if not piece:
                    continue
                buf.append((piece, False, cur_line))
                for c in piece:
                    if c == "[":
                        open_brackets += 1
                    elif c == "]" and open_brackets > 0:
                        open_brackets -= 1
                if open_brackets == 0:
                    flush_buf()

        flush_buf()
        in_list_item_first_para = False

    return results


# ---------------------------------------------------------------------------
# Template Schema Extraction (100% derived from template ASTs)
# ---------------------------------------------------------------------------


def _first_bullet_list(blocks: list[Block]) -> list[ListItem]:
    items: list[ListItem] = []
    for block in blocks:
        if block.kind == "bullet_list" and block.items:
            items.extend(block.items)
    return items


def _extract_checklist_items(items: list[ListItem]) -> tuple[ChecklistItemSpec, ...]:
    specs: list[ChecklistItemSpec] = []
    for item in items:
        parsed = parse_checkbox_item(item.inline)
        if parsed is None or not parsed[1]:
            raise ValueError(f"Expected checkbox item with bold label at line {item.start_line}")
        _, label, _ = parsed
        sub_keys: list[KeySpec] = []
        allow_plain_bullets = False
        has_italic_note = False
        nfr_categories: list[str] = []
        nfr_applicable_key: str | None = None
        nfr_non_applicable_key: str | None = None
        for child in item.children:
            styled = parse_styled_key(child.inline)
            if styled is not None:
                c_style, c_name, _ = styled
                sub_keys.append(KeySpec(c_name, c_style, allow_flat_children=bool(child.children)))
                if child.children:
                    cats: list[str] = []
                    for grand in child.children:
                        g_plain = inline_plain_text(grand.inline).strip()
                        if not g_plain.startswith("["):
                            m = PLAIN_KEY_RE.match(g_plain)
                            if m:
                                cats.append(m.group(1).strip())
                    if cats:
                        nfr_categories = cats
                        nfr_applicable_key = c_name
            elif is_standalone_italic(child.inline) is not None:
                has_italic_note = True
            else:
                allow_plain_bullets = True
        if nfr_categories and len(sub_keys) >= 2:
            for sk in sub_keys:
                if sk.name != nfr_applicable_key:
                    nfr_non_applicable_key = sk.name
                    break
        specs.append(
            ChecklistItemSpec(
                label=label,
                sub_keys=tuple(sub_keys),
                allow_plain_bullets=allow_plain_bullets,
                has_italic_note=has_italic_note,
                nfr_categories=tuple(nfr_categories),
                nfr_applicable_key=nfr_applicable_key,
                nfr_non_applicable_key=nfr_non_applicable_key,
            )
        )
    return tuple(specs)


def _extract_item_sub_keys(item: ListItem) -> tuple[KeySpec, ...]:
    keys: list[KeySpec] = []
    for child in item.children:
        parsed = parse_styled_key(child.inline)
        if parsed is None:
            raise ValueError(f"Expected styled sub-key at line {child.start_line}")
        keys.append(KeySpec(parsed[1], parsed[0], allow_flat_children=bool(child.children)))
    return tuple(keys)


def _split_by_bold_headings(blocks: list[Block]) -> list[tuple[str, list[Block]]]:
    groups: list[tuple[str, list[Block]]] = []
    current_heading: str | None = None
    current_blocks: list[Block] = []
    for block in blocks:
        if block.kind == "bold_heading":
            if current_heading is not None:
                groups.append((current_heading, current_blocks))
            current_heading = block.text
            current_blocks = []
        elif current_heading is not None:
            current_blocks.append(block)
    if current_heading is not None:
        groups.append((current_heading, current_blocks))
    return groups


def _extract_priority_tags(items: list[ListItem]) -> tuple[str, ...]:
    tags: list[str] = []
    for item in items:
        extracted = _extract_leading_styled(item.inline, "strong_open", "strong_close")
        if extracted is None:
            continue
        m = re.fullmatch(r"\[(P\d+)\]", extracted[0])
        if m and m.group(1) not in tags:
            tags.append(m.group(1))
    return tuple(tags)


def parse_template_text(
    text: str,
    label: str,
    kind: Literal["parent", "child"],
    parent_phases: tuple[str, ...] = (),
) -> TemplateSchema:
    raw_lines = text.splitlines()
    _, stripped = scan_html_comments(text)
    stripped_tokens = _md_parser().parse(stripped)
    all_headings, slices = parse_document(stripped, tokens=stripped_tokens)

    h1s = [h for h in all_headings if h[0] == 1]
    h2s = [h for h in all_headings if h[0] == 2]
    if len(h1s) != 1 or len(h2s) != 1:
        raise ValueError(f"{label}: template must contain exactly one h1 and one h2")
    if h1s[0][2] >= h2s[0][2] or (slices and h2s[0][2] >= slices[0].line):
        raise ValueError(f"{label}: template h1 must appear before h2 and both before sections")
    h1_title = h1s[0][1]
    h2_text = h2s[0][1]
    bracket_end = h2_text.find("]")
    if bracket_end == -1 or not h2_text[bracket_end + 1 :].strip():
        raise ValueError(f"{label}: template h2 must contain a placeholder followed by a title suffix")
    h2_suffix = h2_text[bracket_end + 1 :]

    section_headings = tuple((s.level, s.title) for s in slices)
    h3_indices = [idx for idx, s in enumerate(slices) if s.level == 3]
    if len(h3_indices) != 6:
        raise ValueError(f"{label}: expected 6 h3 top-level sections, found {len(h3_indices)}")

    meta_slice = slices[h3_indices[0]]
    sec1_h4s = [slices[i] for i in range(h3_indices[2] + 1, h3_indices[3]) if slices[i].level == 4]
    sec2_h4s = [slices[i] for i in range(h3_indices[3] + 1, h3_indices[4]) if slices[i].level == 4]
    sec3_slice = slices[h3_indices[4]]
    sec4_slice = slices[h3_indices[5]]

    if len(sec1_h4s) != 3 or len(sec2_h4s) != 6:
        raise ValueError(f"{label}: expected 3 h4 sections in I and 6 h4 sections in II")

    # Metadata & Tracking
    meta_fields: list[KeySpec] = []
    conventions_heading = ""
    conventions_line = meta_slice.end_line + 1
    maturity_phases: list[str] = []
    meta_list_items: list[ListItem] = []
    seen_conventions = False
    for block in meta_slice.blocks:
        if block.kind == "bold_heading":
            conventions_heading = block.text
            conventions_line = block.start_line
            seen_conventions = True
        elif block.kind == "bullet_list" and block.items and not seen_conventions:
            meta_list_items.extend(block.items)

    for idx, item in enumerate(meta_list_items):
        parsed = parse_styled_key(item.inline)
        if parsed is None:
            raise ValueError(f"{label}:{item.start_line}: expected bold metadata field")
        sub_keys: list[KeySpec] = []
        for child in item.children:
            sub = parse_any_key(child.inline)
            if sub is None:
                raise ValueError(f"{label}:{child.start_line}: expected metadata sub-key")
            sub_keys.append(KeySpec(sub[1], sub[0]))
            maturity_phases.append(sub[1])
        # Detect fields whose template comment demonstrates flat nested bullets (e.g. Child STPs).
        next_start = meta_list_items[idx + 1].start_line if idx + 1 < len(meta_list_items) else conventions_line
        item_raw_span = raw_lines[item.start_line : max(item.start_line, next_start - 1)]
        allow_flat_children = (not sub_keys) and any(INDENTED_BULLET_RE.match(ln) for ln in item_raw_span)
        meta_fields.append(KeySpec(parsed[1], parsed[0], tuple(sub_keys), allow_flat_children=allow_flat_children))

    if not meta_fields or not conventions_heading:
        raise ValueError(f"{label}: metadata fields or conventions heading missing in template")

    effective_phases = tuple(maturity_phases) if maturity_phases else parent_phases

    # Section I.1, I.2, I.3
    section_i1_items = _extract_checklist_items(_first_bullet_list(sec1_h4s[0].blocks))
    i2_items = _first_bullet_list(sec1_h4s[1].blocks)
    if not i2_items:
        raise ValueError(f"{label}: Section I.2 has no template items")
    section_i2_sub_keys = _extract_item_sub_keys(i2_items[0])
    section_i3_items = _extract_checklist_items(_first_bullet_list(sec1_h4s[2].blocks))

    # Section II.1 (Scope of Testing)
    ii1_groups = _split_by_bold_headings(sec2_h4s[0].blocks)
    section_ii1_subs: list[ScopeSubSpec] = []
    for heading, gblocks in ii1_groups:
        gitems = _first_bullet_list(gblocks)
        if not gitems:
            raise ValueError(f"{label}: Scope subheading {heading!r} has no template items")
        ptags = _extract_priority_tags(gitems)
        if ptags:
            section_ii1_subs.append(ScopeSubSpec(heading=heading, kind="goals", priority_tags=ptags))
        else:
            section_ii1_subs.append(
                ScopeSubSpec(heading=heading, kind="keyed_items", sub_keys=_extract_item_sub_keys(gitems[0]))
            )

    # Section II.2 (Test Strategy)
    section_ii2_groups: list[StrategyGroupSpec] = []
    for heading, gblocks in _split_by_bold_headings(sec2_h4s[1].blocks):
        section_ii2_groups.append(
            StrategyGroupSpec(heading=heading, items=_extract_checklist_items(_first_bullet_list(gblocks)))
        )

    # Section II.3 (Test Environment)
    ii3_items = _first_bullet_list(sec2_h4s[2].blocks)
    if not ii3_items:
        raise ValueError(f"{label}: Section II.3 has no template items")
    ii3_parsed = [parse_styled_key(it.inline) for it in ii3_items]
    if all(p is not None for p in ii3_parsed):
        section_ii3_mode: Literal["keyed", "plain_bullets"] = "keyed"
        section_ii3_fields = tuple(KeySpec(p[1], p[0]) for p in ii3_parsed if p is not None)
    else:
        section_ii3_mode = "plain_bullets"
        section_ii3_fields = ()

    # Section II.3.1 (Testing Tools & Frameworks)
    ii3_1_items = _first_bullet_list(sec2_h4s[3].blocks)
    ii3_1_fields: list[KeySpec] = []
    for it in ii3_1_items:
        p = parse_styled_key(it.inline)
        if p is None:
            raise ValueError(f"{label}:{it.start_line}: expected bold field in Section II.3.1")
        ii3_1_fields.append(KeySpec(p[1], p[0]))

    # Section II.4 (Entry Criteria): verify template has checkbox items
    ii4_items = _first_bullet_list(sec2_h4s[4].blocks)
    if not ii4_items or any(parse_checkbox_item(it.inline) is None for it in ii4_items):
        raise ValueError(f"{label}: Section II.4 must contain checkbox items")

    # Section II.5 (Risks)
    section_ii5_categories: list[RiskCategorySpec] = []
    for heading, gblocks in _split_by_bold_headings(sec2_h4s[5].blocks):
        ritems = _first_bullet_list(gblocks)
        if not ritems:
            raise ValueError(f"{label}: Risk category {heading!r} has no template entry")
        top = parse_styled_key(ritems[0].inline)
        if top is None:
            raise ValueError(f"{label}:{ritems[0].start_line}: expected bold Risk key")
        sub = _extract_item_sub_keys(ritems[0])
        if len(sub) < 2:
            raise ValueError(f"{label}:{ritems[0].start_line}: risk entry must have at least Mitigation and Sign-off")
        section_ii5_categories.append(
            RiskCategorySpec(
                heading=heading,
                top_key=KeySpec(top[1], top[0]),
                mitigation_key=sub[0],
                supplemental_keys=sub[1:-1],
                signoff_key=sub[-1],
            )
        )

    # Section III (Test Scenarios & Traceability)
    sec3_items = _first_bullet_list(sec3_slice.blocks)
    if not sec3_items:
        raise ValueError(f"{label}: Section III has no template scenario")
    section_iii_sub_keys = _extract_item_sub_keys(sec3_items[0])
    priority_keys = [sk for sk in section_iii_sub_keys if sk.name == SECTION_III_PRIORITY_KEY]
    scenario_keys = [sk for sk in section_iii_sub_keys if sk.name == SECTION_III_SCENARIO_KEY]
    if len(priority_keys) != 1 or len(scenario_keys) != 1:
        raise ValueError(
            f"{label}:{sec3_items[0].start_line}: Section III scenario must define "
            f"'{SECTION_III_SCENARIO_KEY}' and '{SECTION_III_PRIORITY_KEY}' sub-keys"
        )

    # Section IV (Sign-off and Approval)
    sec4_items = _first_bullet_list(sec4_slice.blocks)
    section_iv_roles: list[KeySpec] = []
    for it in sec4_items:
        p = parse_any_key(it.inline)
        if p is None:
            raise ValueError(f"{label}:{it.start_line}: expected role entry in Section IV")
        section_iv_roles.append(KeySpec(p[1], p[0]))

    # Extract valid bracketed tokens and placeholder tokens directly from the template token stream.
    priority_tags = tuple(tag for sub in section_ii1_subs if sub.kind == "goals" for tag in sub.priority_tags)
    allowed_tokens = frozenset(
        _normalize_bracket(tok)
        for tok in (*priority_tags, *effective_phases, "Tier 1", "Tier 2", "Tier 3")
    )
    placeholders: set[str] = set()
    for _, _, inner in _iter_non_link_brackets(stripped, tokens=stripped_tokens):
        norm = _normalize_bracket(inner)
        if not norm or norm in allowed_tokens or norm == "x":
            continue
        placeholders.add(norm)

    return TemplateSchema(
        kind=kind,
        h1_title=h1_title,
        h2_suffix=h2_suffix,
        headings=section_headings,
        metadata_fields=tuple(meta_fields),
        conventions_heading=conventions_heading,
        maturity_phases=effective_phases,
        section_i1_items=section_i1_items,
        section_i2_sub_keys=section_i2_sub_keys,
        section_i3_items=section_i3_items,
        section_ii1_subs=tuple(section_ii1_subs),
        section_ii2_groups=tuple(section_ii2_groups),
        section_ii3_mode=section_ii3_mode,
        section_ii3_fields=section_ii3_fields,
        section_ii3_1_fields=tuple(ii3_1_fields),
        section_ii5_categories=tuple(section_ii5_categories),
        section_iii_sub_keys=section_iii_sub_keys,
        section_iv_roles=tuple(section_iv_roles),
        placeholders=frozenset(placeholders),
        allowed_bracket_tokens=allowed_tokens,
    )


def parse_template(path: Path, kind: Literal["parent", "child"], parent_phases: tuple[str, ...] = ()) -> TemplateSchema:
    return parse_template_text(path.read_text(encoding="utf-8"), str(path), kind, parent_phases=parent_phases)


def _build_schema_pair(
    parent_text: str,
    child_text: str,
    parent_label: str,
    child_label: str,
) -> tuple[TemplateSchema, TemplateSchema]:
    parent_schema = parse_template_text(parent_text, parent_label, "parent")
    child_schema = parse_template_text(child_text, child_label, "child", parent_phases=parent_schema.maturity_phases)
    combined_placeholders = parent_schema.placeholders | child_schema.placeholders
    parent_schema = TemplateSchema(
        **{f: getattr(parent_schema, f) for f in parent_schema.__dataclass_fields__ if f != "placeholders"},
        placeholders=combined_placeholders,
    )
    child_schema = TemplateSchema(
        **{f: getattr(child_schema, f) for f in child_schema.__dataclass_fields__ if f != "placeholders"},
        placeholders=combined_placeholders,
    )
    return parent_schema, child_schema


def load_schemas(root: Path) -> tuple[TemplateSchema, TemplateSchema]:
    stps_dir = root / "stps"
    stps_resolved = stps_dir.resolve()
    parent_path = root / PARENT_TEMPLATE_REL
    child_path = root / CHILD_TEMPLATE_REL
    for tmpl in (parent_path, child_path):
        rel = tmpl.relative_to(root).as_posix()
        if _has_symlink_component(tmpl, stps_dir):
            raise ValueError(f"{rel}: symlinked template is not allowed")
        try:
            tmpl.resolve().relative_to(stps_resolved)
        except (OSError, RuntimeError, ValueError) as error:
            raise ValueError(f"{rel}: template path must remain inside stps/") from error
        if not tmpl.is_file():
            raise ValueError(f"{rel}: template file is missing")
    return _build_schema_pair(
        parent_path.read_text(encoding="utf-8"),
        child_path.read_text(encoding="utf-8"),
        str(parent_path),
        str(child_path),
    )


# ---------------------------------------------------------------------------
# STP Validation Helpers
# ---------------------------------------------------------------------------


def classify_stp_path(relpath: Path) -> Literal["parent", "child"] | None:
    parts = relpath.parts
    if len(parts) == 3 and parts[0] == "stps":
        return "parent"
    if len(parts) == 4 and parts[0] == "stps":
        return "parent" if parts[3] == "stp.md" else "child"
    return None


def _check_item_descendants_table_or_ordered(
    relpath: str,
    item: ListItem,
    diags: list[Diagnostic],
    context: str,
    span_anchor: tuple[int, int] | None,
) -> None:
    """Recursively reject tables and ordered sublists inside any descendant ListItem."""
    s_line, e_line = span_anchor if span_anchor is not None else (item.start_line, item.end_line)
    if item.has_table:
        diags.append(
            Diagnostic(relpath, item.start_line, s_line, e_line, f"{context}: tables are not allowed inside list item")
        )
    if item.has_ordered_sublist:
        diags.append(
            Diagnostic(
                relpath,
                item.start_line,
                s_line,
                e_line,
                f"{context}: ordered sublists are not allowed inside list item",
            )
        )
    for child in item.children:
        _check_item_descendants_table_or_ordered(relpath, child, diags, context, span_anchor)


def _check_item_hygiene(
    relpath: str,
    item: ListItem,
    diags: list[Diagnostic],
    context: str,
    *,
    max_child_depth: int | None = 0,
    span_anchor: tuple[int, int] | None = None,
) -> None:
    """Recursively reject tables, ordered sublists, and disallowed nested bullets on a ListItem.

    max_child_depth=0 rejects any nested bullet children; max_child_depth=1 allows one level of
    flat bullet children; max_child_depth=None checks only tables/ordered sublists recursively.
    """
    s_line, e_line = span_anchor if span_anchor is not None else (item.start_line, item.end_line)
    if item.has_table:
        diags.append(
            Diagnostic(relpath, item.start_line, s_line, e_line, f"{context}: tables are not allowed inside list item")
        )
    if item.has_ordered_sublist:
        diags.append(
            Diagnostic(
                relpath,
                item.start_line,
                s_line,
                e_line,
                f"{context}: ordered sublists are not allowed inside list item",
            )
        )
    if max_child_depth is None:
        for child in item.children:
            _check_item_hygiene(relpath, child, diags, context, max_child_depth=None, span_anchor=span_anchor)
    elif max_child_depth == 0:
        if item.children:
            diags.append(
                Diagnostic(
                    relpath,
                    item.children[0].start_line,
                    s_line,
                    e_line,
                    f"{context}: nested bullet lists are not allowed here",
                )
            )
            for child in item.children:
                _check_item_descendants_table_or_ordered(relpath, child, diags, context, (s_line, e_line))
    else:
        for child in item.children:
            _check_item_hygiene(
                relpath,
                child,
                diags,
                context,
                max_child_depth=max_child_depth - 1,
                span_anchor=span_anchor,
            )


def _validate_ordered_key_items(
    relpath: str,
    items: list[ListItem],
    expected: tuple[KeySpec, ...],
    missing_line: int,
    diags: list[Diagnostic],
    context: str,
    *,
    allow_plain_fallback: bool = False,
    required_names: frozenset[str] | None = None,
    span_anchor: tuple[int, int] | None = None,
    key_noun: str = "field",
    check_style: bool = True,
) -> dict[str, tuple[ListItem, str]]:
    """Unified ordered-key validator for Metadata, Entry sub-keys, Risks, II.3, II.3.1, III, IV."""
    expected_map = {spec.name: (idx, spec) for idx, spec in enumerate(expected)}
    required = required_names if required_names is not None else frozenset(expected_map)
    matched: dict[str, tuple[ListItem, str]] = {}
    last_idx = -1

    for item in items:
        s_line, e_line = span_anchor if span_anchor is not None else (item.start_line, item.end_line)
        parsed = parse_any_key(item.inline) if allow_plain_fallback else parse_styled_key(item.inline)
        if parsed is None:
            _check_item_hygiene(relpath, item, diags, context, max_child_depth=None, span_anchor=span_anchor)
            diags.append(
                Diagnostic(
                    relpath,
                    item.start_line,
                    s_line,
                    e_line,
                    f"{context}: expected formatted {key_noun} label ({', '.join(k.name for k in expected)})",
                )
            )
            continue
        style, name, rest = parsed
        if name not in expected_map:
            _check_item_hygiene(relpath, item, diags, context, max_child_depth=None, span_anchor=span_anchor)
            diags.append(
                Diagnostic(
                    relpath,
                    item.start_line,
                    s_line,
                    e_line,
                    f"{context}: unexpected {key_noun} '{name}'",
                )
            )
            continue
        idx, spec = expected_map[name]
        if check_style and style != spec.style:
            diags.append(
                Diagnostic(
                    relpath,
                    item.start_line,
                    s_line,
                    e_line,
                    f"{context}: {key_noun} '{name}' must use {spec.style} formatting",
                )
            )
        if name in matched:
            _check_item_hygiene(relpath, item, diags, f"{context} -> '{name}'", max_child_depth=None, span_anchor=span_anchor)
            diags.append(
                Diagnostic(
                    relpath,
                    item.start_line,
                    s_line,
                    e_line,
                    f"{context}: duplicate {key_noun} '{name}'",
                )
            )
            continue
        if idx < last_idx:
            diags.append(
                Diagnostic(
                    relpath,
                    item.start_line,
                    s_line,
                    e_line,
                    f"{context}: {key_noun} '{name}' is out of order",
                )
            )
        last_idx = max(last_idx, idx)

        _check_item_embedded_field_labels(
            relpath,
            item,
            diags,
            f"{context} -> '{name}'",
            skip_leading=(style != "plain"),
            span_anchor=(s_line, e_line),
        )

        if spec.sub_keys:
            # Parent key owns structured sub-keys; check item itself for tables/ordered sublists.
            if item.has_table:
                diags.append(
                    Diagnostic(
                        relpath,
                        item.start_line,
                        s_line,
                        e_line,
                        f"{context} -> '{name}': tables are not allowed inside list item",
                    )
                )
            if item.has_ordered_sublist:
                diags.append(
                    Diagnostic(
                        relpath,
                        item.start_line,
                        s_line,
                        e_line,
                        f"{context} -> '{name}': ordered sublists are not allowed inside list item",
                    )
                )
            _validate_ordered_key_items(
                relpath,
                item.children,
                spec.sub_keys,
                item.start_line,
                diags,
                f"{context} -> '{name}'",
                allow_plain_fallback=True,
                span_anchor=(item.start_line, item.end_line),
                key_noun="sub-key",
                check_style=False,
            )
        else:
            if not rest and not (spec.allow_flat_children and item.children):
                diags.append(
                    Diagnostic(
                        relpath,
                        item.start_line,
                        s_line,
                        e_line,
                        f"{context}: {key_noun} '{name}' must not be empty",
                    )
                )
            _check_item_hygiene(
                relpath,
                item,
                diags,
                f"{context} -> '{name}'",
                max_child_depth=1 if spec.allow_flat_children else 0,
                span_anchor=span_anchor,
            )

        matched[name] = (item, rest)

    miss_start, miss_end = span_anchor if span_anchor is not None else (missing_line, missing_line)
    for spec in expected:
        if spec.name in required and spec.name not in matched:
            diags.append(
                Diagnostic(
                    relpath,
                    missing_line,
                    miss_start,
                    miss_end,
                    f"{context}: missing required {key_noun} '{spec.name}'",
                )
            )
    return matched


def _extract_nfr_categories_from_item(item: ListItem, known_lower: dict[str, str]) -> set[str]:
    found: set[str] = set()
    candidates: list[tuple[str, bool]] = []
    parsed = parse_styled_key(item.inline)
    if parsed and parsed[2]:
        has_extra = any(
            (t := inline_plain_text(inl).strip()) and not BARE_NA_RE.match(t)
            for inl, _, _ in item.continuation_inlines
        )
        candidates.append((parsed[2], has_extra))
    for child in item.children:
        has_extra = any(
            (t := inline_plain_text(inl).strip()) and not BARE_NA_RE.match(t)
            for inl, _, _ in child.continuation_inlines
        ) or any(
            (t := inline_plain_text(gc.inline).strip()) and not BARE_NA_RE.match(t)
            for gc in child.children
        )
        candidates.append((inline_plain_text(child.inline).strip(), has_extra))

    for text, has_extra in candidates:
        cleaned = text.strip()
        if not cleaned or NONE_START_RE.match(cleaned):
            continue
        lines = cleaned.splitlines()
        first_line = lines[0]
        delim_match = re.search(r"[:—–]|(?<=\s)-(?=\s)", first_line)
        if delim_match is None:
            continue
        prefix = first_line[: delim_match.start()].rstrip()
        after_full = cleaned[delim_match.end() :].strip()
        if not prefix or not (after_full or has_extra):
            continue
        if not has_extra and BARE_NA_RE.match(after_full):
            continue
        whole_norm = prefix.strip().strip("*_").lower()
        if whole_norm in known_lower:
            found.add(known_lower[whole_norm])
            continue
        tokens = re.split(r",|/|&|\band\b", prefix, flags=re.IGNORECASE)
        for tok in tokens:
            norm = tok.strip().strip("*_").lower()
            if norm in known_lower:
                found.add(known_lower[norm])
    return found


def _validate_checklist_section(
    relpath: str,
    items: list[ListItem],
    expected: tuple[ChecklistItemSpec, ...],
    section_line: int,
    diags: list[Diagnostic],
    context: str,
) -> None:
    expected_map = {spec.label: (idx, spec) for idx, spec in enumerate(expected)}
    seen: set[str] = set()
    last_idx = -1

    for item in items:
        parsed = parse_checkbox_item(item.inline)
        if parsed is None or not parsed[1]:
            _check_item_hygiene(relpath, item, diags, context, max_child_depth=None)
            diags.append(
                Diagnostic(
                    relpath,
                    item.start_line,
                    item.start_line,
                    item.end_line,
                    f"{context}: expected checkbox item '- [ ] **Label**' or '- [x] **Label**'",
                )
            )
            continue
        _, label, _ = parsed
        if label not in expected_map:
            _check_item_hygiene(relpath, item, diags, context, max_child_depth=None)
            diags.append(
                Diagnostic(
                    relpath,
                    item.start_line,
                    item.start_line,
                    item.end_line,
                    f"{context}: unexpected checklist item '{label}'",
                )
            )
            continue
        idx, spec = expected_map[label]
        if label in seen:
            _check_item_hygiene(relpath, item, diags, f"{context} -> '{label}'", max_child_depth=None)
            diags.append(
                Diagnostic(
                    relpath,
                    item.start_line,
                    item.start_line,
                    item.end_line,
                    f"{context}: duplicate checklist item '{label}'",
                )
            )
            continue
        if idx < last_idx:
            diags.append(
                Diagnostic(
                    relpath,
                    item.start_line,
                    item.start_line,
                    item.end_line,
                    f"{context}: checklist item '{label}' is out of order",
                )
            )
        last_idx = max(last_idx, idx)
        seen.add(label)

        if item.has_table:
            diags.append(
                Diagnostic(
                    relpath,
                    item.start_line,
                    item.start_line,
                    item.end_line,
                    f"{context} -> '{label}': tables are not allowed inside checklist item",
                )
            )
        if item.has_ordered_sublist:
            diags.append(
                Diagnostic(
                    relpath,
                    item.start_line,
                    item.start_line,
                    item.end_line,
                    f"{context} -> '{label}': ordered sublists are not allowed inside checklist item",
                )
            )
        if not item.children:
            diags.append(
                Diagnostic(
                    relpath,
                    item.start_line,
                    item.start_line,
                    item.end_line,
                    f"{context} -> '{label}': missing details under checklist item",
                )
            )
            continue

        expected_sub = {sk.name: (s_idx, sk) for s_idx, sk in enumerate(spec.sub_keys)}
        seen_sub: dict[str, ListItem] = {}
        first_seen_order: list[int] = []
        for child in item.children:
            styled = parse_styled_key(child.inline)
            if styled is not None:
                c_style, c_name, c_rest = styled
                if c_name not in expected_sub:
                    _check_item_hygiene(relpath, child, diags, f"{context} -> '{label}'", max_child_depth=None)
                    diags.append(
                        Diagnostic(
                            relpath,
                            child.start_line,
                            child.start_line,
                            child.end_line,
                            f"{context} -> '{label}': unexpected sub-key '{c_name}'",
                        )
                    )
                    continue
                s_idx, sk = expected_sub[c_name]
                if c_style != sk.style:
                    diags.append(
                        Diagnostic(
                            relpath,
                            child.start_line,
                            child.start_line,
                            child.end_line,
                            f"{context} -> '{label}': sub-key '{c_name}' must use {sk.style} formatting",
                        )
                    )
                if not c_rest and not (sk.allow_flat_children and child.children):
                    diags.append(
                        Diagnostic(
                            relpath,
                            child.start_line,
                            child.start_line,
                            child.end_line,
                            f"{context} -> '{label}': sub-key '{c_name}' must not be empty",
                        )
                    )
                _check_item_embedded_field_labels(
                    relpath,
                    child,
                    diags,
                    f"{context} -> '{label}' -> '{c_name}'",
                    skip_leading=True,
                )
                _check_item_hygiene(
                    relpath,
                    child,
                    diags,
                    f"{context} -> '{label}' -> '{c_name}'",
                    max_child_depth=1 if sk.allow_flat_children else 0,
                )
                if sk.allow_flat_children:
                    for flat_child in child.children:
                        invented = parse_styled_key(flat_child.inline) or parse_colon_outside_styled_key(
                            flat_child.inline
                        )
                        if invented is not None:
                            diags.append(
                                Diagnostic(
                                    relpath,
                                    flat_child.start_line,
                                    flat_child.start_line,
                                    flat_child.end_line,
                                    f"{context} -> '{label}' -> '{c_name}': unexpected styled sub-key '{invented[1]}' under flat bullet list",
                                )
                            )
                        _check_item_embedded_field_labels(
                            relpath,
                            flat_child,
                            diags,
                            f"{context} -> '{label}' -> '{c_name}'",
                            skip_leading=(invented is not None),
                        )
                if c_name not in seen_sub:
                    if first_seen_order and s_idx < first_seen_order[-1]:
                        diags.append(
                            Diagnostic(
                                relpath,
                                child.start_line,
                                child.start_line,
                                child.end_line,
                                f"{context} -> '{label}': sub-key '{c_name}' is out of order",
                            )
                        )
                    first_seen_order.append(s_idx)
                    seen_sub[c_name] = child
                elif not spec.allow_plain_bullets:
                    diags.append(
                        Diagnostic(
                            relpath,
                            child.start_line,
                            child.start_line,
                            child.end_line,
                            f"{context} -> '{label}': duplicate sub-key '{c_name}'",
                        )
                    )
            else:
                _check_item_hygiene(relpath, child, diags, f"{context} -> '{label}'", max_child_depth=0)
                outside = parse_colon_outside_styled_key(child.inline)
                if outside is not None:
                    diags.append(
                        Diagnostic(
                            relpath,
                            child.start_line,
                            child.start_line,
                            child.end_line,
                            f"{context} -> '{label}': unexpected sub-key '{outside[1]}' (invented or misformatted key label)",
                        )
                    )
                elif not spec.allow_plain_bullets and not spec.has_italic_note:
                    diags.append(
                        Diagnostic(
                            relpath,
                            child.start_line,
                            child.start_line,
                            child.end_line,
                            f"{context} -> '{label}': expected structured sub-key ({', '.join(k.name for k in spec.sub_keys)})",
                        )
                    )
                _check_item_embedded_field_labels(
                    relpath,
                    child,
                    diags,
                    f"{context} -> '{label}'",
                    skip_leading=(outside is not None),
                )

        for sk in spec.sub_keys:
            if sk.name not in seen_sub:
                diags.append(
                    Diagnostic(
                        relpath,
                        item.start_line,
                        item.start_line,
                        item.end_line,
                        f"{context} -> '{label}': missing required sub-key '{sk.name}'",
                    )
                )

        if spec.nfr_categories and spec.nfr_applicable_key and spec.nfr_non_applicable_key:
            known_lower = {cat.lower(): cat for cat in spec.nfr_categories}
            covered: set[str] = set()
            if spec.nfr_applicable_key in seen_sub:
                covered |= _extract_nfr_categories_from_item(seen_sub[spec.nfr_applicable_key], known_lower)
            if spec.nfr_non_applicable_key in seen_sub:
                covered |= _extract_nfr_categories_from_item(seen_sub[spec.nfr_non_applicable_key], known_lower)
            for cat in spec.nfr_categories:
                if cat not in covered:
                    diags.append(
                        Diagnostic(
                            relpath,
                            item.start_line,
                            item.start_line,
                            item.end_line,
                            f"{context} -> '{label}': missing NFR category '{cat}' "
                            f"(must appear under '*{spec.nfr_applicable_key}:*' or '*{spec.nfr_non_applicable_key}:*')",
                        )
                    )

    for spec in expected:
        if spec.label not in seen:
            diags.append(
                Diagnostic(
                    relpath,
                    section_line,
                    section_line,
                    section_line,
                    f"{context}: missing required checklist item '{spec.label}'",
                )
            )


def _validate_keyed_entries(
    relpath: str,
    items: list[ListItem],
    sub_keys: tuple[KeySpec, ...],
    section_line: int,
    diags: list[Diagnostic],
    context: str,
) -> None:
    if not items:
        diags.append(Diagnostic(relpath, section_line, section_line, section_line, f"{context}: missing bullet entries"))
        return
    for item in items:
        extracted = _extract_leading_styled(item.inline, "strong_open", "strong_close")
        if extracted is None or not extracted[0]:
            diags.append(
                Diagnostic(
                    relpath,
                    item.start_line,
                    item.start_line,
                    item.end_line,
                    f"{context}: entry must begin with bold title '- **...**'",
                )
            )
        if item.has_table:
            diags.append(
                Diagnostic(
                    relpath,
                    item.start_line,
                    item.start_line,
                    item.end_line,
                    f"{context}: tables are not allowed inside entry",
                )
            )
        if item.has_ordered_sublist:
            diags.append(
                Diagnostic(
                    relpath,
                    item.start_line,
                    item.start_line,
                    item.end_line,
                    f"{context}: ordered sublists are not allowed inside entry",
                )
            )
        _validate_ordered_key_items(
            relpath,
            item.children,
            sub_keys,
            item.start_line,
            diags,
            context,
            span_anchor=(item.start_line, item.end_line),
            key_noun="sub-key",
        )


def _check_no_disallowed_blocks(relpath: str, blocks: list[Block], diags: list[Diagnostic], context: str) -> None:
    for block in blocks:
        if block.kind == "table":
            diags.append(
                Diagnostic(
                    relpath,
                    block.start_line,
                    block.start_line,
                    block.end_line,
                    f"{context}: Markdown tables are not allowed",
                )
            )
        elif block.kind == "ordered_list":
            diags.append(
                Diagnostic(
                    relpath,
                    block.start_line,
                    block.start_line,
                    block.end_line,
                    f"{context}: ordered lists are not allowed",
                )
            )


def _reject_unexpected_bold_headings(relpath: str, blocks: list[Block], diags: list[Diagnostic], context: str) -> None:
    for block in blocks:
        if block.kind == "bold_heading":
            diags.append(
                Diagnostic(
                    relpath,
                    block.start_line,
                    block.start_line,
                    block.end_line,
                    f"{context}: unexpected bold subheading '{block.text}'",
                )
            )


def _validate_section_blocks_by_bold(
    relpath: str,
    blocks: list[Block],
    expected_headings: tuple[str, ...],
    section_line: int,
    diags: list[Diagnostic],
    context: str,
    allow_omissions: bool = False,
) -> dict[str, tuple[int, list[Block]]]:
    expected_idx = {h: idx for idx, h in enumerate(expected_headings)}
    result: dict[str, tuple[int, list[Block]]] = {}
    last_idx = -1
    current: str | None = None
    seen_any_bold = False

    for block in blocks:
        if block.kind == "bold_heading":
            seen_any_bold = True
            name = block.text
            if name not in expected_idx:
                diags.append(
                    Diagnostic(
                        relpath,
                        block.start_line,
                        block.start_line,
                        block.end_line,
                        f"{context}: unexpected bold subheading '{name}'",
                    )
                )
                current = None
                continue
            idx = expected_idx[name]
            if name in result:
                diags.append(
                    Diagnostic(
                        relpath,
                        block.start_line,
                        block.start_line,
                        block.end_line,
                        f"{context}: duplicate bold subheading '{name}'",
                    )
                )
                current = None
                continue
            if idx < last_idx:
                diags.append(
                    Diagnostic(
                        relpath,
                        block.start_line,
                        block.start_line,
                        block.end_line,
                        f"{context}: bold subheading '{name}' is out of order",
                    )
                )
            last_idx = max(last_idx, idx)
            result[name] = (block.start_line, [])
            current = name
        elif current is not None:
            result[current][1].append(block)
        elif block.kind == "table":
            diags.append(
                Diagnostic(
                    relpath,
                    block.start_line,
                    block.start_line,
                    block.end_line,
                    f"{context}: Markdown tables are not allowed",
                )
            )
        elif block.kind == "ordered_list":
            diags.append(
                Diagnostic(
                    relpath,
                    block.start_line,
                    block.start_line,
                    block.end_line,
                    f"{context}: ordered lists are not allowed",
                )
            )
        elif not seen_any_bold and block.kind not in ("paragraph", "hr"):
            diags.append(
                Diagnostic(
                    relpath,
                    block.start_line,
                    block.start_line,
                    block.end_line,
                    f"{context}: unexpected {block.kind.replace('_', ' ')} before first bold subheading",
                )
            )

    if not allow_omissions:
        for h in expected_headings:
            if h not in result:
                diags.append(
                    Diagnostic(
                        relpath,
                        section_line,
                        section_line,
                        section_line,
                        f"{context}: missing required subheading '{h}'",
                    )
                )
    return result


def _validate_risk_entry(
    relpath: str,
    entry: ListItem,
    spec: RiskCategorySpec,
    allow_none_omission: bool,
    diags: list[Diagnostic],
) -> None:
    context = f"Risks -> '{spec.heading}'"
    if entry.has_table:
        diags.append(
            Diagnostic(
                relpath,
                entry.start_line,
                entry.start_line,
                entry.end_line,
                f"{context}: tables are not allowed inside risk entry",
            )
        )
    if entry.has_ordered_sublist:
        diags.append(
            Diagnostic(
                relpath,
                entry.start_line,
                entry.start_line,
                entry.end_line,
                f"{context}: ordered sublists are not allowed inside risk entry",
            )
        )
    top = parse_styled_key(entry.inline)
    if top is None or top[1] != spec.top_key.name or top[0] != spec.top_key.style:
        for child in entry.children:
            _check_item_hygiene(
                relpath, child, diags, context, max_child_depth=None, span_anchor=(entry.start_line, entry.end_line)
            )
        diags.append(
            Diagnostic(
                relpath,
                entry.start_line,
                entry.start_line,
                entry.end_line,
                f"{context}: risk entry must start with '**{spec.top_key.name}:**'",
            )
        )
        return
    risk_value = top[2]
    if not risk_value:
        diags.append(
            Diagnostic(
                relpath,
                entry.start_line,
                entry.start_line,
                entry.end_line,
                f"{context}: '**{spec.top_key.name}:**' must not be empty",
            )
        )
    _check_item_embedded_field_labels(
        relpath,
        entry,
        diags,
        f"{context} -> '{spec.top_key.name}'",
        skip_leading=True,
    )
    is_none_risk = allow_none_omission and bool(NO_RISK_RE.match(risk_value))

    full_keys = (spec.mitigation_key, *spec.supplemental_keys, spec.signoff_key)
    required_names = frozenset({spec.mitigation_key.name} if is_none_risk else {k.name for k in full_keys})

    matched = _validate_ordered_key_items(
        relpath,
        entry.children,
        full_keys,
        entry.start_line,
        diags,
        context,
        required_names=required_names,
        span_anchor=(entry.start_line, entry.end_line),
        key_noun="risk sub-key",
    )
    if is_none_risk and spec.mitigation_key.name in matched:
        mit_item, mit_val = matched[spec.mitigation_key.name]
        has_extra = any(inline_plain_text(inl).strip() for inl, _, _ in mit_item.continuation_inlines) or any(
            inline_plain_text(child.inline).strip() for child in mit_item.children
        )
        if BARE_NA_RE.match(mit_val.strip()) and not has_extra:
            diags.append(
                Diagnostic(
                    relpath,
                    mit_item.start_line,
                    entry.start_line,
                    entry.end_line,
                    f"{context}: '{spec.mitigation_key.name}' requires a short justification, not bare '{mit_val.strip()}'",
                )
            )


def _validate_scenario_top(token: Token) -> bool:
    """Validate `- **[<Jira-ID>]** — <summary>`, `- **[[<Jira-ID>](url)]** — <summary>`, or `- [**[<Jira-ID>]**](url) — <summary>`."""
    children = _strip_empty_text(token.children or [])
    if not children:
        return False

    close_idx = -1
    inner_id = ""
    if children[0].type == "strong_open":
        depth = 0
        inner_tokens: list[Token] = []
        for idx, child in enumerate(children):
            if child.type == "strong_open":
                depth += 1
            elif child.type == "strong_close":
                depth -= 1
                if depth == 0:
                    close_idx = idx
                    break
            else:
                inner_tokens.append(child)
        if close_idx == -1:
            return False
        has_link = any(t.type == "link_open" for t in inner_tokens)
        bold_text = "".join(t.content for t in inner_tokens if t.type in ("text", "code_inline")).strip()
        if has_link:
            inner_id = bold_text[1:-1].strip() if (bold_text.startswith("[") and bold_text.endswith("]")) else bold_text
        else:
            if not (bold_text.startswith("[") and bold_text.endswith("]")):
                return False
            inner_id = bold_text[1:-1].strip()
    elif children[0].type == "link_open":
        depth = 0
        inner_tokens = []
        for idx, child in enumerate(children):
            if child.type == "link_open":
                depth += 1
            elif child.type == "link_close":
                depth -= 1
                if depth == 0:
                    close_idx = idx
                    break
            else:
                inner_tokens.append(child)
        if close_idx == -1:
            return False
        inner = _strip_empty_text(inner_tokens)
        if len(inner) < 3 or inner[0].type != "strong_open" or inner[-1].type != "strong_close":
            return False
        strong_depth = 0
        strong_close_at = -1
        for s_idx, tok in enumerate(inner):
            if tok.type == "strong_open":
                strong_depth += 1
            elif tok.type == "strong_close":
                strong_depth -= 1
                if strong_depth == 0:
                    strong_close_at = s_idx
                    break
        if strong_close_at != len(inner) - 1:
            return False
        bold_text = "".join(t.content for t in inner[1:-1] if t.type in ("text", "code_inline")).strip()
        inner_id = bold_text[1:-1].strip() if (bold_text.startswith("[") and bold_text.endswith("]")) else bold_text
    else:
        return False

    if not SCENARIO_JIRA_KEY_RE.fullmatch(inner_id):
        return False

    rest = "".join(
        t.content if t.type in ("text", "code_inline") else (" " if t.type in ("softbreak", "hardbreak") else "")
        for t in children[close_idx + 1 :]
    )
    return bool(EM_DASH_SPLIT_RE.match(rest))


# ---------------------------------------------------------------------------
# Per-section STP validators
# ---------------------------------------------------------------------------


def _validate_headings_skeleton(
    relpath: str,
    all_headings: list[tuple[int, str, int]],
    slices: list[SectionSlice],
    schema: TemplateSchema,
    diags: list[Diagnostic],
) -> dict[int, SectionSlice]:
    h1s = [h for h in all_headings if h[0] == 1]
    h2s = [h for h in all_headings if h[0] == 2]
    other_levels = [h for h in all_headings if h[0] not in (1, 2, 3, 4)]

    if not h1s:
        diags.append(Diagnostic(relpath, 1, 1, 1, f"missing h1 heading '{schema.h1_title}'"))
    else:
        if h1s[0][1] != schema.h1_title:
            diags.append(
                Diagnostic(
                    relpath,
                    h1s[0][2],
                    h1s[0][2],
                    h1s[0][2],
                    f"h1 heading must be '{schema.h1_title}', found '{h1s[0][1]}'",
                )
            )
        for extra in h1s[1:]:
            diags.append(Diagnostic(relpath, extra[2], extra[2], extra[2], f"unexpected extra h1 heading '{extra[1]}'"))

    if not h2s:
        anchor = h1s[0][2] if h1s else 1
        diags.append(Diagnostic(relpath, anchor, anchor, anchor, f"missing h2 heading ending with '{schema.h2_suffix}'"))
    else:
        h2_title = h2s[0][1]
        if not h2_title.endswith(schema.h2_suffix) or not h2_title[: -len(schema.h2_suffix)].strip():
            diags.append(
                Diagnostic(
                    relpath,
                    h2s[0][2],
                    h2s[0][2],
                    h2s[0][2],
                    f"h2 heading must have a title ending with '{schema.h2_suffix}'",
                )
            )
        for extra in h2s[1:]:
            diags.append(Diagnostic(relpath, extra[2], extra[2], extra[2], f"unexpected extra h2 heading '{extra[1]}'"))

    for lvl, title, line in other_levels:
        diags.append(Diagnostic(relpath, line, line, line, f"unexpected h{lvl} heading '{title}'"))

    first_section_line = slices[0].line if slices else None
    if h1s and h2s and h2s[0][2] < h1s[0][2]:
        diags.append(
            Diagnostic(relpath, h2s[0][2], h2s[0][2], h2s[0][2], "h2 heading must appear after h1 heading")
        )
    if h1s and first_section_line is not None and h1s[0][2] > first_section_line:
        diags.append(
            Diagnostic(
                relpath,
                h1s[0][2],
                h1s[0][2],
                h1s[0][2],
                "h1 heading must appear before the first section heading",
            )
        )
    if h2s and first_section_line is not None and h2s[0][2] > first_section_line:
        diags.append(
            Diagnostic(
                relpath,
                h2s[0][2],
                h2s[0][2],
                h2s[0][2],
                "h2 heading must appear before the first section heading",
            )
        )

    expected_pos = {pair: idx for idx, pair in enumerate(schema.headings)}
    matched_slices: dict[int, SectionSlice] = {}
    last_idx = -1
    for sl in slices:
        pair = (sl.level, sl.title)
        if pair not in expected_pos:
            diags.append(
                Diagnostic(
                    relpath,
                    sl.line,
                    sl.line,
                    sl.line,
                    f"unexpected or renamed h{sl.level} heading '{sl.title}'",
                )
            )
            continue
        idx = expected_pos[pair]
        if idx in matched_slices:
            diags.append(
                Diagnostic(
                    relpath,
                    sl.line,
                    sl.line,
                    sl.line,
                    f"duplicate h{sl.level} heading '{sl.title}'",
                )
            )
            continue
        if idx < last_idx:
            diags.append(
                Diagnostic(
                    relpath,
                    sl.line,
                    sl.line,
                    sl.line,
                    f"h{sl.level} heading '{sl.title}' is out of order",
                )
            )
        last_idx = max(last_idx, idx)
        matched_slices[idx] = sl

    for idx, (lvl, title) in enumerate(schema.headings):
        if idx not in matched_slices:
            anchor = 1
            for prev in range(idx - 1, -1, -1):
                if prev in matched_slices:
                    anchor = matched_slices[prev].line
                    break
            diags.append(
                Diagnostic(
                    relpath,
                    anchor,
                    anchor,
                    anchor,
                    f"missing required h{lvl} heading '{title}'",
                )
            )

    return matched_slices


def _validate_metadata_section(relpath: str, sl: SectionSlice, schema: TemplateSchema, diags: list[Diagnostic]) -> None:
    meta_items: list[ListItem] = []
    in_conventions = False
    conventions_line = sl.line
    conventions_blocks: list[Block] = []
    for block in sl.blocks:
        if block.kind == "bold_heading":
            if block.text == schema.conventions_heading and not in_conventions:
                in_conventions = True
                conventions_line = block.start_line
            else:
                diags.append(
                    Diagnostic(
                        relpath,
                        block.start_line,
                        block.start_line,
                        block.end_line,
                        f"{sl.title}: unexpected bold subheading '{block.text}'",
                    )
                )
        elif in_conventions:
            conventions_blocks.append(block)
        elif block.kind == "bullet_list" and block.items:
            meta_items.extend(block.items)
        elif block.kind == "table":
            diags.append(
                Diagnostic(
                    relpath,
                    block.start_line,
                    block.start_line,
                    block.end_line,
                    f"{sl.title}: Markdown tables are not allowed",
                )
            )
        elif block.kind == "ordered_list":
            diags.append(
                Diagnostic(
                    relpath,
                    block.start_line,
                    block.start_line,
                    block.end_line,
                    f"{sl.title}: ordered lists are not allowed",
                )
            )

    _validate_ordered_key_items(relpath, meta_items, schema.metadata_fields, sl.line, diags, sl.title)

    if in_conventions:
        conv_bullets = 0
        for block in conventions_blocks:
            if block.kind == "bullet_list" and block.items:
                conv_bullets += len(block.items)
                for item in block.items:
                    _check_item_hygiene(relpath, item, diags, schema.conventions_heading, max_child_depth=0)
            elif block.kind == "hr":
                continue
            else:
                diags.append(
                    Diagnostic(
                        relpath,
                        block.start_line,
                        block.start_line,
                        block.end_line,
                        f"{schema.conventions_heading}: must contain bullets only (no tables or extra blocks)",
                    )
                )
        if conv_bullets == 0:
            diags.append(
                Diagnostic(
                    relpath,
                    conventions_line,
                    conventions_line,
                    conventions_line,
                    f"{schema.conventions_heading}: must contain at least one bullet item when present",
                )
            )


def _validate_feature_overview_section(relpath: str, sl: SectionSlice, diags: list[Diagnostic]) -> None:
    has_content = False
    for block in sl.blocks:
        if block.kind == "hr":
            continue
        if block.kind == "table":
            diags.append(
                Diagnostic(
                    relpath,
                    block.start_line,
                    block.start_line,
                    block.end_line,
                    f"{sl.title}: Markdown tables are not allowed",
                )
            )
        elif block.kind == "ordered_list":
            diags.append(
                Diagnostic(
                    relpath,
                    block.start_line,
                    block.start_line,
                    block.end_line,
                    f"{sl.title}: ordered lists are not allowed",
                )
            )
        elif block.kind == "bold_heading":
            diags.append(
                Diagnostic(
                    relpath,
                    block.start_line,
                    block.start_line,
                    block.end_line,
                    f"{sl.title}: unexpected bold subheading '{block.text}'",
                )
            )
        else:
            if block.kind == "paragraph" and block.inline is not None:
                _check_embedded_field_labels(
                    relpath, block.inline, block.start_line, block.end_line, diags, sl.title
                )
            elif block.kind == "bullet_list" and block.items:
                for item in block.items:
                    _check_item_hygiene(relpath, item, diags, sl.title, max_child_depth=None)
                    _check_item_embedded_labels_recursive(relpath, item, diags, sl.title)
            has_content = True
    if not has_content:
        diags.append(Diagnostic(relpath, sl.line, sl.line, sl.line, f"{sl.title}: must not be empty"))


def _validate_section_ii1_scope(relpath: str, sl: SectionSlice, schema: TemplateSchema, diags: list[Diagnostic]) -> None:
    sub_headings = tuple(s.heading for s in schema.section_ii1_subs)
    groups = _validate_section_blocks_by_bold(relpath, sl.blocks, sub_headings, sl.line, diags, sl.title)
    phase_alt = "|".join(re.escape(p) for p in schema.maturity_phases)
    for sub_spec in schema.section_ii1_subs:
        if sub_spec.heading not in groups:
            continue
        g_line, g_blocks = groups[sub_spec.heading]
        _check_no_disallowed_blocks(relpath, g_blocks, diags, f"{sl.title} -> {sub_spec.heading}")
        g_items = _first_bullet_list(g_blocks)
        if sub_spec.kind == "goals":
            if not g_items:
                diags.append(
                    Diagnostic(
                        relpath, g_line, g_line, g_line, f"{sub_spec.heading}: must contain at least one goal bullet"
                    )
                )
                continue
            priority_rank = {tag: idx for idx, tag in enumerate(sub_spec.priority_tags)}
            prio_alt = "|".join(re.escape(t) for t in sub_spec.priority_tags)
            goal_tag_re = (
                re.compile(rf"^\[({prio_alt})\](?:\[({phase_alt})\])?$")
                if phase_alt
                else re.compile(rf"^\[({prio_alt})\]$")
            )
            last_rank = -1
            for item in g_items:
                _check_item_hygiene(relpath, item, diags, sub_spec.heading, max_child_depth=0)
                _check_item_embedded_field_labels(
                    relpath,
                    item,
                    diags,
                    sub_spec.heading,
                    skip_leading=True,
                )
                extracted = _extract_leading_styled(item.inline, "strong_open", "strong_close")
                if extracted is None:
                    diags.append(
                        Diagnostic(
                            relpath,
                            item.start_line,
                            item.start_line,
                            item.end_line,
                            f"{sub_spec.heading}: goal must start with bold priority tag e.g. '**[P0]**'",
                        )
                    )
                    continue
                tag_text, rest = extracted
                m = goal_tag_re.fullmatch(tag_text)
                if not m:
                    diags.append(
                        Diagnostic(
                            relpath,
                            item.start_line,
                            item.start_line,
                            item.end_line,
                            f"{sub_spec.heading}: invalid priority/phase tag '**{tag_text}**'",
                        )
                    )
                    continue
                if not rest:
                    diags.append(
                        Diagnostic(
                            relpath,
                            item.start_line,
                            item.start_line,
                            item.end_line,
                            f"{sub_spec.heading}: goal description must not be empty",
                        )
                    )
                rank = priority_rank[m.group(1)]
                if rank < last_rank:
                    diags.append(
                        Diagnostic(
                            relpath,
                            item.start_line,
                            item.start_line,
                            item.end_line,
                            f"{sub_spec.heading}: '{m.group(1)}' goal appears out of order "
                            f"(expected {' -> '.join(sub_spec.priority_tags)})",
                        )
                    )
                last_rank = max(last_rank, rank)
        else:
            _validate_keyed_entries(relpath, g_items, sub_spec.sub_keys, g_line, diags, sub_spec.heading)


def _validate_section_ii2_strategy(
    relpath: str,
    sl: SectionSlice,
    schema: TemplateSchema,
    diags: list[Diagnostic],
) -> None:
    group_headings = tuple(g.heading for g in schema.section_ii2_groups)
    groups = _validate_section_blocks_by_bold(relpath, sl.blocks, group_headings, sl.line, diags, sl.title)
    for g_spec in schema.section_ii2_groups:
        if g_spec.heading not in groups:
            continue
        g_line, g_blocks = groups[g_spec.heading]
        _check_no_disallowed_blocks(relpath, g_blocks, diags, f"{sl.title} -> {g_spec.heading}")
        _validate_checklist_section(
            relpath,
            _first_bullet_list(g_blocks),
            g_spec.items,
            g_line,
            diags,
            f"{sl.title} -> {g_spec.heading}",
        )


def _validate_section_ii3_environment(
    relpath: str,
    sl: SectionSlice,
    schema: TemplateSchema,
    diags: list[Diagnostic],
) -> None:
    _check_no_disallowed_blocks(relpath, sl.blocks, diags, sl.title)
    _reject_unexpected_bold_headings(relpath, sl.blocks, diags, sl.title)
    env_items = _first_bullet_list(sl.blocks)
    if schema.section_ii3_mode == "keyed":
        _validate_ordered_key_items(relpath, env_items, schema.section_ii3_fields, sl.line, diags, sl.title)
        return
    if not env_items:
        diags.append(Diagnostic(relpath, sl.line, sl.line, sl.line, f"{sl.title}: must contain plain bullets"))
    for item in env_items:
        _check_item_hygiene(relpath, item, diags, sl.title, max_child_depth=0)
        if parse_styled_key(item.inline) is not None or parse_colon_outside_styled_key(item.inline) is not None:
            diags.append(
                Diagnostic(
                    relpath,
                    item.start_line,
                    item.start_line,
                    item.end_line,
                    f"{sl.title}: child STP Test Environment must use plain bullets, not keyed fields",
                )
            )
        elif not inline_plain_text(item.inline).strip():
            diags.append(
                Diagnostic(
                    relpath,
                    item.start_line,
                    item.start_line,
                    item.end_line,
                    f"{sl.title}: bullet must not be empty",
                )
            )
        else:
            _check_item_embedded_field_labels(relpath, item, diags, sl.title)


def _validate_section_ii4_entry_criteria(relpath: str, sl: SectionSlice, diags: list[Diagnostic]) -> None:
    _check_no_disallowed_blocks(relpath, sl.blocks, diags, sl.title)
    _reject_unexpected_bold_headings(relpath, sl.blocks, diags, sl.title)
    criteria = _first_bullet_list(sl.blocks)
    if not criteria:
        diags.append(Diagnostic(relpath, sl.line, sl.line, sl.line, f"{sl.title}: missing entry criteria checkboxes"))
    for item in criteria:
        _check_item_hygiene(relpath, item, diags, sl.title, max_child_depth=0)
        _check_item_embedded_field_labels(relpath, item, diags, sl.title)
        parsed = parse_checkbox_item(item.inline)
        if parsed is None or not parsed[2]:
            diags.append(
                Diagnostic(
                    relpath,
                    item.start_line,
                    item.start_line,
                    item.end_line,
                    f"{sl.title}: entry criterion must be a non-empty checkbox '- [ ]' or '- [x]'",
                )
            )


def _validate_section_ii5_risks(relpath: str, sl: SectionSlice, schema: TemplateSchema, diags: list[Diagnostic]) -> None:
    cat_headings = tuple(c.heading for c in schema.section_ii5_categories)
    is_child = schema.kind == "child"
    groups = _validate_section_blocks_by_bold(
        relpath, sl.blocks, cat_headings, sl.line, diags, sl.title, allow_omissions=is_child
    )
    if is_child and not groups:
        section_texts = [b.text for b in sl.blocks if b.kind == "paragraph"] + [
            inline_plain_text(it.inline) for it in _first_bullet_list(sl.blocks)
        ]
        if not any("none beyond the parent stp" in t.lower() for t in section_texts):
            diags.append(
                Diagnostic(
                    relpath,
                    sl.line,
                    sl.line,
                    sl.line,
                    f"{sl.title}: child STP must list standard risk categories or state 'None beyond the parent STP'",
                )
            )
    for cat_spec in schema.section_ii5_categories:
        if cat_spec.heading not in groups:
            continue
        g_line, g_blocks = groups[cat_spec.heading]
        _check_no_disallowed_blocks(relpath, g_blocks, diags, f"{sl.title} -> {cat_spec.heading}")
        entries = _first_bullet_list(g_blocks)
        if not entries:
            diags.append(
                Diagnostic(
                    relpath,
                    g_line,
                    g_line,
                    g_line,
                    f"{sl.title} -> '{cat_spec.heading}': missing risk entry",
                )
            )
        for entry in entries:
            _validate_risk_entry(relpath, entry, cat_spec, allow_none_omission=not is_child, diags=diags)


def _validate_section_iii_scenarios(
    relpath: str,
    sl: SectionSlice,
    schema: TemplateSchema,
    diags: list[Diagnostic],
) -> None:
    _check_no_disallowed_blocks(relpath, sl.blocks, diags, sl.title)
    _reject_unexpected_bold_headings(relpath, sl.blocks, diags, sl.title)
    scenarios = _first_bullet_list(sl.blocks)
    if not scenarios:
        diags.append(Diagnostic(relpath, sl.line, sl.line, sl.line, f"{sl.title}: must contain at least one scenario"))
    tier_re = re.compile(r"^\[Tier [123]\]\s+\S")
    phase_alt = "|".join(re.escape(p) for p in schema.maturity_phases)
    prio_tags = tuple(tag for sub in schema.section_ii1_subs if sub.kind == "goals" for tag in sub.priority_tags)
    prio_alt = "|".join(re.escape(t) for t in prio_tags)
    prio_val_re = (
        re.compile(rf"^(?:{prio_alt})(?:\s+\[(?:{phase_alt})\])?(?:\s+[^\[\s].*)?$")
        if phase_alt
        else re.compile(rf"^(?:{prio_alt})(?:\s+[^\[\s].*)?$")
    )
    for entry in scenarios:
        if not _validate_scenario_top(entry.inline):
            diags.append(
                Diagnostic(
                    relpath,
                    entry.start_line,
                    entry.start_line,
                    entry.end_line,
                    f"{sl.title}: scenario bullet must start with '- **[<Jira-ID>]** — <summary>'",
                )
            )
        if entry.has_table:
            diags.append(
                Diagnostic(
                    relpath,
                    entry.start_line,
                    entry.start_line,
                    entry.end_line,
                    f"{sl.title}: tables are not allowed inside scenario",
                )
            )
        if entry.has_ordered_sublist:
            diags.append(
                Diagnostic(
                    relpath,
                    entry.start_line,
                    entry.start_line,
                    entry.end_line,
                    f"{sl.title}: ordered sublists are not allowed inside scenario",
                )
            )
        sub_matched = _validate_ordered_key_items(
            relpath,
            entry.children,
            schema.section_iii_sub_keys,
            entry.start_line,
            diags,
            sl.title,
            span_anchor=(entry.start_line, entry.end_line),
            key_noun="sub-key",
        )
        if SECTION_III_SCENARIO_KEY in sub_matched:
            sc_item, sc_val = sub_matched[SECTION_III_SCENARIO_KEY]
            if not tier_re.match(sc_val):
                diags.append(
                    Diagnostic(
                        relpath,
                        sc_item.start_line,
                        entry.start_line,
                        entry.end_line,
                        f"{sl.title}: '*{SECTION_III_SCENARIO_KEY}:*' must start with '[Tier 1]', '[Tier 2]', or '[Tier 3]' followed by scenario text",
                    )
                )
        if SECTION_III_PRIORITY_KEY in sub_matched:
            pr_item, pr_val = sub_matched[SECTION_III_PRIORITY_KEY]
            if not prio_val_re.match(pr_val):
                diags.append(
                    Diagnostic(
                        relpath,
                        pr_item.start_line,
                        entry.start_line,
                        entry.end_line,
                        f"{sl.title}: '*{SECTION_III_PRIORITY_KEY}:*' must start with {'/'.join(prio_tags)}"
                        + (f" (optional [{'/'.join(schema.maturity_phases)}])" if schema.maturity_phases else ""),
                    )
                )


def _validate_section_iv_signoff(
    relpath: str,
    sl: SectionSlice,
    schema: TemplateSchema,
    diags: list[Diagnostic],
) -> None:
    _check_no_disallowed_blocks(relpath, sl.blocks, diags, sl.title)
    _reject_unexpected_bold_headings(relpath, sl.blocks, diags, sl.title)
    _validate_ordered_key_items(
        relpath,
        _first_bullet_list(sl.blocks),
        schema.section_iv_roles,
        sl.line,
        diags,
        sl.title,
        allow_plain_fallback=True,
    )


def validate_stp_content(relpath: str, text: str, schema: TemplateSchema) -> list[Diagnostic]:
    diags: list[Diagnostic] = []

    # 1. Surviving HTML comments outside code blocks / fences / inline code.
    comment_spans, stripped = scan_html_comments(text)
    for start_line, end_line in comment_spans:
        diags.append(
            Diagnostic(
                relpath,
                start_line,
                start_line,
                end_line,
                "surviving HTML comment must be removed from filled STP",
            )
        )

    # 2. Parse AST once and scan non-code, non-link text tokens for unreplaced placeholders.
    stripped_tokens = _md_parser().parse(stripped)
    for line_no, raw, inner in _iter_non_link_brackets(stripped, tokens=stripped_tokens):
        norm = _normalize_bracket(inner)
        if not norm or norm in schema.allowed_bracket_tokens or norm == "x":
            continue
        if JIRA_KEY_RE.fullmatch(inner.strip()):
            continue
        if norm in schema.placeholders or GENERIC_PLACEHOLDER_RE.match(norm):
            diags.append(
                Diagnostic(
                    relpath,
                    line_no,
                    line_no,
                    line_no,
                    f"unreplaced template placeholder {raw}",
                )
            )

    # 3. Validate heading skeleton and dispatch per-section validators.
    all_headings, slices = parse_document(stripped, tokens=stripped_tokens)
    matched_slices = _validate_headings_skeleton(relpath, all_headings, slices, schema, diags)

    h3_indices = [idx for idx, (lvl, _) in enumerate(schema.headings) if lvl == 3]
    meta_idx, overview_idx = h3_indices[0], h3_indices[1]
    sec1_h4_idxs = [i for i in range(h3_indices[2] + 1, h3_indices[3]) if schema.headings[i][0] == 4]
    sec2_h4_idxs = [i for i in range(h3_indices[3] + 1, h3_indices[4]) if schema.headings[i][0] == 4]
    sec3_idx, sec4_idx = h3_indices[4], h3_indices[5]

    if meta_idx in matched_slices:
        _validate_metadata_section(relpath, matched_slices[meta_idx], schema, diags)
    if overview_idx in matched_slices:
        _validate_feature_overview_section(relpath, matched_slices[overview_idx], diags)
    if sec1_h4_idxs[0] in matched_slices:
        sl = matched_slices[sec1_h4_idxs[0]]
        _check_no_disallowed_blocks(relpath, sl.blocks, diags, sl.title)
        _reject_unexpected_bold_headings(relpath, sl.blocks, diags, sl.title)
        _validate_checklist_section(relpath, _first_bullet_list(sl.blocks), schema.section_i1_items, sl.line, diags, sl.title)
    if sec1_h4_idxs[1] in matched_slices:
        sl = matched_slices[sec1_h4_idxs[1]]
        _check_no_disallowed_blocks(relpath, sl.blocks, diags, sl.title)
        _reject_unexpected_bold_headings(relpath, sl.blocks, diags, sl.title)
        _validate_keyed_entries(relpath, _first_bullet_list(sl.blocks), schema.section_i2_sub_keys, sl.line, diags, sl.title)
    if sec1_h4_idxs[2] in matched_slices:
        sl = matched_slices[sec1_h4_idxs[2]]
        _check_no_disallowed_blocks(relpath, sl.blocks, diags, sl.title)
        _reject_unexpected_bold_headings(relpath, sl.blocks, diags, sl.title)
        _validate_checklist_section(relpath, _first_bullet_list(sl.blocks), schema.section_i3_items, sl.line, diags, sl.title)
    if sec2_h4_idxs[0] in matched_slices:
        _validate_section_ii1_scope(relpath, matched_slices[sec2_h4_idxs[0]], schema, diags)
    if sec2_h4_idxs[1] in matched_slices:
        _validate_section_ii2_strategy(relpath, matched_slices[sec2_h4_idxs[1]], schema, diags)
    if sec2_h4_idxs[2] in matched_slices:
        _validate_section_ii3_environment(relpath, matched_slices[sec2_h4_idxs[2]], schema, diags)
    if sec2_h4_idxs[3] in matched_slices:
        sl = matched_slices[sec2_h4_idxs[3]]
        _check_no_disallowed_blocks(relpath, sl.blocks, diags, sl.title)
        _reject_unexpected_bold_headings(relpath, sl.blocks, diags, sl.title)
        _validate_ordered_key_items(relpath, _first_bullet_list(sl.blocks), schema.section_ii3_1_fields, sl.line, diags, sl.title)
    if sec2_h4_idxs[4] in matched_slices:
        _validate_section_ii4_entry_criteria(relpath, matched_slices[sec2_h4_idxs[4]], diags)
    if sec2_h4_idxs[5] in matched_slices:
        _validate_section_ii5_risks(relpath, matched_slices[sec2_h4_idxs[5]], schema, diags)
    if sec3_idx in matched_slices:
        _validate_section_iii_scenarios(relpath, matched_slices[sec3_idx], schema, diags)
    if sec4_idx in matched_slices:
        _validate_section_iv_signoff(relpath, matched_slices[sec4_idx], schema, diags)

    return diags


# ---------------------------------------------------------------------------
# Repository & Git Diff Validation
# ---------------------------------------------------------------------------


def root_errors(root: Path) -> list[str]:
    stps = root / "stps"
    if stps.is_symlink():
        return ["stps: symlinked STP roots are not allowed"]
    if not stps.exists() or not stps.is_dir():
        return ["stps: directory is missing"]
    try:
        stps.resolve().relative_to(root.resolve())
    except (OSError, RuntimeError, ValueError):
        return ["stps: STP root must remain inside the repository"]
    return []


def _has_symlink_component(path: Path, stop_at: Path) -> bool:
    cur = path
    while True:
        if cur.is_symlink():
            return True
        if cur == stop_at or cur.parent == cur:
            return False
        cur = cur.parent


def _find_stps_symlinks(root: Path, stps_dir: Path) -> list[str]:
    """Walk stps/ without following symlinks and reject any symlinked file, directory, or broken link."""
    errors: list[str] = []
    for dirpath, dirnames, filenames in os.walk(stps_dir, followlinks=False):
        cur_dir = Path(dirpath)
        dirnames.sort()
        filenames.sort()
        for name in list(dirnames):
            entry = cur_dir / name
            if entry.is_symlink():
                errors.append(f"{entry.relative_to(root).as_posix()}:1: symlinked STP paths are not allowed")
                dirnames.remove(name)
        for name in filenames:
            entry = cur_dir / name
            if entry.is_symlink():
                errors.append(f"{entry.relative_to(root).as_posix()}:1: symlinked STP paths are not allowed")
    return errors


def _is_template_path(rel_posix: str) -> bool:
    return rel_posix.startswith("stps/stp-template/")


def _is_governance_path(rel_posix: str) -> bool:
    return _is_template_path(rel_posix) or rel_posix in GOVERNANCE_EXACT_PATHS


def _validate_base_ref_arg(base_ref: str) -> str | None:
    if not base_ref:
        return "base ref must not be empty"
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in base_ref):
        return "base ref must not contain control characters"
    if any(ch.isspace() for ch in base_ref):
        return "base ref must not contain whitespace"
    if base_ref.startswith("-"):
        return "base ref must not start with '-'"
    if "^{" in base_ref:
        return "base ref must not contain '^{' expressions"
    return None


def _resolve_base_oid(root: Path, base_ref: str) -> tuple[str | None, str | None]:
    err = _validate_base_ref_arg(base_ref)
    if err:
        return None, err
    try:
        rev = subprocess.run(
            ["git", "rev-parse", "--verify", "--end-of-options", f"{base_ref}^{{commit}}"],
            cwd=root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
            env=git_env(),
        )
    except (OSError, ValueError, UnicodeError, subprocess.CalledProcessError) as error:
        return None, f"cannot inspect base ref {base_ref}: {error}"
    base_oid = rev.stdout.strip()
    if not OID_RE.fullmatch(base_oid):
        return None, f"cannot inspect base ref {base_ref}: unexpected commit OID {base_oid!r}"
    return base_oid, None


def _resolve_diff_base_oid(root: Path, base_oid: str) -> tuple[str | None, str | None]:
    """Resolve merge-base(base_oid, HEAD) so `git show` matches `git diff base_oid...HEAD`."""
    try:
        res = subprocess.run(
            ["git", "merge-base", "--end-of-options", base_oid, "HEAD"],
            cwd=root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
            env=git_env(),
        )
    except (OSError, ValueError, UnicodeError, subprocess.CalledProcessError) as error:
        return None, f"cannot compute merge-base for {base_oid} and HEAD: {error}"
    merge_base = res.stdout.strip()
    if not OID_RE.fullmatch(merge_base):
        return None, f"cannot compute merge-base for {base_oid} and HEAD: unexpected commit OID {merge_base!r}"
    return merge_base, None


def _git_rel_path(root: Path, rel_posix: str) -> tuple[str | None, str | None]:
    rel_path = Path(rel_posix)
    if rel_path.is_absolute() or ".." in rel_path.parts:
        return None, f"path must be relative to repository root: {rel_posix}"
    try:
        top = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            cwd=root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
            env=git_env(),
        )
        top_path = Path(top.stdout.strip()).resolve()
        git_rel = (root.resolve() / rel_path).relative_to(top_path).as_posix()
    except (OSError, RuntimeError, ValueError, UnicodeError, subprocess.CalledProcessError) as error:
        return None, str(error)
    return git_rel, None


def _git_show_file(root: Path, oid: str, rel_posix: str) -> tuple[str | None, str | None]:
    """Read UTF-8 file content at a validated commit OID or HEAD."""
    git_rel, rel_err = _git_rel_path(root, rel_posix)
    if rel_err is not None or git_rel is None:
        return None, f"cannot read {rel_posix} at {oid}: {rel_err}"
    try:
        res = subprocess.run(
            ["git", "show", "--end-of-options", f"{oid}:{git_rel}", "--"],
            cwd=root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
            env=git_env(),
        )
    except (OSError, RuntimeError, ValueError, UnicodeError, subprocess.CalledProcessError) as error:
        return None, f"cannot read {rel_posix} at {oid}: {error}"
    return res.stdout, None


def _git_ls_tree_entries(
    root: Path,
    rev: str,
    *paths: str,
    recursive: bool = False,
) -> tuple[dict[str, str], str | None]:
    """Return {rel_posix: git_mode} from `git ls-tree` at rev for paths relative to root."""
    cmd = ["git", "ls-tree", "-z"]
    if recursive:
        cmd.append("-r")
    cmd.extend(["--end-of-options", rev, "--", *paths])
    try:
        res = subprocess.run(cmd, cwd=root, capture_output=True, check=True, env=git_env())
    except (OSError, ValueError, UnicodeError, subprocess.CalledProcessError) as error:
        return {}, f"cannot inspect tree at {rev}: {error}"

    raw = res.stdout
    if raw and not raw.endswith(b"\0"):
        return {}, f"malformed git ls-tree output at {rev}: missing NUL terminator"
    entries: dict[str, str] = {}
    for rec in raw.split(b"\0"):
        if not rec:
            continue
        meta, sep, path_bytes = rec.partition(b"\t")
        if not sep:
            return {}, f"malformed git ls-tree record at {rev}"
        mode = os.fsdecode(meta.split(b" ", 1)[0])
        entries[os.fsdecode(path_bytes)] = mode
    return entries, None


def _git_changed_files(root: Path, base_oid: str) -> tuple[list[tuple[str, str]], list[str]]:
    """Return list of (status, rel_posix_path) from `git diff --name-status --no-renames <base_oid>...HEAD --`."""
    try:
        result = subprocess.run(
            ["git", "diff", "-z", "--name-status", "--no-renames", "--relative", f"{base_oid}...HEAD", "--"],
            cwd=root,
            capture_output=True,
            check=True,
            env=git_env(),
        )
    except (OSError, ValueError, UnicodeError, subprocess.CalledProcessError) as error:
        return [], [f"cannot inspect base ref {base_oid}: {error}"]

    raw = result.stdout
    if raw and not raw.endswith(b"\0"):
        return [], ["malformed git diff status stream: missing NUL terminator"]
    fields = raw.split(b"\0")
    if fields and fields[-1] == b"":
        fields.pop()

    records: list[tuple[str, str]] = []
    idx = 0
    while idx < len(fields):
        if not fields[idx]:
            return [], ["malformed git diff status record: empty status"]
        status = os.fsdecode(fields[idx])
        if not valid_status(status):
            return [], [f"malformed git diff status record: {status!r}"]
        path_count = 2 if status[0] in "RC" else 1
        paths = fields[idx + 1 : idx + 1 + path_count]
        if len(paths) != path_count or any(not p for p in paths):
            return [], [f"malformed git diff status record: {status!r}"]
        path_str = os.fsdecode(paths[-1])
        records.append((status, path_str))
        idx += 1 + path_count
    return records, []


def _extract_block_spans(text: str) -> list[tuple[str, int, int]]:
    """Return (token_type, start_line, end_line) for list_item_open and paragraph_open tokens."""
    _, stripped = scan_html_comments(text)
    spans: list[tuple[str, int, int]] = []
    for tok in _md_parser().parse(stripped):
        if tok.type in ("list_item_open", "paragraph_open") and tok.map:
            start = tok.map[0] + 1
            end = max(start, tok.map[1])
            spans.append((tok.type, start, end))
    return spans


def _map_base_line_to_head(base_line: int, hunks: list[tuple[int, int, int, int]]) -> int | None:
    """Map an unchanged 1-based line in base_text to its 1-based line in head_text, or None if changed/deleted."""
    delta = 0
    for b_start, b_count, _h_start, h_count in hunks:
        if b_count == 0:
            if base_line <= b_start:
                return base_line + delta
            delta += h_count
        else:
            if base_line < b_start:
                return base_line + delta
            if base_line < b_start + b_count:
                return None
            delta += h_count - b_count
    return base_line + delta


def _deletion_affected_head_ranges(
    hunks: list[tuple[int, int, int, int]],
    base_text: str,
    head_text: str,
) -> list[tuple[int, int]]:
    """Map non-blank lines removed in deletion-only or mixed hunks to their surviving enclosing blocks in HEAD.

    Surviving paragraphs emit their full innermost HEAD span. Surviving list items emit only
    their first surviving own HEAD line—suppressed if that own line is already covered when
    the item has a direct own-body deletion, or if any covered range overlaps the item's HEAD
    span when all deletions came from nested child bullets—so untouched sibling child bullets
    and parent headers are spared without letting a child edit hide a parent's own-body
    deletion.
    """
    base_lines = base_text.splitlines()
    deleted_nonblank: list[int] = []
    for b_start, b_count, _h_start, _h_count in hunks:
        if b_count == 0:
            continue
        for b_line in range(b_start, b_start + b_count):
            if 1 <= b_line <= len(base_lines) and base_lines[b_line - 1].strip():
                deleted_nonblank.append(b_line)
    if not deleted_nonblank:
        return []

    base_spans = _extract_block_spans(base_text)
    head_spans = _extract_block_spans(head_text)
    head_by_kind: dict[str, list[tuple[int, int]]] = {}
    for kind, s, e in head_spans:
        head_by_kind.setdefault(kind, []).append((s, e))

    base_list_spans = [(s, e) for k, s, e in base_spans if k == "list_item_open"]
    added_head_ranges = [(h_start, h_start + h_count - 1) for _, _, h_start, h_count in hunks if h_count > 0]
    covered: list[tuple[int, int]] = list(added_head_ranges)

    affected: list[tuple[int, int]] = []
    seen: set[tuple[int, int]] = set()
    ordered_base_spans = sorted(
        base_spans,
        key=lambda span: (span[2] - span[1], 0 if span[0] == "paragraph_open" else 1, -span[1]),
    )
    for kind, b_start, b_end in ordered_base_spans:
        pos = bisect_left(deleted_nonblank, b_start)
        if pos >= len(deleted_nonblank) or deleted_nonblank[pos] > b_end:
            continue
        child_list_spans = (
            [
                (c_start, c_end)
                for c_start, c_end in base_list_spans
                if b_start <= c_start and c_end <= b_end and (c_start, c_end) != (b_start, b_end)
            ]
            if kind == "list_item_open"
            else []
        )
        surviving_head_line: int | None = None
        for b_line in range(b_start, b_end + 1):
            if 1 <= b_line <= len(base_lines) and not base_lines[b_line - 1].strip():
                continue
            if child_list_spans and any(c_start <= b_line <= c_end for c_start, c_end in child_list_spans):
                continue
            mapped = _map_base_line_to_head(b_line, hunks)
            if mapped is not None:
                surviving_head_line = mapped
                break
        if surviving_head_line is None:
            continue
        enclosing = [
            (h_start, h_end)
            for h_start, h_end in head_by_kind.get(kind, ())
            if h_start <= surviving_head_line <= h_end
        ]
        if not enclosing:
            continue
        innermost = min(enclosing, key=lambda span: (span[1] - span[0], -span[0]))
        if kind == "paragraph_open":
            target = innermost
        else:
            has_own_deletion = False
            idx = pos
            while idx < len(deleted_nonblank) and deleted_nonblank[idx] <= b_end:
                d_line = deleted_nonblank[idx]
                if not any(c_start <= d_line <= c_end for c_start, c_end in child_list_spans):
                    has_own_deletion = True
                    break
                idx += 1
            overlap_target = (surviving_head_line, surviving_head_line) if has_own_deletion else innermost
            if _overlaps(overlap_target, covered):
                continue
            target = (surviving_head_line, surviving_head_line)
        if target not in seen:
            seen.add(target)
            affected.append(target)
            covered.append(target)
    return affected


def _git_changed_line_ranges(
    root: Path,
    diff_base_oid: str,
    head_rel_posix: str,
    base_rel_posix: str | None = None,
    *,
    base_text: str | None = None,
    head_text: str | None = None,
) -> tuple[list[tuple[int, int]], list[str]]:
    """Parse `git diff -U0 --inter-hunk-context=0` into inclusive 1-based line ranges in HEAD.

    Non-blank lines removed inside deletion-only or mixed hunks (`base_count > 0`) are mapped back
    to any surviving enclosing list item / paragraph in HEAD, while blank-line deletions and
    full-entry deletions do not mark adjacent untouched legacy entries as edited.
    """
    src_rel = base_rel_posix or head_rel_posix
    git_base_rel, base_err = _git_rel_path(root, src_rel)
    if base_err is not None or git_base_rel is None:
        return [], [f"cannot diff {src_rel} against {diff_base_oid}: {base_err}"]
    git_head_rel, head_err = _git_rel_path(root, head_rel_posix)
    if head_err is not None or git_head_rel is None:
        return [], [f"cannot diff {head_rel_posix} against {diff_base_oid}: {head_err}"]
    try:
        result = subprocess.run(
            [
                "git",
                "diff",
                "--no-ext-diff",
                "--no-textconv",
                "-U0",
                "--inter-hunk-context=0",
                "--end-of-options",
                f"{diff_base_oid}:{git_base_rel}",
                f"HEAD:{git_head_rel}",
            ],
            cwd=root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
            env=git_env(),
        )
    except (OSError, ValueError, UnicodeError, subprocess.CalledProcessError) as error:
        return [], [f"cannot diff {head_rel_posix} against {diff_base_oid}: {error}"]

    hunks: list[tuple[int, int, int, int]] = []
    ranges: list[tuple[int, int]] = []
    for line in result.stdout.splitlines():
        m = HUNK_HEADER_RE.match(line)
        if not m:
            continue
        b_start = int(m.group(1))
        b_count = int(m.group(2)) if m.group(2) is not None else 1
        h_start = int(m.group(3))
        h_count = int(m.group(4)) if m.group(4) is not None else 1
        hunks.append((b_start, b_count, h_start, h_count))
        if h_count > 0:
            ranges.append((h_start, h_start + h_count - 1))
    if base_text is not None and head_text is not None:
        ranges.extend(_deletion_affected_head_ranges(hunks, base_text, head_text))
    return ranges, []


def _overlaps(span: tuple[int, int], ranges: list[tuple[int, int]]) -> bool:
    s_start, s_end = span
    return any(s_start <= r_end and s_end >= r_start for r_start, r_end in ranges)


def _select_legacy_modified_diagnostics(
    diags: list[Diagnostic],
    base_diags: list[Diagnostic],
    changed_ranges: list[tuple[int, int]],
) -> list[Diagnostic]:
    """Return the union of diff-overlapping diagnostics and newly introduced diagnostics (multiset diff)."""
    curr_counts = Counter(d.message for d in diags)
    base_counts = Counter(d.message for d in base_diags)
    extra_counts = curr_counts - base_counts

    selected_indices: set[int] = set()
    for idx, diag in enumerate(diags):
        if _overlaps((diag.start_line, diag.end_line), changed_ranges):
            selected_indices.add(idx)
            if extra_counts[diag.message] > 0:
                extra_counts[diag.message] -= 1

    for idx, diag in enumerate(diags):
        if idx not in selected_indices and extra_counts[diag.message] > 0:
            selected_indices.add(idx)
            extra_counts[diag.message] -= 1

    return [diags[i] for i in range(len(diags)) if i in selected_indices]


def _is_valid_stp_rel_posix(rel_posix: str) -> bool:
    rel_path = Path(rel_posix)
    return not (
        rel_path.is_absolute()
        or rel_path.as_posix() != rel_posix
        or ".." in rel_path.parts
        or not rel_posix.startswith("stps/")
        or not rel_posix.endswith(".md")
        or _is_template_path(rel_posix)
    )


def _extract_moved_stub_target(text: str) -> str | None:
    if not is_moved_stub(text):
        return None
    content = without_fenced_blocks(text)
    marker_content = without_html_tags(without_inline_code(content))
    markers = MARKER.findall(marker_content)
    return markers[0] if len(markers) == 1 else None


def _validate_stp_text(
    rel_posix: str,
    text: str,
    parent_schema: TemplateSchema,
    child_schema: TemplateSchema,
) -> tuple[list[Diagnostic], bool]:
    """Classify and validate STP text. Returns (diagnostics, is_filled_stp)."""
    if _is_template_path(rel_posix):
        return [], False
    if is_moved_stub(text):
        return [], False
    kind = classify_stp_path(Path(rel_posix))
    if kind is None:
        return [
            Diagnostic(
                rel_posix,
                1,
                1,
                1,
                "invalid STP path layout (expected stps/<sig>/<feature>.md, stps/<sig>/<feature>/stp.md, or stps/<sig>/<feature>/<child>.md)",
            )
        ], True
    schema = parent_schema if kind == "parent" else child_schema
    return validate_stp_content(rel_posix, text, schema), True


def validate_stp_file(
    source: Path,
    root: Path,
    stps_dir: Path,
    parent_schema: TemplateSchema,
    child_schema: TemplateSchema,
) -> tuple[list[Diagnostic], bool]:
    """Validate one working-tree STP file through full classification. Returns (diagnostics, is_filled_stp)."""
    relpath = source.relative_to(root)
    rel_posix = relpath.as_posix()
    if _is_template_path(rel_posix):
        return [], False
    if _has_symlink_component(source, stps_dir):
        return [Diagnostic(rel_posix, 1, 1, 1, "symlinked STP paths are not allowed")], False
    try:
        source.resolve().relative_to(stps_dir.resolve())
    except (OSError, RuntimeError, ValueError):
        return [Diagnostic(rel_posix, 1, 1, 1, "STP path must remain inside stps/")], False
    try:
        text = source.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as error:
        return [Diagnostic(rel_posix, 1, 1, 1, f"cannot read file: {error}")], False
    return _validate_stp_text(rel_posix, text, parent_schema, child_schema)


def _read_head_file_cached(
    root: Path,
    rel_posix: str,
    cache: dict[str, str],
) -> tuple[str | None, str | None]:
    if rel_posix in cache:
        return cache[rel_posix], None
    text, err = _git_show_file(root, "HEAD", rel_posix)
    if err is not None or text is None:
        return None, err or f"cannot read {rel_posix} at HEAD"
    cache[rel_posix] = text
    return text, None


def _validate_head_file(
    root: Path,
    rel_posix: str,
    head_stps: dict[str, str],
    head_cache: dict[str, str],
    parent_schema: TemplateSchema,
    child_schema: TemplateSchema,
) -> tuple[list[Diagnostic], bool]:
    """Validate one STP file at HEAD. Returns (diagnostics, is_filled_stp)."""
    if _is_template_path(rel_posix):
        return [], False
    mode = head_stps.get(rel_posix)
    if mode == "120000":
        return [Diagnostic(rel_posix, 1, 1, 1, "symlinked STP paths are not allowed")], False
    if mode not in ("100644", "100755"):
        return [Diagnostic(rel_posix, 1, 1, 1, "expected a regular file")], False
    text, err = _read_head_file_cached(root, rel_posix, head_cache)
    if err is not None or text is None:
        return [Diagnostic(rel_posix, 1, 1, 1, err or f"cannot read {rel_posix} at HEAD")], False
    return _validate_stp_text(rel_posix, text, parent_schema, child_schema)


def _load_schemas_at_head(
    root: Path,
    head_stps: dict[str, str],
    head_cache: dict[str, str],
) -> tuple[TemplateSchema, TemplateSchema]:
    parent_rel = PARENT_TEMPLATE_REL.as_posix()
    child_rel = CHILD_TEMPLATE_REL.as_posix()
    texts: dict[str, str] = {}
    for rel in (parent_rel, child_rel):
        mode = head_stps.get(rel)
        if mode == "120000":
            raise ValueError(f"{rel}: symlinked template is not allowed")
        if mode not in ("100644", "100755"):
            raise ValueError(f"{rel}: template file is missing")
        text, err = _read_head_file_cached(root, rel, head_cache)
        if err is not None or text is None:
            raise ValueError(err or f"{rel}: cannot read template at HEAD")
        texts[rel] = text
    return _build_schema_pair(texts[parent_rel], texts[child_rel], parent_rel, child_rel)


def _load_legacy_stps_at_head(root: Path, head_cache: dict[str, str]) -> frozenset[str]:
    entries, err = _git_ls_tree_entries(root, "HEAD", "tools", LEGACY_STPS_PATH, recursive=False)
    if err is not None:
        raise ValueError(err)
    if entries.get("tools") == "120000" or entries.get(LEGACY_STPS_PATH) == "120000":
        raise ValueError(f"{LEGACY_STPS_PATH}: symlinked legacy list is not allowed")
    mode = entries.get(LEGACY_STPS_PATH)
    if mode is None:
        return frozenset()
    if mode not in ("100644", "100755"):
        raise ValueError(f"{LEGACY_STPS_PATH}: expected a regular file")
    text, show_err = _read_head_file_cached(root, LEGACY_STPS_PATH, head_cache)
    if show_err is not None or text is None:
        raise ValueError(show_err or f"cannot read {LEGACY_STPS_PATH} at HEAD")
    return _parse_legacy_stps_text(text)


def _detect_moved_legacy_sources(
    root: Path,
    diff_base_oid: str,
    changed: list[tuple[str, str]],
    base_legacy: frozenset[str],
    head_stps: dict[str, str],
    head_cache: dict[str, str],
) -> dict[str, str]:
    """Detect same-kind moves of listed legacy STPs in HEAD: returns {dst_rel_posix: src_rel_posix}.

    Only same-template-kind moves transfer legacy status; cross-kind feature↔child moves are
    excluded here so their destination is validated in full as a new file.
    """
    added_paths = {p for st, p in changed if st == "A"}
    candidates: dict[str, list[str]] = {}
    for status, src in changed:
        if status in ("A", "D") or src not in base_legacy or not _is_valid_stp_rel_posix(src):
            continue
        if head_stps.get(src) not in ("100644", "100755"):
            continue
        head_src_text, err = _read_head_file_cached(root, src, head_cache)
        if err is not None or head_src_text is None:
            continue
        dst = _extract_moved_stub_target(head_src_text)
        if dst is None or dst == src or not _is_valid_stp_rel_posix(dst):
            continue
        src_kind = classify_stp_path(Path(src))
        dst_kind = classify_stp_path(Path(dst))
        if src_kind is None or dst_kind is None or src_kind != dst_kind:
            continue
        if dst not in added_paths or head_stps.get(dst) not in ("100644", "100755"):
            continue
        head_dst_text, dst_err = _read_head_file_cached(root, dst, head_cache)
        if dst_err is not None or head_dst_text is None or is_moved_stub(head_dst_text):
            continue
        base_src_text, base_err = _git_show_file(root, diff_base_oid, src)
        if base_err is not None or base_src_text is None or is_moved_stub(base_src_text):
            continue
        candidates.setdefault(dst, []).append(src)
    return {dst: srcs[0] for dst, srcs in candidates.items() if len(srcs) == 1}


def validate(
    root: Path,
    base_ref: str | None = None,
    legacy_stps: frozenset[str] | None = None,
) -> list[str]:
    if base_ref is None:
        errors = root_errors(root)
        if errors:
            return errors

        stps_dir = root / "stps"
        # Always check every entry (files, directories, broken links) under stps/ for symlinks.
        errors.extend(_find_stps_symlinks(root, stps_dir))
        if errors:
            return errors

        try:
            parent_schema, child_schema = load_schemas(root)
        except (OSError, UnicodeError, ValueError) as error:
            return [f"template error: {error}"]

        try:
            legacy = load_legacy_stps(root) if legacy_stps is None else legacy_stps
        except (OSError, UnicodeError, ValueError) as error:
            return [f"legacy list error: {error}"]

        for source in sorted(stps_dir.rglob("*.md")):
            rel_posix = source.relative_to(root).as_posix()
            if _is_template_path(rel_posix) or rel_posix in legacy:
                continue
            diags, _ = validate_stp_file(source, root, stps_dir, parent_schema, child_schema)
            errors.extend(d.format() for d in diags)
        return errors

    # PR CI mode (--base-ref): read all inputs consistently from HEAD (and diff_base_oid).
    base_oid, base_err = _resolve_base_oid(root, base_ref)
    if base_err or base_oid is None:
        return [base_err or f"cannot inspect base ref {base_ref}"]

    changed, git_errors = _git_changed_files(root, base_oid)
    if git_errors:
        return git_errors

    diff_base_oid, merge_base_err = _resolve_diff_base_oid(root, base_oid)
    if merge_base_err or diff_base_oid is None:
        return [merge_base_err or f"cannot compute merge-base for {base_oid} and HEAD"]

    head_stps, tree_err = _git_ls_tree_entries(root, "HEAD", "stps", recursive=True)
    if tree_err is not None:
        return [tree_err]
    if not head_stps:
        return ["stps: directory is missing"]
    if head_stps.get("stps") == "120000":
        return ["stps: symlinked STP roots are not allowed"]
    if "stps" in head_stps:
        return ["stps: directory is missing"]

    symlink_errors = [
        f"{path}:1: symlinked STP paths are not allowed"
        for path, mode in sorted(head_stps.items())
        if mode == "120000"
    ]
    if symlink_errors:
        return symlink_errors

    head_cache: dict[str, str] = {}
    try:
        parent_schema, child_schema = _load_schemas_at_head(root, head_stps, head_cache)
    except (OSError, UnicodeError, ValueError) as error:
        return [f"template error: {error}"]

    legacy_change_status = next((st for st, p in changed if p == LEGACY_STPS_PATH), None)
    if legacy_stps is not None:
        head_legacy = legacy_stps
        base_legacy = legacy_stps
    else:
        try:
            head_legacy = _load_legacy_stps_at_head(root, head_cache)
        except (OSError, UnicodeError, ValueError) as error:
            return [f"legacy list error: {error}"]
        if legacy_change_status is None:
            base_legacy = head_legacy
        elif legacy_change_status == "A":
            base_legacy = frozenset()
        else:
            base_legacy_text, base_legacy_err = _git_show_file(root, diff_base_oid, LEGACY_STPS_PATH)
            if base_legacy_err is not None:
                return [base_legacy_err]
            base_legacy = _parse_legacy_stps_text(base_legacy_text or "")

    moved_legacy_sources = _detect_moved_legacy_sources(
        root, diff_base_oid, changed, base_legacy, head_stps, head_cache
    )

    errors: list[str] = []
    # Guard on tools/legacy_stps.txt:
    # - Template PRs (or initial validator bootstrap) may add existing failing STPs under the new schema.
    # - Same-template-kind move PRs may transfer a listed legacy STP from its old redirect stub path to
    #   its new path (cross-kind feature↔child moves do not transfer legacy status and are validated in full).
    # - Removed entries (including deleting tools/legacy_stps.txt) are validated in full below.
    has_template_change = any(_is_template_path(p) for _, p in changed)
    removed_legacy: frozenset[str] = frozenset()
    move_legacy_checked: set[str] = set()
    stale_legacy_reported: set[str] = set()
    if legacy_change_status is not None and legacy_stps is None:
        added_legacy = head_legacy - base_legacy
        removed_legacy = base_legacy - head_legacy
        move_added_legacy = added_legacy & set(moved_legacy_sources)
        non_move_added_legacy = added_legacy - move_added_legacy
        changed_set = set(changed)
        is_bootstrap = ("A", "tools/check_stp_structure.py") in changed_set and ("A", LEGACY_STPS_PATH) in changed_set
        if non_move_added_legacy:
            if not has_template_change and not is_bootstrap:
                errors.append(
                    f"Only template PRs may add entries to {LEGACY_STPS_PATH}; STP PRs may only remove entries "
                    f"(added: {', '.join(sorted(non_move_added_legacy))})"
                )
            elif has_template_change and not is_bootstrap:
                for rel_posix in sorted(non_move_added_legacy):
                    if not _is_valid_stp_rel_posix(rel_posix):
                        errors.append(
                            f"{LEGACY_STPS_PATH}: added entry '{rel_posix}' must point to an existing non-template STP under stps/"
                        )
                        continue
                    if head_stps.get(rel_posix) not in ("100644", "100755"):
                        stale_legacy_reported.add(rel_posix)
                        errors.append(
                            f"{LEGACY_STPS_PATH}: added entry '{rel_posix}' does not point to an existing STP file"
                        )
                        continue
                    added_diags, is_filled = _validate_head_file(
                        root, rel_posix, head_stps, head_cache, parent_schema, child_schema
                    )
                    if not is_filled:
                        stale_legacy_reported.add(rel_posix)
                        errors.append(
                            f"{LEGACY_STPS_PATH}: added entry '{rel_posix}' must point to a non-template, non-stub STP under stps/"
                        )
                    elif not added_diags:
                        errors.append(
                            f"{LEGACY_STPS_PATH}: added entry '{rel_posix}' already passes full validation under the current template"
                        )
        if move_added_legacy and not is_bootstrap:
            for rel_posix in sorted(move_added_legacy):
                move_legacy_checked.add(rel_posix)
                src_posix = moved_legacy_sources[rel_posix]
                if src_posix in head_legacy:
                    stale_legacy_reported.add(src_posix)
                    errors.append(
                        f"{LEGACY_STPS_PATH}: transferring legacy status to '{rel_posix}' requires removing old redirect stub '{src_posix}'"
                    )
                added_diags, is_filled = _validate_head_file(
                    root, rel_posix, head_stps, head_cache, parent_schema, child_schema
                )
                if not is_filled:
                    errors.append(
                        f"{LEGACY_STPS_PATH}: added entry '{rel_posix}' must point to a non-template, non-stub STP under stps/"
                    )
                elif not added_diags:
                    errors.append(
                        f"{LEGACY_STPS_PATH}: added entry '{rel_posix}' already passes full validation under the current template"
                    )

    changed_governance: list[str] = []
    changed_filled_stps: list[tuple[str, str]] = []
    stale_legacy_candidates: list[tuple[str, str]] = []

    for status, rel_posix in changed:
        if _is_governance_path(rel_posix):
            changed_governance.append(rel_posix)
            continue
        if status == "D":
            if rel_posix in head_legacy:
                stale_legacy_candidates.append((rel_posix, "deleted"))
            continue
        if not rel_posix.startswith("stps/") or not rel_posix.endswith(".md"):
            continue
        mode = head_stps.get(rel_posix)
        if mode == "120000":
            errors.append(f"{rel_posix}:1: symlinked STP paths are not allowed")
            continue
        if mode not in ("100644", "100755"):
            errors.append(f"{rel_posix}:1: expected a regular file")
            continue
        text, show_err = _read_head_file_cached(root, rel_posix, head_cache)
        if show_err is not None or text is None:
            errors.append(f"{rel_posix}:1: {show_err or f'cannot read {rel_posix} at HEAD'}")
            continue
        if is_moved_stub(text):
            if rel_posix in head_legacy:
                stale_legacy_candidates.append((rel_posix, "stub"))
            continue
        changed_filled_stps.append((status, rel_posix))

    if changed_governance and changed_filled_stps:
        stp_list = ", ".join(p for _, p in changed_filled_stps)
        gov_list = ", ".join(changed_governance)
        errors.append(
            f"PR bundles filled STP changes ({stp_list}) with governance/template/validator changes ({gov_list}); "
            "split into separate PRs"
        )
        return errors

    full_validated: set[str] = set()
    for status, rel_posix in changed_filled_stps:
        diags, _ = _validate_head_file(root, rel_posix, head_stps, head_cache, parent_schema, child_schema)
        moved_src = moved_legacy_sources.get(rel_posix)
        if moved_src is not None:
            if diags:
                if rel_posix not in head_legacy or moved_src in head_legacy:
                    if moved_src in head_legacy:
                        stale_legacy_reported.add(moved_src)
                    if not (rel_posix in move_legacy_checked and rel_posix in head_legacy and moved_src in head_legacy):
                        errors.append(
                            f"{LEGACY_STPS_PATH}: moving legacy STP '{moved_src}' to '{rel_posix}' requires updating "
                            f"{LEGACY_STPS_PATH} to replace '{moved_src}' with '{rel_posix}'"
                        )
            else:
                full_validated.add(rel_posix)
                if moved_src in head_legacy and rel_posix not in move_legacy_checked:
                    stale_legacy_reported.add(moved_src)
                    errors.append(
                        f"{LEGACY_STPS_PATH}: remove old redirect stub '{moved_src}' (moved to '{rel_posix}', which passes full validation)"
                    )
                if rel_posix in head_legacy and rel_posix not in move_legacy_checked:
                    errors.append(
                        f"{LEGACY_STPS_PATH}: '{rel_posix}' already passes full validation and must not be listed"
                    )
                continue

        is_moved_legacy = moved_src is not None
        is_in_place_legacy = status != "A" and rel_posix in base_legacy and rel_posix in head_legacy

        if not is_moved_legacy and not is_in_place_legacy:
            # Newly added (non-moved) or non-legacy STP: validate in FULL.
            full_validated.add(rel_posix)
            errors.extend(d.format() for d in diags)
            continue

        base_rel = moved_src if is_moved_legacy and moved_src is not None else rel_posix
        # Modified or moved legacy STP: report union of diff-overlapping diagnostics and newly introduced diagnostics.
        kind = classify_stp_path(Path(rel_posix))
        if kind is None:
            errors.extend(d.format() for d in diags)
            continue
        base_text, show_err = _git_show_file(root, diff_base_oid, base_rel)
        if show_err is not None or base_text is None:
            errors.append(show_err or f"cannot read {base_rel} at {diff_base_oid}")
            continue
        head_text, head_show_err = _read_head_file_cached(root, rel_posix, head_cache)
        if head_show_err is not None or head_text is None:
            errors.append(head_show_err or f"cannot read {rel_posix} at HEAD")
            continue
        ranges, diff_errors = _git_changed_line_ranges(
            root,
            diff_base_oid,
            rel_posix,
            base_rel_posix=base_rel,
            base_text=base_text,
            head_text=head_text,
        )
        if diff_errors:
            errors.extend(diff_errors)
            continue
        if is_moved_stub(base_text):
            base_diags: list[Diagnostic] = []
        else:
            schema = parent_schema if kind == "parent" else child_schema
            base_diags = validate_stp_content(rel_posix, base_text, schema)
        selected = _select_legacy_modified_diagnostics(diags, base_diags, ranges)
        errors.extend(d.format() for d in selected)

    for rel_posix, reason in stale_legacy_candidates:
        if rel_posix in stale_legacy_reported:
            continue
        if reason == "deleted":
            errors.append(
                f"{LEGACY_STPS_PATH}: remove stale entry '{rel_posix}' (file was deleted)"
            )
        else:
            errors.append(
                f"{LEGACY_STPS_PATH}: remove stale entry '{rel_posix}' (file is now a moved redirect stub)"
            )

    for rel_posix in sorted(removed_legacy):
        if rel_posix in full_validated:
            continue
        if not _is_valid_stp_rel_posix(rel_posix):
            continue
        if rel_posix not in head_stps:
            continue
        rem_diags, _ = _validate_head_file(root, rel_posix, head_stps, head_cache, parent_schema, child_schema)
        full_validated.add(rel_posix)
        if rem_diags:
            errors.append(
                f"{LEGACY_STPS_PATH}: cannot remove legacy entry '{rel_posix}' while it still fails full validation"
            )
            errors.extend(d.format() for d in rem_diags)

    if has_template_change:
        for rel_posix in sorted(
            p for p, mode in head_stps.items() if mode in ("100644", "100755") and p.endswith(".md")
        ):
            if _is_template_path(rel_posix) or rel_posix in head_legacy or rel_posix in full_validated:
                continue
            tmpl_diags, is_filled = _validate_head_file(
                root, rel_posix, head_stps, head_cache, parent_schema, child_schema
            )
            full_validated.add(rel_posix)
            if tmpl_diags:
                if is_filled:
                    errors.append(
                        f"{rel_posix}: template change breaks non-legacy STP; add it to {LEGACY_STPS_PATH} in this PR"
                    )
                errors.extend(d.format() for d in tmpl_diags)

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--base-ref", help="validate only PR changes against this base ref (plus PR-bundling gate)")
    args = parser.parse_args()
    errors = validate(args.root.resolve(), args.base_ref)
    if errors:
        print("STP structure validation failed:")
        print("\n".join(f"- {error}" for error in errors))
        return 1
    print("STP structure validation passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
