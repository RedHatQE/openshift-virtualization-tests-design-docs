#!/usr/bin/env python3
"""Validate STP section headings against the STP templates."""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from bisect import bisect_right
from collections import Counter
from pathlib import Path

_TOOLS_DIR = str(Path(__file__).resolve().parent)
if _TOOLS_DIR not in sys.path:
    sys.path.insert(0, _TOOLS_DIR)

from check_stp_moves import MARKER, git_env, without_fenced_blocks, without_html_tags, without_inline_code  # noqa: E402

PARENT_TEMPLATE = Path("stps/stp-template/stp.md")
CHILD_TEMPLATE = Path("stps/stp-template/child-stp.md")
ATX_HEADING = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*))?$")
THEMATIC_BREAK = re.compile(r"^ {0,3}(?:(?:\*[ \t]*){3,}|(?:-[ \t]*){3,}|(?:_[ \t]*){3,})$")
# CommonMark §5.2: ordered-list markers are ASCII digits only (Python \d also matches Unicode digits).
LIST_ITEM = re.compile(r"^( {0,3})(?:[-+*]|([0-9]{1,9})[.)])([ \t]+|$)")
SETEXT_UNDERLINE = re.compile(r"^ {0,3}(=+|-+)[ \t]*$")
BLOCKQUOTE = re.compile(r"^ {0,3}>[ \t]?")
TABLE_DELIM_CELL = re.compile(r"^[ \t]*:?-{1,}:?[ \t]*$")
BLOCK_COMMENT_OPEN = re.compile(r"^ {0,3}<!--")
HTML_TYPE1_OPEN = re.compile(r"^ {0,3}<(?:pre|script|style|textarea)(?:[ \t>]|$)", re.IGNORECASE)
HTML_TYPE1_CLOSE = re.compile(r"</(?:pre|script|style|textarea)>", re.IGNORECASE)
HTML_END_BLOCKS = (
    (re.compile(r"^ {0,3}<\?"), "?>"),
    (re.compile(r"^ {0,3}<![A-Za-z]"), ">"),
    (re.compile(r"^ {0,3}<!\[CDATA\["), "]]>"),
)
HTML_TYPE6_OPEN = re.compile(
    r"^ {0,3}</?(?:address|article|aside|base|basefont|blockquote|body|caption|center|col|colgroup|dd|details|dialog|dir|div|dl|dt|fieldset|figcaption|figure|footer|form|frame|frameset|h[1-6]|head|header|hr|html|iframe|legend|li|link|main|menu|menuitem|nav|noframes|ol|optgroup|option|p|param|search|section|summary|table|tbody|td|tfoot|th|thead|title|tr|track|ul)(?:[ \t]|$|/?>)",
    re.IGNORECASE,
)
HTML_TYPE7_OPEN = re.compile(
    r"""^ {0,3}(?:<(?!(?:pre|script|style|textarea)(?:[ \t/]|>))[A-Za-z][A-Za-z0-9-]*(?:[ \t]+[A-Za-z_:][A-Za-z0-9_.:-]*(?:[ \t]*=[ \t]*(?:[^\s"'=<>`]+|'[^']*'|"[^"]*"))?)*[ \t]*/?>|</[A-Za-z][A-Za-z0-9-]*[ \t]*>)[ \t]*$""",
    re.IGNORECASE,
)
FENCE_OPEN = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
FENCE_CLOSE = re.compile(r"^ {0,3}(`{3,}|~{3,})[ \t]*$")
BACKTICK_RUN = re.compile(r"`+")
BASE_REF_ENV = "STP_STRUCTURE_BASE_REF"
DEFAULT_BASE_REFS = ("upstream/main", "origin/main", "main")
Heading = tuple[int, str]


def _run_git(root: Path, *args: str) -> subprocess.CompletedProcess[str] | None:
    try:
        return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace", env=git_env())
    except OSError:
        return None


