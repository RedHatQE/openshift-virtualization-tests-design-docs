# Software Test Plan (STP) Guide

## What is an STP?

A **Software Test Plan (STP)** is a comprehensive document that serves as the overall roadmap for testing a feature or enhancement. It details the scope, approach, resources, and schedule for all testing activities.

The STP is a **mandatory deliverable** for formal QE sign-off and feature acceptance in OpenShift Virtualization.

## Why Do We Need STPs?

### Quality Assurance
- Ensures **systematic coverage** of all requirements (functional and non-functional)
- Provides **clear visibility** of test coverage, required resources, and identified risks
- Documents **untestable aspects** upfront with stakeholder agreement

### Process Alignment
- Aligns QE activities with the OpenShift Virtualization release cycle
- Ensures **automation is merged for GA**
- Creates a shared understanding between Dev, QE, and Product Management

### Risk Management
- Explicitly identifies what **can** and **cannot** be tested
- Requires stakeholder sign-off on untestable functionalities
- Documents mitigation strategies for identified risks

## STP Structure

**The template is the source of truth for the structure and format of an STP:**
[`stps/stp-template/stp.md`](../stps/stp-template/stp.md) (child STPs:
[`child-stp.md`](../stps/stp-template/child-stp.md)). It contains inline instructions for most fields.
This guide does not restate those instructions; it maps the template's parts and explains their purpose and the
process around them. If this guide and the template ever disagree, the template wins and the guide must be
fixed. The one exception is the fixed-structure rule below: it is stated in full here and kept in sync with
the four other copies, so a disagreement between it and a template is a copy-sync defect to fix in all five
copies, not an STP finding.
Shared reference sections in this guide (such as `Constraint Categories` and `Windows Considerations`)
hold the detailed definitions referenced by the templates; the templates remain authoritative for
STP structure and field format.

| Template part | Purpose |
|:--------------|:--------|
| Metadata & Tracking, Feature Overview | Identify the feature (links, maturity, owners) and explain it to a reader who has not seen it before |
| I. Motivation and Requirements Review | The quality interpretation of the feature: requirements, customer value, testability, acceptance criteria, Feature Limitations and the outcome of the design review (Developer Handoff / QE Kickoff). Sign-off confirms that this interpretation is correct and shared |
| II.1 Scope of Testing | Testing Goals (with priority), Out of Scope, Test Limitations |
| II.2 Test Strategy | Which of the listed testing types apply and the high-level approach for each |
| II.3 / II.3.1 Environment, Tools | What the tests need to run; only new or non-standard tools |
| II.4 Entry Criteria | What must be true before testing starts |
| II.5 Risks | Uncertainties, grouped by the template's risk categories, each with mitigation and sign-off |
| III. Test Scenarios & Traceability | Each new scenario traced to a Jira requirement, with tier and priority |
| IV. Sign-off and Approval | Sign-off by at least one person per function (Feature Owner, Quality Owner, Product Manager) |

### The Template Is Fixed

[`stps/stp-template/stp.md`](../stps/stp-template/stp.md) (feature STPs) and
[`stps/stp-template/child-stp.md`](../stps/stp-template/child-stp.md) (child STPs) define both the
section structure **and** the field set. An STP fills the template; it does not extend it. Moved-STP
stubs (`# MOVED` files containing `<!-- STP-MOVED-TO: ... -->`, validated by
`tools/check_stp_moves.py`) and non-STP files under `stps/` (such as `OWNERS` and
`.qualityflow/*.yaml`) are exempt from both the fixed-template structure check and the HTML-comment
rules below.

Not allowed in an STP (feature or child), and blocking on review:

- adding a section, numbered subsection, checklist item, metadata field, field inside a checklist
  item, or Section III key
- renaming or reordering any of those
- removing any of those that is not listed as conditional below
- splitting one field into several, or nesting new keys inside an existing field
- field-shaped content inside a field: a bold or italic label followed by `:` and a value, a
  `Key: value` line, or a table column that behaves like a field. Occasional non-schema prose
  emphasis (such as `**Note:**` starting an explanatory sentence) is allowed, and extra detail must
  be free prose, but repeating a bold/italic `Label:` prefix across sibling entries or using it to
  encode per-entry attributes is a new field (CRITICAL). Template-defined lines that use a term or
  key-value shape — the `Document Conventions` term line (`- **Term** — definition` or
  `- **Term:** definition`) and the template's named NFR category lines (`Category: ...`) — follow
  the template and are not invented fields
