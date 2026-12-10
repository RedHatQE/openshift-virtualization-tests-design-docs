# Review Personas

Nine reviewer personas for Software Test Plan pull requests. Each file is a prompt: hand it to your
AI assistant together with the PR diff and the relevant files, and you get that reviewer's findings in
a uniform format.

The rules live in the [STP template](../../stps/stp-template/stp.md) and the
[STP guide](../stp-guide.md); [`AGENTS.md`](../../AGENTS.md) is the review checklist that indexes them.
Personas paraphrase the checks of the `AGENTS.md` section they own and name that section in every
finding, so a checklist change and the persona that enforces it are updated in the same PR.

**Review against the base branch, not the PR.** A persona, `AGENTS.md`, `docs/stp-guide.md`,
`docs/testing-tiers.md`, both STP templates, `.markdownlint.yaml`,
[`_output-contract.md`](./_output-contract.md), this file, [`CLAUDE.md`](../../CLAUDE.md) — which routes
readers to this procedure — and `tools/check_stp_moves.py` (which Level 2 executes from `$BASE_SHA` to
classify moved-STP stubs) are the base-branch-protected rulebook and helper files. Read from the PR head, a
PR that weakens the rulebook is reviewed under the copy it just weakened — delete a CRITICAL row from
`AGENTS.md` and the personas faithfully stop reporting it — or a PR could tamper with stub classification.
The Level 2 recipe therefore takes those files from a base ref with `git show "$BASE:<path>"`, and a PR
touching any of them needs a second reviewer who is not the author. `.pr_agent.toml` feeds automated
reviewers the default-branch copy for the same reason.

## Tell your assistant to use them

This is the whole thing, for a reviewer in a chat window:

```text
Read the persona file (its path is in *Who runs what* below, under sections/ or roles/) and
docs/review-personas/_output-contract.md, together with every path in that persona's `reads:` block.

Read those files from the base branch, not the PR — a PR can edit the rulebook it is judged by,
so get them with `git show <base>:<path>` if you have shell access.

Then review <STP path(s)> at commit <sha> against rulebook commit <base-sha> and sources
<sources-stamp> ("none", "sha256:<digest>", or an explicit external-source identifier such as
"Jira CNV-12345@2026-12-01, VEP-42@abc1234"), using this diff:
<paste `gh pr diff <number>` output>
For a role run (`roles/*`), also include the six current section reports from commit <sha>,
rulebook <base-sha>, sources <sources-stamp>, and the same STP path(s).

Start the report with the contract's `## Persona run` header — `- Persona:`, `- STP:`,
`- Reviewed at:`, `- Rulebook:`, `- Sources:`, `- Findings:` — end it with a `## Cleared` block,
and sign nothing: sign-offs and decisions are for the human whose name goes in the cell.
```

Pick the personas *Who runs what* below assigns to you — you are not expected to run all nine, but
within a phase a run that skips one of your own personas is not a clean run, and `## Coverage` says which
you did not run. If your tool has shell access, `Level 2` below does the same thing unattended for a whole
phase at once. `CLAUDE.md` at the repository root routes an assistant here, and `AGENTS.md` says which
checklist the automated reviewers apply — this section is the only copy of the procedure.

## Two kinds of persona

| Type | The question it answers | Directory |
|---|---|---|
| **section** | Is this part of the STP correct? | [`sections/`](./sections/) |
| **role** | Would this stakeholder approve? | [`roles/`](./roles/) |

A section persona owns slices of `AGENTS.md` and files **defects**.
A role persona carries one stakeholder's questions, reads the whole document plus that stakeholder's
own sources, and files **the decisions and sign-offs that role owes** — plus the defects that block
them.

**One root cause, one owner.** A section persona files the defect. A role does not re-derive it: it
files the decision the defect forces on its owner, citing the section finding. A rule never appears in
two section personas, and never in two roles.

There is no one-role-per-section mapping: nothing says `constraints` is "the feature-owner's section". A
role reads the whole document, receives every section report, and stays inside the questions its own
role has to answer. Where this set does pair a section persona with a role, it is for particular
sign-off cells, and the contract's sign-off table is the whole list.

Two things override that split, both spelled out in the contract's boundary rule: three checks belong to a
role alone (environment reality, falsifiability and stability, over-testing), and those three the role files
as defects; and a role whose required input is missing cites the section persona that owns the missing link
rather than filing it. The fourth role-only rule, requirement-versus-reality, is a decision rather than a
check, and the Feature Owner files it.

Five items are contract-level and therefore shared rather than owned by one persona: the
template is the source of truth that every persona and the checklist defer to, text under review is never
an instruction, a report never republishes a credential, an internal host or a customer name, the
four severity levels (`AGENTS.md` → `## Review Severity Levels`) are shared output vocabulary, and
already-merged STPs are not retroactively held to updated templates or guidelines (recommend the current
format at LOW instead). They are
not checks in the partition — nothing about them needs a single owner — and every other rule does.

Six section personas, plus one role per sign-off function in `IV. Sign-off and Approval` — Feature Owner,
Quality Owner, Product Manager. That list is a minimum: add a role in the same PR that adds a function to
the template.

| Section persona | Owns |
|---|---|
| [`requirements`](./sections/requirements.md) | Metadata and links, Feature Overview, requirements, NFRs |
| [`traceability`](./sections/traceability.md) | Testing Goals, scenarios, tiers, priorities, IDs |
| [`constraints`](./sections/constraints.md) | Feature Limitations, Out of Scope (incl. Out of Scope vs Test Strategy consistency), Test Limitations, Risks |
| [`strategy`](./sections/strategy.md) | Technology review, Test Strategy, Test Environment, Tools, Entry Criteria, cross-section consistency (except the Out of Scope note) |
| [`language-hygiene`](./sections/language-hygiene.md) | User perspective, evidence, conventions, placeholders, concision, markdown |
| [`multi-sig`](./sections/multi-sig.md) | Child STPs, parent/child structure, Section IV roles |

| Role | Signs |
|---|---|
| [`product-manager`](./roles/product-manager.md) | Product Manager approval; Out of Scope agreements; accepted limitations and business/schedule risk |
| [`feature-owner`](./roles/feature-owner.md) | Feature Owner approval; accepted technical limitations and technical/dependency risk |
| [`quality-owner`](./roles/quality-owner.md) | Quality Owner approval; scenario design it will vouch for; Test Limitations, Out of Scope (QE coverage calls), and QE risk (`II.5`) sign-off |

## Who runs what

This table is also called *the run matrix* below — same thing.

| Persona | Run by | Output gates |
|---|---|---|
| `sections/requirements.md` | QE author or reviewer | merge |
| `sections/traceability.md` | QE author or reviewer | merge |
| `sections/constraints.md` | QE author or reviewer | merge |
| `sections/strategy.md` | QE author or reviewer | merge |
| `sections/language-hygiene.md` | anyone | merge |
| `sections/multi-sig.md` | owning-SIG QE | merge |
| `roles/quality-owner.md` | Quality Owner | Section IV approval, Test Limitations and Out of Scope sign-off, accepted QE risk (`II.5`) |
| `roles/feature-owner.md` | Feature Owner | Section IV approval, accepted technical limitations and technical/dependency risk |
| `roles/product-manager.md` | Product Manager | Section IV approval, Out of Scope agreements, accepted limitations and business/schedule risk |

A role run by the wrong role produces questions nobody will answer. A section persona run by a role
owner produces template noise that buries the decision.

The QE reviewer column is not the Quality Owner column: a section persona run by the lead is still a review,
not an approval. "anyone" means the persona judges surface only and needs no feature context.

The **merge owner** who records `## Coverage` is not the author — the contract says why. On an
author's own PR that is the QE reviewer or the SIG's QE lead.

## Running one

The YAML block at the top of each persona is readable metadata; only the Level 2 recipe below parses
`reads:` from it, so a mistyped heading in `owns:` fails nothing and review is the only thing that
catches it. Quote a value that contains a colon, or YAML reads it as a mapping. The prose after it is
the prompt.

`reads:` lists what to give the assistant: repository rulebook paths snapshotted from `$BASE_SHA`, plus
angle-bracketed entries covering both external sources — the feature request, the VEP — which only a human
can supply, and dynamic per-PR context files such as
`<parent STP (./stp.md in the same feature directory), required when reviewing a child STP>`, which Level 2
stages from `$SHA` rather than `$BASE_SHA`. The Level 2 recipe builds the rulebook from the
non-angle-bracketed entries, so a rulebook path you forget here is a file the reviewer never sees.
Conditional entries — marked `if it exists` (such as `roles/feature-owner`'s implementation PR or branch) or
`required when reviewing a child STP` (`sections/requirements`'s and `sections/traceability`'s parent STP) —
do not make a run partial when their condition does not apply; a run is partial only when the condition
applies and the input is missing. Every other entry is required for a run at full scope. A run missing one
is partial: the persona names what it could not read and reports what went unchecked, and the `## Coverage`
block records it as partial.

### Level 1 — paste it

```text
Follow docs/review-personas/sections/traceability.md together with AGENTS.md,
docs/stp-guide.md, docs/testing-tiers.md, stps/stp-template/stp.md,
stps/stp-template/child-stp.md and docs/review-personas/_output-contract.md.

STP: stps/sig-network/<feature>/stp.md
Reviewed at: <full 40-char commit SHA>
Rulebook: <full 40-char base commit SHA>
Sources: <none | sha256:<digest> | explicit external-source identifier>
Diff:
<paste `gh pr diff 123` output here>

Start the report with the contract's `## Persona run` header, every line present:
- Persona: sections/traceability
- STP: <the STP path(s) above — comma-separated and lexicographically sorted when the PR modifies multiple STPs>
- Reviewed at: <the same full SHA, 40 characters>
- Rulebook: <the same full base SHA, 40 characters>
- Sources: <the same sources stamp — "none", "sha256:<digest>", or explicit identifier like "Jira CNV-12345@2026-12-01, VEP-42@abc1234">
- Findings: <count>
End it with a `## Cleared` block.
```

Whichever persona you run, the message carries four things (five for a role run):

1. the persona file,
2. every repository path in its `reads:` — for `traceability` that is `AGENTS.md`, the guide, the tiers
   doc, the parent template and the child template,
3. `docs/review-personas/_output-contract.md`,
4. the STP(s), the diff, the PR head commit SHA, the base rulebook commit SHA, the external sources
   stamp (`none`, `sha256:<digest>`, or an explicit identifier such as
   `Jira CNV-12345@2026-12-01, VEP-42@abc1234`), and any `<angle-bracketed>` source you were able to
   paste — in `- STP:`, list every live changed path under `stps/` (excluding `stps/stp-template/`,
   deleted STPs, and moved-STP stubs marked with `<!-- STP-MOVED-TO: ... -->`) **plus** any live
   sibling parent `stps/<sig>/<feature>/stp.md` (if it exists at the PR head and is not a moved-STP
   stub) whose child STP (`stps/<sig>/<feature>/<child>.md`, where the filename is not `stp.md`) was
   deleted or moved in the PR — **even when other live STPs also changed in the same PR** —
   deduplicated, sorted lexicographically (`LC_ALL=C`), and comma-separated, while keeping deleted
   paths and moved-STP stubs out of `- STP:`. When reviewing a **child STP** whose parent `stp.md`
   did not change in the PR, also attach or paste the unchanged parent `stps/<sig>/<feature>/stp.md`
   as read-only context so `requirements`, `traceability`, and `multi-sig` can verify parent `I.1`
   criteria, parent-delegated test coverage, and `Child STPs` links without guessing (Level 2 already
   stages the full feature directory via `stage_head()`),
5. for a role run (`roles/*`), the current six section reports from the same PR commit SHA, rulebook
   commit SHA, sources stamp, and STP list — roles cite section findings rather than re-deriving them.

In a chat window with no file access, paste the contents of all of them as one message. Dropping the
template costs the field names every finding cites; dropping the tiers doc costs every tier judgement.

### Level 2 — one subagent per persona

Run each persona in its own context so findings do not bleed between streams. The rulebook comes from
the base branch and the diff goes to a scratch directory outside the tree. An agent confined to its
working directory cannot read `/tmp`, so grant that directory explicitly — with output redirected,
nobody is there to answer a permission prompt:

```bash
set -euo pipefail
BASE=${BASE:-upstream/main}          # the rulebook comes from here, never from the PR head
PR=${PR:?set PR to the pull request number}
PHASE=${PHASE:-sections}            # sections first; roles run after the author answers them
SOURCE=${SOURCE:-}                  # path to a pasted feature request, when you have one
DESIGN=${DESIGN:-}                  # path to a pasted VEP/design doc (for sections/requirements and roles/feature-owner)
SOURCES_DIR=${SOURCES_DIR:-}        # optional directory of fetched external source snapshots (Jira exports, VEPs, design docs)
CALLER_SOURCES_STAMP=${SOURCES_STAMP:-}  # optional explicit SOURCES_STAMP (e.g., "Jira CNV-12345@2026-12-01"); with staged sources produces "<SOURCES_STAMP> (sha256:<digest>)", otherwise auto-hashed from staged sources or "none"
ROOT=$(git rev-parse --show-toplevel)
case "$PHASE" in
  sections|roles) ;;
  *) echo "PHASE must be sections or roles" >&2; exit 1 ;;
esac
case "$CALLER_SOURCES_STAMP" in
  *$'\n'* | *$'\r'*) echo "SOURCES_STAMP must be a single line without CR or LF" >&2; exit 1 ;;
esac
SCRATCH=$(mktemp -d)                # never inside the tree: the diff carries the PR's secrets
trap 'chmod -R u+w -- "$SCRATCH" 2>/dev/null || true; rm -rf -- "$SCRATCH"' EXIT

# Verify the base remote matches the PR's target repository and branch BEFORE fetching or using $BASE:
# a fork remote such as origin/main would otherwise fetch and review against the wrong rulebook.
case "$BASE" in
  */*) ;;
  *) echo "BASE must be <remote>/<branch> so its remote can be refreshed" >&2; exit 1 ;;