def _git_oid(root: Path, *args: str) -> str | None:
    proc = _run_git(root, *args)
    return proc.stdout.strip() or None if proc and proc.returncode == 0 else None


def _fmt(heading: Heading) -> str:
    return f"{'#' * heading[0]} {heading[1]}" if heading[1] else "#" * heading[0]


def _move_markers(text: str) -> list[str]:
    return MARKER.findall(without_html_tags(without_inline_code(without_fenced_blocks(text))))


def _move_target(text: str) -> str | None:
    """Return target path when text has exactly one STP-MOVED-TO marker; multi-marker files are not stubs and grant no baseline."""
    markers = _move_markers(text)
    return markers[0] if len(markers) == 1 else None


def _has_move_marker(text: str) -> bool:
    return bool(_move_markers(text))


def is_moved_stub(text: str) -> bool:
    return bool(_move_target(text))


def _split_indent(line: str, base_col: int = 0) -> tuple[int, str]:
    """Return ``(indent_cols, rest)`` relative to ``base_col``, expanding leading tabs to 4-column tab stops (CommonMark §2.2)."""
    col = base_col
    for idx, ch in enumerate(line):
        if ch == " ":
            col += 1
        elif ch == "\t":
            col += 4 - (col % 4)
        else:
            return col - base_col, line[idx:]
    return col - base_col, ""


def _list_item_indent(line: str, base_col: int, in_paragraph: bool = False) -> tuple[int, str] | None:
    """Parse a CommonMark §5.2 list marker, returning ``(content_col, rest)`` or ``None``.

    ``THEMATIC_BREAK`` runs first because ``---`` / ``***`` take precedence over bullet markers.
    Empty items and items with 5+ columns of space after the marker advance by 1 column (leaving
    extra leading spaces as indented content). When ``in_paragraph`` is ``True``, empty items and
    ordered markers whose integer value is not ``1`` cannot interrupt the paragraph.
    """
    if THEMATIC_BREAK.match(line) or not (match := LIST_ITEM.match(line)):
        return None
    is_empty = not line[match.end(0) :].strip(" \t")
    if in_paragraph and (is_empty or (match.group(2) is not None and int(match.group(2)) != 1)):
        return None
    marker_end = match.end(0) - len(match.group(3))
    col = base_col + marker_end
    if is_empty:
        return col + 1, ""
    after = col
    for ch in match.group(3):
        after += 4 - (after % 4) if ch == "\t" else 1
    if after - col >= 5:
        return col + 1, " " * (after - col - 1) + line[match.end(0) :]
    return after, line[match.end(0) :]


def _table_cells(line: str) -> list[str] | None:
    s = line.strip(" \t")
    if not s:
        return None
    cells: list[str] = []
    start = 0
    for idx, ch in enumerate(s):
        if ch == "|":
            bs = 0
            j = idx - 1
            while j >= start and s[j] == "\\":
                bs += 1
                j -= 1
            if bs % 2 == 0:
                cells.append(s[start:idx])
                start = idx + 1
    cells.append(s[start:])
    if cells and cells[0] == "":
        cells.pop(0)
    if cells and cells[-1] == "":
        cells.pop()
    return cells or None


def _is_table_delimiter(header: str, delim: str) -> bool:
    if ("|" not in delim and ":" not in delim) or len(delim) - len(delim.lstrip(" \t")) >= 4:
        return False
    header_cells = _table_cells(header)
    delim_cells = _table_cells(delim)
    return bool(
        header_cells
        and delim_cells
        and len(header_cells) == len(delim_cells)
        and all(TABLE_DELIM_CELL.match(cell) for cell in delim_cells)
    )


def _strip_one_blockquote(line: str, base_col: int) -> tuple[int, str] | None:
    if not (m := BLOCKQUOTE.match(line)):
        return None
    prefix = m.group(0)
    rest = line[m.end() :]
    if prefix.endswith("\t"):
        tab_col = base_col + len(prefix) - 1
        pad = 4 - (tab_col % 4) - 1
        return tab_col + 1, " " * pad + rest
    return base_col + len(prefix), rest


