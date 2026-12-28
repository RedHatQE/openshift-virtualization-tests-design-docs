# Openshift-virtualization-tests Test plan

<!-- TEMPLATE RULES (delete all HTML comments before submitting)

- **Keep the structure fixed:** fill in the existing sections, checklist items, metadata fields, and
  Section III keys as shown. Do not add, rename, reorder, or delete fields.
- **Allowed omissions:** `Document Conventions` (when no SIG-specific terms apply), risk categories
  with no SIG-specific risk — collapsing Section II.5 to `"None beyond the parent STP"` when
  no SIG-specific risks apply — and unused `[P0]`/`[P1]`/`[P2]` placeholder goal lines. Whenever a
  SIG-specific risk is listed, keep its exact standard category heading and all fields (`Risk`,
  `Mitigation`, its category-specific supplemental field where present, and `Sign-off`).
- **Repeating lines is allowed:** add as many content lines as needed (requirements, acceptance
  criteria, NFRs, feature or test limitations, out-of-scope items, challenges, APIs, topology items,
  goals, environment requirements, entry criteria, risk entries, scenarios, or terms).
- **No empty or bare answers:** replace every placeholder with real content. When a field does not
  apply, write "None" or "N/A" with a brief reason.
- **Editing an existing child STP?** Update only the entries you touch to match this template; leave
  untouched legacy entries as they are.
- **Need a new field?** Propose it in a separate template PR that updates the template together with
  the review guidance (`docs/stp-guide.md`, `AGENTS.md`, `.coderabbit.yaml`, `.pr_agent.toml`).
  Otherwise, put extra details as plain prose in an existing field or in the parent STP / design doc. -->

## **[Feature Title — SIG-Specific Scope] - Quality Engineering Plan**

### **Metadata & Tracking**

- **Parent STP:** [Parent STP](./stp.md)
- **Feature Tracking:** [Link to the relevant feature in Jira]
- **Epic Tracking:** [Link to the SIG-specific tracking Jira Epic, or "Same as parent"]
- **QE Owner(s):** [Name(s)]
- **SIG:** [sig-xyz — the SIG this child STP covers]