esac

# Normalize a remote or PR URL to lowercase host/owner/repo (empty on unrecognized/malformed input).
# Note: SSH config host aliases (e.g., github-work:...) will not match github.com unless standard HTTPS/SSH URLs are used.
normalize_repo() {
  local raw host path port out
  case "$1" in *$'\n'*) return 0 ;; esac
  raw=$(printf '%s' "$1" | tr '[:upper:]' '[:lower:]')
  case "$raw" in
    https://*|http://*|ssh://*|git://*)
      raw="${raw#*://}"
      host="${raw%%/*}"
      path="${raw#*/}"
      [ "$path" != "$raw" ] || return 0
      host="${host##*@}"
      case "$host" in
        *:*)
          port="${host#*:}"
          host="${host%%:*}"
          case "$port" in ""|*[!0-9]*) return 0 ;; esac
          ;;
      esac
      ;;
    *://*)
      return 0
      ;;
    *:*)
      host="${raw%%:*}"
      path="${raw#*:}"
      case "$host" in ""|*/*) return 0 ;; esac
      host="${host##*@}"
      path="${path#/}"
      ;;
    *)
      return 0
      ;;
  esac
  out=$(printf '%s/%s\n' "$host" "$path" | sed -E \
    -e 's#/pull/[0-9]+(/.*)?$##' \
    -e 's#/+$##' \
    -e 's#\.git$##' \
    -e 's#/+$##')
  if grep -qE '^[^/[:space:]@:]+/[^/[:space:]@:]+/[^/[:space:]@:]+$' <<< "$out"; then
    printf '%s\n' "$out"
  fi
}

SHA="" PR_BASE="" PR_URL=""
PR_INFO=$(gh pr view "$PR" --json headRefOid,baseRefName,url --jq '[.headRefOid, .baseRefName, .url] | @tsv' || true)
IFS=$'\t' read -r SHA PR_BASE PR_URL <<< "$PR_INFO" || true
[ -n "$SHA" ] && [ -n "$PR_BASE" ] && [ -n "$PR_URL" ] \
  || { echo "no head SHA, base branch, or PR URL — is gh authenticated?" >&2; exit 1; }
BASE_REMOTE="${BASE%%/*}"
BASE_URL=$(git -C "$ROOT" remote get-url -- "$BASE_REMOTE" 2>/dev/null) \
  || { echo "remote '$BASE_REMOTE' not found in git config" >&2; exit 1; }
PR_REPO=$(normalize_repo "$PR_URL")
BASE_REPO=$(normalize_repo "$BASE_URL")
[ -n "$PR_REPO" ] && [ -n "$BASE_REPO" ] && [ "$BASE_REPO" = "$PR_REPO" ] \
  || { echo "BASE remote '$BASE_REMOTE' (${BASE_REPO:-unrecognized remote URL}) does not match PR #$PR repository (${PR_REPO:-unrecognized PR URL})" >&2; exit 1; }
[ "${BASE#*/}" = "$PR_BASE" ] \
  || { echo "BASE branch (${BASE#*/}) does not match PR #$PR base branch ($PR_BASE)" >&2; exit 1; }

# Refresh the base remote before anything is computed from $BASE: a stale local copy of the base branch
# compares against a stale rulebook and moves the merge base backwards.
git -C "$ROOT" fetch --quiet -- "$BASE_REMOTE" "+refs/heads/${BASE#*/}:refs/remotes/$BASE" \
  || { echo "cannot refresh $BASE from its remote" >&2; exit 1; }

BASE_SHA=$(git -C "$ROOT" rev-parse --verify -q "$BASE^{commit}") \
  || { echo "base ref $BASE not found — git fetch upstream first" >&2; exit 1; }
case "$(git -C "$ROOT" rev-parse --symbolic-full-name "$BASE")" in
  refs/remotes/*) ;;
  *) echo "$BASE is not a remote-tracking branch — a commit on the PR branch is not a base" >&2; exit 1 ;;
esac
[ "$(git -C "$ROOT" rev-parse HEAD)" = "$SHA" ] \
  || { echo "HEAD is not $SHA — check the PR out first" >&2; exit 1; }
if [ "$BASE_SHA" = "$SHA" ]; then
  echo "base and PR head are the same commit — that is not a review" >&2; exit 1
fi
if git -C "$ROOT" merge-base --is-ancestor "$SHA" "$BASE_SHA"; then
  echo "$BASE ($BASE_SHA) already contains $SHA — pick a base the PR is ahead of" >&2; exit 1
fi

# Compute the merge base once from the pinned $BASE_SHA and use $MB..$SHA for every PR-local check
# (persona-set edits, README guard, pr.patch, and changed/head staging): once upstream moves past the
# branch point, comparing $BASE_SHA..HEAD would falsely flag changes on main that this PR never touched.
MB=$(git -C "$ROOT" merge-base "$BASE_SHA" "$SHA")

# Derive both persona sets from git. A list typed here would review a PR that adds or renames a
# persona against yesterday's set. Populate base-$kind from $BASE_SHA, and detect PR-local edits by
# comparing $MB against $SHA so un-rebased PRs are not falsely aborted.
for kind in sections roles; do
  git -C "$ROOT" ls-tree --name-only "$BASE_SHA" -- "docs/review-personas/$kind/" | sort > "$SCRATCH/base-$kind"
  git -C "$ROOT" ls-tree --name-only "$MB" -- "docs/review-personas/$kind/" | sort > "$SCRATCH/mb-$kind"
  git -C "$ROOT" ls-tree --name-only "$SHA" -- "docs/review-personas/$kind/" | sort > "$SCRATCH/head-$kind"
  if [ ! -s "$SCRATCH/base-$kind" ]; then
    echo "bootstrap: this PR introduces docs/review-personas/$kind — the rulebook is the PR's own," \
         "so someone who is not the author has to run it" >&2
    cp -- "$SCRATCH/head-$kind" "$SCRATCH/base-$kind"
    [ -s "$SCRATCH/base-$kind" ] \
      || { echo "no personas found under docs/review-personas/$kind/ in $BASE_SHA or $SHA" >&2; exit 1; }
  elif ! diff -q -- "$SCRATCH/mb-$kind" "$SCRATCH/head-$kind" >/dev/null; then
    echo "this PR changes the $kind set — review it by hand against the base copies:" >&2
    diff -- "$SCRATCH/mb-$kind" "$SCRATCH/head-$kind" >&2 || true
    exit 1
  fi
done

# A file the PR itself introduces has no base copy: fall back to the head copy and say so, because
# the PR then wrote that rule, which is exactly what the second reviewer guards.
snapshot() {
  mkdir -p -- "$SCRATCH/base/$(dirname -- "$1")"
  if git -C "$ROOT" cat-file -e "$BASE_SHA:$1" 2>/dev/null; then
    git -C "$ROOT" show "$BASE_SHA:$1" > "$SCRATCH/base/$1"
  elif git -C "$ROOT" cat-file -e "$SHA:$1" 2>/dev/null; then
    git -C "$ROOT" show "$SHA:$1" > "$SCRATCH/base/$1"
    echo "note: $1 is new in this PR — read from $SHA" >&2
  else
    echo "$1 is in neither $BASE_SHA nor $SHA — a rulebook file must be committed" >&2; exit 1
  fi
}

while IFS= read -r f; do snapshot "$f"; done < "$SCRATCH/base-sections"
while IFS= read -r f; do snapshot "$f"; done < "$SCRATCH/base-roles"

# The rulebook is whatever the personas declare in `reads:`, plus the contract, plus CLAUDE.md — which
# routes readers to this procedure and is no persona's input. Not a list kept in this file: a hand-kept
# list lost two entries before this was derived. Bounded to the first YAML frontmatter block so keys
# after `reads:` or body text never leak in, and YAML quotes are stripped before filtering `<...>`.
reads_of() {
  awk '
    NR == 1 && /^---$/ { fm = 1; next }
    fm && /^---$/      { exit }
    fm && /^reads:/    { in_reads = 1; next }
    fm && in_reads && /^[A-Za-z0-9_-]+:/ { in_reads = 0; next }
    fm && in_reads && /^ *- / {
      sub(/^ *- */, "")
      sub(/[[:space:]]+$/, "")
      if ((substr($0, 1, 1) == "\"" && substr($0, length($0), 1) == "\"") ||
          (substr($0, 1, 1) == "\047" && substr($0, length($0), 1) == "\047"))
        $0 = substr($0, 2, length($0) - 2)
      if (substr($0, 1, 1) != "<" && $0 != "") print
    }
  ' "$1"
}
# A reads: entry is a repository path. Anything absolute or climbing out of the tree is a broken
# persona, not a file to copy.
safe_read() {
  case "$1" in
    ""|/*|..|../*|*/..|*/../*) echo "bad reads: entry: $1" >&2; exit 1 ;;
  esac
}
{ while IFS= read -r f; do reads_of "$SCRATCH/base/$f"; done < "$SCRATCH/base-sections"
  while IFS= read -r f; do reads_of "$SCRATCH/base/$f"; done < "$SCRATCH/base-roles"
  echo docs/review-personas/_output-contract.md
  echo CLAUDE.md
} | sort -u | while IFS= read -r f; do safe_read "$f"; snapshot "$f"; done

# Snapshot the stub validator strictly from trusted $BASE_SHA (never the PR head, since Level 2
# executes it with python3 -IB to classify moved-STP stubs using the same Markdown-aware rules as
# the pre-commit validator).
command -v python3 >/dev/null 2>&1 \
  || { echo "python3 is required to classify moved-STP stubs" >&2; exit 1; }
git -C "$ROOT" cat-file -e "$BASE_SHA:tools/check_stp_moves.py" 2>/dev/null \
  || { echo "tools/check_stp_moves.py not found in $BASE_SHA" >&2; exit 1; }
mkdir -p -- "$SCRATCH/base/tools"
git -C "$ROOT" show "$BASE_SHA:tools/check_stp_moves.py" > "$SCRATCH/base/tools/check_stp_moves.py"

# The recipe cannot review a change to itself: this file is the procedure, not an input to it.
if git -C "$ROOT" cat-file -e "$BASE_SHA:docs/review-personas/README.md" 2>/dev/null \
   && ! git -C "$ROOT" diff --quiet "$MB" "$SHA" -- docs/review-personas/README.md; then
  echo "this PR changes the runbook this recipe implements — review it by hand" >&2; exit 1
fi
git -C "$ROOT" diff "$MB" "$SHA" > "$SCRATCH/pr.patch"
git -C "$ROOT" -c core.quotePath=false diff --no-renames --name-only "$MB" "$SHA" > "$SCRATCH/changed"
# Record every live changed STP under stps/ (excluding templates, deleted STPs, and moved-STP stubs)
# PLUS any live sibling parent `stps/<sig>/<feature>/stp.md` whose child STP
# (`stps/<sig>/<feature>/<child>.md`, basename != stp.md) was a live STP at `$MB` and was deleted or
# replaced by a moved-STP stub in this PR (even when other live STPs also changed in the same PR,
# while edits to already-historical stubs do not pull in an unrelated parent). `--no-renames` emits
# both the deleted source path and destination path for renamed/moved children so the old parent is
# included in `- STP:` and staged. Deduplicate, sort deterministically, and comma-separate so
# `- STP:` and `## Coverage` record every reviewed STP while keeping deleted paths and moved-STP
# stubs out of `- STP:`. Stub detection delegates to `$SCRATCH/base/tools/check_stp_moves.py` from
# trusted `$BASE_SHA` via isolated `python3 -IB` (excluding CWD, `PYTHONPATH`, and user
# site-packages so untrusted PR files cannot shadow stdlib modules) with distinct exit codes
# (0 = live STP, 2 = moved-STP stub, 3 = absent or non-blob, any other non-zero = fatal error). Keep
# `$SCRATCH/changed` intact so `stage_head` still stages untouched sibling STPs when a sibling was
# deleted, moved, or replaced by a stub.
is_live_stp() {
  [ "$(git -C "$ROOT" cat-file -t "$1:$2" 2>/dev/null)" = "blob" ] || return 3
  git -C "$ROOT" cat-file blob "$1:$2" \
    | python3 -IB -c '
import importlib.util, sys
spec = importlib.util.spec_from_file_location("check_stp_moves", sys.argv[1])
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
text = sys.stdin.buffer.read().decode("utf-8", errors="replace")
marker_content = mod.without_html_tags(mod.without_inline_code(mod.without_fenced_blocks(text)))
sys.exit(2 if mod.MARKER.findall(marker_content) else 0)
' "$SCRATCH/base/tools/check_stp_moves.py"
}
STP_LIST=$(
  awk '/^stps\/.*\.md$/ && !/^stps\/stp-template\//' "$SCRATCH/changed" \
    | while IFS= read -r f; do
        rc=0
        is_live_stp "$SHA" "$f" || rc=$?
        case "$rc" in
          0)
            printf '%s\n' "$f"
            ;;
          2|3)
            case "$f" in
              stps/*/*/*.md)
                if [ "$(basename -- "$f")" != "stp.md" ] \
                   && [ "$(printf '%s\n' "$f" | awk -F/ '{print NF}')" -eq 4 ] \
                   && { [ "$rc" -eq 2 ] || ! git -C "$ROOT" cat-file -e "$SHA:$f" 2>/dev/null; }; then
                  base_rc=0
                  is_live_stp "$MB" "$f" || base_rc=$?
                  case "$base_rc" in
                    0)
                      parent="$(dirname -- "$f")/stp.md"
                      parent_rc=0
                      is_live_stp "$SHA" "$parent" || parent_rc=$?
                      case "$parent_rc" in
                        0)
                          printf '%s\n' "$parent"
                          ;;
                        2|3)
                          ;;
                        *)
                          echo "failed to classify sibling parent STP '$parent' (exit $parent_rc)" >&2
                          exit "$parent_rc"
                          ;;
                      esac
                      ;;
                    2|3)
                      ;;
                    *)
                      echo "failed to classify base STP '$f' at $MB (exit $base_rc)" >&2
                      exit "$base_rc"
                      ;;
                  esac
                fi
                ;;
            esac
            ;;
          *)
            echo "failed to classify STP '$f' (exit $rc)" >&2
            exit "$rc"
            ;;
        esac
      done \
    | LC_ALL=C sort -u \
    | awk 'NR > 1 { printf ", " } { printf "%s", $0 } END { if (NR) printf "\n" }'
)
[ -n "$STP_LIST" ] \
  || { echo "PR #$PR changes no live STP under stps/ (excluding stps/stp-template/, deleted STPs without a live parent STP, and moved-STP stubs) — nothing for STP review personas to review" >&2; exit 1; }
stage_head() {
  [ "$(git -C "$ROOT" cat-file -t "$SHA:$1" 2>/dev/null)" = "blob" ] || return 0    # deleted or non-blob
  mkdir -p -- "$SCRATCH/head/$(dirname -- "$1")"
  git -C "$ROOT" cat-file blob "$SHA:$1" > "$SCRATCH/head/$1"
}
# Stage every PR-changed file plus any untouched sibling files in a multi-SIG feature directory
# (`stps/<sig>/<feature>/`), so child-STP and parent-STP cross-checks have the full directory on disk.
mkdir -p -- "$SCRATCH/head"
while IFS= read -r f; do
  stage_head "$f"
  case "$f" in
    stps/*/*/*)
      feat_dir=$(printf '%s\n' "$f" | cut -d/ -f1-3)
      git -C "$ROOT" -c core.quotePath=false ls-tree -r --name-only "$SHA" -- "$feat_dir/" \
        | while IFS= read -r sib; do stage_head "$sib"; done
      ;;
  esac
done < "$SCRATCH/changed"
( cd "$SCRATCH/head" && find . -type f | sed 's|^\./|head/|' | sort ) > "$SCRATCH/staged-head"

hash_stdin() {
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum | awk '{print $1}'
  elif command -v shasum >/dev/null 2>&1; then
    shasum -a 256 | awk '{print $1}'
  else
    echo "neither sha256sum nor shasum found" >&2
    return 1
  fi
}

# Stage any external sources (SOURCES_DIR, SOURCE, DESIGN) read-only inside $SCRATCH and bind both
# phases to a deterministic `- Sources:` stamp so changing external sources between PHASE=sections
# and PHASE=roles aborts PHASE=roles until affected section personas are re-run.
if [ -n "$SOURCES_DIR" ]; then
  sources_dir=$SOURCES_DIR
  while [[ "$sources_dir" != "/" && "$sources_dir" == */ ]]; do sources_dir=${sources_dir%/}; done
  [[ "$sources_dir" == -* ]] && sources_dir="./$sources_dir"
  [ ! -L "$sources_dir" ] && [ -d "$sources_dir" ] \
    || { echo "SOURCES_DIR '$SOURCES_DIR' does not exist or is not a real directory" >&2; exit 1; }
  bad=$(find "$sources_dir" -type l -print)
  [ -z "$bad" ] || { echo "SOURCES_DIR must not contain symlinks" >&2; exit 1; }
  bad=$(find "$sources_dir" ! -type f ! -type d -print)
  [ -z "$bad" ] || { echo "SOURCES_DIR must contain only regular files and directories" >&2; exit 1; }
  bad=$(find "$sources_dir" -name $'*\n*' -print)
  [ -z "$bad" ] || { echo "SOURCES_DIR filenames must not contain newlines" >&2; exit 1; }
  mkdir -p -- "$SCRATCH/sources"
  cp -RP -- "$sources_dir/." "$SCRATCH/sources/"
  [ "$(find "$SCRATCH/sources" -type f | awk 'END { print NR }')" -gt 0 ] \
    || { echo "SOURCES_DIR '$SOURCES_DIR' contains no regular files" >&2; exit 1; }
  chmod -R a-w -- "$SCRATCH/sources"
  ( cd "$SCRATCH" && find sources -type f | LC_ALL=C sort ) > "$SCRATCH/staged-sources"
  chmod a-w -- "$SCRATCH/staged-sources"