def _is_blockquote_non_paragraph(line: str, allow_type7: bool) -> bool:
    return bool(
        not line.strip(" \t")
        or ATX_HEADING.match(line)
        or THEMATIC_BREAK.match(line)
        or ((opening := FENCE_OPEN.match(line)) and (opening.group(1)[0] != "`" or "`" not in opening.group(2)))
        or BLOCK_COMMENT_OPEN.match(line)
        or HTML_TYPE1_OPEN.match(line)
        or any(pat.match(line) for pat, _ in HTML_END_BLOCKS)
        or HTML_TYPE6_OPEN.match(line)
        or (allow_type7 and HTML_TYPE7_OPEN.match(line))
    )


def _is_closed_single_line_block(line: str) -> bool:
    return bool(
        ATX_HEADING.match(line)
        or THEMATIC_BREAK.match(line)
        or (BLOCK_COMMENT_OPEN.match(line) and "-->" in line[line.index("<!--") + 4 :])
    )


def _peel_quoted_containers(line: str, state: tuple[int, ...], base_col: int) -> tuple[tuple[int, ...], bool]:
    while True:
        if (stripped := _strip_one_blockquote(line, base_col)) is not None:
            base_col, line = stripped
            state = (*state, 0)
            continue
        if not line.strip(" \t"):
            if state and state[-1] > 0:
                return (state, False)
            return ((), False)
        if _is_blockquote_non_paragraph(line, allow_type7=True):
            if _is_closed_single_line_block(line):
                return (state, False)
            return ((), False)
        if state and (li := _list_item_indent(line, base_col, in_paragraph=False)) is not None:
            new_col, line = li
            state = (*state[:-1], state[-1] + (new_col - base_col))
            base_col = new_col
            continue
        col_after, _ = _split_indent(line, base_col)
        return (state, col_after < 4)


def _blockquote_paragraph_state(
    content: str, state: tuple[tuple[int, ...], bool], base_col: int = 0
) -> tuple[tuple[int, ...], bool]:
    # shortcut: unclosed fence/HTML/comment blocks inside quoted lists reset state to ((), False); track nested multi-line block containers if needed
    levels, in_para = state
    if not levels:
        return _peel_quoted_containers(content, (), base_col)
    cur, col = content, base_col
    for level, req_indent in enumerate(levels):
        stripped = _strip_one_blockquote(cur, col)
        if stripped is None:
            if not in_para:
                return _peel_quoted_containers(cur, levels[:level], col) if level > 0 else ((), False)
            if _is_blockquote_non_paragraph(cur, allow_type7=False):
                return ((), False)
            if (li := _list_item_indent(cur, col, in_paragraph=False)) is not None:
                new_col, item_rest = li
                parent_state = (*levels[: level - 1], levels[level - 1] + (new_col - col)) if level else ()
                return _peel_quoted_containers(item_rest, parent_state, new_col)
            return state
        col, cur = stripped
        if req_indent > 0:
            rel_col, rest = _split_indent(cur, col)
            if rel_col >= req_indent:
                cur = " " * (rel_col - req_indent) + rest
                col += req_indent
                if level < len(levels) - 1:
                    continue
                if not in_para:
                    return _peel_quoted_containers(cur, levels, col)
                if SETEXT_UNDERLINE.match(cur):
                    return (levels, False)
                if not cur.strip(" \t"):
                    return (levels, False)
                if _is_blockquote_non_paragraph(cur, allow_type7=False):
                    return (levels, False) if _is_closed_single_line_block(cur) else ((), False)
                if BLOCKQUOTE.match(cur):
                    return _peel_quoted_containers(cur, levels, col)
                if (li := _list_item_indent(cur, col, in_paragraph=True)) is not None:
                    new_col, item_rest = li
                    return _peel_quoted_containers(item_rest, (*levels[:-1], req_indent + (new_col - col)), new_col)
                return state
            if not cur.strip(" \t"):
                return (levels, False)
            if not in_para:
                return _peel_quoted_containers(cur, (*levels[:level], 0), col)
            if BLOCKQUOTE.match(cur):
                return _peel_quoted_containers(cur, (*levels[:level], 0), col)
            if _is_blockquote_non_paragraph(cur, allow_type7=False):
                return ((*levels[:level], 0), False) if _is_closed_single_line_block(cur) else ((), False)
            if (li := _list_item_indent(cur, col, in_paragraph=False)) is not None:
                new_col, item_rest = li
                return _peel_quoted_containers(item_rest, (*levels[:level], new_col - col), new_col)
            return state
        if level < len(levels) - 1:
            continue
        if not in_para:
            return _peel_quoted_containers(cur, levels, col)
        if BLOCKQUOTE.match(cur):
            return _peel_quoted_containers(cur, levels, col)
        if SETEXT_UNDERLINE.match(cur) or _is_blockquote_non_paragraph(cur, allow_type7=False):
            return ((), False)
        if (li := _list_item_indent(cur, col, in_paragraph=True)) is not None:
            new_col, item_rest = li
            return _peel_quoted_containers(item_rest, (*levels[:-1], new_col - col), new_col)
        return state
    return state


