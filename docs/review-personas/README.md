# Review Personas

Nine reviewer personas for Software Test Plan pull requests: six `sections/` personas partition the
review checklist by focus; three `roles/` personas carry the stakeholder decisions and sign-offs the
template requires. Each file is a prompt — hand it to your AI assistant with the inputs below and you
get that reviewer's findings in a uniform format.

**Precedence.** The template (`stps/stp-template/stp.md`, `child-stp.md` for a child STP) is the source
of truth for STP structure, format and content; [`docs/stp-guide.md`](../stp-guide.md) covers purpose
and process; [`AGENTS.md`](../../AGENTS.md) is the review index that compresses both into a checklist;
Markdown style is governed by `.markdownlint.yaml` and `AGENTS.md` → `## Formatting Rules`. Where they
disagree, the template is right and the differing document is corrected in the same PR.

**Always read rulebook files from the base branch, never the PR head** — a PR that weakens the rulebook
would otherwise be reviewed under the copy it just weakened. Read the persona file,
[`_output-contract.md`](./_output-contract.md) and every repository path in the persona's `reads:` block
with `git show <base>:<path>`. A PR that edits `AGENTS.md`, the templates, the guides, `.markdownlint.yaml`,
`CLAUDE.md`, `_output-contract.md`, or anything under `docs/review-personas/` needs a reviewer who is not
the author. The one exception is to the base-branch reading rule (never to the non-author reviewer rule): a
**brand-new rulebook file with no base-branch counterpart**, whether a new persona or a new shared
rulebook file such as `_output-contract.md` or this README — a file that renames, moves, replaces,
or supersedes an existing base-branch rulebook file is still held to the base-branch copy it
supersedes. When testing before merge, read ONLY those brand-new
file(s) from the PR commit under test, keep every existing rulebook file (`AGENTS.md`, templates, guides,
existing personas, `.markdownlint.yaml`, and this README and `_output-contract.md` once merged) pinned
to the base branch, and record that PR commit in the run header as
`- Rulebook: <base commit SHA> (new rulebook files: <PR commit SHA>)`. In pre-merge testing against
a merged STP, `<PR commit SHA>` loads ONLY the brand-new rulebook file(s), while `- Reviewed at:`
uses the merged test STP's commit SHA (supplied with its path and content/diff separately); changing
either `<base commit SHA>` or `<PR commit SHA>` counts as a rulebook commit SHA change requiring
section re-runs.

## Tell your assistant to use them

This is the whole thing, for a reviewer in a chat window:

```text
Read the persona file docs/review-personas/<sections|roles>/<persona>.md and
docs/review-personas/_output-contract.md, together with every repository path listed in that
persona's `reads:` block. Read all of them from the base branch, not the PR head — a PR can edit
the rulebook it is judged by, so use `git show <base>:<path>`. For pre-merge testing of brand-new
rulebook file(s) with no base-branch counterpart against a merged STP, read ONLY those brand-new
file(s) from `<PR commit SHA>`, keep every existing rulebook file pinned to `<base commit SHA>`,
record `- Rulebook: <base commit SHA> (new rulebook files: <PR commit SHA>)`, and supply the merged
test STP's path, commit SHA (for `- Reviewed at:`), and content/diff separately, per
`docs/review-personas/_output-contract.md`.

Then review <STP path(s)> at commit <reviewed STP commit SHA> (per `_output-contract.md`) against
rulebook commit <base commit SHA> — exact commit SHAs, never "working tree" or a branch name — and
external sources:
<none | immutable source stamps per _output-contract.md>, using this diff:
<paste `gh pr diff <number>` output>

For a role run (roles/*), also include the current section reports (all 6 for multi-SIG STPs; 5 for
single-SIG STPs where sections/multi-sig is skipped) for the same STP path(s),
reviewed STP SHA, rulebook SHA and matching external-source stamps (or `none` for personas that
take no external sources). If the reviewed STP commit SHA or the rulebook commit SHA has changed
since the section reports were run, re-run all applicable section personas (5 for single-SIG,
6 for multi-SIG) first, so every section report's `- Reviewed at:` and `- Rulebook:` match the
current run.

Start the report with the contract's "## Persona run" header and end it with a "## Cleared" block.
Do NOT sign, approve, or fill any sign-off cell — sign-offs and decisions are for the human whose
name goes in the cell.
```

External sources, when present, are pinned with an immutable source stamp — a sha256 digest
(`sha256:<hex>`) of the external-source file bytes passed to the run, shown with its source
(`Jira CNV-12345 (sha256:<hex>)`), or an immutable VCS commit SHA (`VEP-42@abc1234`) — never
a mutable, non-content-addressed stamp such as a Jira updated timestamp, and never a date-only stamp.

