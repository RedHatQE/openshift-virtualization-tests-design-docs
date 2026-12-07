# AI Review Guide for STP Pull Requests

This document is a review checklist for AI review tools (CodeRabbit, Claude Code) working on STPs
in this repository. It is an index and a review workflow, not a source of rules: the STP structure, format
and content requirements are defined by the template (`stps/stp-template/stp.md`), purpose and process
are described in `docs/stp-guide.md` (which also holds the shared reference definitions: "Constraint
Categories", "Windows Considerations"), and DP/TP/GA phase coverage expectations are defined in
`docs/testing-maturity-guide.md`. When this checklist and the template differ, the template is right and
this checklist needs fixing. The one exception is
[Template Structure Compliance](#template-structure-compliance), whose rule text is normative here and
is kept in sync with the other four copies — the templates, `docs/stp-guide.md`, the
`.coderabbit.yaml` structure block and the `.pr_agent.toml` `extra_instructions` — so no copy drifts
from the others. The five copies are `AGENTS.md`, the templates (`stps/stp-template/stp.md`
and `stps/stp-template/child-stp.md`, counted as one copy),
`docs/stp-guide.md`, `.coderabbit.yaml` and `.pr_agent.toml`. `README.md` and `CLAUDE.md` only
point at these rules and carry no copy of them. The templates define what an STP must contain; this
section defines how that is reviewed.
If they ever disagree, the copies are out of sync: that is a template-PR defect to fix in all five,
not an STP finding.

Evaluate new and edited STPs against the current template and guide. Existing STPs do not have to comply
with updated guidelines and templates. For merged STPs still under refinement, untouched legacy entries
keep the shape they were approved with (do not flag them); an entry a PR adds or modifies follows the
current template, and divergence there is CRITICAL (see
[Template Structure Compliance](#template-structure-compliance)).

---

## Core Principles

1. **User perspective only** — STPs describe what users experience, not how the system works internally.
   No internal API field names, internal component references, or implementation mechanisms.
   User-facing objects that the user must create or edit (for example a resource kind or feature gate
   named in the feature's documentation) may be named; explain them in Document Conventions.
2. **Every claim needs evidence** — sign-offs and Jira links. No empty placeholders in approved STPs.
3. **Distinguish constraint categories** — Feature Limitations, Test Limitations, Out of Scope, and Risks
   are distinct concepts. Never mix them.
   See the "Constraint Categories" section of `docs/stp-guide.md` for definitions.
4. **Traceability is mandatory** — every test scenario must map to a Jira requirement ID with tier and priority.
5. **Concise and actionable** — no walls of text, no template boilerplate left in, no vague statements.
6. **The template structure is fixed** — an STP fills the existing template; it never extends it.
   New sections, fields, or per-scenario keys require a separate PR that changes the template.
   See [Template Structure Compliance](#template-structure-compliance).

---

## Template Structure Compliance

The section structure and the field set of an STP are defined by the templates only:
`stps/stp-template/stp.md` for feature STPs and `stps/stp-template/child-stp.md` for child STPs.
An STP **fills** the template — it does not change it. Moved-STP stubs (`# MOVED` files containing
`<!-- STP-MOVED-TO: ... -->`, validated by `tools/check_stp_moves.py`) and non-STP files under
`stps/` (such as `OWNERS` and `.qualityflow/*.yaml`) are exempt from both the fixed-template
structure check and the HTML-comment rules below.

**CRITICAL — an STP PR that changes the structure blocks approval.** Structural changes are:

- **Adding** a section, numbered subsection, checklist item, metadata field, field inside a
  checklist item, or Section III key
- **Renaming** or **reordering** any of those
- **Removing** any of those that is not listed as conditional below
- **Splitting** one field into several, or nesting new keys inside an existing field
- **Field-shaped content inside a field**: a bold or italic run followed by `:` and a value, a
  `Key: value` line, or a table column that behaves like a field is a new field wherever it appears.
  Occasional non-schema prose emphasis (such as `**Note:**` starting an explanatory sentence) is
  allowed, but repeating a bold/italic `Label:` prefix across sibling entries or using it to encode
  per-entry attributes is a new field (CRITICAL). Template-defined lines that use a term or
  key-value shape — the `Document Conventions` term line (`- **Term** — definition` or
  `- **Term:** definition`) and the template's named NFR category lines (`Category: ...`) — follow
  the template and are not invented fields.
- **A new group heading inside a section** — a standalone bold or italic line, or a heading, that
  introduces a group of items — is a new subsection, wherever it appears.
- **Inside a field, only two things are allowed:** plain sentences, and the template's own lines
  repeated — nested, or at the same level for the `Document Conventions` term line
  (`- **Term** — definition` / `- **Term:** definition`). Any other nested list item, ordered list,
  table, or content-bearing HTML element inside a field is a new field (HTML comments are governed
  by the rule below).

The bracketed *labels* the template itself defines stay in a filled field: `[Jira-ID]` on a
Section III entry, `[P0]`/`[P1]`/`[P2]` on a Testing Goal, the optional phase tag on a goal as
`[P0][TP]` or on a scenario as `- *Priority:* P0 [TP]`, and `[Tier N]` (that is `[Tier 1]`,
`[Tier 2]`, or `[Tier 3]`) at the start of `Test Scenario`. Also sanctioned, because the template
itself writes them: Markdown link labels
(`[sig-network](./network.md)`, `([Risks](./stp.md#5-risks))`) and the checklist markers `[ ]`/`[x]`.
Bracketed placeholders (such as `[version or N/A]` or `[Name]`) are replaced when the field is
filled. Any other bracketed *token acting as a key or label* is a new field.

**Repeating a template line is content, not structure.** Extra entry criteria, extra risk entries
inside one category, extra scenarios, and extra requirements, criteria, NFRs, or limitations all
repeat an item the template already defines — that is allowed and expected. Testing Goals
(`[P0]`/`[P1]`/`[P2]`) are repeatable content rows, so unused priority placeholder lines may be
dropped. Likewise, moving the template's named NFR category lines (`Category: ...`) from
`*Applicable NFRs:*` to `*Non-applicable or uncovered NFRs:*` follows the template — it is neither
a field removal nor an invented `Key: value` field.

**Conditional items — the only permitted omissions:**

- `Document Conventions` (in both feature and child STPs)
- in a feature STP, the supplemental field and `Sign-off` line of a risk category that has no
  risk — such a category reads `None — [why]` in `Risk`, gives the matching justification in
  `Mitigation`, and drops the supplemental field and `Sign-off`
- in a child STP, risk categories with no SIG-specific risk — collapsing Section II.5 to
  `"None beyond the parent STP"` when no SIG-specific risks apply (whenever a SIG-specific risk is
  listed, it keeps its exact standard category heading from the 7 standard categories and all
  fields: `Risk`, `Mitigation`, its category-specific supplemental field where present, and
  `Sign-off`)

Nothing else is optional in a feature or child STP. Template wording such as "if applicable",
"if needed", or "if separate" never licenses deleting a labelled field — every field the template
shows stays.

Child STPs are held to their own field set — `child-stp.md` has no `Enhancement(s)`, `Feature
Maturity`, `Owning SIG`, `Participating SIGs`, or `Child STPs` field — it carries `Parent STP` and
its own `SIG` instead — and no `Value`/`Use cases` item, and that is correct. The no-extend rule
applies to a child STP exactly as it does to a feature STP: it must not add fields the child
template does not define.

**Section III has a fixed shape.** Each entry is a bullet with the Jira ID bold, the requirement
summary as a user story, then two keys — tier inline as the first token of `Test Scenario`:

```markdown
- **[Jira-ID]** — As a [role], I want [action], so that [benefit]
  - *Test Scenario:* [Tier N] [scenario]
  - *Priority:* P0
```

A child STP uses the same shape. `Test ID`, `Upstream coverage`, `Downstream required`,
`Covered upstream`, `Pending (Tier 2 downstream)`, `Gap resolution`, and a separate `Tier` key are
new fields.

**HTML comments are not part of a filled STP.** They carry guidance only — never a field, value, or
key the visible document does not show. A comment carrying a field, key, or value is CRITICAL
structure smuggling; any other surviving comment is HIGH. This does not apply to the templates under
`stps/stp-template/`, to `AGENTS.md`, to `docs/*.md`, to moved-STP stubs (`# MOVED` files containing
`<!-- STP-MOVED-TO: ... -->`, validated by `tools/check_stp_moves.py`), or to non-STP files under
`stps/` (such as `OWNERS` and `.qualityflow/*.yaml`) — none of those are filled STPs, so a comment
there is never a finding.

**Common rejection reasons:**

- Metadata fields added to carry links the template has no field for, e.g. `Implementation PR`,
  `Upstream e2e PR`
- A numbered `III.1` subsection invented inside one STP
- Renaming a supplemental risk field the template already defines (e.g. writing
  `Missing or unavailable environments` where the template says `Missing resources or
  infrastructure`, or `Reason untestable and mitigation approach` where it says `Alternative
  validation approach`), or relabelling `Sign-off` as `PM/DEV Sign-off`, instead of proposing the
  rename in a template PR
- Turning a template section into a different shape — e.g. rewriting the `**Timeline/Schedule**`
  risk headings as `- [x] **Timeline/Schedule**` checklist items
- Structure smuggled in through field text: an extra bold label, a nested key-value line, or a
  table inside a field

**Where structural changes belong:** a separate PR to this repository that changes
`stps/stp-template/stp.md` and/or `child-stp.md` together with the `Template Structure Compliance`
section of `AGENTS.md`, `docs/stp-guide.md`, the structure block in `.coderabbit.yaml` and the
`extra_instructions` in `.pr_agent.toml` — the five copies, reviewed on its own. STPs may use
a new field only after that template PR is merged.

**A PR must not bundle a dependency.** If an STP change uses a field, key, or section that the same
PR adds, renames, or removes in a template, `AGENTS.md`, `docs/stp-guide.md`,
`docs/testing-tiers.md`, `.coderabbit.yaml` or `.pr_agent.toml`, flag it CRITICAL and ask for a
split: the structure change must be reviewed alone. The same applies to any PR that changes a rule
source — `AGENTS.md`, `docs/stp-guide.md`, `docs/testing-tiers.md`, `.coderabbit.yaml`,
`.pr_agent.toml`, or a template — and an STP in the same diff: split it, so the rule cannot be
rewritten under cover of the STP that benefits from it. An unrelated typo fix in a template or rule
source is fine.

**Where the content belongs instead:** details a proposed field would carry go into free prose in
an existing field, or outside the STP (design doc, VEP, tests repository). A detail that is
genuinely useful but has no matching field is a template discussion — not a reason to add a key to
one STP.

**Template and rule-copy PRs replace the STP shape check with their own gate.** For files under
`stps/stp-template/`, and for rule-only PRs editing any of the other four synced rule-copy files
(`AGENTS.md`, `docs/stp-guide.md`, `.coderabbit.yaml`, `.pr_agent.toml`) even when
`stps/stp-template/` is untouched, verify that the PR:

- does not silently remove a required structure rule, section, or field/item not listed as
  conditional above — a rename or a documented replacement is allowed, an unexplained deletion is
  not
- when it changes structure (such as adding, renaming, reordering, or removing a section, numbered
  subsection, checklist item, metadata field, field inside a checklist item, or Section III key) or
  shared rule guidance, updates all four rule-copy files — `AGENTS.md` (this section),
  `docs/stp-guide.md`, `.coderabbit.yaml` (the structure and rule-copy blocks), and the
  `extra_instructions` in `.pr_agent.toml` — plus the affected template(s)
  (`stps/stp-template/stp.md` and `stps/stp-template/child-stp.md`, both where the item or rule
  applies) whenever STP structure, template fields, or the templates' top rule notice are affected,
  in the same PR, so no copy drifts

A typo, wording, or comment-only edit in a template or rule-copy file that leaves fields and shared
rules unchanged is exempt: it needs no rule-copy update and must not be flagged for one.

**Already-merged STPs are exempt** (see also Content Quality Rules). Template rules are not
retroactively enforced. The exemption is per entry, not per section: entries a PR adds or modifies
follow the current template, and legacy entries the PR leaves alone keep the shape they were
approved with. Re-shaping a legacy entry onto the current template is exactly that required update —
renaming its fields to the current names is the re-shape, not a structure change, and is not
CRITICAL. Only divergence from the **current** template counts.

---

## Section-by-Section Review Checklist

### Metadata & Tracking

- [ ] Enhancement(s) links to a VEP, design doc, or HLD (not "N/A" without justification)
- [ ] Feature Tracking links to the feature-level Jira
- [ ] Epic Tracking links to the feature tracking epic (not the QE Jira)
- [ ] Feature Maturity lists each phase with its target version using the structured format:
  `DP: [version or N/A]`, `TP: [version or N/A]`, `GA: [version]`.
  Standard maturity phases: **Dev Preview (DP)**, **Tech Preview (TP)**, **General Availability (GA)**.
  A typical progression is DP → TP → GA across releases (e.g., DP in 4.22, TP in 4.23, GA in 5.0).
  The STP always targets GA; it must clearly state which intermediate phases (DP/TP), if any, its phase tags refer to.
  See `docs/testing-maturity-guide.md` for phase-specific coverage expectations.
- [ ] QE Owner(s) listed with name and contact
- [ ] Owning SIG and Participating SIGs are correct
- [ ] Document Conventions defines only feature-specific terms, not standard ones
  (VM, PVC, CDI, etc. are known to all reviewers — do not define them)
- [ ] Document Conventions uses a bulleted list with one term per line, not inline comma-separated text
- [ ] Reviewer should follow the linked feature request and tracking epic
  to verify:
  - Requirements in the STP align with the feature request definition
  - Acceptance criteria cover the scope defined in the feature epic
- [ ] VEP and design doc links are present and the STP content
  is consistent with those sources

### Feature Overview

- [ ] 2-8 sentences maximum
- [ ] Describes what the feature does from the user's perspective
- [ ] Explains why it matters to customers
- [ ] No implementation details (no internal API fields, no internal component names); documented
  user-facing objects the user must create or edit may be named (see Core Principle 1)
- [ ] For multi-phase features (Dev Preview → Tech Preview → GA), states how the test
  scope relates to the phases
- [ ] Claims made in the Feature Overview (e.g., "isolated," "secure," "non-disruptive,"
  "seamless") must have matching acceptance criteria and test scenarios. If the feature
  doesn't test a claim: remove the claim from the Overview, document it in Out of Scope
  with Rationale and Sign-off (Quality Owner or Product Manager, name), or reference existing coverage
  elsewhere (do not use Out of Scope for work already covered by other teams/suites).

**Common rejection reasons:**
- Feature Overview makes claims ("hardware-isolated," "safe multi-tenant") with no matching
  acceptance criteria or test scenarios, and without documenting the gap in Out of Scope
  with Rationale and Sign-off (Quality Owner or Product Manager)
- Feature Overview describes internal system changes instead of user capabilities

### I.1 — Requirement & User Story Review

- [ ] All checklist items have checkboxes marked `[x]` with content filled in, or are left `[ ]`
  with the reason recorded in the item's own lines (as the template instructs)
- [ ] Requirements are specific and testable — each names a behavior **and** the condition it must
  hold under, and does not repeat the Feature Overview ("Support migration" is not a requirement)
- [ ] *Value* states the customer cost of *not* having the feature (broken workflow, unmet SLA,
  paid-for workaround) — not a list of product capabilities
- [ ] Customer use cases are in user story format ("As a [role], I want [action], so that [benefit]")
- [ ] Use cases name a concrete role a customer would recognize (VM owner, cluster admin, SRE),
  not a generic "user", and each maps to a Section III scenario, to named existing regression
  coverage in Test Strategy, or to a signed-off Out of Scope or Test Limitation entry
- [ ] Acceptance criteria are individual list items — each is a specific, verifiable pass/fail condition
- [ ] Acceptance criteria describe observable user outcomes, not internal system behavior
- [ ] For features claiming seamless or non-disruptive behavior, acceptance criteria must include
  at least one condition that can *only* pass if disruption never occurred. A criterion that checks
  end-state alone (e.g., "X is present after the operation") is insufficient — it would also pass
  after a disruptive stop-and-restart cycle. The criterion must be one that *would fail* if a
  disrupt-then-restore sequence happened instead of the claimed seamless path.
- [ ] NFRs explicitly address every NFR the template lists, including monitoring and observability, Usability,
  Downtime, Connectivity and Portability
- [ ] NFRs not covered have justification
- [ ] Scalability NFR: if the feature relies on a platform mechanism (e.g., live migration) that
  has existing scale constraints (e.g., cluster-level parallelism limits), those constraints must
  be acknowledged — even if the feature itself introduces no new scale requirements. Saying "no new
  scale requirements" is not sufficient when the underlying mechanism imposes limits.
- [ ] UI NFR: "no UI changes introduced" does not justify dismissing UI testing. The question is
  whether UI testing adds value from a customer perspective. That determination belongs to PM or UX,
  not QE. If the answer is "not needed," it must be reasoned from customer value, not from the
  absence of code changes.

**Common rejection reasons:**
- Acceptance criteria say "feature works" instead of specifying HOW we know it works
- Acceptance criteria for seamless/non-disruptive features only verify end-state — a disrupt-then-restore
  sequence would produce the same passing result
- Requirements repeat the feature overview instead of listing actual D/S Jira requirements
- Requirements are one generic sentence that could describe any feature, with no behavior and no
  condition to test against
- *Value* or use cases list product capabilities instead of customer consequence, or use cases are
  written for an unnamed "user" and trace to no scenario, named existing regression coverage, or
  signed-off Out of Scope / Test Limitation entry
- NFRs section says "N/A" without explaining why each NFR category doesn't apply
- Scalability NFR dismissed as "no new requirements" when the feature depends on a mechanism with
  existing cluster-level scale limits
- UI NFR dismissed with "no UI changes" without PM/UX input on whether testing adds customer value

### I.2 — Feature Limitations

- [ ] Each limitation has a sign-off: `*Sign-off:* [Name]`
- [ ] Limitations are constraints (not scope decisions)
- [ ] If no limitations: `"None — reviewed and confirmed that no feature limitations apply for
  this release."` (or `"None — reviewed and confirmed that no SIG-specific feature limitations
  apply"` in a child STP) above `*Sign-off:* [Name]`
- [ ] Open bugs that affect the feature are listed with Jira links

**Common rejection reasons:**
- "None identified" without sign-off confirmation
- Test limitations listed here instead of in Section II.1
- Out-of-scope decisions listed here instead of in Section II.1

### I.3 — Technology and Design Review

- [ ] All items use `[x]` checkboxes
- [ ] Developer Handoff describes actual meeting takeaways, not just "meeting conducted"
- [ ] Technology Challenges lists specific challenges and their impact on testing
- [ ] API Extensions mentions only user-facing APIs — no internal component APIs
- [ ] Topology Considerations specifies cluster requirements and impact on test design
- [ ] Topology Considerations describes cluster and network topology — not internal resource creation
- [ ] If the feature (or a child STP's SIG scope) touches Windows guest-facing areas (see
  "Windows Considerations" in docs/stp-guide.md), confirm Technology Challenges evaluated the
  Windows guest divergence risks, described in user-facing terms per Core Principle 1. A child STP
  may state "None — covered by the parent STP" when the parent STP's Technology Challenges already
  evaluates those risks — verify that parent coverage

**Common rejection reasons:**
- Developer Handoff is a single generic sentence with no substance
- API Extensions lists 10+ internal API fields (belongs in design doc, not STP)
- Technology Challenges mentions implementation mechanisms instead of testing impact
- Technology Challenges for a feature touching Windows guest-facing areas (see "Windows
  Considerations" in docs/stp-guide.md) omit Windows guest divergence risks — including a child
  STP claiming "None — covered by the parent STP" when the parent STP does not evaluate them

### II.1 — Scope of Testing

**Testing Goals:**
- [ ] Written from end-user perspective ("Deploy a VM from..." not "Verify DataImportCron creates...")
- [ ] Each goal has priority: P0 (blocks GA), P1 (required for coverage), P2 (nice-to-have);
  an optional phase tag (e.g. `[P0][TP]`) is allowed when a goal must also pass at an intermediate phase
- [ ] Goals are SMART: Specific, Measurable, Achievable, Relevant, Verifiable
- [ ] Distinguish between new functional tests and regression tests
- [ ] If regression goals are included in Testing Goals, they identify which SIG test suites
  run on the feature cluster. Regression testing is primarily documented in Test Strategy (II.2),
  and regression tests are NOT included in the Test Scenarios section (III).
- [ ] Each P0 functional goal's negative/failure path (e.g., "what happens if migration fails?",
  "what if the VM starts during the operation?", "what about error handling?") is handled via one of
  three mutually exclusive outcomes:
  1. a new negative/failure-path Testing Goal with a matching Section III scenario, OR
  2. named existing regression coverage in Test Strategy (II.2), never marked Out of Scope — in a
     child STP, pair it with a plain-prose `[P0]` negative/failure-path Testing Goal naming the
     existing SIG test suite and referencing Test Strategy (II.2) instead of Section III (no extra
     bracket tag such as `[Regression]` or bold `Regression:` prefix); in a feature/parent STP,
     naming the suite under Regression Testing in II.2 suffices and a regression Testing Goal in
     II.1 is optional (if included, the same plain-prose form referencing II.2), OR
  3. an Out of Scope entry with Rationale and Quality Owner or Product Manager sign-off
     ("considered" alone is insufficient) — unless it is also an Acceptance Criterion, which cannot
     be moved to Out of Scope and must be tested (via a Section III scenario or named existing
     regression coverage in Test Strategy (II.2)).
- [ ] Goals are ordered by priority (P0 first, then P1, then P2); phase tags do not change the ordering
- [ ] Testing goals are fully actionable: they name all configuration dimensions needed to implement
  the test (e.g., for networking: both the binding type and the CNI in use). A goal that names
  only one dimension leaves test authors to guess the rest.
- [ ] Test scenarios that validate behavior *after* a feature operation has completed and the system
  has reached a stable state (e.g., "verify behavior after upgrade", "verify VM is migratable after
  feature completes") require explicit justification. Once stable, the system typically cannot
  distinguish how it arrived there. Such scenarios must name a concrete mechanism by which the
  feature's prior execution would produce a different outcome than a baseline reaching the same state.

**Out of Scope:**
- [ ] Each item has Rationale and a Quality Owner or Product Manager Sign-off with a name
- [ ] Items are decisions QE made (not constraints imposed on QE — those are Test Limitations)
- [ ] Format per template: `- **Item** / *Rationale:* / *Sign-off (Quality Owner or Product Manager):*`
- [ ] Items are genuinely out of scope — if already tested elsewhere,
  document as existing coverage, not out of scope

**Test Limitations:**
- [ ] Each limitation has sign-off: `*Sign-off:* [Name]`
- [ ] Items are constraints imposed on QE (not decisions QE made — those are Out of Scope)

**Common rejection reasons:**
- Testing goals use implementation language ("verify boot sources are provisioned")
  instead of user language ("deploy a VM from each available boot source")
- Out of Scope items have `[Name]` placeholder instead of actual sign-offs
- Regression tests mixed with new functional tests in Testing Goals without naming the existing
  SIG test suite and referencing Test Strategy (II.2) — a plain-prose regression-coverage goal
  naming the SIG test suite and referencing II.2 is permitted (and required in a child STP when
  existing regression coverage satisfies a P0 functional goal's negative/failure path), not a
  finding
- Missing priority levels on goals
- Testing goal names only one configuration dimension (e.g., binding type) when others are required
  (e.g., CNI) to make the goal implementable
- Test scenario added for post-stable-state behavior without justifying why the feature's
  execution history would produce a different outcome than baseline
- No negative or failure-path coverage for P0 functional goals — only happy-path coverage, with
  neither a negative/failure-path Testing Goal with a matching Section III scenario, nor named
  existing regression coverage in Test Strategy (II.2) (paired in a child STP with a plain-prose
  [P0] negative/failure-path Testing Goal naming the existing SIG test suite and referencing II.2;
  optional in a feature/parent STP), nor an Out of Scope entry with Rationale and Quality Owner or
  Product Manager sign-off (or moving an Acceptance Criterion to Out of Scope)

### II.2 — Test Strategy

- [ ] All testing types are addressed (checked or unchecked with justification)
- [ ] Every testing type from the template's Test Strategy section is present (Functional, Automation, Regression, Self-Validation,
  Performance, Scale, Security, Usability, Monitoring, Compatibility, Upgrade, Dependencies,
  Cross Integrations, Cloud Testing)
- [ ] Unchecked items without details = incomplete review — flag this
- [ ] Self-Validation: if the feature introduces core operational scenarios, confirm whether
  any new tests should be included in the self-validation test package
- [ ] Usability Testing: if checked, must describe what QE tests (not "UI team owns it")
- [ ] If UI team owns UI testing, uncheck Usability and note in details
- [ ] Monitoring: explicitly state whether alerts/metrics are required
- [ ] Security: if Security NFR or Security Testing makes specific security claims
  (e.g., "prevents command injection," "restricts access to authorized commands"),
  a matching Testing Goal (II.1) and Section III scenario must exist. Vague security
  claims without test coverage create false confidence.
- [ ] Upgrade Testing: even if N/A, confirm the upgrade path was evaluated
- [ ] Performance/Scale: even if deferred, document the consideration and plans
- [ ] UI: if the feature has UI work, document who tests it (QE or UI team) with Jira link
- [ ] Compatibility Testing (Windows / guest OS): if the feature (or a child STP's SIG scope)
  touches Windows guest-facing areas (see "Windows Considerations" in docs/stp-guide.md),
  verify **Windows guest coverage** was explicitly evaluated with one of the sanctioned
  outcomes listed there, keeping all written STP prose
  (Details, Out of Scope Rationale, Goals, Scenarios) user-facing per Core Principle 1.
  Multi-SIG delegation — "Covered by parent STP" / "Covered by [SIG name]" in a child STP,
  "Covered by [child STP / SIG name]" in a multi-SIG parent STP — is valid only when the
  referenced STP documents a sanctioned Windows outcome; verify that coverage.
  Flag silent omission of Windows, a bare `"tested on Linux/Fedora/RHEL"` dismissal, or an
  unsigned *Details* waiver on a guest-facing area unless a sanctioned outcome applies.
  Note: a guest-OS-agnostic explanation in the Compatibility Testing details is valid only
  when the feature does not touch Windows guest-facing areas
- [ ] If any testing type's details state something "must be verified/tested/validated,"
  a corresponding Testing Goal (II.1) and Section III scenario must exist. Claims in
  Test Strategy that aren't backed by goals/scenarios are empty promises.
- [ ] Test Strategy details describe what is tested and how — not QE internal processes
  (triage workflows, bug filing conventions, defect classification). Keep process
  documentation in QE runbooks, not STPs.

**Common rejection reasons:**
- Usability checked but details say "UI team covers this" (contradictory)
- Items marked N/A without justification
- Upgrade Testing marked N/A without confirming upgrade path was considered
- Test Strategy details claim something "must be verified" but no Testing Goal or scenario covers it
- Feature touches Windows guest-facing areas (see "Windows Considerations" in docs/stp-guide.md)
  but Windows guest coverage is omitted or dismissed (e.g., "tested on Linux" or an unsigned
  claim in Details) without a sanctioned outcome from docs/stp-guide.md — including delegation
  ("Covered by parent STP" / "Covered by [SIG name]" / "Covered by [child STP / SIG name]")
  where the referenced STP does not document a sanctioned Windows outcome

### II.3 — Test Environment

- [ ] All fields filled or marked N/A (no empty fields)
- [ ] OCP and OpenShift Virtualization versions are explicit (exact versions
  preferred; qualified ranges like "4.22 and later" are acceptable)
- [ ] Storage class specified (not generic)
- [ ] Platform specified (Bare metal, AWS, etc.)
- [ ] Special Configurations documented if non-standard

### II.3.1 — Testing Tools & Frameworks

- [ ] Only lists NEW or non-standard tools
- [ ] Standard tools (pytest, etc.) are NOT listed
- [ ] CI/CD: if a special Jenkins job or lane is needed, document it

### II.4 — Entry Criteria

- [ ] At minimum: requirements approved + test environment configured
- [ ] Feature-specific entry criteria added where applicable
- [ ] Items marked `[x]` when completed, `[ ]` when pending; a "None" feature-specific entry
  criterion is also marked `[x]` (recording that the question was answered), whereas real pending
  blockers stay `[ ]`.

### II.4.1 — Cross-Section Consistency

Reviewers must verify these cross-references between sections:

- [ ] Entry Criteria completion status (`[x]` vs `[ ]`) matches Dependencies and Test Limitations
  — do not mark entry criteria complete if Dependencies or Test Limitations describe the same
  item as a blocker
- [ ] Testability claims ("all requirements testable through existing suites") align with
  Automation Testing (II.2) and Section III — if new automation is required, Testability
  must say so
- [ ] Out of Scope "None" must be consistent with Test Strategy exclusions — if any testing
  type explicitly skips coverage (e.g., Cloud Testing says "no dedicated cloud scenarios"),
  that exclusion belongs in Out of Scope, not hidden in Test Strategy details
- [ ] Security/Monitoring claims in Test Strategy (II.2) must have matching Testing Goals
  in II.1 and Section III scenarios (see II.2 Security and must-be-verified rules)

### II.5 — Risks

- [ ] ALL standard risk categories are addressed — Timeline/Schedule, Test Coverage, Test Environment,
  Untestable Aspects, Resource Constraints, Dependencies, and Other — and no category is dropped
  where the template keeps it: a feature STP keeps all 7 categories, while a child STP omits
  categories with no SIG-specific risk (collapsing Section II.5 to `"None beyond the parent STP"`
  when none apply) and keeps the exact standard category heading and full fields whenever a
  SIG-specific risk exists (see "Multi-SIG Features and Child STPs" in `docs/stp-guide.md`)
- [ ] "Other" category is present in feature STPs (and in child STPs when a SIG-specific risk does
  not fit the six categories above), holding risks that don't fit the standard categories — or
  `None — [why]` in a feature STP when nothing fits it
- [ ] When a risk exists: full entry required — Risk description, Mitigation strategy, Sign-off,
  and the category-specific supplemental field:
  *Estimated impact on schedule* (Timeline/Schedule),
  *Areas with reduced coverage* (Test Coverage),
  *Missing resources or infrastructure* (Test Environment),
  *Current capacity gaps* (Resource Constraints),
  *Dependent teams or components* (Dependencies),
  *Alternative validation approach* (Untestable Aspects)
- [ ] When no risk exists in a category that stays in the STP: the shape is explicit — `Risk` reads
  `None — [why]`, `Mitigation` gives the matching justification (not just "N/A"), and the category's
  supplemental field and `Sign-off` line are dropped
- [ ] Mitigations are specific and actionable (not "we will address this")

**Common rejection reasons:**
- All risks marked N/A (unrealistic — every feature has some risk)
- Missing sign-off on risk entries where a real risk is described
- Mitigation says "N/A" without explaining why no mitigation is needed
- Vague mitigations without specific actions
- Missing risk categories entirely

### III — Test Scenarios & Traceability

- [ ] Every scenario has a Jira Requirement ID (not "[TBD]").
  Multiple scenarios may reference the same requirement ID, but the Section III structure must follow
  the template.
- [ ] Requirement summaries use user story format ("As a [role], I want...")
- [ ] Each scenario states its Tier (1, 2, or 3) in the scenario line, as in the template, and a Priority
  (P0/P1/P2, optionally with a phase tag)
- [ ] Every non-regression Testing Goal from Section II.1 has a matching scenario here; regression goals
  refer to their coverage in Test Strategy (II.2)
- [ ] Every Acceptance Criterion from Section I.1 is covered by a scenario here, or by named existing
  regression coverage in Test Strategy (II.2)
- [ ] Granularity: if one scenario can fail while another passes, they are separate items
- [ ] Scenario descriptions include observable pass criteria — not just "verify X works correctly."
  Define what "correctly" means (e.g., "metrics are non-zero and consistent with the observed
  migration workload," not "metrics are reported correctly")
- [ ] Scenario expected outcomes are correct — especially for security-sensitive operations.
  A scenario that expects success for a path-traversal input or injection payload validates
  a vulnerability as correct behavior. Verify the expected result matches the feature's
  intended security posture.
- [ ] Regression tests are NOT listed here (they belong in Test Strategy)

**Tier classification:**
- **Tier 1**: Single feature, isolated — API validation, basic CRUD, single operation
- **Tier 2**: End-to-end user workflows, multi-feature integration, upgrade paths
- **Tier 3**: Extended validation — tests with higher execution cost (longer runtime, heavier resource usage, or complex setup) that typically run in dedicated test cycles rather than standard CI lanes

**Common rejection reasons:**
- All requirement IDs are "[TBD]" — blocks approval
- Test scenarios describe implementation ("verify DataSource creation") instead of
  user outcomes ("verify VMs can be created from architecture-specific boot sources")
- Missing tier or priority
- Scenarios don't map back to acceptance criteria
- Scenario descriptions use unmeasurable language ("works correctly," "reported correctly")
  without defining observable pass criteria
- Scenario expects the wrong outcome (e.g., success for a path-traversal input that should
  be rejected) — a test with the wrong expected result validates bugs as features

### IV — Sign-off and Approval

- [ ] Sign-off lists at least one person per function required by the template
  (Feature Owner, Quality Owner, Product Manager), each with name and GitHub handle
- [ ] No placeholder text remaining

---

## Multi-SIG Features

When an STP spans multiple SIGs:

- All participating SIGs must be listed and must have confirmed their test scope
- Child STPs (per-SIG) should NOT duplicate the parent STP — they cover the SIG-specific part of it
  and add scope, never fields
- Each SIG's regression responsibility must be explicitly documented
- Cross-SIG test scenarios (e.g., cross-architecture VM connectivity) must have a clear owner

### Directory Structure

Multi-SIG features use a **feature directory** under the owning SIG:

```text
stps/<owning-sig>/<feature-name>/
├── stp.md              ← parent STP (owned by the feature's primary SIG)
├── <sig-name>.md       ← child STP per participating SIG
└── ...
```

Example — multi-arch feature owned by sig-iuo with 4 participating SIGs:

```text
stps/sig-iuo/multiarch/
├── stp.md
├── network.md
├── storage.md
├── virt.md
└── infra.md
```

**Rules:**

- The parent STP (`stp.md`) defines the overall scope, requirements, and acceptance criteria
- Each child STP covers only the participating SIG's test scope — goals, scenarios, and risks
  specific to that SIG
- Child STPs should follow the child STP template (`stps/stp-template/child-stp.md`)
- Child STPs reference the parent for shared context (Feature Overview, requirements, acceptance
  criteria) — they do NOT repeat it
- The feature directory may include an `OWNERS` file listing reviewers from all participating SIGs
- Single-SIG features do NOT use a feature directory — place the STP directly under `stps/<sig>/`

### Child STP Review Checklist

Intentional differences from the parent STP are listed under "Multi-SIG Features and Child STPs" in
`docs/stp-guide.md`. Review the child STP against that list instead of re-deriving it here.

Feature-wide Test Environment (II.3) and Entry Criteria (II.4) are owned by the parent STP: the
parent's required environment fields and minimum entry criteria do not apply to a child STP. Any
SIG-specific Entry Criteria in a child STP (II.4) use `- [ ]` / `- [x]` checkboxes (`[x]` when met
or answered `"None — covered by the parent STP"`, `[ ]` while pending). In Metadata, `Parent STP`
must link to the parent STP and `SIG` must name the SIG the child covers.

- [ ] Parent STP lists all child STPs in the feature directory with links
- [ ] Child STP follows the child STP template (`stps/stp-template/child-stp.md`)
- [ ] Child STP does NOT duplicate Feature Overview, requirements, or acceptance criteria from parent
- [ ] Child STP defines only the participating SIG's test scope, scenarios, and risks
- [ ] When a child STP is added to a feature directory that already has a parent STP,
  verify the parent is updated to include the new child
- [ ] When a parent STP is added to a feature directory that already contains child STPs,
  verify the parent lists all existing children

---

## Content Quality Rules

### DO
- Write from the user's perspective ("As a VM admin, I want to...")
- Use specific, verifiable language in acceptance criteria
- Provide rationale for every out-of-scope item
- Link every test scenario to a Jira requirement
- Clearly separate: Feature Limitations | Test Limitations | Out of Scope | Risks
- Use the current template format for STPs being added or modified in the PR
  (do not retroactively enforce on already-merged STPs —
  see [Template Structure Compliance](#template-structure-compliance))
- Fill the template exactly as defined — every section, checklist item, metadata field, and
  scenario key keeps its template name, shape, and position (see [Template Structure Compliance](#template-structure-compliance))
- Put content that has no matching field as free prose inside an existing field (no new bullet,
  label, `Key: value` line, table, or HTML element), or outside the
  STP (design doc, VEP, tests repository) — never in a new field
- Remove all template HTML comments and example text before submitting
- Handle each P0 functional goal's negative/failure path via a negative/failure-path Testing Goal
  with a matching Section III scenario, named existing regression coverage in Test Strategy (II.2)
  (in a child STP paired with a plain-prose regression-coverage negative `[P0]` Testing Goal
  referencing II.2, while in a feature/parent STP naming the suite there suffices — never Out of
  Scope), or an Out of Scope entry with Rationale and Quality Owner or Product Manager sign-off
  (unless it is also an Acceptance Criterion, which cannot be moved to Out of Scope)
- Document what is NOT tested with explicit sign-off — anything untested must be visible
- Order testing goals by priority (P0 first)

### DON'T
- Use implementation terms (internal API field names, internal component names), other than documented
  user-facing objects the user must create or edit
- Leave template placeholder text ("[Add details]", "[Name]", "[TBD]")
- Mark all risks as N/A
- Mix constraint categories (limitations vs. out-of-scope vs. risks)
- List standard tools in Testing Tools section
- Define standard acronyms in Document Conventions (VM, PVC, CDI are known)
- Repeat the Feature Overview in the Requirements section
- Leave completed or applicable checklist items unchecked (leaving `[ ]` is only valid when the
  item's lines explain why it is N/A, incomplete, or pending)
- List items as "Out of Scope" when they are already covered by existing tests or other teams
- Describe Topology Considerations in terms of internal resource creation — use cluster/network topology only
- Include QE internal process language in Test Strategy (triage, bug filing, defect classification)
- Submit child STPs that duplicate content from the parent STP
- Add, rename, reorder, or remove a template item in an STP — or let an STP change depend on a
  structure change made in the same PR; propose the structure change separately instead

---

## Formatting Rules

- Follow `.markdownlint.yaml` configuration
- Code blocks must specify language (MD040)
- Images must have alt text (MD045)
- No multiple consecutive blank lines
- Trailing whitespace will be removed by pre-commit hooks
- Files must end with a newline
- Inline HTML is permitted in general repository docs where `.markdownlint.yaml` allows it, but
  content-bearing HTML elements are not allowed inside filled STP fields (see
  [Template Structure Compliance](#template-structure-compliance))

---

## Review Severity Levels

| Level | Meaning | Action |
|-------|---------|--------|
| **CRITICAL** | Blocks approval. Missing traceability, empty sign-offs, contradictions, template structure changes in an STP | Must fix before merge |
| **HIGH** | Template non-compliance, incomplete sections, vague content | Must fix before merge |
| **MEDIUM** | Formatting issues, minor content improvements | Should fix |
| **LOW** | Style suggestions, optional enhancements | Nice to have |