def _strip_inline_comments(line: str) -> str:
    pieces: list[str] = []
    i, n = 0, len(line)
    comment = line.find("<!--", i)
    # shortcut: inline-code shielding is single-line (multi-line code spans with <!-- are not masked), track spans across lines if needed
    runs_by_len: dict[int, list[int]] | None = None
    while comment != -1:
        tick = line.find("`", i, comment)
        if tick != -1:
            if runs_by_len is None:
                runs_by_len = {}
                for m in BACKTICK_RUN.finditer(line):
                    runs_by_len.setdefault(m.end() - m.start(), []).append(m.start())
            j = tick
            while j < n and line[j] == "`":
                j += 1
            run_len = j - tick
            positions = runs_by_len.get(run_len, ())
            pos = bisect_right(positions, tick)
            nxt = positions[pos] + run_len if pos < len(positions) else j
            pieces.append(line[i:nxt])
            i = nxt
            if i > comment:
                comment = line.find("<!--", i)
            continue
        end = line.find("-->", comment + 4)
        if end == -1:
            break
        pieces.append(line[i:comment])
        i = end + 3
        comment = line.find("<!--", i)
    pieces.append(line[i:])
    return "".join(pieces)


def strip_non_heading_blocks(text: str) -> str:
    out_lines: list[str] = []
    fence: tuple[str, int] | None = None
    fence_list_indent: int | None = None
    in_comment = False
    # html_end sentinel: "" = blank-line terminator (Types 6-7); str/Pattern = closing condition (Types 1, 3-5; Type 2 comments use in_comment).
    html_end: str | re.Pattern[str] | None = None
    # CommonMark §5.2: track enclosing list items as (content_indent, is_empty) so unindented lines end list-enclosed blocks and blank lines end empty items.
    list_indents: list[tuple[int, bool]] = []
    html_list_indent: int | None = None
    # CommonMark §4.6 / §5.2: paragraph-continuation lines exclude blank lines, ATX headings, thematic breaks, list items, and block containers;
    # Type 7 HTML blocks, empty list items, and ordered markers != 1 cannot interrupt a paragraph.
    in_paragraph = False
    para_start: int | None = None
    in_table = False
    # (per-blockquote-level list indents, has_open_paragraph) for quoted blocks.
    blockquote_state: tuple[tuple[int, ...], bool] = ((), False)
    prev_content: str | None = None
    # Sticky guard: a lazy continuation line that closes a list item blocks setext rewrites and GFM table starts for the rest of the paragraph.
    lazy_closed = False

    def reset_flow() -> None:
        nonlocal in_paragraph, para_start, in_table, blockquote_state, prev_content
        in_paragraph = False
        para_start = None
        in_table = False
        blockquote_state = ((), False)
        prev_content = None

    for line in text.splitlines():
        is_blank = not line.strip(" \t")
        indent, rest = (0, "") if is_blank else _split_indent(line)
        # CommonMark fences: closing uses same char with length >= opening; backtick info strings cannot contain '`'.
        if fence is not None:
            if not is_blank and fence_list_indent is not None and indent < fence_list_indent:
                fence = None
                fence_list_indent = None
                while list_indents and indent < list_indents[-1][0]:
                    list_indents.pop()
                reset_flow()
            else:
                if not is_blank:
                    fence_line = " " * (indent - (fence_list_indent or 0)) + rest
                    if (close := FENCE_CLOSE.match(fence_line)) and close.group(1)[0] == fence[0] and len(close.group(1)) >= fence[1]:
                        fence = None
                        fence_list_indent = None
                continue
        if not is_blank and html_list_indent is not None and indent < html_list_indent:
            in_comment = False
            html_end = None
            html_list_indent = None
            reset_flow()
        if in_comment:
            if "-->" in line:
                in_comment = False
                html_list_indent = None
            reset_flow()
            continue
        if html_end is not None:
            if isinstance(html_end, re.Pattern):
                if html_end.search(line):
                    html_end = None
                    html_list_indent = None
            elif is_blank if html_end == "" else (html_end in line):
                html_end = None
                html_list_indent = None
            reset_flow()
            continue
        if is_blank:
            while list_indents and list_indents[-1][1]:
                list_indents.pop()
            reset_flow()
            out_lines.append(line)
            continue
        if not in_paragraph:
            lazy_closed = False
        closed_item = False
        while list_indents and indent < list_indents[-1][0]:
            list_indents.pop()
            closed_item = True
        if closed_item:
            if in_paragraph or blockquote_state[1]:
                lazy_closed = True
            in_table = False
            blockquote_state = ((), False)
            prev_content = None
        if list_indents:
            list_indents = [(col, False) for col, _ in list_indents]
        base_indent = list_indents[-1][0] if list_indents else 0
        content = " " * (indent - base_indent) + rest
        # CommonMark §4.6/§4.3: an =/- line directly after paragraph text is a setext underline (a lazy
        # continuation line cannot be one, so a just-closed list item keeps --- a thematic break);
        # rewrite the paragraph as one ATX heading line so extract_headings sees it.
        if in_paragraph and para_start is not None and not closed_item and not lazy_closed and (setext := SETEXT_UNDERLINE.match(content)):
            level = 1 if setext.group(1)[0] == "=" else 2
            out_lines[para_start:] = [f"{'#' * level} {' '.join(part.strip() for part in out_lines[para_start:])}"]
            reset_flow()
            continue
        while (item := _list_item_indent(content, base_indent, in_paragraph and not closed_item)) is not None:
            base_indent, content = item
            list_indents.append((base_indent, not content.strip(" \t")))
            reset_flow()
        active_list_indent = list_indents[-1][0] if list_indents else None
        if opening := FENCE_OPEN.match(content):
            marker = opening.group(1)
            if marker[0] != "`" or "`" not in opening.group(2):
                fence = (marker[0], len(marker))
                fence_list_indent = active_list_indent
                reset_flow()
                continue
        if BLOCK_COMMENT_OPEN.match(content):
            if "-->" not in content:
                in_comment = True
                html_list_indent = active_list_indent
            reset_flow()
            continue
        if HTML_TYPE1_OPEN.match(content):
            if not HTML_TYPE1_CLOSE.search(content):
                html_end = HTML_TYPE1_CLOSE
                html_list_indent = active_list_indent
            reset_flow()
            continue
        if (closer := next((end for pat, end in HTML_END_BLOCKS if pat.match(content)), None)) is not None:
            if closer not in content:
                html_end = closer
                html_list_indent = active_list_indent
            reset_flow()
            continue
        if HTML_TYPE6_OPEN.match(content) or ((not in_paragraph or closed_item) and HTML_TYPE7_OPEN.match(content)):
            html_end = ""
            html_list_indent = active_list_indent
            reset_flow()
            continue
        # CommonMark §4.4: 4+ columns of relative indent outside paragraphs/tables/blockquotes are an indented code block,
        # so literal '<!--' on that line must not be stripped as an inline HTML comment.
        is_indented_code = not in_paragraph and not in_table and not blockquote_state[1] and len(content) - len(content.lstrip(" \t")) >= 4
        emitted_line = line if is_indented_code else _strip_inline_comments(line)
        out_lines.append(emitted_line)
        was_in_paragraph = in_paragraph
        if (
            in_paragraph
            and prev_content is not None
            and not closed_item
            and not lazy_closed
            and _is_table_delimiter(prev_content, content)
        ):
            reset_flow()
            in_table = True
        elif BLOCKQUOTE.match(content):
            new_state = _blockquote_paragraph_state(content, blockquote_state, base_indent)
            reset_flow()
            blockquote_state = new_state
        elif ATX_HEADING.match(content) or THEMATIC_BREAK.match(content):
            reset_flow()
        elif in_table:
            reset_flow()
            in_table = True
        elif blockquote_state[1]:
            prev_state = blockquote_state
            reset_flow()
            blockquote_state = prev_state
        else:
            blockquote_state = ((), False)
            in_paragraph = bool(content.strip(" \t")) and bool(emitted_line.strip(" \t")) and (was_in_paragraph or not is_indented_code)
            if not in_paragraph:
                para_start = None
                prev_content = None
            else:
                if not was_in_paragraph:
                    para_start = len(out_lines) - 1
                prev_content = content
    return "\n".join(out_lines)


