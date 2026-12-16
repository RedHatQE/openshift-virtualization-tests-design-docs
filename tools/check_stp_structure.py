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
ATX_HEADING = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?[ \t]*(?:[ \t]+#+)?[ \t]*$")
BLOCK_COMMENT_OPEN = re.compile(r"^ {0,3}<!--")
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


def is_moved_stub(text: str) -> bool:
    return bool(MARKER.search(without_html_tags(without_inline_code(without_fenced_blocks(text)))))


def strip_non_heading_blocks(text: str) -> str:
    out_lines: list[str] = []
    fence: tuple[str, int] | None = None
    in_comment = False
    for line in text.splitlines():
        # CommonMark fences: closing uses same char with length >= opening; backtick info strings cannot contain '`'.
        if fence is not None:
            if (close := FENCE_CLOSE.match(line)) and close.group(1)[0] == fence[0] and len(close.group(1)) >= fence[1]:
                fence = None
            continue
        if in_comment:
            if "-->" in line:
                in_comment = False
            continue
        if opening := FENCE_OPEN.match(line):
            marker = opening.group(1)
            if marker[0] != "`" or "`" not in opening.group(2):
                fence = (marker[0], len(marker))
                continue
        if BLOCK_COMMENT_OPEN.match(line):
            if "-->" not in line:
                in_comment = True
            continue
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
            pieces.append(line[i:comment])
            end = line.find("-->", comment + 4)
            if end == -1:
                in_comment = True
                break
            i = end + 3
            comment = line.find("<!--", i)
        if not in_comment:
            pieces.append(line[i:])
        out_lines.append("".join(pieces))
    return "\n".join(out_lines)


def extract_headings(text: str) -> list[Heading]:
    headings: list[Heading] = []
    for line in strip_non_heading_blocks(text).splitlines():
        if not (match := ATX_HEADING.match(line)):
            continue
        level = len(match.group(1))
        raw = (match.group(2) or "").strip()
        raw = "" if re.fullmatch(r"#+", raw) else raw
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
    if paths:
        raw_paths = paths
    elif (
        (toplevel := _run_git(root, "rev-parse", "--show-toplevel")) is not None
        and toplevel.returncode == 0
        and (top_dir := toplevel.stdout.strip())
        and Path(top_dir).resolve() == root
    ):
        tracked = _run_git(root, "ls-files", "-z", "--", "stps")
        raw_paths = [Path(p) for p in tracked.stdout.split("\0") if p] if tracked and tracked.returncode == 0 else []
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
