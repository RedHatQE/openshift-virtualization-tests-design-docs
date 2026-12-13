#!/usr/bin/env python3
"""Validate STP section headings against the STP templates."""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

_TOOLS_DIR = str(Path(__file__).resolve().parent)
if _TOOLS_DIR not in sys.path:
    sys.path.insert(0, _TOOLS_DIR)

from check_stp_moves import MARKER, git_env, without_fenced_blocks, without_html_tags, without_inline_code  # noqa: E402

PARENT_TEMPLATE = Path("stps/stp-template/stp.md")
CHILD_TEMPLATE = Path("stps/stp-template/child-stp.md")
ATX_HEADING = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?[ \t]*(?:[ \t]+#+)?[ \t]*$")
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


def is_moved_stub(text: str) -> bool:
    return bool(MARKER.search(without_html_tags(without_inline_code(without_fenced_blocks(text)))))


def strip_html_comments(text: str) -> str:
    out: list[str] = []
    i, n = 0, len(text)
    comment = text.find("<!--", 0)
    lf = crlf = 0
    while comment != -1:
        tick = text.find("`", i, comment)
        if tick != -1:
            j = tick
            while j < n and text[j] == "`":
                j += 1
            delim = text[tick:j]
            if lf != -1 and lf < j:
                lf = text.find("\n\n", j)
            if crlf != -1 and crlf < j:
                crlf = text.find("\r\n\r\n", j)
            limit = n if lf == -1 else lf
            if crlf != -1 and crlf < limit:
                limit = crlf
            end = text.find(delim, j, limit)
            while end != -1 and ((end > 0 and text[end - 1] == "`") or (end + len(delim) < n and text[end + len(delim)] == "`")):
                end = text.find(delim, end + 1, limit)
            if end != -1 and end > comment and text.find("\n", j, comment) != -1:
                end = -1
            nxt = end + len(delim) if end != -1 else j
            out.append(text[i:nxt])
            i = nxt
            if i > comment:
                comment = text.find("<!--", i)
            continue
        out.append(text[i:comment])
        end = text.find("-->", comment + 4)
        if end == -1:
            out.append(text[comment:])
            return "".join(out)
        i = end + 3
        comment = text.find("<!--", i)
    out.append(text[i:])
    return "".join(out)


def extract_headings(text: str) -> list[Heading]:
    headings: list[Heading] = []
    for line in strip_html_comments(without_fenced_blocks(text)).splitlines():
        if not (match := ATX_HEADING.match(line)):
            continue
        level = len(match.group(1))
        if level == 2:
            headings.append((2, "<Feature Title>"))
        else:
            raw = (match.group(2) or "").strip()
            raw = "" if re.fullmatch(r"#+", raw) else raw
            headings.append((level, " ".join(raw.strip("*_").strip().split())))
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
    if base_ref is not None:
        if not base_ref:
            return None, "base ref must not be empty"
        if any(ord(c) < 32 for c in base_ref):
            return None, "base ref must not contain control characters"
        if base_ref.startswith("-"):
            return None, "base ref must not start with '-'"
        oid = _git_oid(root, "merge-base", "HEAD", base_ref) or _git_oid(root, "rev-parse", "--verify", f"{base_ref}^{{commit}}")
        return (oid, None) if oid else (None, f"cannot resolve base ref {base_ref!r}")
    for candidate in DEFAULT_BASE_REFS:
        if oid := _git_oid(root, "merge-base", "HEAD", candidate):
            return oid, None
    return _git_oid(root, "rev-parse", "--verify", "HEAD^{commit}"), None


def read_base_file(root: Path, base_oid: str, rel_posix: str) -> str | None:
    proc = _run_git(root, "cat-file", "blob", f"{base_oid}:{rel_posix}")
    return proc.stdout if proc and proc.returncode == 0 else None


def validate_stp(rel_posix: str, text: str, template_headings: list[Heading], base_text: str | None) -> list[str]:
    if is_moved_stub(text):
        return []
    if base_text is not None and is_moved_stub(base_text):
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


def collect_targets(root: Path, paths: list[Path] | None) -> list[Path]:
    root = root.resolve()
    raw_paths = paths if paths else ((root / "stps").rglob("*.md") if (root / "stps").is_dir() else ())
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
    errors: list[str] = []
    for rel in collect_targets(root, paths):
        rel_posix = rel.as_posix()
        try:
            text = (root / rel).read_text(encoding="utf-8")
        except (OSError, UnicodeError) as error:
            errors.append(f"{rel_posix}: cannot read file: {error}")
            continue
        template = child_headings if (root / rel.parent / "stp.md").is_file() and rel.name != "stp.md" else parent_headings
        errors.extend(validate_stp(rel_posix, text, template, read_base_file(root, base_oid, rel_posix) if base_oid else None))
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--base-ref", default=None, help="git base ref to diff existing STPs against")
    parser.add_argument("paths", nargs="*", type=Path, help="optional STP paths to validate")
    args = parser.parse_args(argv)
    if errors := validate(args.root, args.base_ref, args.paths or None):
        print("STP structure validation failed:\n" + "\n".join(f"- {error}" for error in errors))
        return 1
    print("STP structure validation passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