def extract_headings(text: str) -> list[Heading]:
    headings: list[Heading] = []
    for line in strip_non_heading_blocks(text).splitlines():
        if not (match := ATX_HEADING.match(line)):
            continue
        level = len(match.group(1))
        raw = (match.group(2) or "").rstrip(" \t")
        if raw.endswith("#"):
            stripped = raw.rstrip("#")
            if not stripped or stripped[-1] in " \t":
                raw = stripped.rstrip(" \t")
        title = " ".join(raw.strip("*_").strip().split())
        headings.append((2, "<Feature Title>") if level == 2 and title else (level, title))
    return headings


def load_template(root: Path, rel: Path) -> tuple[list[Heading], str | None]:
    path = root / rel
    if not path.is_file():
        return [], f"{rel.as_posix()}: template file is missing"
    try:
        headings = extract_headings(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError) as error:
        return [], f"{rel.as_posix()}: cannot read template: {error}"
    return (headings, None) if headings else ([], f"{rel.as_posix()}: template contains no headings")


def resolve_base_ref(root: Path, base_ref: str | None) -> tuple[str | None, str | None]:
    if base_ref is None:
        base_ref = os.environ.get(BASE_REF_ENV) or None
    if base_ref is not None:
        if not base_ref:
            return None, "base ref must not be empty"
        if any(ord(c) < 32 for c in base_ref):
            return None, "base ref must not contain control characters"
        if base_ref.startswith("-"):
            return None, "base ref must not start with '-'"
        oid = _git_oid(root, "merge-base", "HEAD", base_ref) or _git_oid(root, "rev-parse", "--verify", f"{base_ref}^{{commit}}")
        return (oid, None) if oid else (None, f"cannot resolve base ref {base_ref!r}")
    # Prefer the newest remote merge-base so a stale remote doesn't flag merged STPs as new (incomparable bases keep priority order); fall back to local main only if no remote ref exists.
    candidates: list[str] = []
    for candidate in DEFAULT_BASE_REFS[:-1]:
        if (oid := _git_oid(root, "merge-base", "HEAD", candidate)) and oid not in candidates:
            candidates.append(oid)
    if candidates:
        best = candidates[0]
        for oid in candidates[1:]:
            anc = _run_git(root, "merge-base", "--is-ancestor", best, oid)
            if anc and anc.returncode == 0:
                best = oid
        return best, None
    if oid := _git_oid(root, "merge-base", "HEAD", DEFAULT_BASE_REFS[-1]):
        return oid, None
    # Refuse silent HEAD fallback when commits exist (avoids diffing committed STPs against themselves); unborn repos treat all STPs as new.
    head = _run_git(root, "rev-parse", "--verify", "HEAD^{commit}")
    if head and head.returncode == 0:
        return None, f"cannot resolve a default base ref (tried {', '.join(DEFAULT_BASE_REFS)}); pass --base-ref <ref> or set {BASE_REF_ENV}"
    return None, None


