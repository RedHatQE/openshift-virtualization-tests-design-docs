# Openshift-virtualization-tests Test plan

## **Allow live-migration of VMs from one namespace to another - Quality Engineering Plan**

### **Metadata & Tracking**

- **Enhancement(s):** [VEP 24 - Decentralized live migration](https://github.com/kubevirt/enhancements/issues/24).
- **Feature Tracking:** [VIRTSTRAT-96](https://redhat.atlassian.net/browse/VIRTSTRAT-96)
- **Epic Tracking:** [CNV-69751](https://redhat.atlassian.net/browse/CNV-69751)
- **Feature Maturity:**
  - DP: CNV v4.22.0
  - TP: CNV v5.0.0
  - GA: CNV v5.1.0
- **QE Owner(s):** Jenia Peimer
- **Owning SIG:** sig-storage (Storage Platform)
- **Participating SIGs:** None; Storage Platform owns the integration scenarios, with MTV and network development consultation.
- **Child STPs:** None — single-SIG feature

**Document Conventions**

- **MTV:** Migration Toolkit for Virtualization.
- **KubeMACPool:** MAC allocation service whose coexistence checks affect migration receivers.
- **Receiver:** Destination VM prepared while the source VM still exists.
- **RWO FS:** ReadWriteOnce storage with Filesystem volume mode for persistent VM state.
- **vTPM/EFI:** Virtual Trusted Platform Module and Extensible Firmware Interface guest state whose preservation matters during transfer.
- **CCLM:** Cross-Cluster Live Migration

### **Feature Overview**

VM owners can live-migrate a running VM between namespaces within one cluster while the VM remains Running. This lets customers reorganize workloads without a disruptive stop-and-restart operation. This plan covers the CNV v5.1.0 GA scope, including fixed-MAC workloads.

---

### **I. Motivation and Requirements Review (QE Review Guidelines)**

#### **1. Requirement & User Story Review Checklist**

- [x] **Review Requirements**
  - Same-cluster migration initiated through MTV, with the VM remaining Running throughout transfer, including cross-storage migration and VMs with hotplugged disks.
  - Fixed-MAC receiver coexistence with KubeMACPool enabled.
  - Persistent-state PVC (vTPM/EFI) retained across the namespace transfer on RWO FS storage, for Linux and Windows.
  - Automated downstream coverage.

- [x] **Understand Value and Customer Use Cases**
  - *Value:* Without this feature, moving a VM to another namespace requires stopping and restarting it, forcing a workload outage. Customers who reorganize workloads across namespaces (ownership, quota, or policy changes) must schedule downtime to do so.
  - *Use cases:*
    - As a VM owner, I want to move my running VM to another namespace in the same cluster without downtime, so that I can reorganize workloads without an outage.
    - As a VM owner, I want my fixed MAC and persistent guest state retained during that move, so that the VM keeps its identity and state after the transfer.

- [x] **Testability**
  - *Unclear or untestable requirements:* None — all requirements are testable and unambiguous. New downstream automation is required because lower-level migration coverage does not prove the MTV workflow; continuity is verified by comparing VM boot time, guest boot ID, storage data, and vTPM/EFI data before and after migration.

- [x] **Acceptance Criteria**
  - MTV completes same-cluster namespace migration while the VM remains Running, with unchanged boot time, guest boot ID and disk data.
  - Cross-storage migration (storage A to B and back) and VMs with hotplugged disks preserve boot time, guest boot ID and disk data across the namespace transfer.
  - Invalid migration requests are rejected without moving the VM.
  - With KubeMACPool enabled (default situation), a receiver VM retaining the fixed MAC while the source exists.
  - VM with RWO FS persistent-state PVC migrates successfully between namespaces and retains persistent guest state in the target persistent-state PVC in the target namespace, for Linux and Windows.
  - New downstream automation covers the scenarios above.
  - *Gaps or missing criteria:* None — acceptance criteria cover all requirements and value claims.

- [x] **Non-Functional Requirements (NFRs)**
  - *Applicable NFRs:*
    - Connectivity: the VM remains Running during the migration window; unchanged boot time and boot ID prove the VM was not restarted.
    - Downtime: no workload restart during the transfer; boot time and guest boot ID remain unchanged pre- and post-migration.
    - Portability: works across different storage classes, exercised through cross-storage migration scenarios (A→B and B→A).
  - *Non-applicable or uncovered NFRs:*
    - Performance: No latency/throughput target is introduced by this epic; not a QE test target this cycle.
    - Scalability: Parallel-migration capacity is not a QE test target here; the underlying live-migration mechanism's cluster-level parallelism limits are owned by the scale suites, and scale testing is out of scope (see II.2).
    - Security: No new authorization boundary is introduced by this epic.
    - Monitoring / Observability: No new metric or alert is introduced; MTV progress/UI observability is not validated as a QE scenario (see II.2).
    - UI / Usability: MTV UI/progress experience is not validated as a QE scenario this cycle; coverage is through the automated MTV API migration scenarios in Section III.
    - Documentation: Documentation and release-note content are delivered by the documentation team as a dependency (see II.2) and are not validated as QE scenarios.

#### **2. Feature Limitations**

- None — reviewed and confirmed that no feature limitations apply for this release.
  - *Sign-off:* Jenia Peimer / 29.12.2026

#### **3. Technology and Design Review**

- [x] **Developer Handoff/QE Kickoff**
  - *Key takeaways and concerns:*
    - Design was walked through with Dev during the CCLM scrums: namespace migration reuses the existing MTV migration API already used for CCLM, so no new customer-facing API is added.
    - The same-cluster provider can confuse source and target migration objects; MTV-7232 fixes the source-namespace idempotency lookup. QE concern: tests must exercise the real MTV API path, not manually created lower-level migrations.
    - KubeMACPool and MTV MAC validation can disagree about valid receiver coexistence. QE concern: confirm the receiver can retain the fixed MAC while the source VM still exists (VM objects may coexist).
    - Persistent-state PVC (vTPM/EFI) must transfer and be retained in the target namespace on RWO FS storage. QE concern: verify guest state is preserved, not just that the VM reaches Running.

- [x] **Technology Challenges**
  - The same-cluster provider can confuse source and target migration objects; MTV-7232 fixes the source-namespace idempotency lookup.
  - KubeMACPool and MTV MAC validation can disagree about valid receiver coexistence.
  - Ensure persistent-state PVC transferred correctly.
  - *Impact on testing approach:*
    - Exercise real MTV API paths, not manually created lower-level migrations.
    - Verify the VM remains Running across the handoff; unchanged boot time and boot ID confirm it was not restarted.

- [x] **API Extensions**
  - No new customer-facing API - existing MTV migration API that is already used for CCLM.

- [x] **Test Environment Needs**
  - *See environment requirements in Section II.3 and testing tools in Section II.3.1*
    - Cluster with at least two compatible nodes for Live Migration.
    - MTV installed.

- [x] **Topology Considerations**
  - Two namespaces on one multi-worker cluster.

### **II. Software Test Plan (STP)**

#### **1. Scope of Testing**

Validate the CNV v5.1.0 GA namespace-migration workflow through MTV API: baseline continuity (VM remains Running: boot time, guest boot ID, disk data), cross-storage migration, invalid-request rejection, fixed-MAC handoff, and persistent guest state (vTPM/EFI) on RWO FS storage, including VMs with hotplugged disks across Linux and Windows. Storage Platform owns these integration checks.

**Testing Goals**

- **[P0]** Same-cluster cross-namespace VM migration through the MTV API keeps the VM Running (unchanged boot time, guest boot ID and disk data), including VMs with hotplugged disks.
- **[P0]** Fixed-MAC VM migration with KubeMACPool enabled allows receiver coexistence, with the receiver retaining the fixed MAC while the source still exists.
- **[P0]** VM migration with a persistent-state PVC (vTPM/EFI) on RWO FS storage retains guest state in the target namespace, for Linux and Windows.
- **[P1]** An invalid migration request (e.g., invalid destination) is rejected without moving the VM, and the source VM remains Running.
- **[P1]** Cross-storage cross-namespace VM migration (storage A→B and B→A) keeps the VM Running (unchanged boot time, guest boot ID and disk data).

**Out of Scope (Testing Scope Exclusions)**

- **Dedicated throughput, large-scale and soak benchmarking**
  - *Rationale:* No quantitative benchmark is specified for this epic.
  - *Sign-off (Quality Owner or Product Manager):* Jenia Peimer / 22.12.2026

- **Parallel-migration capacity / scale limits**
  - *Rationale:* Scale testing is out of scope for this plan; parallel-migration capacity is owned by the scale suites.
  - *Sign-off (Quality Owner or Product Manager):* Jenia Peimer / 22.12.2026

- **Documentation and release-note content validation, and MTV progress/UI observability**
  - *Rationale:* Documentation and release-note are delivered by the documentation team as a dependency; the MTV UI/progress experience is not validated as a QE scenario in this plan.
  - *Sign-off (Quality Owner or Product Manager):* Jenia Peimer / 22.12.2026

- **Failure after migration starts (mid-migration failure and source recovery)**
  - *Rationale:* Handling of a migration that fails after it has started (e.g., source VM recovery/rollback mid-transfer) is owned by the underlying live-migration mechanism and its existing regression coverage; this plan validates the MTV same-cluster cross-namespace workflow, not post-start failure recovery.
  - *Sign-off (Quality Owner or Product Manager):* Jenia Peimer / 29.12.2026

**Test Limitations**

- None — reviewed and confirmed that no test limitations apply for this release.
  - *Sign-off:* Jenia Peimer / 22.12.2026

#### **2. Test Strategy**

**Functional**

- [x] **Functional Testing**
  - *Details:* Same-cluster MTV migration.
- [x] **Automation Testing**
  - *Details:* Automate all runtime scenarios in openshift-virtualization-tests; Linux in Tier 2, Windows in Tier 3.
- [x] **Regression Testing**
  - *Details:* Keep the KubeVirt namespace-migration suite - it uses no orchestrator (MTV).
- [ ] **Self-Validation Testing**
  - *Details:* Not adding. The tests require MTV. The need can be assessed later.

**Non-Functional**

- [ ] **Performance Testing**
  - *Details:* Out-of-scope

- [ ] **Scale Testing**
  - *Details:* Out-of-scope

- [ ] **Security Testing**
  - *Details:* No new authorization boundary is identified in this epic.

- [ ] **Usability Testing**
  - *Details:* Out of scope for this plan. The MTV UI/progress experience is not validated as a QE scenario; coverage is through the automated MTV API migration scenarios in Section III.

- [ ] **Monitoring**
  - *Details:* No new metric/alert acceptance requirement.

**Integration & Compatibility**

- [ ] **Compatibility Testing**
  - *Details:* Evaluated: No compatibility testing needed.
- [ ] **Upgrade Testing**
  - *Details:* Evaluated: No upgrade testing needed.
- [x] **Dependencies**
  - *Details:* MTV builds availability.
- [x] **Cross Integrations**
  - *Details:* Storage Platform owns MTV plus KubeVirt plus KubeMACPool handoff validation.

**Infrastructure**

- [ ] **Cloud Testing**
  - *Details:* No dedicated Cloud Provider is required; the feature is platform-agnostic and runs on the standard test cluster.

#### **3. Test Environment**

- **Cluster Topology:** One cluster with at least two schedulable workers compatible for live migration, and two distinct test namespaces.
- **OCP & OpenShift Virtualization Version(s):** OpenShift Virtualization CNV v5.1.0 and compatible MTV version.
- **CPU Virtualization:** VT-x or AMD-V enabled on baseline workers; supported virtualization capability on the cloud configuration.
- **Compute Resources:** Capacity for one source VM plus receiver VM.
- **Special Hardware:** No special hardware.
- **Storage:** Two OpenShift Virtualization-supported storage classes for cross-storage migration (e.g., `ocs-storagecluster-ceph-rbd-virtualization` and `hostpath-csi-basic` or any other supported storages).
- **Network:** OVN-Kubernetes pod network; KubeMACPool enabled for fixed-MAC scenarios.
- **Required Operators:** OpenShift Virtualization, MTV.
- **Platform:** No special platform.
- **Special Configurations:** No special configuration.

#### **3.1. Testing Tools & Frameworks**

- **Test Framework:** Standard tooling — no additional framework required.
- **CI/CD:** New tests will run in the existing tier2 and tier3 lanes.
- **Other Tools:** No other tools.

#### **4. Entry Criteria**

- [x] Requirements and design documents are **approved and merged**
- [x] Test environment can be **set up and configured** (see Section II.3 - Test Environment)
- [x] Design-phase kickoff and testability decisions confirmed with Development and QE (see Section I.3 Developer Handoff/QE Kickoff).

#### **5. Risks**

**Timeline/Schedule**

- **Risk:** Downstream integration and new automation may miss the CNV v5.1.0 feature freeze on 2026-11-30.
  - **Mitigation:** Prioritize all P0 automation.
  - *Estimated impact on schedule:* GA closure slips if required automation is not merged.
  - *Sign-off:* Jenia Peimer / 22.12.2026

**Test Coverage**

- **Risk:** Short disruptions may be missed by final-state observations.
  - **Mitigation:** Verify VM boot time and bootID are matching pre- and post-migration.
  - *Areas with reduced coverage:* Outages below observation resolution.
  - *Sign-off:* Jenia Peimer / 22.12.2026

**Test Environment**

- **Risk:** Restricted pool of environments, infrastructure outages.
  - **Mitigation:** Reserve a Bare-Metal cluster.
  - *Missing resources or infrastructure:* Available healthy multi-worker cluster.
  - *Sign-off:* Jenia Peimer / 22.12.2026

**Untestable Aspects**

- **Risk:** None — no untestable requirement identified.
  - **Mitigation:** Not applicable — no untestable requirement identified.

**Resource Constraints**

- **Risk:** Thin QE capacity, intermittent infrastructure outages.
  - **Mitigation:** Work harder and in case of infra outages escalate to the relevant team.
  - *Sign-off:* Jenia Peimer / 22.12.2026

**Dependencies**

- **Risk:** Hard to track MTV builds and what they contain. MTV bugs are not always updated with the fix build.
  - **Mitigation:** Work with MTV team if any clarifications needed.
  - *Dependent teams or components:* MTV delivery.
  - *Sign-off:* Jenia Peimer / 22.12.2026

**Other**

- **Risk:** None — all identified risks fit the categories above.
  - **Mitigation:** Not applicable — all identified risks fit the categories above.

---

### **III. Test Scenarios & Traceability**

- **[CNV-69751]** — As a VM owner, I want cross-namespace Live Migrate a VM.

  VM types to test:
  - VM with dataVolumeTemplate, InstanceType and Preference.
  - VM booting from a standalone DV.
  - VM booting from a standalone PVC + 3 hotplugged DVs/PVCs.

  - *Test Scenario:* **TS-01**: [Tier 2] Verify unchanged VM boot time, guest boot ID, and disk data on all disks.
    - *Priority:* P0

- **[CNV-69751]** — As a VM owner, I want to retain a fixed MAC address during namespace migration
  - *Test Scenario:* **TS-02**: [Tier 2] Verify fixed-MAC migration with KubeMACPool enabled allows receiver coexistence, with the receiver retaining the fixed MAC while the source still exists
    - *Priority:* P0

- **[CNV-69751]** — As a VM owner, I want my VM's persistent-state PVC retained during namespace migration

  VM types to test:
  - Linux VM with vTPM, dataVolumeTemplate, InstanceType and Preference.
  - Linux VM with vTPM booting from a standalone PVC (imitating VM migrated by MTV to OCP cluster from other virtualization provider).

  - *Test Scenario:* **TS-03**: [Tier 2] Verify unchanged VM boot time, guest boot ID, and disk data on all disks.
    - *Priority:* P0

  - *Test Scenario:* **TS-04**: [Tier 2] Verify VM with RWO FS persistent-state PVC migrates between namespaces and retains persistent guest state (vTPM/EFI and storage data) in the target persistent-state PVC
    - *Priority:* P0

- **[CNV-69751]** — As a VM owner, I want cross-namespace Live Migrate VM with persistent-state PVC and hotplugged disk

  VM types to test:
  - Linux VM with vTPM, dataVolumeTemplate, InstanceType and Preference, and 3 hotplugged DVs.
  - Windows VM with vTPM, dataVolumeTemplate, InstanceType and Preference, and 3 hotplugged DVs.
  - Windows VM with vTPM booting from a standalone PVC, and 3 hotplugged DVs.

  - *Test Scenario:* **TS-05**: [Tier 3] Verify unchanged VM boot time, guest boot ID, and disk data on all disks.
    - *Priority:* P0

  - *Test Scenario:* **TS-06**: [Tier 3] Verify persistent-state PVC migrates between namespaces and retains persistent guest state (vTPM/EFI and storage data) in the target persistent-state PVC.
    - *Priority:* P0

- **[CNV-69751]** — As a VM owner, I want invalid migration to be rejected

  - *Test Scenario:* **TS-07**: [Tier 2] Verify invalid destination is rejected without moving the VM, and the source VM remains Running
    - *Priority:* P1

- **[CNV-69751]** — As a VM owner, I want cross-namespace cross-storage Live Migrate a VM.

  VM types to test:
  - VM with dataVolumeTemplate boot disk, dataVolumeTemplate blank disk, InstanceType and Preference, and 1 hotplugged DV.

  - *Test Scenario:* **TS-08**: [Tier 2] Running VM migrated across namespace from storage A to storage B. VM boot time, boot ID and storage data unchanged.
    - *Priority:* P1

  - *Test Scenario:* **TS-09**: [Tier 2] Running VM migrated across namespace from storage B to storage A. VM boot time, boot ID and storage data unchanged.
    - *Priority:* P1

---

### **IV. Sign-off and Approval**

This Software Test Plan requires sign-off from at least one person per function:

- Feature Owner: Alexander Wels @awels
- Quality Owner: Jenia Peimer @jpeimer
- Product Manager: Peter Lauterbach @peterclauterbach (can be delegated to Dan Kenigsberg @dankenigsberg if needed)
