# Openshift-virtualization-tests Test plan

## **Report virtio Version Per VM - Quality Engineering Plan**

### **Metadata & Tracking**

- **Enhancement(s):** [Guest Device Info Metrics, VEP 385](https://github.com/kubevirt/enhancements/pull/386)
- **Feature Tracking:** [VIRTSTRAT-658](https://redhat.atlassian.net/browse/VIRTSTRAT-658)
- **Epic Tracking:** [CNV-87826](https://redhat.atlassian.net/browse/CNV-87826)
- **Feature Maturity:**
  - DP: N/A
  - TP: N/A
  - GA: CNV v5.1.0 [confirm]
- **QE Owner(s):** Roni Kishner
- **Owning SIG:** CNV Infrastructure
- **Participating SIGs:** None — single-SIG feature
- **Child STPs:** None — single-SIG feature

**Document Conventions (if applicable):**

- **Virtio-Win:** VirtIO drivers for Windows guests.
- **VMStats:** Host-side virtual machine statistics used to retrieve guest-reported device information.
- **Active driver:** A driver for a currently present PCI device reported by the guest agent; distinct from an installed driver with no active device.

### **Feature Overview**

Windows VM owners can inspect the versions of their active Virtio-Win drivers from the host. This visibility helps administrators inventory guest drivers without opening a session to every VM. The plan covers driver reporting for the CNV v5.1.0 target; release availability remains subject to confirmation. Fleet alerts and console notifications are delivered through the linked observability and UI work.

---

### **I. Motivation and Requirements Review (QE Review Guidelines)**

This section documents the mandatory QE review process. The goal is to understand the feature's value,
technology, and testability before formal test planning.

#### **1. Requirement & User Story Review Checklist**

- [x] **Review Requirements**
  - *List the key D/S requirements reviewed:*
    - CNV-87826 acceptance criterion: Windows driver versions are reported when querying VMStats.
    - CNV-97975 separates fleet monitoring delivery from the collection backend.
    - CNV-92050 and VIRTSTRAT-658 describe the notification experience consuming this data.
    - CNV-98605 explicitly tracks installed-but-inactive driver reporting as follow-up work.

- [x] **Understand Value and Customer Use Cases**
  - *Describe the feature's value to customers:*
    - Host-side driver inventory makes driver maintenance decisions possible across Windows VMs.
  - *List the customer use cases identified:*
    - As a Windows VM owner, I want to inspect installed active driver versions without a guest login.
    - As a cluster admin, I want each VM's driver inventory distinguishable so I can identify update candidates.

- [x] **Testability**
  - *Note any requirements that are unclear or untestable:*
    - Driver-reporting outcomes can be compared with independently collected Windows guest inventory; new cluster automation is required.
    - Windows Auto Updates status and the last successful update appear in broad user stories but not in the epic acceptance criterion or VEP 385; see Out of Scope and Untestable Aspects.
    - Downstream availability remains unresolved in the parent feature's October updates; entry criteria prevent assuming upstream availability proves downstream support.

- [x] **Acceptance Criteria**
  - *List the acceptance criteria:*
    - A supported Windows VM's reported active Virtio-Win driver names and versions match its guest inventory.
    - Reported inventories identify the correct Windows VM when guests have different driver versions.
    - Unsupported device reporting produces an empty successful inventory rather than a false driver value.
    - A genuine collection failure is distinguishable from an empty successful inventory.
    - Following a guest reboot after a driver change, the inventory reflects the newly installed driver version.
  - *Note any gaps or missing criteria:*
    - Only the first outcome is an explicit Jira acceptance criterion; the others are validation outcomes derived from the current collection path.
    - The release owner must confirm the final data-freshness contract and release availability before execution.

- [x] **Non-Functional Requirements (NFRs)**
  - *Applicable NFRs:*
    - Monitoring: host-side device inventory preserves reported versions and VM identity for the separately owned metric and alert path.
    - Observability: the reporting path returns a non-empty successful inventory for supported Windows guests and an empty successful inventory for unsupported Linux device reporting.
    - Documentation: CNV-97845 must describe guest-agent prerequisites and active-device coverage accurately for OpenShift Virtualization 4.19 (CNV v5.1.0).
  - *Non-applicable or uncovered NFRs:*
    - UI: console banner content, current/available version presentation and accessibility are owned by CNV-92050, HPUX-1981 and HPUX-2009.
    - Usability: notification presentation is not delivered by this backend plan and is covered by the linked UI work.
    - Performance: no latency or throughput SLA was supplied; dedicated benchmarking is excluded below.
    - Security: no new access-control boundary is defined; existing authenticated collection controls remain regression responsibilities.
    - Scalability: no approved fleet-scale target was supplied; dedicated scale qualification is excluded below.
    - Portability: the collection contract is guest-OS specific and covered through Windows and Linux variants, not cross-platform portability.
    - Downtime: no feature-specific downtime promise is made; reporting is read-only.
    - Connectivity: guest administrative connectivity is an environment prerequisite, not a product connectivity SLA.

#### **2. Feature Limitations**

The limitations are documented to ensure alignment between development, QA, and product teams.
The following are confirmed product constraints accepted before testing begins.

- **Only active Windows PCI device drivers are inventoried**
  - Installed-but-inactive coverage is tracked separately in [CNV-98605](https://redhat.atlassian.net/browse/CNV-98605), dependent on [RHEL-240309](https://redhat.atlassian.net/browse/RHEL-240309).
  - Linux has no equivalent driver inventory through this command.
  - *Sign-off:* [Name/Date]

- **Guest reporting requires a compatible running QEMU Guest Agent**
  - An unsupported command gives an empty successful response; an unavailable agent is a collection error, not evidence that drivers are current.
  - *Sign-off:* [Name/Date]

- **Pre-existing VMs need a current launcher for new device data**
  - The VEP specifies migration or VM restart to adopt the new collection capability across a cluster upgrade.
  - *Sign-off:* [Name/Date]

- **Driver minimum comparison is supplied by a separately managed reference**
  - The distributor supplies the minimum-driver reference; without it, the OutdatedGuestDeviceDrivers alert cannot identify outdated drivers.
  - *Sign-off:* [Name/Date]

#### **3. Technology and Design Review**

- [ ] **Developer Handoff/QE Kickoff**
  - *Key takeaways and concerns:*
    - No meeting record was supplied. Hold the design walkthrough with development and participating teams before finalizing the release contract.
    - Confirm ownership, downstream acceptance, unsupported-agent semantics and freshness timing at that walkthrough.

- [x] **Technology Challenges**
  - *List identified challenges:*
    - Historical KubeVirt PR 18771 proposed direct metrics behind GuestDeviceMetrics; it closed unmerged and is not the current design.
    - VMStatsCollector now carries opaque guest-get-devices data; parsing, metric production and alert rules belong to the observability implementation.
    - The merged VEP specifies a 30-minute device cache while the checked-out implementation uses five minutes.
    - HCO's merged configuration uses the v1alpha2 minimum-build schema while the VEP change that documents that schema is still open.
    - Guest reboot resets cached agent data; failure and unsupported-command responses follow different paths.
  - *Impact on testing approach:*
    - Compare real Windows guest data against host-reported inventory rather than reimplementing only transport unit tests.
    - Confirm the shipped cache policy before timing-sensitive assertions and retain the reboot-specific freshness check.
    - Do not assume the diagnostic must-gather output proves runtime reporting or alert delivery.

- [x] **API Extensions**
  - *List new or modified APIs:*
    - Host-side statistics provide an additional guest-device inventory category; no new VM status fields are introduced.
  - *Testing impact:*
    - Validate data fidelity, VM attribution, unsupported reporting and collection failures through the supported host statistics interface.

- [x] **Test Environment Needs**
  - *See environment requirements in Section II.3 and testing tools in Section II.3.1*
    - Windows guests require a dedicated execution lane and guest access for an independent inventory oracle.

- [x] **Topology Considerations**
  - *Describe topology requirements:*
    - One OpenShift cluster with multiple virtualization-capable workers and an IPv4 primary network.
    - Two Windows VMs with distinct driver versions, including same-name VMs in different namespaces for attribution checks.
  - *Impact on test design:*
    - Run the isolated Linux unsupported-command check separately from the dedicated Windows scenarios.

### **II. Software Test Plan (STP)**

This STP serves as the **overall roadmap for testing**, detailing the scope, approach, resources, and schedule.

#### **1. Scope of Testing**

Test host-side active driver inventory for Windows guests, correct VM attribution, empty results for unsupported reporting, explicit collection failures, and inventory freshness following a driver change and guest reboot. Windows client and server releases supported by the target product share the same reporting contract and are configuration variants of these scenarios. Compute validates the collection path; Infrastructure QE owns the scenarios in this plan. Observability and UI deliver and validate their own consumption layers under the linked epics.

**Testing Goals**

- **[P0]** As a Windows VM owner, verify reported active driver versions match the guest inventory on supported Windows client and server releases.
- **[P1]** As a cluster admin, verify unsupported reporting returns an empty successful result while an unavailable Windows guest agent reports collection failure.
- **[P1]** As a Windows VM owner, verify a driver change followed by guest reboot replaces the previously reported driver version.
- **[P2]** As a cluster admin, verify inventories remain associated with the correct Windows VM across namespaces.

**Out of Scope (Testing Scope Exclusions)**

- **Windows Auto Updates state and update history**
  - *Rationale:* Broad epic stories request these, but neither the concrete acceptance criterion nor the reviewed device-reporting design defines an interface or expected result. Require PM disposition at design walkthrough; if retained for this release, reopen this plan with implementable criteria before release sign-off. This exclusion is proposed, not evidence of accepted scope reduction.
  - *Sign-off (Quality Owner or Product Manager):* [Name/Date]

- **Dedicated performance, fleet-scale and multi-cloud qualification**
  - *Rationale:* No approved benchmark or platform-specific behavior is defined for the new device category. This cycle validates the functional reporting contract on bare metal; quantitative capacity qualification requires approved targets and a separate cycle before any capacity claim.
  - *Sign-off (Quality Owner or Product Manager):* [Name/Date]

**Test Limitations**

None — no confirmed constraints on QE execution capacity were supplied; required resources must be established through Entry Criteria before execution.
  - *Sign-off:* [Name/Date]

#### **2. Test Strategy**

**Functional**

- [x] **Functional Testing** — Validates that the feature works according to specified requirements and user stories
  - *Details:* Compare host-side inventories with independent guest inventory, distinguish unsupported responses from failures, and validate reboot-driven freshness.

- [x] **Automation Testing** — Confirms test automation plan is in place for CI and regression coverage (all tests are expected to be automated)
  - *Details:* Automate all six scenarios. Windows scenarios use the dedicated Tier 3 lane; the Linux reporting check runs as Tier 1. Existing mocked unit tests provide partial transport coverage, not real guest inventory validation.

- [x] **Regression Testing** — Verifies that new changes do not break existing functionality
  - *Details:* Compute runs existing VMStats request validation, disabled availability-control, cache, mixed-category and per-command error unit tests. Infrastructure and Virt run existing guest OS, filesystem, user information and Windows guest-tools tests. Observability owns preservation of existing monitoring series under CNV-97975. Text search for this epic, all linked keys and feature terms found no existing product test asserting the new inventory behavior.

- [ ] **Self-Validation Testing** — Should any of the new tests be included in the self-validation test package?
  - *Details:* No new product health-check package is defined. Windows inventory requires guest setup inappropriate for a fast universal self-validation subset; the Linux negative check remains normal functional coverage.

**Non-Functional**

- [ ] **Performance Testing** — Validates feature performance meets requirements (latency, throughput, resource usage)
  - *Details:* No latency or throughput SLA was supplied. Dedicated benchmarking follows the exclusion in II.1; functional freshness is not represented as a performance SLA.

- [ ] **Scale Testing** — Validates feature behavior under increased load and at production-like scale (e.g., large number of VMs, nodes, or concurrent operations)
  - *Details:* Dedicated scale qualification is excluded in II.1. The reviewed design describes cached guest polling and up to ten concurrent node polls in the consuming stack; capacity and cardinality verification belong to Observability's qualification with approved targets, not a new backend capacity guarantee.

- [ ] **Security Testing** — Verifies security requirements, RBAC, authentication, authorization, and vulnerability scanning
  - *Details:* No new permission boundary is defined for this opaque device category. Existing collection authentication regression remains with Compute; mapping permissions and metric disclosure belong to the Observability delivery scope.

- [ ] **Usability Testing** — Validates user experience and accessibility requirements
  - *Details:* The User Interface team owns banner content, current/available version presentation, update guidance and accessibility in CNV-92050, with HPUX-1981/HPUX-2009. No backend claim of UI completion is made here; that team must confirm its scope before feature sign-off.

- [ ] **Monitoring** — Does the feature require metrics and/or alerts?
  - *Details:* Yes at feature level: Observability owns driver metrics, supported-version mapping, outdated-driver alert firing/resolution, absent/invalid mapping cases and runbook verification under CNV-97975 and VEP 385. This backend plan validates the inventory feeding those tests; it does not claim fleet alerts are implemented here.

**Integration & Compatibility**

- [x] **Compatibility Testing** — Ensures feature works across supported platforms, versions, and configurations
  - *Details:* Cover supported Windows client/server guest variants through the same inventory scenarios and an unsupported Linux guest through empty successful reporting. Guest availability and supported-agent behavior are prerequisites; unsupported behavior must not be mistaken for a current driver.

- [ ] **Upgrade Testing** — Validates upgrade paths from previous versions, data migration, and configuration preservation
  - *Details:* Evaluated: this category creates no persistent VM spec/status state to migrate or convert. Existing VM adoption requires migration or restart as recorded in Feature Limitations; generic product upgrade and mixed-version collection remain Compute's existing VEP 143 regression scope.

- [x] **Dependencies** — Blocked by deliverables from other components/products. Identify what we need from other teams before we can test.
  - *Details:* The product delivery team must accept VMStatsCollector downstream in the target release. Compute must supply the compatible collection build and resolve the freshness contract. Observability and UI must confirm their separately tracked delivery/test commitments; infrastructure such as storage is an environment prerequisite, not a team delivery dependency.

- [x] **Cross Integrations** — Does the feature affect other features or require testing by other teams? Identify the impact we cause.
  - *Details:* Infrastructure QE owns host inventory fidelity; Compute owns collection compatibility; HCO owns reference deployment under CNV-99182 and CNV-101817; Observability owns monitoring and alert rules in CNV-97975; UI owns console notifications in CNV-92050; Documentation owns CNV-97845. Each consuming team must test against the same driver inventory contract before feature sign-off.

**Infrastructure**

- [ ] **Cloud Testing** — Does the feature require multi-cloud platform testing? Consider cloud-specific features.
  - *Details:* No cloud-specific device-reporting behavior is defined. Dedicated multi-cloud qualification is the exclusion in II.1; bare-metal functional results do not establish cloud qualification.

#### **3. Test Environment**

- **Cluster Topology:** 3 control-plane nodes and 3 virtualization-capable workers; one cluster.
- **OCP & OpenShift Virtualization Version(s):** OpenShift 4.19 with OpenShift Virtualization CNV v5.1.0.
- **CPU Virtualization:** Intel VT-x or AMD-V enabled; x86_64 Windows-compatible nodes.
- **Compute Resources:** Planning baseline per worker: at least 8 vCPUs and 32 GiB RAM; size guest allocations to the supported Windows image requirements.
- **Special Hardware:** N/A; no device passthrough or accelerator needed.
- **Storage:** ocs-storagecluster-ceph-rbd-virtualization.
- **Network:** OVN-Kubernetes primary network, IPv4; guest administrative connectivity available.
- **Required Operators:** OpenShift Virtualization installation and its normal dependencies; no additional operator required for backend-only verification.
- **Platform:** Bare metal.
- **Special Configurations:** Supported Windows client/server images with compatible QEMU Guest Agent; a legacy agent that rejects device inventory; a Linux guest returning unsupported device inventory; controlled driver versions and guest access for independent verification; the supported VMStatsCollector availability control enabled for positive reporting.

#### **3.1. Testing Tools & Frameworks**

- **Test Framework:** Standard.
- **CI/CD:** Dedicated Windows execution lane for Tier 3 scenarios.
- **Other Tools:** Independent Windows driver-inventory capture using existing guest administration facilities; no new tool dependency.

#### **4. Entry Criteria**

The following conditions must be met before testing can begin:

- [ ] Requirements and design documents are **approved and merged**
- [ ] Test environment can be **set up and configured** (see Section II.3 - Test Environment)
- [ ] Release owner confirms the GA CNV v5.1.0 target and downstream VMStatsCollector acceptance despite the parent feature's unresolved upstream maturity/delivery discussion.
- [ ] Infrastructure owner confirms the OpenShift 4.19 / CNV v5.1.0 lane uses ocs-storagecluster-ceph-rbd-virtualization and provides the required Windows guest images and agent matrix.
- [ ] Compute confirms device cache freshness timing: merged design says thirty minutes, current checkout five minutes; automation uses the shipped contract.
- [ ] Design walkthrough resolves Windows update-status/history scope and collects the corresponding PM/Lead agreement or expands this plan with implementation evidence.
- [ ] Participating teams confirm their linked test responsibilities and any required child STPs before overall feature approval.
- [ ] Supported guest images, guest credentials through approved secret handling, driver versions and inventory oracle are available.
- [ ] The collection interface is reachable through supported authenticated access and Windows negative-agent configurations are reproducible.

#### **5. Risks**

**Timeline/Schedule**

- **Risk:** Target release acceptance may lag upstream collection availability
  - **Mitigation:** Resolve the release decision with the product delivery owner before scheduling execution; complete the core Windows inventory validation first once a supported build is available.
  - *Estimated impact on schedule:* Execution cannot start until downstream acceptance; duration depends on the release decision.
  - *Sign-off:* [Name/Date]

**Test Coverage**

- **Mitigation:** No risk identified beyond explicit coverage exclusions; reduced coverage for quantitative capacity and platform breadth, see Out of Scope. Observability, UI and Documentation must independently confirm their linked work; backend success alone is not overall feature sign-off.

**Test Environment**

- **Risk:** Supported Windows and legacy-agent combinations may not reproduce all reporting outcomes
  - **Mitigation:** Prove the compatible, unsupported and disconnected-agent setups before execution; use captured responses only to supplement unit coverage, not replace Windows functional validation.
  - *Missing resources or infrastructure:* No missing lab resource is confirmed; guest/agent matrix availability is unverified.
  - *Sign-off:* [Name/Date]

**Untestable Aspects**

- **Risk:** Original Windows update-status and history expectations may remain without an agreed contract
  - **Mitigation:** See Out of Scope; require a PM decision at the design walkthrough before release sign-off. If retained, development must provide an interface and verifiable criteria and this plan must expand before that scope can be accepted.
  - *Alternative validation approach:* Review the requirement against an agreed design; driver inventory is not a substitute for update-status validation.
  - *Sign-off:* [Name/Date]

**Resource Constraints**

- **Mitigation:** No risk identified — no confirmed staffing shortage was supplied; the six focused scenarios reuse existing guest-test infrastructure and require a scheduled Windows lane.

**Dependencies**

- **Risk:** Freshness timing and consumer-layer delivery may diverge from the backend contract
  - **Mitigation:** Compute resolves design/source timing before assertions are finalized; Infrastructure, Observability and UI agree the same contract and verify each linked delivery before overall approval.
  - *Dependent teams or components:* Compute; Observability CNV-97975; User Interface CNV-92050.
  - *Sign-off:* [Name/Date]

---

### **III. Test Scenarios & Traceability**

- **[CNV-87826]** — As a Windows VM owner, I want to view installed active Virtio-Win driver versions from the host
  - *Test Scenario:* **TS-01**: [Tier 3] [PARTIAL_COVERAGE] Verify reported driver versions match Windows guest inventory
    - *Priority:* P0

- **[CNV-87826]** — As a cluster admin, I want to distinguish driver inventories between Windows VMs
  - *Test Scenario:* **TS-02**: [Tier 3] Verify driver inventories remain distinct between Windows VMs
    - *Priority:* P2

- **[CNV-87826]** — As a Windows VM owner, I want unsupported reporting distinguished from reporting failures
  - *Test Scenario:* **TS-03**: [Tier 3] [PARTIAL_COVERAGE] Verify unsupported Windows agents return empty driver inventory
    - *Priority:* P1
  - *Test Scenario:* **TS-04**: [Tier 3] [PARTIAL_COVERAGE] Verify unavailable Windows agents report driver collection failure
    - *Priority:* P1

- **[CNV-87826]** — As a cluster admin, I want unsupported Linux driver inventory reported without failure
  - *Test Scenario:* **TS-05**: [Tier 1] [PARTIAL_COVERAGE] Verify Linux driver inventory is empty without failure
    - *Priority:* P1

- **[CNV-87826]** — As a Windows VM owner, I want driver reporting refreshed when the guest reboots
  - *Test Scenario:* **TS-06**: [Tier 3] [PARTIAL_COVERAGE] Verify updated driver versions appear following guest reboot
    - *Priority:* P1

---

### **IV. Sign-off and Approval**

This Software Test Plan requires approval from the following stakeholders:

* **Reviewers:**
  - QE: Roni Kishner
  - Development: Felix Matouschek
* **Approvers:**
  - QE Lead: [Name / @github-handle]
  - Dev Lead: Dominik Holler
  - Product Manager: [Name / @github-handle]