- a new group heading inside a section: a standalone bold or italic line, or a heading, that
  introduces a group of items — that is a new subsection

Inside a field value, the bracketed labels the template itself defines stay in a filled field:
`[Jira-ID]` on a Section III entry, `[P0]`/`[P1]`/`[P2]` on a Testing Goal, the optional phase tag on a
goal as `[P0][TP]` or on a scenario as `- *Priority:* P0 [TP]`, and `[Tier N]` (that is `[Tier 1]`,
`[Tier 2]`, or `[Tier 3]`) at the start of `Test Scenario`. Also sanctioned, because the template
itself writes them: Markdown link labels and the checklist markers `[ ]`/`[x]`. Bracketed
placeholders (such as `[version or N/A]` or `[Name]`) are replaced when the field is filled. Any
other bracketed *token acting as a key or label* is a new field.

**Section III has one entry shape.** Each entry is a bullet with the Jira ID bold, the requirement
summary as a user story, then exactly two keys — the tier inline as the first token of
`Test Scenario`:

```markdown
- **[Jira-ID]** — As a [role], I want [action], so that [benefit]
  - *Test Scenario:* [Tier N] [scenario]
  - *Priority:* P0
```

A child STP uses the same shape. A separate `Tier` key, `Test ID`, `Upstream coverage`,
`Downstream required`, `Covered upstream`, `Pending (Tier 2 downstream)` and `Gap resolution` are new
fields.

**Inside a field, only two things are allowed:** plain sentences, and the template's own lines
repeated — nested, or at the same level for the `Document Conventions` term line
(`- **Term** — definition` / `- **Term:** definition`). Any other nested list item, ordered list,
table, or content-bearing HTML element inside a field is a new field (HTML comments are governed by
the rule below).

**Repeating a template line is content, not structure** — extra entry criteria, extra risk
entries, extra scenarios, requirements, criteria, NFRs, or limitations are all allowed. Testing
Goals (`[P0]`/`[P1]`/`[P2]`) are repeatable content rows, so unused priority placeholder lines may
be dropped. Likewise, moving the template's named NFR category lines (`Category: ...`) from
`*Applicable NFRs:*` to `*Non-applicable or uncovered NFRs:*` follows the template — it is neither
a field removal nor an invented `Key: value` field.

**Conditional items — the only permitted omissions:** `Document Conventions` (in both feature and
child STPs); in a feature STP, the supplemental field plus `Sign-off` line of a risk category that
has no risk — such a category reads `None — [why]` in `Risk`, gives the matching justification in
`Mitigation`, and drops the supplemental field and `Sign-off`; and in a child STP, risk categories
with no SIG-specific risk — collapsing Section II.5 to `"None beyond the parent STP"` when no
SIG-specific risks apply (whenever a SIG-specific risk is listed, it keeps its exact standard
category heading from the 7 standard categories and all fields: `Risk`, `Mitigation`, its
category-specific supplemental field where present, and `Sign-off`). Nothing else is optional in a
feature or child STP: template wording like "if applicable", "if needed", or "if separate" never
licenses deleting a labelled field — every field the template shows stays.

Child STPs are held to `child-stp.md`'s own field set, which legitimately has no `Enhancement(s)`,
`Feature Maturity`, `Owning SIG`, `Participating SIGs`, or `Child STPs` field — it carries
`Parent STP` and its own `SIG` instead — and no `Value`/`Use cases` item, and may not add fields
beyond it either.

In a filled STP, HTML comments carry guidance only — never a field, key, or value the visible
document does not show — and they are removed before submitting: a comment carrying a field, key, or
value is CRITICAL structure smuggling, and any other surviving comment is HIGH. This does not apply
to the templates under `stps/stp-template/`, to `AGENTS.md`, to `docs/*.md`, to moved-STP stubs
(`# MOVED` files containing `<!-- STP-MOVED-TO: ... -->`, validated by `tools/check_stp_moves.py`),
or to non-STP files under `stps/` (such as `OWNERS` and `.qualityflow/*.yaml`) — none of those are
filled STPs, so a comment there is never a finding.

If a field is missing or badly shaped, that is a **template change** and needs its own PR to this
repository; STPs adopt the new structure only after that PR merges. A detail that has no matching
field belongs in free prose in an existing field, or outside the STP (design doc, VEP, tests
repository).