For any multi-SIG feature — parent or child, including moved or deleted children — attach the affected
parent `./stp.md` and the feature directory's file listing / sibling child STPs, so
[`sections/multi-sig.md`](./sections/multi-sig.md) can verify `Child STPs` in both directions.

Pick the personas the ownership tables below assign to you; you are not expected to run all nine.
Missing required inputs make a run partial, and the merged `## Coverage` block
([`_output-contract.md`](./_output-contract.md)) records it. This section is the only copy of the
procedure: [`CLAUDE.md`](../../CLAUDE.md) at the repository root routes an assistant here, and
`AGENTS.md` says which checklist the automated reviewers apply.

## Persona Map & Ownership

Two types of persona:

- **`sections/`** — owns slices of `AGENTS.md` and files **defects** against it.
- **`roles/`** — files the **stakeholder decisions** and **`SIGN-OFF` rows** one sign-off function owes,
  plus the three defect checks no section persona can make
  ([`feature-owner`](./roles/feature-owner.md): `II.3` environment feasibility;
  [`quality-owner`](./roles/quality-owner.md): falsifiability/stability and over-testing)
  and the role-only decision ([`feature-owner`](./roles/feature-owner.md): requirement-versus-reality).

**One root cause, one owner.** Roles cite section findings — `(see: sections/<name>)` — instead of
re-deriving a defect a section persona already filed. A rule never appears in two personas.

| Section persona | Run by | Owns |
|---|---|---|
| [`sections/requirements.md`](./sections/requirements.md) | QE author or reviewer | Metadata & links, Feature Overview, `I.1` (requirements, value, use cases, testability, acceptance criteria, NFRs), child metadata |
| [`sections/traceability.md`](./sections/traceability.md) | QE author or reviewer | `II.1` Testing Goals, `III` Scenarios & Traceability, priority/IDs/coverage, testable `II.5` risk→coverage tracing |
| [`sections/constraints.md`](./sections/constraints.md) | QE author or reviewer | `I.2` Feature Limitations, `II.1` Out of Scope & Test Limitations, `II.5` Risks (structure, categories, mitigations & sign-offs), Out of Scope vs `II.2`/Section `III` consistency, **`IV` Sign-off completeness** |
| [`sections/strategy.md`](./sections/strategy.md) | QE author or reviewer | `I.3` Tech & Design, `II.2` Test Strategy, `II.3`/`II.3.1` Environment & Tools, `II.4` Entry Criteria, `II.4.1` consistency (except Out of Scope) |
| [`sections/language-hygiene.md`](./sections/language-hygiene.md) | anyone | User perspective, Document Conventions, template residue, prose evidence, concision, Markdown formatting |
| [`sections/multi-sig.md`](./sections/multi-sig.md) | owning-SIG QE — run when Participating SIGs or Child STPs is not None, on child STPs, or in feature directories (`stps/<sig>/<feature>/`); skip only for single-SIG STPs under `stps/<sig>/` | Directory structure, parent↔child links, child template compliance & non-duplication, per-SIG regression & cross-SIG ownership |

| Role | Run by | Owns |
|---|---|---|
| [`roles/feature-owner.md`](./roles/feature-owner.md) | Feature Owner | `IV` Feature Owner approval; `I.2` technical exposure; `II.5` technical/dependency risk; `II.3` environment feasibility; requirement-vs-reality |
| [`roles/quality-owner.md`](./roles/quality-owner.md) | Quality Owner | `IV` Quality Owner approval; `II.1` Test Limitations; `II.1` Out of Scope (QE coverage calls); `II.5` QE coverage/environment/capacity risk; falsifiability/stability; over-testing |
| [`roles/product-manager.md`](./roles/product-manager.md) | Product Manager | `IV` Product Manager approval; `II.1` Out of Scope (product decisions); `I.2` business exposure; `II.5` business/schedule risk; product promises & phase commitments |

## Running reviews

Two phases: run `sections/` first; run `roles/` once no applicable section report is partial (no
`partial / unverified` entry in `## Cleared` and no section persona listed on `## Coverage`'s
`- Partial:` line), no section report has a `- Omitted:` remainder, and
no open section defects remain other than the grouped blank/placeholder sign-off cell defect(s)
from [`sections/constraints`](./sections/constraints.md) and open stakeholder `DECISION` findings from
`sections/` (see step 4 below for the post-signing re-run), because roles cite section findings.

**Level 1 — chat.** Use the prompt above; for a multi-SIG feature, also attach the family context
described right below the prompt. A run with missing required inputs is partial — the merge owner
records that in `## Coverage`.

**Level 2 — isolated subagents.** One persona per read-only context, tool-agnostic:

1. Snapshot the persona file, `_output-contract.md`, and every non-`<...>` `reads:` repository path
   from the base branch (`git show <base>:<path>`) — pre-merge brand-new-rulebook runs follow the
   base-branch reading exception above.
2. Stage the PR diff and the changed STPs — plus the full `stps/<sig>/<feature>/` directory for
   multi-SIG features — and any external sources (`Feature Tracking` Jira, VEP/design doc) read-only,
   outside the repository. For a pre-merge run against a merged STP (step 1's brand-new-rulebook
   case), stage that merged test STP's path, commit SHA (for `- Reviewed at:`), and content/diff
   separately, per the base-branch reading exception above.
3. Run `sections/` first, one persona per context, and save each report to gitignored
   `review-out/<name>.md`.
4. After the author commits fixes for the section defects (or whenever the reviewed STP commit
   SHA or the rulebook commit SHA changes), re-run all applicable section personas (5 for
   single-SIG, 6 for multi-SIG) on the current reviewed STP commit SHA (pre-merge
   brand-new-rulebook runs follow the base-branch reading exception above). Once no applicable
   section report in the re-run is partial (no `partial / unverified` entry in `## Cleared` and no
   section persona listed on `## Coverage`'s `- Partial:` line), no section report has a
   `- Omitted:` remainder, and no open section defects remain other than the
   grouped blank/placeholder sign-off cell defect(s) from
   [`sections/constraints`](./sections/constraints.md) and open stakeholder `DECISION` findings from
   `sections/`, run `roles/` the same way, passing those current section reports — each matching
   the current reviewed STP SHA in `- Reviewed at:` and the current rulebook SHA in `- Rulebook:`
   — plus each role's required external sources. After owners sign and fill those cells on the final
   commit, re-run the applicable section personas on that final commit first, then re-run the role
   personas passing those updated section reports.
5. Validate each report before merging: a matching `## Persona run` header and a populated
   `## Cleared` block.

**Level 3 — tool adapters.** Wrap a persona in a subagent or editor rule if your tool supports it.
Commit the generation recipe, not the generated tool files. Personas remain hand-run: they are
deliberately absent from `.coderabbit.yaml` and `.pr_agent.toml`, which apply `AGENTS.md` to the diff.

## Merging results

1. Collect every finding row from every report; collapse same-location, same-root-cause rows into one,
   keeping the most actionable wording.
2. Sort the merged list by severity, most severe first; keep it at or under ~15 rows.
3. A `DECISION` row is answered by the stakeholder it names — Product Manager, Feature Owner or
   Quality Owner — never by the persona runner or the STP author as such.
4. `SIGN-OFF` rows become the Section `IV` checklist: each carries the cell and the question its
   signer must answer. Never pre-filled, never a claim that something was verified.
5. A `DECISION` is resolved when the named stakeholder answers and the STP records the answer — not
   when prose changes.
6. Verify external-source stamps and record the cycle's union in `## Coverage` per
   [`_output-contract.md`](./_output-contract.md#run-header).

Report format, evidence, channels and budget: [`_output-contract.md`](./_output-contract.md).

## Adding a persona

1. Decide the type — owns part of `AGENTS.md` (`type: section`), or one stakeholder's questions
   (`type: role`) — and copy the closest existing file:

```yaml
---
persona: <file-name-without-extension>
type: section            # or: role
owns:                    # section only — exact heading text from AGENTS.md
  - II.5 — Risks
  - "II.1 — Scope of Testing (partial: Out of Scope)"
signs:                   # role only — the sign-off cells this role completes
  - "IV — Sign-off and Approval (Quality Owner)"
reads:                   # repository paths, plus <angle-bracketed> external sources a human pastes
  - AGENTS.md
---
```

2. Quote any YAML value containing a colon: `- II.1 — Scope of Testing (partial: Testing Goals)` is
   silently parsed as a mapping unless quoted.
3. Write `## Do NOT report` first — the scope boundary is what makes nine personas useful instead of
   nine copies of the same review.
4. Keep ownership disjoint: compare against every other persona; if two would file the same finding,
   the boundary is wrong. A persona that takes over a check edits the persona it came from and this
   file's ownership tables in the same PR.
5. Test the new persona once against a merged STP before trusting it. The new persona does not yet
   exist on the base branch: follow the base-branch reading exception above (record
   `- Rulebook: <base commit SHA> (new rulebook files: <PR commit SHA>)`).

## Related

- [`AGENTS.md`](../../AGENTS.md) — the review checklist these personas compress (an index, not the rules)
- [`docs/stp-guide.md`](../stp-guide.md) — STP purpose, lifecycle and structure
- [`_output-contract.md`](./_output-contract.md) — the report format every persona emits