def read_base_file(root: Path, base_oid: str, rel_posix: str) -> str | None:
    proc = _run_git(root, "cat-file", "blob", f"{base_oid}:{rel_posix}")
    return proc.stdout if proc and proc.returncode == 0 else None


def validate_stp(rel_posix: str, text: str, template_headings: list[Heading], base_text: str | None) -> list[str]:
    if is_moved_stub(text):
        return []
    if base_text is not None and _has_move_marker(base_text):
        base_text = None
    curr = extract_headings(text)
    curr_counts, tmpl_counts = Counter(curr), Counter(template_headings)
    errors: list[str] = []
    if base_text is None:
        errors.extend(f"{rel_posix}: missing template section '{_fmt(h)}'" for h in tmpl_counts - curr_counts)
        for h in curr_counts - tmpl_counts:
            kind = "unexpected non-template" if tmpl_counts[h] == 0 else "duplicate template"
            errors.append(f"{rel_posix}: {kind} section '{_fmt(h)}'")
        if not errors and curr != template_headings:
            got, expected = next((g, e) for g, e in zip(curr, template_headings) if g != e)
            errors.append(f"{rel_posix}: section '{_fmt(got)}' is out of order (expected '{_fmt(expected)}')")
        return errors
    base_counts = Counter(extract_headings(base_text))
    for h in curr_counts - base_counts:
        if curr_counts[h] > tmpl_counts[h]:
            kind = "added non-template" if tmpl_counts[h] == 0 else "added duplicate template"
            errors.append(f"{rel_posix}: {kind} section '{_fmt(h)}'")
    errors.extend(f"{rel_posix}: removed template section '{_fmt(h)}'" for h in base_counts - curr_counts if curr_counts[h] < tmpl_counts[h])
    return errors