**Template and rule-copy PR governance gate:** The same governance gate applies both to template PRs
under `stps/stp-template/` and to rule-only PRs editing `AGENTS.md`, `docs/stp-guide.md`,
`.coderabbit.yaml`, or `.pr_agent.toml` even when `stps/stp-template/` is untouched:

- Do not silently remove a required structure rule, section, or non-conditional field/item — a
  rename or a documented replacement is allowed, an unexplained deletion is not.
- When a PR changes structure (such as adding, renaming, reordering, or removing a section,
  numbered subsection, checklist item, metadata field, field inside a checklist item, or Section III
  key) or shared rule guidance, it must update all four rule-copy files — this guide, the `Template
  Structure Compliance` section of `AGENTS.md`, `.coderabbit.yaml` (the structure and rule-copy
  blocks), and the `extra_instructions` in `.pr_agent.toml` — plus the affected template(s)
  (`stps/stp-template/stp.md` and `stps/stp-template/child-stp.md`, both where the item or rule
  applies) whenever STP structure, template fields, or the templates' top rule notice are affected,
  together in the same PR so no copy drifts. `README.md` and `CLAUDE.md` only point at these rules
  and carry no copy of them.
- A typo, wording, or comment-only edit in a template or rule-copy file that leaves fields and
  shared rules unchanged is exempt: it needs no rule-copy update and should not be flagged for one.

A structure change must not ride along inside an STP PR: flag CRITICAL any PR where an STP change
uses a field, key, or section the same PR adds, renames, or removes in a template, in `AGENTS.md`, in
this guide, in `docs/testing-tiers.md`, in `.coderabbit.yaml`, or in `.pr_agent.toml` — a PR that
changes a rule source and an STP in the same diff must be split. An unrelated typo fix in a template
or rule source is fine.

Consequence for reviewers: a useful-but-unknown field in an STP is a CRITICAL structure violation,
not a suggestion to extend the template. A structure change is reviewed on its own, from the
template PR that introduces it.

**Already-merged STPs keep the shape they were approved with.** Template rules are not retroactively
enforced. The exemption is per entry: entries a PR adds or modifies follow the current template, and
legacy entries the PR leaves alone are not flagged. Re-shaping a legacy entry onto the current
template — renaming its fields to the current names — is that required update, not a structure
change. Only divergence from the **current** template counts. See the checklist in `AGENTS.md`.

### Purpose of Each Part

The template says what to fill in. This section explains why each part exists and when it happens.

**Feature Overview and metadata.** Let a reader who has never seen the feature understand what it is,
why customers need it and how its maturity phases map to releases, and find the tracking links.

**I. Motivation and Requirements Review.** Happens before test planning. It makes sure the requirements are
understood, testable and unambiguous, that acceptance criteria are verifiable, and that the non-functional
requirements listed in the template are considered. Feature Limitations are recorded here as confirmed
product constraints. The critical checkpoint is the Developer Handoff / QE Kickoff meeting, where development
and architecture walk through the design. Its purpose is to find untestable aspects and ambiguous
requirements early, while they are cheap to fix.

**II.1 Scope of Testing.** States what testing is meant to achieve: verify that the feature meets its
requirements, find defects, and assess quality and release readiness. The scope must cover functional and
non-functional requirements and trace back to the user stories from Section I; the user stories drive the
testing priorities. Testing Goals are specific and measurable so that completion can be judged objectively.
Out of Scope and Test Limitations make the gap between what the product can do and what QE verifies visible.

**II.2 Test Strategy.** Decides which testing types apply and the high-level approach for each, including
dependencies on other components, monitoring, impact on other features, guest OS compatibility
(including Windows guests when guest-facing paths are affected — see Windows Considerations below),
and UI. Goals say *what* must be verified; the strategy says *how* and with which types of testing.

**II.3 Test Environment and Tools.** States the virtualization-specific needs up front, so the environment can
be prepared in time; the template lists the fields to fill. Tools are listed only when they are new or
different from standard test infrastructure.

**II.4 Entry Criteria.** The conditions that must hold before test execution starts, such as approved
requirements and design and an environment that can be set up. Feature-specific conditions are added as needed.
Mark items `[x]` when completed, `[ ]` when pending; a "None" feature-specific entry criterion is
also marked `[x]` (recording that the question was answered), whereas real pending blockers stay
`[ ]`.