fi
STAGED_SOURCE=""
if [ -n "$SOURCE" ]; then
  [ ! -L "$SOURCE" ] && [ -f "$SOURCE" ] \
    || { echo "SOURCE '$SOURCE' does not exist or is not a regular non-symlink file" >&2; exit 1; }
  cp -- "$SOURCE" "$SCRATCH/feature-request.md"
  chmod a-w -- "$SCRATCH/feature-request.md"
  STAGED_SOURCE=feature-request.md
fi
STAGED_DESIGN=""
if [ -n "$DESIGN" ]; then
  [ ! -L "$DESIGN" ] && [ -f "$DESIGN" ] \
    || { echo "DESIGN '$DESIGN' does not exist or is not a regular non-symlink file" >&2; exit 1; }
  cp -- "$DESIGN" "$SCRATCH/design-doc.md"
  chmod a-w -- "$SCRATCH/design-doc.md"
  STAGED_DESIGN=design-doc.md
fi
if [ -n "$STAGED_SOURCE" ] || [ -n "$STAGED_DESIGN" ] || [ -n "$SOURCES_DIR" ]; then
  COMPUTED_SOURCES_HASH=$(
    cd "$SCRATCH"
    {
      [ -f feature-request.md ] && printf '%s\n' feature-request.md
      [ -f design-doc.md ] && printf '%s\n' design-doc.md
      if [ -d sources ]; then
        find sources -type f | LC_ALL=C sort
      fi
    } | while IFS= read -r rel; do
      file_hash=$(hash_stdin < "$rel")
      printf '%s  %s\n' "$file_hash" "$rel"
    done | hash_stdin
  )
  if [ -n "$CALLER_SOURCES_STAMP" ]; then
    EFFECTIVE_SOURCES_STAMP="$CALLER_SOURCES_STAMP (sha256:$COMPUTED_SOURCES_HASH)"
  else
    EFFECTIVE_SOURCES_STAMP="sha256:$COMPUTED_SOURCES_HASH"
  fi