**Document Conventions**
<!-- Optional: if no SIG-specific terms apply, omit both this label and the bullet below.
Otherwise keep the label and repeat the bullet once per term. -->
- **[term]** — [define a term specific to this SIG's scope only]

### **Feature Overview**

<!-- In child STPs: describe this SIG's scope within the parent feature.
Do NOT repeat the parent's Feature Overview. -->

[Describe what this SIG covers within the feature and why it requires separate test planning.]

---

### **I. Motivation and Requirements Review (QE Review Guidelines)**

*This section records the quality interpretation of the SIG's part of the feature. Its purpose is to expose
misunderstandings before testing starts, so reviewers should check it against their own understanding.*

<!-- In child STPs: this section covers only SIG-specific review items.
Feature-wide requirements, acceptance criteria, and NFRs are defined in the parent STP. -->

#### **1. Requirement & User Story Review Checklist**

<!-- **How to complete this checklist:**
1. **Checkbox**: Mark [x] once reviewed — including when answered "None" or "N/A". Leave [ ] only
   when incomplete, and explain why in the bullet(s) directly under that checklist item.
2. Fill in the details under each item. -->

- [ ] **Review Requirements**
  <!-- List the requirements this SIG owns, or "None — all requirements are in the parent STP".
  A requirement states a behavior and the condition it must hold under, so a test can pass or fail
  on it. Give each SIG-specific requirement an identifier — `[req-1]`, `[req-2]`, … — local to this
  child STP (not a Jira key), and repeat the line per requirement. When all requirements live in
  the parent STP, write `- None — all requirements are in the parent STP` without `**[req-1]**`
  (do not label a `None` line as `[req-1]`). -->
  - **[req-1]** [SIG-specific requirement; or write "None — all requirements are in the parent STP" without a req label]

- [ ] **Testability**
  <!-- Confirm SIG-specific requirements are testable and unambiguous. List any requirement that
  cannot be tested as written and why — or write "None — all SIG-specific requirements are testable
  and unambiguous". -->
  - *Unclear or untestable requirements:* [SIG-specific requirement and why, or "None — all SIG-specific requirements are testable and unambiguous"]

- [ ] **Acceptance Criteria**
  <!-- Only list acceptance criteria specific to this SIG's scope, each an observable pass/fail
  condition. Repeat the first line per criterion; note any gaps under the second line. -->
  - [SIG-specific acceptance criterion, or "None — all acceptance criteria are in the parent STP"]
  - *Gaps or missing criteria:* [Gap or missing criterion, "None — SIG-specific acceptance criteria cover all SIG-specific requirements", or "N/A — all acceptance criteria are in the parent STP"]

- [ ] **Non-Functional Requirements (NFRs)**
  <!-- Only list NFRs specific to this SIG's scope. Repeat the nested bullet under either label as
  needed. If all NFRs are covered by the parent STP, state that under the first label and write
  "N/A — all NFRs are covered by the parent STP" under the second. -->
  - *SIG-specific NFRs:*
    - [SIG-specific NFR and its target, or "None — all NFRs are covered by the parent STP"]
  - *NFRs not covered or N/A:*
    - [SIG-specific NFR not covered or not applicable and why, "None — all SIG-specific NFRs are covered", or "N/A — all NFRs are covered by the parent STP"]

#### **2. Feature Limitations**

<!-- List only SIG-specific limitations. Feature-wide limitations belong in the parent STP.
If none, state "None — reviewed and confirmed that no SIG-specific feature limitations apply" and
keep the `*Sign-off:*` line. -->

- **[SIG-specific limitation, or "None — reviewed and confirmed that no SIG-specific feature limitations apply"]**
  - *Sign-off:* [Name]

#### **3. Technology and Design Review**

- [ ] **Developer Handoff/QE Kickoff**
  - *Key takeaways and concerns:* [SIG-specific technical concerns]

- [ ] **Technology Challenges**
  <!-- The SIG-specific technical challenges, and their impact on how this SIG tests the feature.
  Repeat the first bullet per challenge, and repeat the impact bullet per challenge if the impacts
  differ. If this SIG's scope may touch Windows guest-facing risk areas, evaluate the Windows
  divergence risks listed under "Windows Considerations" in docs/stp-guide.md, and describe the
  testing impact in user-facing terms (e.g., "Windows guest driver differences") — or state
  "None — covered by the parent STP" when the parent STP's Technology Challenges already evaluates
  the relevant Windows guest divergence risks. -->
  - [SIG-specific testing challenge, or "None — covered by the parent STP"]
  - *Impact on testing approach:* [Impact on this SIG's tests, or "N/A — covered by the parent STP"]

- [ ] **API Extensions**
  <!-- New APIs belong in the parent STP. List here only if this SIG tests existing APIs in a
  SIG-specific way, otherwise state "N/A — see parent STP". Repeat the first bullet per API, and
  repeat the testing-impact bullet per API if the impacts differ. -->
  - [SIG-specific testing of an existing user-facing API, or "N/A — see parent STP"]
  - *Testing impact:* [Impact, or "N/A — see parent STP"]

- [ ] **Test Environment Needs**
  - *See environment requirements in Section II.3 and testing tools in Section II.3.1*

- [ ] **Topology Considerations**
  <!-- Cluster and network topology the SIG needs — not internal resource creation. Repeat the first
  bullet per topology item, and repeat the impact bullet per item if the impacts differ. -->
  - [SIG-specific topology requirement, or "None — covered by the parent STP"]
  - *Impact on test design:* [Impact, or "N/A — covered by the parent STP"]

### **II. Software Test Plan (STP)**

#### **1. Scope of Testing**

**Testing Goals**

<!-- List only this SIG's testing goals. Feature-wide goals belong in the parent STP.
Testing Goals are **higher-level testing objectives** (prioritized coverage of parent or
SIG-specific Section I.1 Acceptance Criteria and NFRs): they state *what* capability or property is
verified and its priority, without duplicating Section III's concrete test scenarios or repeating
numeric thresholds already specified in parent or SIG-specific Section I.1 Acceptance Criteria /
NFRs.

- List one goal per bullet, ordered **P0 first, then P1, then P2**. Priorities refer to GA; omit
  priority levels that do not apply. As in the parent STP, an optional phase tag (e.g.
  `**[P0][TP]**`) marks goals that must also pass at an intermediate phase; phase names come from
  the parent STP.
- For each **P0 functional goal**, handle its negative/failure path using one of three mutually
  exclusive cases:
  - **New test:** pair the P0 functional goal with a negative/failure-path goal and a matching
    Section III scenario.
  - **Already covered by an existing regression suite:** pair the P0 functional goal with a `[P0]`
    negative/failure-path Testing Goal written in plain prose (no extra bracket tag such as
    `[Regression]` or bold `Regression:` prefix) naming the existing SIG test suite and referring to
    **Regression Testing** in Test Strategy (II.2) instead of repeating it in Section III — never
    mark existing coverage as Out of Scope.
  - **Genuinely untested:** record it in **Out of Scope** (with Quality Owner or Product Manager
    sign-off; "considered" alone is insufficient) — unless it is also an Acceptance Criterion, which
    cannot be moved to Out of Scope and must be tested (either via a Section III scenario or named
    existing regression coverage in Test Strategy (II.2)). -->

- **[P0]** [SIG-specific functional or non-functional testing objective covering parent or SIG-specific Section I.1 Acceptance Criteria / NFRs; add a phase tag such as `[P0][TP]` only if needed]
- **[P0]** [SIG-specific negative / failure-path objective for the P0 functional goal above — expected error or recovery behavior]
- **[P1]** [SIG-specific high-priority functional, non-functional, or integration testing objective covering parent or SIG-specific Section I.1 Acceptance Criteria / NFRs]
- **[P2]** [SIG-specific nice-to-have testing objective covering lower-priority parent or SIG-specific Section I.1 Acceptance Criteria / NFRs]

**Out of Scope (Testing Scope Exclusions)**

<!-- List items this SIG explicitly will not test. If something is out of scope for the
entire feature, it belongs in the parent STP — not here. If none, state "None — [why]" and keep the
`*Rationale:*` and `*Sign-off (Quality Owner or Product Manager):*` lines. -->

- **[Item, or "None — [why]"]**
  - *Rationale:* [Why this SIG won't test it, or "Not applicable — [same reason]"]
  - *Sign-off (Quality Owner or Product Manager):* [Name]

**Test Limitations**

<!-- Constraints on this SIG's testing approach. If none, state "None — [why]" and keep the
`*Sign-off:*` line. -->

- **[SIG-specific test limitation, or "None — [why]"]**
  - *Sign-off:* [Name]

#### **2. Test Strategy**

<!-- Mark items that this SIG will test. For items covered by the parent STP or other SIGs,
uncheck and state "Covered by parent STP" or "Covered by [SIG name]"; where an item does not apply
to this SIG at all, uncheck and state "N/A — [reason]". -->

**Functional**

- [ ] **Functional Testing**
  - *Details:* [SIG-specific functional testing approach]

- [ ] **Automation Testing**
  - *Details:* [SIG-specific automation plan]

- [ ] **Regression Testing**
  - *Details:* [Which existing SIG test suites run on the feature cluster]

- [ ] **Self-Validation Testing** — Tests to include in the self-validation package
  - *Details:* [SIG-specific, or "Covered by parent STP"]

**Non-Functional**

- [ ] **Performance Testing**
  - *Details:* [SIG-specific, or "Covered by parent STP"]

- [ ] **Scale Testing**
  - *Details:* [SIG-specific, or "Covered by parent STP"]

- [ ] **Security Testing**
  - *Details:* [SIG-specific, or "Covered by parent STP"]

- [ ] **Usability Testing**
  - *Details:* [SIG-specific, or "Covered by parent STP"]

- [ ] **Monitoring**
  - *Details:* [SIG-specific; state whether alerts/metrics are required, or "Covered by parent STP"]

**Integration & Compatibility**

- [ ] **Compatibility Testing**
  <!-- Evaluate Windows guest coverage per "Windows Considerations" in docs/stp-guide.md: when this
  SIG's scope touches a Windows guest-facing area, apply a sanctioned outcome there per Windows
  coverage decision — including "Covered by parent STP" / "Covered by [SIG name]" when that STP
  documents a sanctioned Windows outcome; skipping Windows cannot be waived by an unsigned note in
  *Details*. Use "N/A — [reason, when non-guest-facing]" only when this SIG's scope does not touch
  Windows guest-facing areas; keep submitted prose user-facing. -->
  - *Details:* [SIG-specific, "Covered by parent STP", "Covered by [SIG name]", or "N/A — [reason, when non-guest-facing]"]

- [ ] **Upgrade Testing**
  - *Details:* [SIG-specific, or "Covered by parent STP"]

- [ ] **Dependencies**
  - *Details:* [SIG-specific blocking dependencies]

- [ ] **Cross Integrations**
  - *Details:* [SIG-specific, or "Covered by parent STP"]

**Infrastructure**

- [ ] **Cloud Testing**
  - *Details:* [SIG-specific, "Covered by parent STP", or "N/A — [reason]"]

#### **3. Test Environment**

<!-- Covered in the parent STP; state here only what this SIG adds or overrides. Repeat the line
per requirement. If nothing applies, write "None — covered by the parent STP". -->

- [SIG-specific environment requirement, or "None — covered by the parent STP"]

#### **3.1. Testing Tools & Frameworks**

<!-- List only tools this SIG adds that are new or non-standard to the feature's testing. Keep
every field below — none may be added, removed, or renamed. Keep `Standard` for `Test Framework`
when no custom framework is needed; for `CI/CD` and `Other Tools`, replace the placeholder with the
required lane/tool or `N/A — [reason]`. -->

- **Test Framework:** Standard

- **CI/CD:** [SIG-specific CI lanes, or "N/A — parent STP / standard CI lanes cover this SIG"]

- **Other Tools:** [SIG-specific extra tools, or "N/A — no extra tooling beyond parent STP"]

#### **4. Entry Criteria**

<!-- Covered by the parent STP. List SIG-specific entry criteria below, or write "None — covered by
the parent STP" if none apply. Mark [x] when complete (including when answered "None — covered by
the parent STP"); leave [ ] while a SIG-specific prerequisite is still pending. -->

- [ ] [SIG-specific entry criterion, or "None — covered by the parent STP"]

#### **5. Risks**

Feature-wide risks are stated in the parent STP ([Risks](./stp.md#5-risks)) and are not repeated here.

<!-- List only risks specific to this SIG, grouped under the parent's standard categories
(`Timeline/Schedule`, `Test Coverage`, `Test Environment`, `Untestable Aspects`,
`Resource Constraints`, `Dependencies`, `Other`).
A risk is an uncertainty: something that might happen and could block testing. A constraint that is
already true is a Test Limitation, and a testing decision already taken is Out of Scope; neither
belongs here.

- **Omit categories with no SIG-specific risk.** When this SIG has no specific risks at all, omit
  all 7 category blocks below and write `None beyond the parent STP`.
- **When a SIG-specific risk is present:** use the exact standard category heading(s) below and keep
  all required fields (`Risk`, `Mitigation`, the category-specific supplemental field where present,
  and `Sign-off`) without inventing custom category names or field keys. Repeat the entry for each
  risk inside a category. -->

**Timeline/Schedule**

- **Risk:** [What might delay this SIG's testing]
  - **Mitigation:** [Mitigation plan]
  - *Estimated impact on schedule:* [Delay or schedule impact]
  - *Sign-off:* [Name]

**Test Coverage**

- **Risk:** [Which areas might end up under-tested]
  - **Mitigation:** [Mitigation plan]
  - *Areas with reduced coverage:* [Affected areas]
  - *Sign-off:* [Name]

**Test Environment**

- **Risk:** [What environment resource might be unavailable]
  - **Mitigation:** [Mitigation plan]
  - *Missing resources or infrastructure:* [What is unavailable]
  - *Sign-off:* [Name]

**Untestable Aspects**

- **Risk:** [What this SIG might not be able to verify]
  - **Mitigation:** [Alternative validation]
  - *Alternative validation approach:* [Fallback validation]
  - *Sign-off:* [Name]

**Resource Constraints**

- **Risk:** [What capacity might fall short]
  - **Mitigation:** [Prioritization plan]
  - *Current capacity gaps:* [Staffing or skill gaps]
  - *Sign-off:* [Name]

**Dependencies**

- **Risk:** [Which external dependency might slip or change]
  - **Mitigation:** [Coordination plan]
  - *Dependent teams or components:* [External dependencies]
  - *Sign-off:* [Name]

**Other**

<!-- An uncertainty that does not fit the six categories above. -->

- **Risk:** [Other uncertainty for this SIG]
  - **Mitigation:** [Plan]
  - *Sign-off:* [Name]

---

### **III. Test Scenarios & Traceability**

<!-- List only this SIG's NEW test scenarios (regression tests belong in Test Strategy II.2).
Each scenario points at either a SIG-specific requirement from this child STP's Section I.1
(`[req-1]`, `[req-2]`, …) or a feature-wide requirement owned by the parent STP (`[parent:req-1]`,
`[parent:req-2]`, …); use `[req-N]` for local child requirements and `[parent:req-N]` for parent
requirements.

- **Entry shape:** bold requirement identifier (`[req-N]` or `[parent:req-N]`), then exactly two
  keys: `Test Scenario` (tier inline as `[Tier N]`) and `Priority`.
- **Tier:** inline as `[Tier N]`; see `docs/testing-tiers.md` for Tier 1 / Tier 2 / Tier 3 definitions.
- **Traceability:** every `[req-N]` in this child STP's Section I.1 is covered by at least one
  scenario here, by named existing regression coverage in Test Strategy (II.2), or by a signed-off
  Out of Scope or Test Limitation entry in II.1 (parent STP `[req-N]` entries may be covered via
  `[parent:req-N]` here); every non-regression Testing Goal above has a matching scenario here
  (regression goals refer to Test Strategy (II.2)); every SIG-specific Acceptance Criterion (I.1)
  is covered here or by named existing regression coverage in Test Strategy (II.2).
- **Brackets:** `[req-N]`, `[parent:req-N]`, `[Tier N]`, and optional phase tags (e.g., `P0 [TP]`)
  keep their brackets; drop brackets from all other placeholders. -->

- **[req-N]**
  - *Test Scenario:* [Tier N] [Description, with an observable pass criterion]
  - *Priority:* [P0/P1/P2; add phase tag such as P0 [TP] only if needed]

---

### **IV. Sign-off and Approval**

<!-- Signed by this SIG's Feature Owner and Quality Owner, plus the feature's Product Manager. -->

This Software Test Plan requires sign-off from at least one person per function:

- Feature Owner: [Name / @github-handle]
- Quality Owner: [Name / @github-handle]
- Product Manager: [Name / @github-handle]
