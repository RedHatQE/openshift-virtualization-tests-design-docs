# AI Review Guide for STP Pull Requests

This document is a review checklist for AI review tools (CodeRabbit, Claude Code) working on STPs
in this repository. It is an index and a review workflow, not a source of rules: the STP structure, format
and content requirements are defined by the template (`stps/stp-template/stp.md`), and purpose and process
are described in `docs/stp-guide.md`, which also holds the shared reference definitions ("Constraint
Categories", "Windows Considerations"). When this checklist and the template differ, the template is right and
this checklist needs fixing.

Evaluate new and edited STPs against the current template and guide. Existing STPs do not have to comply
with updated guidelines and templates. For merged STPs still under refinement, recommend the new format
rather than requiring it.

## Review Personas

Nine reviewer personas for STP pull requests live in the
[review personas README](./docs/review-personas/README.md). The six `sections/` personas partition the
checklist below by review focus and file defects; the three `roles/` personas — Feature Owner, Quality
Owner, Product Manager — file the stakeholder decisions and sign-off questions the template requires.
Four rules belong to roles alone: `feature-owner` files `II.3` environment feasibility (defect) and
decides requirement-versus-reality (decision); `quality-owner` files falsifiability/stability and
Tier 2 over-testing (defects). The Product Manager owns no defect check of its own — it owns the
product-commitment, waiver and accepted-risk decisions the other findings force on it.

The automated reviewers configured in `.coderabbit.yaml` and `.pr_agent.toml` apply this checklist to
the diff; personas are hand-run by a human reviewer. The procedure — the prompt, the base-branch rule,
the report format, the ownership tables — lives only in
[the review personas README](./docs/review-personas/README.md).

---

## Core Principles

1. **User perspective only** — STPs describe what users experience, not how the system works internally.
   No internal API field names, internal component references, or implementation mechanisms.
   User-facing objects that the user must create or edit (for example a resource kind or feature gate
   named in the feature's documentation) may be named; explain them in Document Conventions.
2. **Every claim needs evidence** — sign-offs, Jira links. No empty placeholders in approved STPs.
3. **Distinguish constraint categories** — Feature Limitations, Test Limitations, Out of Scope, and Risks
   are distinct concepts. Never mix them.
   See the "Constraint Categories" section of `docs/stp-guide.md` for definitions.
4. **Traceability is mandatory** — every test scenario must map to a Jira requirement ID with tier and priority.
5. **Concise and actionable** — no walls of text, no template boilerplate left in, no vague statements.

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
- [ ] QE Owner(s) listed with name(s) (contact optional)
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
- [ ] Every value claim kept in the Feature Overview (e.g., "isolated", "secure", "non-disruptive",
  "seamless", "safe multi-tenant") must have a falsifiable Section I.1 acceptance criterion (one that
  would fail when the claim is violated; for **child STPs**, this criterion may live in either the
  child's `I.1` or the parent STP's `I.1` — flag only when neither defines one) and matching test
  coverage in Section III or named existing regression coverage in Test Strategy (II.2). If the
  feature does not test a claim, remove the claim from the Feature Overview — there is no Out of
  Scope exemption for an untested overview claim.

**Common rejection reasons:**
- Feature Overview makes claims ("isolated", "secure", "non-disruptive", "seamless", "safe multi-tenant")
  with no falsifiable Section I.1 acceptance criterion (for **child STPs**, in neither the child's `I.1`
  nor the parent STP's `I.1`) and matching test coverage in Section III or named existing regression
  coverage in Test Strategy (II.2) — untested claims must be removed from the Feature Overview rather
  than moved to Out of Scope
- Feature Overview describes internal system changes instead of user capabilities

### I.1 — Requirement & User Story Review

- [ ] All checklist items have checkboxes marked `[x]` with content filled in
- [ ] Requirements are listed as specific, testable items — not a repetition of the Feature Overview
- [ ] Customer use cases are in user story format ("As a [role], I want [action], so that [benefit]")
- [ ] Acceptance criteria are individual list items — each is a specific, verifiable pass/fail condition
- [ ] Acceptance criteria describe observable user outcomes, not internal system behavior
- [ ] For retained Feature Overview or in-scope seamless/non-disruptive claims, acceptance criteria
  must include at least one condition that can *only* pass if disruption never occurred (for **child
  STPs**, the matching falsifiable Section `I.1` acceptance criterion may live in either the child's
  `I.1` or the parent STP's `I.1` — flag only when neither defines one). A criterion that checks
  end-state alone (e.g., "X is present after the operation") is insufficient — it would also pass
  after a disruptive stop-and-restart cycle. The criterion must be one that *would fail* if a
  disrupt-then-restore sequence happened instead of the claimed seamless path. (Use cases
  that are not an Acceptance Criterion (and not the sole backing for a retained Feature Overview
  value claim) may instead be recorded as either a
  signed Out of Scope entry with Rationale and Quality Owner or Product Manager sign-off, or a signed
  Test Limitation entry when a constraint imposed on QE per `docs/stp-guide.md` prevents testing
  them; never waive retained Feature Overview claims or Acceptance Criteria.)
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
- Acceptance criteria for retained Feature Overview or in-scope seamless/non-disruptive claims only
  verify end-state — a disrupt-then-restore sequence would produce the same passing result (use
  cases that are not an Acceptance Criterion (and not the sole backing for a retained Feature
  Overview value claim) may instead be covered by a
  signed Out of Scope entry (with Rationale and Quality Owner or Product Manager sign-off) or,
  when a constraint imposed on QE per `docs/stp-guide.md` prevents testing them, a signed
  Test Limitation entry; retained Feature Overview claims and Acceptance Criteria cannot be waived)
- Requirements repeat the feature overview instead of listing actual D/S Jira requirements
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
- [ ] Every P0 functional goal handles its negative/failure path (e.g., "what happens if migration fails?",
  "what if the VM starts during the operation?", "what about error handling?") via at least one of
  three cases: (a) a negative or failure-path Testing Goal with a matching Section III
  scenario; (b) a named existing regression suite in II.2 covering the failure path (child STP:
  paired with a [P0] negative or failure-path regression Testing Goal in II.1 naming the existing
  SIG test suite that covers the failure path and referring to II.2 Regression Testing); or (c) — only
  when the P0 goal is NOT also an Acceptance Criterion — a signed-off Out of Scope entry (Quality
  Owner or Product Manager). A P0 goal that is also an Acceptance Criterion cannot use Out of Scope
  and must be tested via a Section III scenario or named existing regression coverage in II.2.
  "Considered" alone is insufficient.
- [ ] Goals are ordered by priority (P0 first, then P1, then P2); phase tags do not change the ordering
- [ ] Testing goals are fully actionable: they name all configuration dimensions needed to implement
  the test (e.g., for networking: both the binding type and the CNI in use). A goal that names
  only one dimension leaves test authors to guess the rest.
- [ ] Test scenarios that validate behavior *after* a feature operation has completed and the system
  has reached a stable state (e.g., "verify behavior after upgrade", "verify VM is migratable after
  feature completes") require explicit justification. Once stable, the system typically cannot
  distinguish how it arrived there. Such scenarios must name a concrete mechanism by which the
  feature's prior execution would produce a different outcome than a baseline reaching the same state.
- [ ] A user-visible default or feature-gated state the STP states or implies is covered by a Testing
  Goal or named existing regression coverage in II.2 — unless waived via a signed-off Out of Scope or
  Test Limitation entry (never when it backs an Acceptance Criterion or retained Feature Overview
  value claim) — except a DP/TP feature gate's disabled state outside explicit safety cases (e.g.,
  disabling the gate while workloads are running) or an uncovered I.1 Acceptance Criterion or retained
  Feature Overview value claim: per `stps/stp-template/stp.md`, DP/TP STPs focus on the gate enabled
  and do not require disabled-gate Testing Goals or Section III scenarios outside those conditions
  (if already covered by named II.2 regression, reference it there); a disabled-gate non-regression
  Testing Goal kept in II.1 anyway still follows the Section III rules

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
- Regression tests mixed with new functional tests in Testing Goals
- Missing priority levels on goals
- Testing goal names only one configuration dimension (e.g., binding type) when others are required
  (e.g., CNI) to make the goal implementable
- Test scenario added for post-stable-state behavior without justifying why the feature's
  execution history would produce a different outcome than baseline
- A P0 functional goal's failure path handled by none of the three allowed cases: no negative or
  failure-path Testing Goal (with matching Section III scenario), no named existing regression suite
  in II.2 — and no Out of Scope entry with Quality Owner or Product Manager sign-off, which is
  allowed only when the P0 goal is not also an Acceptance Criterion (an AC-flagged P0 goal must be
  tested via a Section III scenario or named existing regression coverage in II.2)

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
- [ ] Items marked `[x]` when completed, `[ ]` when pending
- [ ] Every entry criterion is an observable, verifiable pass/fail condition — not a pending decision
  or an unevidenced "ready" gate

### II.4.1 — Cross-Section Consistency

Reviewers must verify these cross-references between sections:

- [ ] Entry Criteria completion status (`[x]` vs `[ ]`) matches Dependencies and Test Limitations
  — do not mark entry criteria complete if Dependencies or Test Limitations describe the same
  item as a blocker
- [ ] Any status, version, CI lane, or configuration — including II.3 Test Environment fields such as
  platform, storage class, or OCP range — stated in one section matches every other mention in the STP
  that describes the same item in the same scope (same scenario, configuration, or version role);
  legitimate differences — e.g., upgrade source vs destination versions, or distinct CI lanes for
  separate scenarios — are not contradictions
- [ ] Testability claims ("all requirements testable through existing suites") align with
  Automation Testing (II.2) and Section III — if new automation is required, Testability
  must say so
- [ ] Out of Scope "None" must be consistent with Test Strategy exclusions — if any testing
  type explicitly skips coverage (e.g., Cloud Testing says "no dedicated cloud scenarios"),
  that exclusion belongs in Out of Scope, not hidden in Test Strategy details
- [ ] Security/Monitoring claims in Test Strategy (II.2) must have matching Testing Goals
  in II.1 and Section III scenarios (see II.2 Security and must-be-verified rules)

### II.5 — Risks

- [ ] ALL standard risk categories are addressed — parent STPs only; child STPs follow the Risk bullet under
  "Multi-SIG Features and Child STPs" in `docs/stp-guide.md` (even if no risk, include Mitigation with brief justification):
  Timeline/Schedule, Test Coverage, Test Environment, Untestable Aspects,
  Resource Constraints, Dependencies
- [ ] "Other" category: kept in parent STPs even when unused, using the no-risk form per
  `stps/stp-template/stp.md`; omitted in child STPs when no SIG-specific risk applies, per
  `stps/stp-template/child-stp.md`
- [ ] When a risk exists: full entry required — Risk description, Mitigation strategy, Sign-off,
  and the category-specific supplemental field:
  *Estimated impact on schedule* (Timeline/Schedule),
  *Areas with reduced coverage* (Test Coverage),
  *Missing resources or infrastructure* (Test Environment),
  *Current capacity gaps* (Resource Constraints),
  *Dependent teams or components* (Dependencies),
  *Alternative validation approach* (Untestable Aspects)
- [ ] When no risk exists: only a short justification in the Mitigation field is needed
  (not just "N/A"); no Sign-off or category-specific supplemental fields are required
- [ ] Mitigations are specific and actionable (not "we will address this")
- [ ] Any risk describing testable product behavior (not test-environment, schedule, or capacity risk)
  has a Testing Goal (II.1) or named coverage — unless covered by a signed-off Out of Scope or Test
  Limitation entry (never when it backs an Acceptance Criterion or retained value claim)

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
- [ ] Requirement summaries use user story format ("As a [role], I want [action], so that [benefit]")
  with a concrete customer role
- [ ] Each scenario states its Tier (1, 2, or 3) in the scenario line, as in the template, and a Priority
  (P0/P1/P2, optionally with a phase tag)
- [ ] Every non-regression Testing Goal from Section II.1 has a matching scenario here; regression goals
  refer to their coverage in Test Strategy (II.2)
- [ ] At least one covering scenario for each non-regression Testing Goal reaches the goal's priority
  (e.g., a P0 non-regression goal is not covered only by P1/P2 scenarios); regression goals are
  excluded from this Section III check, while their named II.2 coverage stays required
- [ ] Every Acceptance Criterion from Section I.1 is covered by a scenario here, or by named existing
  regression coverage in Test Strategy (II.2)
- [ ] For a parent STP, every Customer Use Case from Section I.1 is covered by a scenario here or by
  named existing regression coverage in Test Strategy (II.2), unless it is not an Acceptance
  Criterion (and not the sole backing for a retained Feature Overview value claim), and the
  coverage gap is recorded as a signed Out of Scope entry (with
  Rationale and Quality Owner or Product Manager sign-off) or a signed Test Limitation entry (when a
  constraint imposed on QE per `docs/stp-guide.md` prevents testing it)
- [ ] Granularity: if one scenario can fail while another passes, they are separate items
- [ ] Scenario descriptions include observable pass criteria — not just "verify X works correctly."
  Define what "correctly" means (e.g., "metrics are non-zero and consistent with the observed
  migration workload," not "metrics are reported correctly")
- [ ] Scenarios referencing a baseline, threshold, stable state, or precondition define it inline or by
  explicit reference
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
  (Feature Owner, Quality Owner, Product Manager), each with name and GitHub handle. Two people on one
  function is allowed
- [ ] No placeholder text remaining

---

## Multi-SIG Features

When an STP spans multiple SIGs:

- All participating SIGs must be listed and must have confirmed their test scope
- Child STPs (per-SIG) should NOT duplicate the parent STP — they extend it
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

Test Environment (II.3) and Entry Criteria (II.4) baselines are owned by the parent: the parent-level
field-filled and completion-status checks do not apply to a child STP. In Test Environment (II.3) a child
STP records a plain list item — its SIG-specific environment additions, or the explicit `"None — covered
by the parent STP"` confirmation, with no checkbox. In Entry Criteria (II.4) it records its SIG-specific
entry criteria, or the same confirmation, with honest `[x]`/`[ ]` checkboxes — `[x]` only once met,
`[ ]` while a SIG-specific prerequisite is still pending (per `stps/stp-template/child-stp.md` and the
strategy persona). In
Metadata, the child's own `SIG` field must name the SIG the child covers.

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
  (do not retroactively enforce on already-merged STPs)
- Remove all template HTML comments and example text before submitting
- Handle each P0 functional goal's failure path via at least one of three cases:
  a negative or failure-path Testing Goal with a matching Section III scenario, a named existing
  regression suite in II.2 covering the failure path, or — only when the P0 goal is not also an
  Acceptance Criterion — a signed-off Out of Scope entry (Quality Owner or Product Manager)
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
- Leave checklist items unchecked when content is filled in
- List items as "Out of Scope" when they are already covered by existing tests or other teams
- Describe Topology Considerations in terms of internal resource creation — use cluster/network topology only
- Include QE internal process language in Test Strategy (triage, bug filing, defect classification)
- Submit child STPs that duplicate content from the parent STP

---

## Formatting Rules

- Follow `.markdownlint.yaml` configuration
- Code blocks must specify language (MD040)
- Images must have alt text (MD045)
- No multiple consecutive blank lines
- Trailing whitespace will be removed by pre-commit hooks
- Files must end with a newline
- Inline HTML is allowed for complex formatting
- A relative link must resolve to a file in this repository

---

## Review Severity Levels

| Level | Meaning | Action |
|-------|---------|--------|
| **CRITICAL** | Blocks approval. Missing traceability, empty sign-offs, contradictions | Must fix before merge |
| **HIGH** | Template non-compliance, incomplete sections, vague content | Must fix before merge |
| **MEDIUM** | Formatting issues, minor content improvements | Should fix |
| **LOW** | Style suggestions, optional enhancements | Nice to have |