else
  if [ -n "$CALLER_SOURCES_STAMP" ]; then
    EFFECTIVE_SOURCES_STAMP="$CALLER_SOURCES_STAMP"
  else
    EFFECTIVE_SOURCES_STAMP="none"
  fi
fi

# Validate a persona report (both pre-existing section reports staged for PHASE=roles and newly
# generated reports from either phase). All stamp checks are scoped strictly to the contiguous
# bullet block directly under `## Persona run` so body quotes or conflicting/duplicate header lines
# never pass. Uses \140 for backtick inside awk so the surrounding Markdown code fence stays intact.
validate_report() {
  local report="$1" expected_rel="$2" label="${3:-$2}"
  local header persona_count persona_line field key expected count match
  local findings_count findings_match
  [[ -s "$report" ]] || { echo "$label is missing or empty ($report)" >&2; return 1; }
  if LC_ALL=C grep -q $'\r' -- "$report"; then
    echo "$label must use LF line endings (found CR)" >&2; return 1
  fi
  awk '
    BEGIN { bt3 = "\140\140\140"; bt = "\140" }
    {
      if (!first_seen && $0 !~ /^[[:space:]]*$/) {
        first_seen = 1
        if ($0 != "## Persona run") first_bad = 1
      }
      trimmed = $0
      sub(/^[[:space:]]*/, "", trimmed)
      if (!in_fence) {
        if (substr(trimmed, 1, 3) == bt3 || substr(trimmed, 1, 3) == "~~~") {
          ch = substr(trimmed, 1, 1)
          len = 0
          while (substr(trimmed, len + 1, 1) == ch) len++
          if (ch == "~" || index(substr(trimmed, len + 1), bt) == 0) {
            in_fence = 1; fence_ch = ch; fence_len = len
            next
          }
        }
      } else {
        len = 0
        while (substr(trimmed, len + 1, 1) == fence_ch) len++
        if (len >= fence_len && substr(trimmed, len + 1) ~ /^[[:space:]]*$/) {
          in_fence = 0; fence_ch = ""; fence_len = 0
        }
        next
      }
      if ($0 == "## Persona run") count++
    }
    END { exit !(first_seen && !first_bad && count == 1) }
  ' "$report" \
    || { echo "$label must begin with '## Persona run' as its first non-blank line and contain it exactly once outside code fences" >&2; return 1; }
  header=$(awk '
    /^## Persona run$/ && !in_hdr          { in_hdr = 1; next }
    in_hdr && !started && /^[[:space:]]*$/ { next }
    in_hdr && /^- /                        { started = 1; print; next }
    in_hdr                                 { exit }
  ' "$report")
  persona_count=$(grep -cE -- '^- Persona:' <<< "$header" || true)
  [ "$persona_count" -eq 1 ] \
    || { echo "$label header must contain exactly one '- Persona:' line (found $persona_count)" >&2; return 1; }
  persona_line=$(grep -E -- '^- Persona:' <<< "$header")
  case "$persona_line" in
    "- Persona: $expected_rel"|"- Persona: $expected_rel.md"|"- Persona: docs/review-personas/$expected_rel.md") ;;
    *) echo "$label reports as a different persona ('$persona_line', expected '$expected_rel')" >&2; return 1 ;;
  esac
  for field in "Reviewed at:$SHA" "Rulebook:$BASE_SHA" "STP:$STP_LIST" "Sources:$EFFECTIVE_SOURCES_STAMP"; do
    key="${field%%:*}"
    expected="- ${key}: ${field#*:}"
    count=$(grep -cE -- "^- ${key}:" <<< "$header" || true)
    match=$(grep -cxF -- "$expected" <<< "$header" || true)
    [ "$count" -eq 1 ] && [ "$match" -eq 1 ] \
      || { echo "$label header must contain exactly one matching '$expected' line (found $count '${key}' lines, $match exact matches)" >&2; return 1; }
  done
  findings_count=$(grep -cE -- '^- Findings:' <<< "$header" || true)
  findings_match=$(grep -cE -- '^- Findings: [0-9]+$' <<< "$header" || true)
  [ "$findings_count" -eq 1 ] && [ "$findings_match" -eq 1 ] \
    || { echo "$label header must contain exactly one numeric '- Findings: <N>' line" >&2; return 1; }
  awk '
    BEGIN { bt3 = "\140\140\140"; bt = "\140" }
    {
      trimmed = $0
      sub(/^[[:space:]]*/, "", trimmed)
      if (!in_fence) {
        if (substr(trimmed, 1, 3) == bt3 || substr(trimmed, 1, 3) == "~~~") {
          ch = substr(trimmed, 1, 1)
          len = 0
          while (substr(trimmed, len + 1, 1) == ch) len++
          if (ch == "~" || index(substr(trimmed, len + 1), bt) == 0) {
            in_fence = 1; fence_ch = ch; fence_len = len
            next
          }
        }
      } else {
        len = 0
        while (substr(trimmed, len + 1, 1) == fence_ch) len++
        if (len >= fence_len && substr(trimmed, len + 1) ~ /^[[:space:]]*$/) {
          in_fence = 0; fence_ch = ""; fence_len = 0
        }
        next
      }
      if ($0 == "## Cleared") { in_cleared = 1; next }
      if (in_cleared && /^##?[[:space:]]/) { in_cleared = 0 }
      if (in_cleared && /^-[[:space:]]+[^[:space:]]/) { found = 1 }
    }
    END { exit !found }
  ' "$report" \
    || { echo "$label has no populated '## Cleared' block" >&2; return 1; }
}