def _is_child_stp(root: Path, rel: Path) -> bool:
    if rel.name == "stp.md":
        return False
    parent = root / rel.parent / "stp.md"
    if not parent.is_file():
        return False
    try:
        parent_text = parent.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as error:
        print(f"warning: cannot read {(rel.parent / 'stp.md').as_posix()} to check parent STP: {error}", file=sys.stderr)
        return False
    return not _has_move_marker(parent_text)


def _is_child_stp_at_base(root: Path, base_oid: str, rel: Path) -> bool:
    if rel.name == "stp.md":
        return False
    parent_text = read_base_file(root, base_oid, (rel.parent / "stp.md").as_posix())
    return parent_text is not None and not _has_move_marker(parent_text)


def _moved_baselines(root: Path, base_oid: str) -> dict[str, tuple[str, bool] | None]:
    """Map move targets to ``(base_text, old_is_child)``, or ``None`` if multiple sources target the same path."""
    moved: dict[str, tuple[str, bool] | None] = {}
    for old_rel in collect_targets(root, None):
        try:
            text = (root / old_rel).read_text(encoding="utf-8")
        except (OSError, UnicodeError) as error:
            print(f"warning: skipping {old_rel.as_posix()} while scanning move stubs: {error}", file=sys.stderr)
            continue
        target = _move_target(text)
        old_posix = old_rel.as_posix()
        if not target or target == old_posix:
            continue
        base_text = read_base_file(root, base_oid, old_posix)
        if base_text is None or _has_move_marker(base_text):
            continue
        if target in moved:
            moved[target] = None
        else:
            moved[target] = (base_text, _is_child_stp_at_base(root, base_oid, old_rel))
    return moved