**II.5 Risks.** Uncertainties that might affect testing, each with a mitigation, grouped by the template's
risk categories. See Constraint Categories below for how risks differ from limitations and Out of Scope.

**III. Test Scenarios & Traceability.** Links the plan to concrete tests: each requirement is traced to its
scenarios so that coverage can be verified. Scenarios stay brief; the test cases themselves live in the test
code or the test management system (for example Jira or Polarion), linked from here where one is used.
Traceability is kept current as tests are implemented, so that Section III is accurate at sign-off.

**IV. Sign-off and Approval.** Records who accepted the plan. Stakeholders approve the STP before test
implementation starts. Feature sign-off is a later milestone, given only when Tier 1 and Tier 2 tests are
defined (Tier 3 where applicable), automation is merged for GA, tests run in the release checklist jobs, and
the documentation is reviewed.

The sign-off functions are:

- **Feature Owner**: the person accountable for the feature from the moment the requirement arrives until GA.
  They don't necessarily do all the work, but they make sure the right work happens, in the right order, by the
  right people, with nothing falling between teams and phases.
- **Quality Owner**: the person accountable for the quality of the feature, both the processes that build quality
  in and the verification that confirms it. They define what "good" means (test strategy, coverage, acceptance
  criteria), design quality in from the start instead of inspecting it at the end, and give the authoritative
  assessment of whether the feature is fit to ship.
- **Product Manager**: the person accountable for defining what gets built and why. They own the product vision
  and roadmap, gather and prioritize requirements from customers, stakeholders and market signals, translate them
  into clear problem statements for the delivery teams, and represent the customer and the business throughout
  the development lifecycle, adjusting priorities and scope as new information emerges; they are the primary
  source of requirements flowing to Feature Owners.

### Multi-SIG Features and Child STPs

When a feature spans multiple SIGs, use a **feature directory** under the owning SIG.
The parent STP defines the overall scope, and each participating SIG contributes a child STP
that covers its specific test scope.

- Start from the child template: [`stps/stp-template/child-stp.md`](../stps/stp-template/child-stp.md)
- Place the child beside the parent, as `stps/<owning-sig>/<feature-name>/<sig-name>.md`

```text
stps/<owning-sig>/<feature-name>/
├── stp.md              ← parent STP
├── <sig-name>.md       ← child STP per participating SIG
└── ...
```

**Parent STP** — defines Feature Overview, requirements, acceptance criteria, and overall coordination.
**Child STPs** — define SIG-specific testing goals, scenarios, strategy, and risks. They reference
the parent for shared context and do NOT duplicate it. A child STP differs from the parent in these ways:

- It omits `Enhancement(s)`, `Feature Maturity`, `Owning SIG`, `Participating SIGs`, `Child STPs`, and
  the `Value` and `Use cases` items of the feature — carrying `Parent STP` and its own `SIG` instead.