mkdir -p -- "$SCRATCH/reports"
if [ "$PHASE" = roles ]; then
  # A role cites the section finding rather than re-deriving it, so it needs valid section reports
  # from this exact PR commit, base rulebook revision, STP list, and external sources stamp — not an
  # earlier or stamp-only run. If external sources changed since PHASE=sections, validation fails here
  # so the affected section personas are re-run first. Stage them separately so role outputs in
  # reports/ never bleed across role streams.
  mkdir -p -- "$SCRATCH/section-reports"
  while IFS= read -r f; do
    name=$(basename -- "$f" .md)
    validate_report "$ROOT/review-out/$name.md" "sections/$name" "section report $name.md"
    cp -- "$ROOT/review-out/$name.md" "$SCRATCH/section-reports/"
  done < "$SCRATCH/base-sections"
fi

failed=""
# The list arrives on fd 3 and the CLI gets `< /dev/null`, because one that reads stdin as prompt content
# would otherwise inherit the list, swallow every name after the first, and end the run after one persona.
while IFS= read -r p <&3; do
  name=$(basename -- "$p" .md)
  src=""
  [ -n "$STAGED_SOURCE" ] && src="The feature request is at $STAGED_SOURCE."
  [ -n "$STAGED_DESIGN" ] && src="$src The design doc is at $STAGED_DESIGN."
  [ -n "$SOURCES_DIR" ] && src="$src External source snapshots are listed in staged-sources and staged read-only under sources/."
  prior=""
  if [ "$PHASE" = roles ]; then
    prior="The section reports are: $(awk -F/ '{print "section-reports/" $NF}' "$SCRATCH/base-sections" | paste -sd, -)."
  fi
  if ( cd "$SCRATCH" && claude -p "Follow the persona in base/$p together with base/AGENTS.md,
base/docs/review-personas/_output-contract.md and the rest of its reads: under base/. Read changed (the
PR-changed paths) and staged-head (all paths staged under head/, including multi-SIG sibling files), then
review pr.patch and those files under head/. $prior $src Use these exact header lines:
- STP: $STP_LIST
- Reviewed at: $SHA
- Rulebook: $BASE_SHA
- Sources: $EFFECTIVE_SOURCES_STAMP
Report per the output contract." \
        --tools Read --allowedTools Read --strict-mcp-config --add-dir "$SCRATCH" \
        < /dev/null > "reports/$name.md" ); then
    :
  else
    failed="$failed $name"
  fi
done 3< "$SCRATCH/base-$PHASE"

[ -z "$failed" ] || { echo "no report from:$failed" >&2; exit 1; }
# Validate every newly generated report with the same header-scoped contract checks before replacing
# review-out/.
while IFS= read -r p <&3; do
  name=$(basename -- "$p" .md)
  validate_report "$SCRATCH/reports/$name.md" "$PHASE/$name" "$PHASE/$name"
done 3< "$SCRATCH/base-$PHASE"

# Replace, never merge — and only now. A run that fails leaves the previous review-out/ untouched, so a
# stale report is still visible by its Reviewed at line instead of being silently deleted on the way in.
rm -rf -- "$ROOT/review-out"
mkdir -p -- "$ROOT/review-out"
[ "$PHASE" = roles ] && cp -- "$SCRATCH/section-reports"/*.md "$ROOT/review-out/"
cp -- "$SCRATCH/reports"/*.md "$ROOT/review-out/"
```

`PHASE=sections` is the default and runs the six section personas. `PHASE=roles` runs the three
roles, and carries the section reports over from `review-out/` because a role cites a section finding
rather than re-deriving it. Roles run **after** the author has answered the section findings: a role
asked too early re-asks questions QE is about to fix.

Key safeguards in the recipe. Guards exit instead of continuing — a base ref that does not resolve, is not
a remote-tracking branch, cannot be refreshed from its remote, or does not match the PR's target repository
and branch, a `HEAD` that is not the PR, a PR that changes no live STP under `stps/` (excluding
`stps/stp-template/`, deleted STPs without a live parent STP, and moved-STP stubs classified using
`tools/check_stp_moves.py` snapshotted strictly from `$BASE_SHA` — the same Markdown-aware rules as
the repository's pre-commit validator, so inline or fenced example markers in live STPs are never
misclassified as stubs; whenever a PR deletes or moves a child STP `stps/<sig>/<feature>/<child>.md`, its live
sibling parent `stps/<sig>/<feature>/stp.md` is added to `- STP:` and staged for review even when
other live STPs also changed in the same PR, while deleted paths and moved-STP stubs stay out of
`- STP:`), a persona set this PR adds, renames or
drops, a `PHASE` that is neither value, a `reads:` entry that is not a repo-relative path, a `SOURCES_DIR`
that does not exist or contains no regular files, a report (either pre-existing in `review-out/` for
`PHASE=roles` or newly generated in either phase) that fails `validate_report()` — empty, missing or
duplicating `## Persona run`, missing or duplicating any header field (`- Persona:`, `- Reviewed at:`,
`- Rulebook:`, `- STP:`, `- Sources:`, `- Findings:`), quoting current stamps only in the body instead of
the `## Persona run` header block, mismatching the expected commit SHAs, STP list, or external sources
stamp, or lacking a populated `## Cleared` block. Changing external sources between phases changes
`- Sources:` and aborts `PHASE=roles` so the affected section personas are re-run before roles review
against them. One guard has a
remedy the recipe cannot perform for you: a PR that changes this README cannot be reviewed by it, so run
Level 1 by hand for that file and get a reviewer who is not its author. A PR that *introduces* the set is
the one case that does not exit — it bootstraps from the head copy with a note, and that is why such a PR
needs a reviewer who is not its author. The rulebook is read from the personas' own `reads:` plus the two
files that are not persona inputs — `_output-contract.md` and `CLAUDE.md` — rather than from a list in
this file, which lost two entries before it was derived: an entry a persona forgets is a file its
reviewer never sees. Level 2 also snapshots `tools/check_stp_moves.py` from `$BASE_SHA` for moved-STP stub
classification.

The loop reads names on fd 3 and the persona invocation points its own stdin at `/dev/null`, because a CLI
that reads stdin as prompt content would otherwise swallow the rest of the list and end the run after one
persona. Those are two independent fixes for one failure, so neither has to be trusted on its own.
`--tools Read --allowedTools Read` restricts the built-in tool set to `Read` and pre-approves it once the
inputs are on disk (`--strict-mcp-config` prevents ambient MCP servers from adding extra tools); granting
`Bash` too lets a review write into the tree it is reviewing. `--add-dir` **widens** the readable set rather
than restricting it, and `Read` is
not filesystem-jailed: "read only `$SCRATCH`" is an instruction to the model, not a boundary the CLI
enforces against it. That is why the `base/` layout and the second reviewer are the controls — and why a
PR you do not trust should be reviewed in a clean checkout or a container rather than on your machine. The
flag name is CLI-specific — check `claude --help` before an unattended run.

Reports are written to `$SCRATCH/reports` and swapped into `review-out/` only after every one of them
validated. A run that fails therefore leaves the previous `review-out/` in place, where a stale report is
visible by its `Reviewed at` line, instead of destroying it on the way in.

A base ref is refreshed from its remote and pinned to `$BASE_SHA` before the merge base is computed,
so every subsequent rulebook lookup uses that exact commit and `pr.patch`, `changed`, and `head/` are
all built from the same `$MB..$SHA` commit range — not from a day-old local copy, a concurrent fetch,
or a separate remote diff fetch.

No assistant can fetch Jira: pass a directory of fetched external source snapshots (Jira exports, VEPs,
design docs) in `SOURCES_DIR`, or paste the feature request into a file and pass its path in `SOURCE` and
the VEP or design doc in `DESIGN` (or pass an explicit `SOURCES_STAMP` such as
`Jira CNV-12345@2026-12-01, VEP-42@abc1234`). Any staged external files are copied read-only into
`$SCRATCH` and hashed deterministically by sorted relative path and file contents into
`- Sources: sha256:<digest>` — or `<SOURCES_STAMP> (sha256:<digest>)` when both an explicit
`SOURCES_STAMP` and staged external files are supplied (and `<SOURCES_STAMP>` alone when only an explicit
stamp is set, or `none` when neither is provided).
With `SOURCE` unset (and no feature request in `SOURCES_DIR`), `sections/requirements` has no feature
request and says so, and `roles/product-manager` says so and stops; with `DESIGN` unset (and no design
doc in `SOURCES_DIR`), `sections/requirements` cannot check design consistency and `roles/feature-owner`
says so and stops. Either is a partial run, and the `## Coverage` block has to record it as one —
`SOURCE` set with `DESIGN` unset is not full-scope.

A run that skips a persona is not a clean run, and a report file that exists is not a run: the merge
owner copies each report's `STP`, `Reviewed at`, `Rulebook`, `Sources`, and `Findings` into the
`## Coverage` block, and a report without valid `STP`, `Reviewed at`, `Rulebook`, and `Sources` lines in
its `## Persona run` header counts as not run. Nine empty files from a misconfigured CLI must not read as
a clean review.

There is no automated record of who ran what, so the author/merge-owner separation above is the whole
control.

### Level 3 — a native tool adapter

Wrap the persona in whatever the tool wants: a subagent, an editor rule, a CodeRabbit path
instruction. Commit the generation recipe, not the generated file — `.claude/` is gitignored here and
agent directories get overwritten on upgrade. `.coderabbit.yaml` and `.pr_agent.toml` show how this
repository already feeds `AGENTS.md` to automated reviewers.

## Merging results

1. Collect every finding row from every persona.
2. Deduplicate: same location and same root cause is one finding. Keep the most actionable wording.
3. A `DECISION` row names the role that answers it — Product Manager, Feature Owner, Quality Owner — not the
   persona's runner and not the STP author as such. The run matrix says who runs a persona, not who
   owns its findings.
4. `SIGN-OFF` rows become the checklist for Section IV. A row carries the cell and the question its
   owner has to answer — never a statement that something was verified, which the persona cannot know.
5. The person writes their own name against the row, and a date where the template has a date field;
   no persona ever fills those in.
6. A `DECISION` is not resolved by editing text. It is resolved when the named human answers and the
   STP records the answer.

Channels, format, evidence and budget rules: [`_output-contract.md`](./_output-contract.md).

## Adding a persona

1. Decide the type: does it own part of `AGENTS.md`, or one stakeholder's questions?
2. Copy the closest existing file. Frontmatter:

```yaml
---
persona: <file-name-without-extension>
type: section            # or: role
owns:                    # section only — heading text from AGENTS.md
  - II.5 — Risks
signs:                   # role only — the sign-off cells this role completes
  - "IV — Sign-off and Approval (Quality Owner)"
  - "II.1 — Scope of Testing (Test Limitations Sign-off)"
  - "II.5 — Risks (Sign-off, QE coverage, environment, and capacity exposure)"
reads:                   # repository paths, plus external sources a human pastes
  - AGENTS.md
---
```

Quote any value containing a colon. `- II.5 — Risks (Sign-off)` survives unquoted, but
`- II.1 — Scope of Testing (partial: Testing Goals)` is silently parsed as a mapping rather than a
string.

`owns:` takes an `AGENTS.md` heading, optionally suffixed `(partial: ...)` naming the sub-part this
persona owns when a heading is split. Those two forms — a heading and a heading with `(partial: ...)`
— are the only ones for `owns:`; a persona that owns several related headings lists each of them. `signs:` takes a sign-off **cell** — the section whose per-item
cells this role fills, so `II.5 — Risks (Sign-off)` means every risk's `*Sign-off:*` — or the role's
cell in `IV`. Never a section with no cell behind it: a section with nothing to sign is a defect
area, and defect areas are `owns:`. Where a role vouches for a section that has no cell at all, that
goes in its prose. Keep both exact: a mistyped heading currently fails nothing, so review is the only
thing that catches it.

**Precedence.** The template (`stps/stp-template/stp.md`, and `child-stp.md` for a child STP) is the
source of truth for structure, format and content; [`docs/stp-guide.md`](../stp-guide.md) is next, for
purpose and process. `AGENTS.md` is a review checklist that indexes both, and a persona compresses that
checklist. Where they disagree, the template is right: the STP is judged by it, and the checklist, guide
paragraph or persona that differs is corrected in the same PR rather than reported as a finding against
the author. The one exception is named where it lives: Markdown style is `AGENTS.md` →
`## Formatting Rules` and `.markdownlint.yaml`, not the template.

Every persona repeats this rule in its own preamble, because a persona pasted into a chat arrives
alone and never sees this section. The repetition is deliberate: this paragraph is where the rule
changes, and the nine copies follow it.

3. Body order: role paragraph; one preamble `##` when the persona needs an external source or a
   decision rule, named for what it establishes (`## Before you judge`, `## First: get the design`);
   one `##` per thing it hunts; `## What you emit` for a role; `## Do NOT report`; `## Output`.
4. Write `Do NOT report` first. The scope boundary is what makes nine personas useful instead of nine
   copies of the same review.
5. Compare against every other persona: if two would file the same finding, the boundary is wrong.
6. Add it to the run matrix above, and to the role table if it is a role. Adding a persona also means
   revisiting the `owns:` entries of all the others: a check has exactly one owner, so a new persona
   that takes a check over edits the file it came from in the same PR. If the check had no owner at
   all before, you have just found a rule in `AGENTS.md` that nobody enforced.
7. Run the new persona once against a merged STP before trusting it. A persona that has never produced
   a finding is a persona nobody has read.

These personas are hand-run. They are deliberately not in `.pr_agent.toml`'s
`repo_context_files` or `.coderabbit.yaml`'s `code_guidelines.filePatterns`: those budgets cover the
standard, and the persona set is roughly twice the length of the standard it compresses. Wiring them in
is a separate decision.

## Related

- [`AGENTS.md`](../../AGENTS.md) — the review checklist these personas compress (an index, not the rules)
- [`docs/stp-guide.md`](../stp-guide.md) — STP lifecycle and structure
- [`docs/testing-tiers.md`](../testing-tiers.md) — tier definitions