def collect_targets(root: Path, paths: list[Path] | None) -> list[Path]:
    root = root.resolve()
    if paths:
        raw_paths = paths
    elif (
        (toplevel := _run_git(root, "rev-parse", "--show-toplevel")) is not None
        and toplevel.returncode == 0
        and (top_dir := toplevel.stdout.strip())
        and Path(top_dir).resolve() == root
    ):
        tracked = _run_git(root, "ls-files", "-z", "--", "stps")
        if tracked is None or tracked.returncode != 0:
            detail = (tracked.stderr.strip() or f"exit status {tracked.returncode}") if tracked is not None else "git failed to execute"
            raise RuntimeError(f"cannot list tracked STP files via git ls-files: {detail}")
        raw_paths = [Path(p) for p in tracked.stdout.split("\0") if p]
    else:
        raw_paths = list((root / "stps").rglob("*.md")) if (root / "stps").is_dir() else []
    targets: set[Path] = set()
    for raw in raw_paths:
        candidate = (raw if raw.is_absolute() else root / raw).resolve()
        if candidate.is_file() and candidate.is_relative_to(root):
            rel = candidate.relative_to(root)
            if len(rel.parts) >= 2 and rel.parts[0] == "stps" and rel.suffix == ".md" and rel.parts[:2] != ("stps", "stp-template"):
                targets.add(rel)
    return sorted(targets)


def validate(root: Path, base_ref: str | None = None, paths: list[Path] | None = None) -> list[str]:
    root = root.resolve()
    parent_headings, parent_err = load_template(root, PARENT_TEMPLATE)
    child_headings, child_err = load_template(root, CHILD_TEMPLATE)
    if errs := [err for err in (parent_err, child_err) if err]:
        return errs
    base_oid, ref_err = resolve_base_ref(root, base_ref)
    if ref_err:
        return [ref_err]
    try:
        targets = collect_targets(root, paths)
    except RuntimeError as error:
        return [str(error)]
    errors: list[str] = []
    moved_baselines: dict[str, tuple[str, bool] | None] | None = None
    for rel in targets:
        rel_posix = rel.as_posix()
        try:
            text = (root / rel).read_text(encoding="utf-8")
        except (OSError, UnicodeError) as error:
            errors.append(f"{rel_posix}: cannot read file: {error}")
            continue
        new_is_child = _is_child_stp(root, rel)
        template = child_headings if new_is_child else parent_headings
        base_text = read_base_file(root, base_oid, rel_posix) if base_oid else None
        if base_text is not None and _has_move_marker(base_text):
            base_text = None
        if base_oid and base_text is None and not is_moved_stub(text):
            if moved_baselines is None:
                try:
                    moved_baselines = _moved_baselines(root, base_oid)
                except RuntimeError as error:
                    return [*errors, str(error)]
            # Inherit the moved baseline only when parent/child kind is unchanged.
            if (moved := moved_baselines.get(rel_posix)) is not None and moved[1] == new_is_child:
                base_text = moved[0]
        errors.extend(validate_stp(rel_posix, text, template, base_text))
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--base-ref", default=None, help=f"git base ref to diff existing STPs against (or set {BASE_REF_ENV})")
    parser.add_argument("paths", nargs="*", type=Path, help="optional STP paths to validate")
    args = parser.parse_args(argv)
    if errors := validate(args.root, args.base_ref, args.paths or None):
        print("STP structure validation failed:\n" + "\n".join(f"- {error}" for error in errors))
        return 1
    print("STP structure validation passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