- Its Feature Overview describes only the SIG's scope.
- Feature-wide Test Environment (II.3) and Entry Criteria (II.4) are owned by the parent STP (the
  parent's required environment fields and minimum entry criteria do not apply to a child STP). The
  child adds only SIG-specific needs; any SIG-specific Entry Criteria in II.4 use `- [ ]` / `- [x]`
  checkboxes (`[x]` when met or answered `"None — covered by the parent STP"`, `[ ]` while pending).
- It lists only SIG-specific risks and links to the parent for the rest; feature-wide risks belong to
  the parent. In Section II.5, risk categories with no SIG-specific risk are omitted — collapsing to
  `"None beyond the parent STP"` when no SIG-specific risks apply; whenever a SIG-specific risk is
  listed, it uses its exact standard category heading from the 7 standard categories and keeps all
  fields (`Risk`, `Mitigation`, its category-specific supplemental field where present, and `Sign-off`).

All other rules in this guide apply to child STPs unchanged.

Single-SIG features place the STP directly under `stps/<sig>/` without a feature directory.

## Constraint Categories

An STP keeps the following kinds of constraints apart. Never mix them.

| Category | Template location | Meaning | Example |
|:---------|:------------------|:--------|:--------|
| **Feature Limitations** | I.2 | Known product constraint: the product does not support it | "Feature only supports IPv4" |
| **Out of Scope** | II.1 | The product works, but QE decided not to test it | "Windows guests are not tested" |
| **Test Limitations** | II.1 | Constraint imposed on QE that prevents testing something QE wants to test | "No dual-stack cluster available" |
| **Risks** | II.5 | Uncertainty that might affect testing, with a mitigation | "Cluster may not be ready in time" |

Rule of thumb: Feature Limitations and Test Limitations are *known facts* (about the product and about what QE
can test), risks are *uncertainties*, Out of Scope is a *decision*.
Every entry that states a limitation, an exclusion or a risk is signed off. A risk category that stays
in the STP with no risk reads `None — [why]` in `Risk`, gives the matching justification in
`Mitigation` — not a bare "N/A" — and drops the category's supplemental field and `Sign-off` line.
The template shows where each sign-off goes.

## Priority and Tier

**Priority** — the priority levels and the optional phase tag are defined in the template's Testing Goals
section; they apply to testing goals and scenarios alike. See "Phase tag" there before tagging a goal.

**Tier** — see [Testing Tiers](./testing-tiers.md). Every scenario in Section III states its tier.

What each maturity phase (DP, TP, GA) must cover, and how to express it in the STP (Testing Goals,
Test Strategy, Section III scenarios, and constraint sections), is in
[Testing by Feature Maturity](./testing-maturity-guide.md).

## Windows Considerations

Windows guests rely on virtio guest drivers and platform features that can diverge from Linux
guests. When a feature (or a child STP's SIG scope) touches any of these guest-facing risk
areas, its STP must explicitly evaluate Windows guest coverage:

- Virtual networking: virtio networking, secondary networks, NIC hotplug/unplug, offloads/MTU,
  post-migration reconnect
- Storage & online snapshots: virtio storage, disk hotplug/unplug under I/O, NTFS, Windows VSS
  freeze/thaw via Guest Agent
- Compute, hotplug & devices: CPU/memory/device hotplug, memory ballooning, Hyper-V
  enlightenments/timers, PCI topology, vGPU/passthrough
- Firmware, security & bootstrapping: UEFI/Secure Boot, persistent vTPM/EFI state across
  snapshots/clones/migrations, Windows preferences/Sysprep, Guest Agent & virtio driver
  lifecycle
- Live migration: pre-copy/PostCopy convergence and handoff of network, timers, hotplugged
  devices, and vTPM/EFI state

Submitted STP prose stays user-facing: describe the risk and testing impact in user-facing terms
(e.g., "Windows guest driver differences" or observable guest behavior), not internal
implementation code details.

When a feature (or child SIG scope) touches one of these areas, each Windows coverage decision
uses one of the following sanctioned outcomes, placed cleanly without mixing Constraint Categories:

- **Applies**: add user-perspective Testing Goal(s) in II.1 and matching Section III scenario(s) —
  typically [Tier 3] when setup/runtime cost is high (see [Testing Tiers](./testing-tiers.md))
- **Already covered by an existing Windows regression suite**: name the suite under Regression
  Testing in Test Strategy (II.2) — not Out of Scope, and not duplicated in Section III
- **Supported by product but skipped by QE this cycle**: record in Out of Scope (II.1) with a
  user-facing rationale for why the residual risk is accepted this cycle, plus Quality Owner or
  Product Manager sign-off
- **Unsupported by product**: record in Feature Limitations (I.2) with sign-off
- **Blocked by lab/hardware**: record in Test Limitations (II.1) with sign-off
- **Multi-SIG delegation**: state "Covered by parent STP" / "Covered by [SIG name]" (in a child
  STP) or "Covered by [child STP / SIG name]" (in a multi-SIG parent STP) in Compatibility Testing
  *Details* — valid only when the referenced STP documents a sanctioned Windows outcome
  (II.1/III scenarios, a named Windows regression suite, or a signed-off limitation/Out of Scope
  entry) for that area

If the feature (or child SIG scope) does **not** touch any Windows guest-facing area above
(genuinely guest-OS-agnostic, e.g., control-plane or operator-only), state why in Compatibility
Testing *Details* (or "N/A — [reason, when non-guest-facing]" in a child STP) — no sign-off is needed.

When a feature (or child SIG scope) **does** touch any Windows guest-facing area above, do not
silently omit Windows, dismiss it with a bare "tested on Linux/Fedora/RHEL", or waive it with an
unsigned note in *Details* — every coverage decision must use one of the sanctioned outcomes above
(covering Windows in II.1/III or via a named regression suite, delegating to another STP that
documents a sanctioned Windows outcome, or recording a signed-off Out of Scope, Feature
Limitations, or Test Limitations entry).

## Checklist Before Requesting Review

- Template HTML comments and example text removed; no template placeholder text is left (`[Add details]`,
  `[Name]`, `[TBD]`); the `[Tier N]` marker is not a placeholder
- Traceability holds: every non-regression Testing Goal has a Section III scenario, and every acceptance
  criterion is covered by a scenario or by named existing regression coverage in Test Strategy
- Every limitation, exclusion and real risk entry is signed off (see Constraint Categories; a risk
  category with no risk drops its `Sign-off` line)
- Structure matches the template: no section, checklist item, metadata field, field inside a
  checklist item, Section III key, or risk field added, renamed, reordered, or non-conditionally
  removed, and the only
  bracketed keys or labels kept in a filled STP are the ones the template sanctions — its own labels,
  Markdown link labels, and the checklist markers (see "The Template Is Fixed")

## Moving an STP

The canonical STP may move, but its historical paths must remain available as permanent stubs. When moving an STP:

1. Move the canonical STP to the new path.
2. Leave a stub at the old path.
3. Update every existing stub for that STP to point directly to the new canonical path.
4. Never delete historical stubs.
5. The pre-commit hooks validate the move stub before submitting the change.

The validator and its regression tests run as pre-commit-managed Python hooks in both local pre-commit and pre-commit.ci. They validate all existing moved-STP stubs; pre-commit does not inspect deleted paths that are no longer present in the working tree.

Use this format for every historical path:

```markdown
<!-- STP-MOVED-TO: stps/<sig>/<current-file>.md -->

# MOVED

This STP was moved to [the current STP](<relative-link-from-this-stub>.md).
```

The Markdown link is relative to the stub's directory. For a nested stub at `stps/sig-virt/feature/old.md` pointing to `stps/sig-virt/feature/current.md`, use `[the current STP](current.md)`. The target in `STP-MOVED-TO` must be the current canonical file, not another stub. The validator checks that targets exist and stubs are clearly marked.

## STP Lifecycle

### 1. Feature Review (Pre-STP)
- QE owner reviews feature requirements and enhancements
- Confirms testability and value for customers
- Developer Handoff/QE Kickoff meeting

### 2. STP Creation
- QE owner writes the STP
- Documents scope, strategy, environment, risks
- Includes an explicit list of untestable aspects

### 3. STP Review and Approval
- Stakeholders review the STP
- All parties agree to risk associated with untestable aspects
- STP approved before test execution begins

### 4. Test Execution
- Implement test cases based on STP
- Track progress against testing goals
- Update traceability matrix

### 5. Sign-off
- Verify acceptance criteria were met
- Automation merged and running in CI
- QE formally signs off the feature

## Release Cycle Integration

### Enhancement Freeze (EF)
- STP must be written, reviewed, and approved
- Testing cannot begin until requirements/design approved

### Code Freeze (CF)
- **Test automation must be merged for GA**
- Features not landing prior to CF need an exception

## Best Practices

### Early Engagement
- Start QE review immediately when the feature is defined
- Attend Developer Handoff/QE Kickoff meeting
- Identify untestable aspects early

### Clear Communication
- Document assumptions and dependencies explicitly
- Use traceability matrix to prove coverage
- Get stakeholder sign-off on non-goals

### Comprehensive Coverage
- Address both functional and non-functional requirements
- Plan for different test environments and configurations
- Include upgrade and backward compatibility testing

### Automation First
- Plan automation strategy upfront
- Identify which tests will be automated
- Ensure automation is merged before GA

### Risk Transparency
- Document all risks, including untestable aspects
- Get explicit stakeholder agreement on risk acceptance
- Propose mitigation strategies

## Common Pitfalls to Avoid

1. **Late STP Creation:** STP must be approved before testing begins
2. **Unclear Scope:** Non-goals must be explicitly documented with stakeholder sign-off
3. **Missing NFRs:** Don't forget performance, security, monitoring requirements
4. **No Traceability:** Must map requirements to test scenarios
5. **Automation Delays:** Automation must be merged for GA - plan early
6. **Untested Assumptions:** All untestable aspects must be explicitly documented

## External Resources

- [KubeVirt VEPs](https://github.com/kubevirt/enhancements/tree/main/veps)
- [OCP Enhancements](https://github.com/openshift/enhancements/tree/master/enhancements)
