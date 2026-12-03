# Openshift-virtualization-tests Test plan

## **Backup and Restore for VirtualMachineTemplates - Quality Engineering Plan**

### **Metadata & Tracking**

- **Enhancement(s):**
  - [KubeVirt backup and restore integration documentation](https://github.com/kubevirt/kubevirt/blob/main/docs/backup-restore-integration.md)
  - [KubeVirt Velero plugin VirtualMachineTemplate support](https://github.com/kubevirt/kubevirt-velero-plugin/pull/453)
- **Feature Tracking:** [VIRTSTRAT-529](https://redhat.atlassian.net/browse/VIRTSTRAT-529)
- **Epic Tracking:** [CNV-94679](https://redhat.atlassian.net/browse/CNV-94679)
- **Feature Maturity:**
  - DP: N/A
  - TP: N/A
  - GA: CNV v5.1.0
- **QE Owner(s):** Geetika Kapoor
- **Owning SIG:** sig-infra
- **Participating SIGs:** sig-storage

**Document Conventions (if applicable):**
- **OADP:** OpenShift API for Data Protection, the product’s backup and restore interface.
- **Velero:** The backup and restore engine used by OADP.
- **VirtualMachineTemplate:** A reusable VirtualMachine definition that users save, parameterize, and process into new VirtualMachines.
- **VirtualMachineTemplateRequest:** A one-shot request that captures an existing VirtualMachine into a VirtualMachineTemplate.
- **Golden image:** The disk image DataVolume, PersistentVolumeClaim, VolumeSnapshot, or DataSource that a template depends on.
- **Data Mover:** The OADP mechanism that moves backup data to backup storage.
- **Namespace remapping:** Restoring into a different namespace while keeping embedded references usable.

### **Feature Overview**

VirtualMachine owners can use OADP and Velero to back up and restore VirtualMachineTemplate resources together with the disks, volumes, and configuration they reference. This preserves a trusted template as a reusable unit instead of requiring users to recreate it manually after loss or migration. Restore also supports moving a template to a different namespace while keeping its internal references usable. The feature is targeted for General Availability in OpenShift Virtualization CNV v5.1.0.

---

### **I. Motivation and Requirements Review (QE Review Guidelines)**

This section documents the mandatory QE review process. The goal is to understand the feature's value, technology, and testability before formal test planning.

*This section records the quality interpretation of the feature. Its purpose is to expose misunderstandings before testing starts, so reviewers should check it against their own understanding of the feature.*

#### **1. Requirement & User Story Review Checklist**

- [x] **Review Requirements**
  - *List the key D/S requirements reviewed:*
    - Back up and restore a VirtualMachineTemplate through OADP/Velero.
    - Preserve all disks and other volumes referenced by the template.
    - Keep the restored template usable for creating a running VirtualMachine.
    - Support restore into a different namespace when OADP remaps namespaces.
    - Do not restore the one-shot VirtualMachineTemplateRequest that originally captured the template.

- [x] **Understand Value and Customer Use Cases**
  - *Describe the feature's value to customers:*
    - Customers can recover reusable VirtualMachineTemplate resources with existing trusted backup tooling.
    - Templates remain useful after namespace loss, accidental deletion, or migration to another namespace.
    - Dependency-aware backup reduces the risk of restoring a template whose golden image or configuration is missing.
  - *List the customer use cases identified:*
    - As a VirtualMachine owner, I want to back up a template I captured from a running VirtualMachine.
    - As a VirtualMachine owner, I want to restore that template after its namespace is deleted and create a new running VirtualMachine from it.
    - As a VirtualMachine owner, I want to restore a template into a different namespace and still create a running VirtualMachine from it.
    - As a VirtualMachine owner, I want backup and restore to preserve the template’s disks, volumes, instance type, and preference.

- [x] **Testability**
  - *Note any requirements that are unclear or untestable:*
    - None. Backup completion, restore completion, resource existence, readiness, and VirtualMachine startup provide observable pass and fail conditions.

- [x] **Acceptance Criteria**
  - *List the acceptance criteria:*
    - Backup and restore through OADP/Velero should be possible.
    - Upstream doc updated.
    - Notification of backup vendors triggered.
  - *Note any gaps or missing criteria:*
    - The epic does not state an explicit recovery-time or data-integrity target.
    - The epic does not define which backup vendors must be notified or what evidence closes that notification criterion.

- [x] **Non-Functional Requirements (NFRs)**
  - *List applicable NFRs and their targets:*
    - Compatibility: Backup and restore must work with OADP Data Mover and snapshot-capable storage.
    - Data integrity: A restored template must remain usable and must create a running VirtualMachine.
    - Usability: Backup and restore must use existing OADP/Velero workflows rather than a new user interface.
  - *Note any NFRs not covered and why:*
    - Performance and scale: No latency, throughput, or concurrent-template targets are defined.
    - Security: No new authorization boundary is introduced; existing OADP and VirtualMachineTemplate permissions apply.
    - Monitoring: No new metrics or alerts are required by the epic.

#### **2. Feature Limitations**

The limitations are documented to ensure alignment between development, QA, and product teams.
The following are confirmed product constraints accepted before testing begins.

- **Restored golden-image DataVolumes lose their owner reference**
  - The restored DataVolume remains usable, but it is no longer garbage-collected together with the VirtualMachineTemplate that originally owned it.
  - *Sign-off:* [Name/Date]

- **Unresolved template parameters are not expanded into concrete dependencies**
  - The template itself is backed up and restored, but automatic dependency discovery cannot follow a reference whose name or namespace remains an unresolved parameter placeholder.
  - *Sign-off:* [Name/Date]

- **VirtualMachineTemplateRequest is not restored**
  - Restore intentionally skips the one-shot capture request and restores the VirtualMachineTemplate it already produced.
  - *Sign-off:* [Name/Date]

#### **3. Technology and Design Review**

- [x] **Developer Handoff/QE Kickoff**
  - *Key takeaways and concerns:*
    - Backup must discover the template’s embedded VirtualMachine dependencies, not only the template object.
    - Golden images can be represented by DataVolumes, PersistentVolumeClaims, VolumeSnapshots, or DataSources.
    - Namespace remapping must rewrite references embedded inside the template, not only the template’s metadata.
    - A restored VirtualMachineTemplateRequest must not rerun capture against a possibly different source VirtualMachine.
    - Parameter placeholders and namespace defaults are the main dependency-discovery risks.

- [x] **Technology Challenges**
  - *List identified challenges:*
    - Dependency graphs can cross DataVolumes, PersistentVolumeClaims, VolumeSnapshots, DataSources, secrets, config maps, service accounts, and network attachments.
    - A golden image may be PVC-only, DataSource-backed, or nested behind another DataSource.
    - Template parameters may be unresolved or may carry fixed default values.
    - Restored owner references and shared DataSources can affect cleanup and overwrite behavior.
  - *Impact on testing approach:*
    - Tests must exercise the full backup-delete-restore-reuse workflow, not only object existence.
    - Targeted scenarios are needed for DataSource chains, PVC-only sources, namespace remapping, and parameterized references.

- [x] **API Extensions**
  - *List new or modified APIs:*
    - No new user-facing API is introduced by this epic.
    - Existing VirtualMachineTemplate and VirtualMachineTemplateRequest resources are included in OADP/Velero backup and restore.
    - Backup tooling uses dependency discovery to identify the resources belonging to a template.
  - *Testing impact:*
    - Verify that existing template APIs remain usable after restore and that dependency discovery captures the resources needed to create a VirtualMachine.

- [x] **Test Environment Needs**
  - *See environment requirements in Section II.3 and testing tools in Section II.3.1*

- [x] **Topology Considerations**
  - *Describe topology requirements:*
    - Same-namespace backup and restore is the primary workflow.
    - Namespace-mapped restore is also supported and must keep embedded references usable.
    - OADP Data Mover and snapshot-capable storage are required for the destructive backup and restore scenarios.
  - *Impact on test design:*
    - Scenarios must delete the source namespace before restore to prove recovery rather than object persistence.
    - A separate namespace-mapping scenario must verify that references inside the restored template point to the target namespace.

### **II. Software Test Plan (STP)**

This STP serves as the **overall roadmap for testing**, detailing the scope, approach, resources, and schedule.

#### **1. Scope of Testing**

This plan covers OADP/Velero backup and restore of VirtualMachineTemplate resources and the dependencies needed to create a running VirtualMachine from a restored template. It targets General Availability in OpenShift Virtualization CNV v5.1.0.

**Testing Goals**

- **[P0]** As a VirtualMachine owner, verify a captured template can be backed up, restored after namespace deletion, and used to create a running VirtualMachine.
- **[P0]** As a VirtualMachine owner, verify a restored template keeps its instance type, preference, and golden image usable.
- **[P0]** As a VirtualMachine owner, verify namespace-mapped restore keeps embedded references usable in the target namespace.
- **[P0]** As a VirtualMachine owner, verify a backup that cannot capture a required dependency reports a clear failure.
- **[P1]** As a VirtualMachine owner, verify DataSource-backed and PVC-only golden images are captured and restored.
- **[P1]** As a VirtualMachine owner, verify a template with fixed parameter defaults preserves its concrete dependencies.
- **[P1]** As a VirtualMachine owner, verify restore does not recreate the one-shot VirtualMachineTemplateRequest.

**Priority Levels:**
- **P0**: Blocks GA - must be complete before release
- **P1**: High priority - required for full feature coverage
- **P2**: Nice-to-have - can be deferred if timeline constraints exist

**Out of Scope (Testing Scope Exclusions)**

The following items are explicitly Out of Scope for this test cycle and represent intentional exclusions.
No verification activities will be performed for these items, and any related issues found will not be classified as defects for this release.

- **Documentation authoring and Vale linting**
  - *Rationale:* Upstream and product documentation are tracked by CNV-94681 and CNV-98168; QE reviews the resulting user workflow but does not own documentation authoring or linting.
  - *Sign-off (Quality Owner or Product Manager):* [Name/Date]

- **Backup partner notification coordination**
  - *Rationale:* CNV-94691 tracks notification of backup vendors; it is a business coordination outcome rather than a cluster behavior testable by QE automation.
  - *Sign-off (Quality Owner or Product Manager):* [Name/Date]

- **Performance and scale testing**
  - *Rationale:* The epic defines no latency, throughput, concurrent-template, or backup-size target.
  - *Sign-off (Quality Owner or Product Manager):* [Name/Date]

- **Cloud-specific backup behavior**
  - *Rationale:* The feature is implemented in the Velero plugin and dependency graph; no cloud-specific backup requirement is defined.
  - *Sign-off (Quality Owner or Product Manager):* [Name/Date]

**Test Limitations**

- **Destructive OADP environment required**
  - Backup and restore scenarios delete the source namespace and depend on OADP Data Mover, Velero, and snapshot-capable storage.
  - *Sign-off:* [Name/Date]

- **No backup-vendor environment**
  - Vendor-specific backup behavior cannot be exercised in the CNV QE cluster.
  - *Sign-off:* [Name/Date]

#### **2. Test Strategy**

**Functional**

- [x] **Functional Testing** — Validates that the feature works according to specified requirements and user stories
  - *Details:* Exercise template backup, namespace deletion, restore, dependency recovery, and creation of a running VirtualMachine from the restored template.

- [x] **Automation Testing** — Confirms test automation plan is in place for CI and regression coverage (all tests are expected to be automated)
  - *Details:* Automate the primary backup-delete-restore-reuse workflow in the OADP test suite; reuse existing template-processing helpers for VirtualMachine creation.

- [x] **Regression Testing** — Verifies that new changes do not break existing functionality
  - *Details:* Run the existing OADP Data Mover suite, VirtualMachineTemplate processing suite, and template upgrade-continuity suite; the existing upgrade suite already covers template persistence across cluster upgrade.

- [ ] **Self-Validation Testing** — Should any of the new tests be included in the self-validation test package?
  - *Details:* Not applicable. The workflow is destructive, requires OADP and snapshot storage, and is too slow for the self-validation package.

**Non-Functional**

- [ ] **Performance Testing** — Validates feature performance meets requirements (latency, throughput, resource usage)
  - *Details:* Not applicable. No performance target is defined; see Out of Scope.

- [ ] **Scale Testing** — Validates feature behavior under increased load and at production-like scale (e.g., large number of VMs, nodes, or concurrent operations)
  - *Details:* Not applicable. No concurrent-template or backup-scale target is defined; see Out of Scope.

- [ ] **Security Testing** — Verifies security requirements, RBAC, authentication, authorization, and vulnerability scanning
  - *Details:* Not applicable. No new authorization boundary is introduced; existing OADP and VirtualMachineTemplate permissions remain in force.

- [ ] **Usability Testing** — Validates user experience and accessibility requirements
  - *Details:* Not applicable. The feature uses the existing OADP/Velero workflow and introduces no new UI or CLI surface.

- [ ] **Monitoring** — Does the feature require metrics and/or alerts?
  - *Details:* Not applicable. The epic does not require new metrics or alerts.

**Integration & Compatibility**

- [x] **Compatibility Testing** — Ensures feature works across supported platforms, versions, and configurations
  - *Details:* Verify the workflow with OADP Data Mover and snapshot-capable storage; include DataSource-backed and PVC-only golden-image sources.

- [ ] **Upgrade Testing** — Validates upgrade paths from previous versions, data migration, and configuration preservation
  - *Details:* Not applicable to this epic. Existing VirtualMachineTemplate upgrade-continuity coverage remains in the regression suite, and this feature introduces no new cluster-upgrade conversion.

- [ ] **Dependencies** — Blocked by deliverables from other components/products. Identify what we need from other teams before we can test.
  - *Details:* No additional team delivery is required for the merged plugin and documentation work; the open QE and dependency-graph changes are tracked as schedule risks.

- [x] **Cross Integrations** — Does the feature affect other features or require testing by other teams? Identify the impact we cause.
  - *Details:* OADP/Velero, CDI DataVolumes, DataSources, snapshot storage, and VirtualMachineTemplate processing must work together; sig-storage owns the DataSource and storage-backed dependency scenarios.

**Infrastructure**

- [ ] **Cloud Testing** — Does the feature require multi-cloud platform testing? Consider cloud-specific features.
  - *Details:* Not applicable. No cloud-specific behavior is defined; see Out of Scope.

#### **3. Test Environment**

- **Cluster Topology:** 3-master/3-worker cluster with OADP installed

- **OCP & OpenShift Virtualization Version(s):** OCP [confirm] with OpenShift Virtualization CNV v5.1.0

- **CPU Virtualization:** VT-x (Intel) or AMD-V enabled

- **Compute Resources:** Sufficient for a RHEL VirtualMachine, golden-image clone, and OADP Data Mover transfer

- **Special Hardware:** N/A

- **Storage:** Snapshot-capable storage class supported by OADP Data Mover

- **Network:** OVN-Kubernetes, IPv4

- **Required Operators:** OADP operator with Velero and the kubevirt-velero-plugin build that supports VirtualMachineTemplate

- **Platform:** Bare metal

- **Special Configurations:** RHEL 10 DataSource available; OADP Data Mover enabled

#### **3.1. Testing Tools & Frameworks**

- **Test Framework:** Standard

- **CI/CD:** N/A

- **Other Tools:** OADP/Velero with Data Mover and the kubevirt-velero-plugin; TS-06 and TS-12 have upstream end-to-end coverage in kubevirt-velero-plugin, while this repository executes all of its scenarios as Tier 2 OpenShift workflows

#### **4. Entry Criteria**

The following conditions must be met before testing can begin:

- [ ] Requirements and design documents are **approved and merged**
- [ ] Test environment can be **set up and configured** (see Section II.3 - Test Environment)
- [ ] OADP, Velero, and the kubevirt-velero-plugin are deployed and healthy
- [ ] Snapshot-capable storage class and RHEL 10 DataSource are available
- [ ] A captured VirtualMachineTemplate with instance type, preference, and golden-image dependency is available
- [ ] The QE automation change for VirtualMachineTemplate backup and restore is merged or available in the test branch

#### **5. Risks**

**Timeline/Schedule**

- **Risk:** The open dependency-graph and QE automation changes may not merge before the CNV v5.1.0 test cycle.
  - **Mitigation:** Prioritize the already merged plugin workflow, track the open PRs daily, and keep the automated scenario focused on the primary backup-delete-restore-reuse path.
  - *Estimated impact on schedule:* 1-2 weeks if the open changes remain unresolved
  - *Sign-off:* [Name/Date]

**Test Coverage**

- **Risk:** Dependency-graph edge cases such as nested DataSources, PVC-only sources, and parameterized references may be missed.
  - **Mitigation:** Include targeted scenarios for each edge case and use PR review findings as the coverage checklist.
  - *Areas with reduced coverage:* Vendor-specific backup implementations and unsupported cross-namespace dependency patterns
  - *Sign-off:* [Name/Date]

**Test Environment**

- **Risk:** OADP Data Mover or snapshot-capable storage may be unavailable or unstable in the QE cluster.
  - **Mitigation:** Validate the environment before running destructive tests and reuse the existing OADP fixtures that already exercise Data Mover.
  - *Missing resources or infrastructure:* A stable snapshot-capable storage class with sufficient capacity for golden-image transfer
  - *Sign-off:* [Name/Date]

**Untestable Aspects**

- **Risk:** Backup-vendor notification cannot be validated by a cluster test.
  - **Mitigation:** Use the notification record from CNV-94691 and the merged upstream documentation as evidence.
  - *Alternative validation approach:* Review the partner notification record and documentation update rather than executing a vendor workflow.
  - *Sign-off:* [Name/Date]

**Resource Constraints**

- **Risk:** Destructive backup and restore tests are slow and compete with other OADP and storage tests.
  - **Mitigation:** Prioritize P0 scenarios, share fixtures, and run edge-case scenarios in a dedicated OADP lane.
  - *Current capacity gaps:* Limited concurrent OADP lanes with snapshot storage
  - *Sign-off:* [Name/Date]

**Dependencies**

- **Risk:** The kubevirt-velero-plugin, KubeVirt dependency discovery, OADP, and storage versions must be aligned.
  - **Mitigation:** Pin the test lane to a build that contains the merged plugin change and verify the OADP and storage versions before execution.
  - *Dependent teams or components:* OADP, storage, and KubeVirt infrastructure
  - *Sign-off:* [Name/Date]

---

### **III. Test Scenarios & Traceability**

- **[CNV-94679]** — As a VirtualMachine owner, I want to back up and restore a captured template with all dependencies needed to create a running VirtualMachine
  - *Test Scenario:* **TS-01**: [Tier 2] Verify restored template creates running VM
    - *Priority:* P0
  - *Test Scenario:* **TS-02**: [Tier 2] Verify restored instance type and preference exist
    - *Priority:* P0
  - *Test Scenario:* **TS-03**: [Tier 2] Verify backup reports missing dependency clearly
    - *Priority:* P0

- **[CNV-94680]** — As a VirtualMachine owner, I want OADP to discover the golden image and configuration referenced by my template
  - *Test Scenario:* **TS-04**: [Tier 2] Verify golden image restores with template
    - *Priority:* P1
  - *Test Scenario:* **TS-05**: [Tier 2] Verify DataSource chain restores backing storage
    - *Priority:* P1
  - *Test Scenario:* **TS-06**: [Tier 2] Verify PVC-only golden image restores
    - *Priority:* P1
    - *Upstream coverage:* kubevirt-velero-plugin tests/vmt_backup_test.go (e2e, kubevirt clusters only)
  - *Test Scenario:* **TS-07**: [Tier 2] Verify restored template uses referenced configuration
    - *Priority:* P1

- **[CNV-94682]** — As a VirtualMachine owner, I want dependency discovery to preserve template references during namespace-mapped restore
  - *Test Scenario:* **TS-08**: [Tier 2] Verify namespace-mapped restore remains usable
    - *Priority:* P0
  - *Test Scenario:* **TS-09**: [Tier 2] Verify parameter defaults preserve dependencies
    - *Priority:* P1
  - *Test Scenario:* **TS-10**: [Tier 2] Verify unresolved parameter template restores unchanged
    - *Priority:* P1

- **[CNV-96763]** — As a VirtualMachine owner, I want the captured source VM removed before backup so restore proves the template graph is self-contained
  - *Test Scenario:* **TS-11**: [Tier 2] Verify restore works after source deletion
    - *Priority:* P0
  - *Test Scenario:* **TS-12**: [Tier 2] Verify restore skips capture request
    - *Priority:* P1
    - *Upstream coverage:* kubevirt-velero-plugin tests/vmt_backup_test.go (e2e, kubevirt clusters only)

- **[CNV-94681]** — As a VirtualMachine owner, I want documented backup and restore procedures to match the tested workflow
  - *Test Scenario:* **TS-13**: [Tier 2] Verify documented restore workflow succeeds
    - *Priority:* P1

---

### **IV. Sign-off and Approval**

This Software Test Plan requires sign-off from at least one person per function:

- Feature Owner: Felix Matouschek
- Quality Owner: Geetika Kapoor
- Product Manager: [Name / @github-handle]
