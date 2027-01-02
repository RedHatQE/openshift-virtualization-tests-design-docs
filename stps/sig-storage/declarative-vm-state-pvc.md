# Openshift-virtualization-tests Test plan

## **Clone and Storage Migration support for VMState PVC - Quality Engineering Plan**

### **Metadata & Tracking**

- **Enhancement(s):** [KubeVirt VEP #312: Declarative VMState PVC](https://github.com/kubevirt/enhancements/blob/main/veps/sig-storage/312-declarative-vmstate/vep.md)
- **Feature Tracking:** N/A — no feature-level parent is assigned in Jira.
- **Epic Tracking:** [CNV-79308](https://redhat.atlassian.net/browse/CNV-79308)
- **Feature Maturity:**
  - DP: CNV v5.1.0
  - TP: CNV v5.2.0
  - GA: CNV v5.3.0
- **QE Owner(s):** [Emanuele Prella](https://github.com/ema-aka-young)
- **Owning SIG:** sig-storage
- **Participating SIGs:** N/A

**Document Conventions:**

- **VMState PVC:** A persistent storage volume that holds virtual machine state such as vTPM, EFI, and change-tracking data.
- **vTPM:** Virtual Trusted Platform Module.
- **EFI:** Extensible Firmware Interface.
- **CBT:** QEMU Changed Block Tracking, which enables incremental backups of VM disks.
- **CBT test disk:** A persistent guest disk on a dedicated PVC that supports online incremental backup. Keep the disk PVC and its VM volume name unchanged when moving VMState or attaching the disk to the adopter.
- **Backup tracker:** User-facing resource that tracks a VM's CBT backup checkpoints for full and incremental backup chains.
- **`DeclarativeVMState`:** Feature gate that allows a VM to reference an existing VMState PVC or request a new PVC through a volume claim template.
- **`IncrementalBackup`:** Feature gate that makes full and incremental VM backups available.
- **Declarative VMState:** The VM owner references or requests a VMState PVC in the VM configuration.
- **Implicit VMState:** OpenShift Virtualization creates the VMState PVC automatically.
- **Declarative-source snapshot:** A snapshot taken from a VM that explicitly references an existing VMState PVC or requests one through a volume claim template.
- **Source storage:** The storage class or volume used before a clone or storage migration operation.

### **Feature Overview**

OpenShift Virtualization will preserve captured vTPM and EFI state when users clone a virtual machine or migrate its storage. Guests depend on this state for security and boot continuity. The feature covers independent clone storage, state storage migration, and continued use of the target volume, including during Windows live storage migration. CBT history follows the same VM when its VMState PVC moves and is cleared when a different VM adopts the PVC. Feature Limitations describes what happens when a snapshot lacks captured state. The plan targets GA and marks checks also required at Tech Preview with [TP].

---

### **I. Motivation and Requirements Review (QE Review Guidelines)**

QE interprets the clone and storage migration requirements as preserving usable guest state across both operations. A clone needs independent state storage, and a migrated VM must continue using its migrated state when source storage becomes inaccessible.

#### **1. Requirement & User Story Review Checklist**

- [x] **Review Requirements**
  - *List the key D/S requirements reviewed:*
    - [CNV-98256](https://redhat.atlassian.net/browse/CNV-98256): Clone captured VMState, adopt released VMState, move RWO VMState using a claim template, and report the active PVC. Preserve the VM's backup history when moving its storage and clear that history when a different VM adopts the PVC. See the [merged implementation](https://github.com/kubevirt/kubevirt/pull/19173) for the behavior contract.
    - [CNV-100645](https://redhat.atlassian.net/browse/CNV-100645): Clone VMs from implicit VMState sources into declarative targets once the tested build contains the fix.
    - [CNV-79312](https://redhat.atlassian.net/browse/CNV-79312): Tracks upgrade consideration. QE proposes verifying that pre-upgrade guest state remains usable on the same VM and PVC. The supported release pair still needs confirmation.

- [x] **Understand Value and Customer Use Cases**
  - *Describe the feature's value to customers:* Customers can clone captured security/boot state or migrate persistent state without losing it or accidentally sharing it between VMs; uncaptured-state snapshots report the limitation instead of silently reusing the source.
  - *List the customer use cases identified:*
    - As a VM owner, I want my clone to retain any captured vTPM state and EFI variables from the source VM so that its security and boot settings carry over.
    - As a VM owner, I want to move my VM's guest disks and VMState PVC to a different storage class and keep using its saved vTPM state and EFI variables.

- [x] **Testability**
  - *Note any requirements that are unclear or untestable:* The acceptance criteria require new end-to-end checks and extensions to the existing Windows storage migration and CBT tests. Legacy clone, GA upgrade, and source-independence execution depend on their criteria in II.4.

- [x] **Acceptance Criteria**
  - *List the acceptance criteria:*
    - A clone with captured VMState can read the source VM's saved vTPM-protected data and EFI variables and uses a separate VMState PVC.
    - After storage migration, the VM reports the target VMState PVC as active and can read the vTPM-protected data and EFI variables saved before the move.
    - After Windows live storage migration, all guest disks and the active VMState PVC use the target storage class.
    - During Windows live storage migration, the VM stays running from start to completion without a stop or restart.
    - After storage migration, the VM can start from the same target VMState PVC while the original VMState volume cannot be mounted, read its saved EFI variables, and either read saved vTPM-protected data (Linux) or boot and unlock TPM-protected BitLocker automatically without a recovery key (Windows).
    - A clone from a declarative-source snapshot without captured VMState reports the missing state. With a claim template inherited from the snapshot, the clone warns and starts with fresh independent state. Without an inherited template, the clone is rejected.
    - The same VM can take an incremental backup from its pre-migration checkpoint after RWO VMState storage migration.
    - A different VM adopting the released PVC backs up the tracked disk in full, then takes an incremental backup from its own new checkpoint.
  - *Note any gaps or missing criteria:* The epic leaves failure recovery and Windows continuity thresholds unspecified. The plan uses preservation of saved guest state and uninterrupted guest runtime as observable QE criteria. VEP templating and PVC sizing workflows are outside the clone, storage migration, and released-state adoption scope tracked here.

- [x] **Non-Functional Requirements (NFRs)**
  - *List applicable NFRs and their targets:*
    - Security and integrity: captured vTPM and EFI state remains usable after clone or storage migration. Concurrent writers cannot share the same VMState PVC.
    - Compatibility and reliability: source adoption, clone and storage migration preserve saved guest state. Failed operations preserve the original volume and state.
    - Backup integrity requires preserving CBT history during same-VM VMState storage migration and clearing it on adoption by a different VM.
    - Observability: users can identify the active state volume and distinguish unavailable state, exclusive-use rejection and fresh-state fallback through VM status or warning events.
    - Usability: II.2 covers API status, error, and warning feedback. OpenShift web console and accessibility testing is documented as out of scope in II.1.
    - Downtime: Windows live storage migration must complete without stopping or restarting the guest.
    - Documentation: review release notes and clone, VM live migration, and storage migration caveats against delivered behavior, including legacy-source, uncaptured-state, and storage-migration boundaries. Complete the reviews tracked by [CNV-79311](https://redhat.atlassian.net/browse/CNV-79311) and [CNV-79315](https://redhat.atlassian.net/browse/CNV-79315) before feature sign-off.
  - *Note any NFRs not covered and why:*
    - Performance and scale benchmarking have no feature-specific targets. Functional checks respect the cluster's configured VM live migration parallelism and storage capacity limits.
    - Monitoring introduces no new metrics or alerts. Functional tests cover user-visible state and failure reporting.
    - Connectivity: The guest runtime check covers continuity during Windows storage migration. The feature defines no separate network interruption or throughput target.
    - Portability: The plan covers the workflows on the qualified CSI storage and OpenShift platform in II.3. The feature defines no cloud-specific requirement.

#### **2. Feature Limitations**

- **RWO VMState PVC referenced only by source blocks VM live migration without a volume claim template**
  - *Sign-off:* [Alvaro Romero](https://github.com/alromeros)/2026-11-25

- **Declarative VMState storage requires Filesystem volume mode**
  - *Sign-off:* [Alvaro Romero](https://github.com/alromeros)/2026-11-25

- **An existing implicit-state VM cannot be converted in place by adding declarative state configuration**
  - A new or recreated VM may adopt its released legacy PVC.
  - *Sign-off:* [Alvaro Romero](https://github.com/alromeros)/2026-11-25

- **Legacy implicit-state cloning is blocked until the CNV-100645 fix is included in the tested build**
  - [CNV-100645](https://redhat.atlassian.net/browse/CNV-100645) tracks cloning from an implicit source into a declarative target. Confirm that the fix in [KubeVirt PR #19814](https://github.com/kubevirt/kubevirt/pull/19814) is present in the tested build before executing those variants.
  - *Sign-off:* [Alvaro Romero](https://github.com/alromeros)/2026-11-25

- **A snapshot cannot preserve state it did not capture**
  - For a declarative-source snapshot, restoring to a different VM without an inherited volume claim template is rejected. With an inherited template, the user receives a warning and the target starts with fresh, independent state.
  - *Sign-off:* [Alvaro Romero](https://github.com/alromeros)/2026-11-25

#### **3. Technology and Design Review**

- [x] **Developer Handoff/QE Kickoff**
  - *Key takeaways and concerns:* QE reviewed the [declarative VMState design](https://github.com/kubevirt/enhancements/blob/main/veps/sig-storage/312-declarative-vmstate/vep.md) and [CNV-98256](https://redhat.atlassian.net/browse/CNV-98256). Verify that a clone has an independent copy of saved state and that a migrated VM reports and uses state on the target storage.

- [x] **Technology Challenges**
  - *List identified challenges:* Persistent vTPM and EFI state is security- and boot-sensitive, storage behavior differs across storage classes, and Windows live storage migration must coordinate disk migration with VMState storage migration.
  - *Impact on testing approach:* Compare saved guest vTPM-protected data and EFI variables to verify state preservation. Cover direct and snapshot clones from declarative and, once the fix is delivered, legacy sources. Moving an RWO VMState PVC to a target storage class happens during VM live migration via the volume claim template. For Windows live storage migration, the storage migration plan supplies the guest-disk destinations and the VM's volume claim template supplies the RWO VMState destination. Ordinary RWX VM live migration may reuse the shared state volume.

- [x] **API Extensions**
  - *List new or modified APIs:* The declarative VMState API lets users reference an existing PVC or request one through a volume claim template, and VM status reports the active VMState volume.
  - *Testing impact:* Cover released-source adoption and missing-source reporting, target creation, active-volume reporting, and continued use of the correct volume after clone or storage migration. Reuse existing feature-level contracts for Linux adoption, exclusive use, and missing-source errors.

- [x] **Test Environment Needs**
  - *See environment requirements in Section II.3 and testing tools in Section II.3.1*

- [x] **Topology Considerations**
  - *Describe topology requirements:* Use an OpenShift Virtualization cluster with two distinct supported storage classes and schedulable source and destination nodes for VM live migration.
  - *Impact on test design:* Clone and storage-migration scenarios can share cluster setup. Keep both storage classes available to the workers selected for Windows live storage migration. Use a disposable source volume for TS-011 and TS-024 so the checks can make that volume unavailable while keeping target storage available.

### **II. Software Test Plan (STP)**

#### **1. Scope of Testing**

**Testing Goals**

- **[P0] [TP]** Verify that Linux and Windows direct and snapshot clones with captured state use independent storage and preserve vTPM and EFI state. Exercise declarative sources on both milestones. Run the legacy-source variants at each milestone when the build meets the CNV-100645 entry criterion in II.4.
- **[P0] [TP]** Verify that native RWO storage migration and Windows live storage migration use the target storage class and preserve saved vTPM and EFI state. Verify that Windows live storage migration keeps the guest running throughout.
- **[P1] [TP]** Verify that a failed clone leaves original state usable. For a declarative-source snapshot without captured state, verify rejection without an inherited claim template and a warning with fresh, independent state when the clone inherits a template.
- **[P1] [TP]** Verify that failed native storage migration or Windows live storage migration leaves the original vTPM and EFI state usable.
- **[P1] [TP]** Verify that a VM with a source-only RWO VMState PVC reports why VM live migration is blocked and can complete it after the owner adds a volume claim template and restarts the VM.
- **[P1] [TP]** Verify that after native RWO storage migration or Windows live storage migration, the VM can start from the migrated VMState PVC while the original VMState volume cannot be mounted, read saved EFI state, and either read saved vTPM-protected data (Linux) or unlock TPM-protected BitLocker automatically without a recovery key (Windows).
- **[P1] [TP]** Verify that Windows can adopt released state and retain saved vTPM and EFI state across reboot. Run the existing Linux adoption and startup-error checks in II.2.
- **[P1] [TP]** Verify that a different VM adopting a released VMState PVC starts its own backup chain with a full backup and continues it with an incremental backup. The upstream ownership unit test in II.2 verifies that adoption clears the previous VM's CBT data.
- **[P1] [TP]** Verify that the same VM retains its CBT checkpoint and can continue incremental backups after its RWO VMState PVC moves to the target storage class.
- **[P1]** Verify that Linux and Windows still use their previously migrated VMState PVCs and can read saved vTPM and EFI state after a supported upgrade to GA.
- **[P2]** Verify that changing vTPM and EFI test values in a Windows clone leaves the source VM's saved values intact.

**Priority Levels:**

- **P0** blocks GA.
- **P1** is required for full feature coverage.
- **P2** can be deferred if the schedule is constrained.

**Out of Scope (Testing Scope Exclusions)**

- **Performance and scale benchmarking**
  - *Rationale:* QE will verify functional behavior within the lab's VM live migration and storage limits. Jira and the design define no latency, throughput, or scale target to benchmark.
  - *Sign-off (Quality Owner or Product Manager):* [Krzysztof Majcher](https://github.com/kmajcher-rh)/2026-12-17

- **OpenShift web console workflows and accessibility**
  - *Rationale:* Declarative VMState configuration, clone, and storage migration workflows are API/YAML-driven, and dedicated web console and accessibility testing does not add sufficient customer value for this release. API status, warning, and rejection feedback are covered in II.2.
  - *Sign-off (Quality Owner or Product Manager):* [Krzysztof Majcher](https://github.com/kmajcher-rh)/2026-12-17

**Test Limitations**

- **Source-storage fault injection is restricted to isolated, disposable storage**
  - Qualify a source-volume disconnect or equivalent scoped fault that leaves target storage available through a VM stop and start. Confirm the source is inaccessible and the fresh guest instance can use its saved state from the target.
  - *Sign-off:* [Alvaro Romero](https://github.com/alromeros)/2026-11-25

#### **2. Test Strategy**

**Functional**

- [x] **Functional Testing** — Validates that the feature works according to specified requirements and user stories
  - *Details:* Cover VM clone, native storage migration, Windows live storage migration, persistent-state usability, target-volume reference, and source-storage independence. Exercise direct and snapshot clones with captured state from declarative sources on Linux and Windows. Repeat with legacy sources when the build includes the fix in I.2.

- [x] **Automation Testing** — Confirms test automation plan is in place for CI and regression coverage (all tests are expected to be automated)
  - *Details:* Run the existing cluster regressions listed under Regression Testing. Automate Tier 2 Linux workflows and Tier 3 Windows workflows in RedHatQE/openshift-virtualization-tests. Run the TP-tagged cases at Tech Preview and GA. Run the Linux and Windows upgrade cases for GA.

- [x] **Regression Testing** — Verifies that new changes do not break existing functionality
  - *Details:* Run the existing SIG Storage cluster regressions on the feature build. Use upstream unit coverage for the contracts listed separately below.
    - Existing KubeVirt startup checks cover released-storage adoption by a second Fedora VM, including reads of the saved TPM secret and EFI variable. They also cover missing-PVC and in-use reporting at startup.
    - Existing Fedora snapshot restore checks cover saved state and a distinct PVC on the restored VM. TS-001 and TS-002 cover both clone entry points and check the clone's active PVC.
    - Existing RWO VMState checks cover saved TPM and EFI values across VM live migration and restart. TS-009 applies those checks to declarative RWO storage migration across storage classes. TS-010 checks the new active target PVC.
    - Existing Windows vTPM storage migration checks cover boot time, guest-file integrity, and disk placement. TS-017 adds active VMState placement. TS-018 verifies continuous guest runtime during declarative RWO VMState storage migration.
    - Existing backup checks verify that backups remain incremental after a VM moves to another node. TS-023 applies that check to declarative RWO VMState storage migration across storage classes.
    - Existing platform coverage owns the broader Windows guest-version and application matrix, storage-class provisioning, and basic PVC binding. This plan verifies VMState workflows on the selected guest images and storage classes.
    - Upstream unit tests cover the source-only RWO VM live migration restriction and the VM update that adds the claim template. TS-013 covers rejection and TS-014 covers successful retry on a cluster.
    - An upstream unit test verifies that adoption by a different VM clears the previous VM's CBT data. TS-022 verifies that the adopter starts and continues its own backup chain on a cluster.

- [ ] **Self-Validation Testing** — Should any of the new tests be included in the self-validation test package?
  - *Details:* No new package inclusion is proposed for the multi-operation clone/storage migration workflows. Tier 1 adoption and reporting reuse existing feature checks. Curated downstream self-validation package membership is a separate selection decision.

**Non-Functional**

- [ ] **Performance Testing** — Validates feature performance meets requirements (latency, throughput, resource usage)
  - *Details:* Not applicable; no performance target is defined.

- [ ] **Scale Testing** — Validates feature behavior under increased load and at production-like scale (e.g., large number of VMs, nodes, or concurrent operations)
  - *Details:* See the benchmarking exclusion in II.1. Run functional cases within the cluster's configured VM live migration parallelism and available storage capacity.

- [x] **Security Testing** — Verifies security requirements, RBAC, authentication, authorization, and vulnerability scanning
  - *Details:* Verify captured vTPM and EFI state remains usable after clone or storage migration, and that uncaptured-state fallback creates independent fresh state. Run the existing exclusive-use check listed under Regression Testing.

- [x] **Usability Testing** — Validates user-facing feedback
  - *Details:* Through the API, verify that users can identify the active target PVC, understand why an uncaptured-state clone or source-only RWO VM live migration is rejected, and distinguish fresh-state fallback from preservation. Reuse the missing and in-use errors covered by the regression checks. OpenShift web console and accessibility testing is documented as out of scope in II.1.

- [ ] **Monitoring** — Does the feature require metrics and/or alerts?
  - *Details:* Not applicable; no new metric or alert requirement is defined.

**Integration & Compatibility**

- [x] **Compatibility Testing** — Ensures feature works across supported platforms, versions, and configurations
  - *Details:* Validate clone, native storage migration, and Windows live storage migration with distinct source and target storage classes.

- [x] **Upgrade Testing** — Validates upgrade paths from previous versions, data migration, and configuration preservation
  - *Details:* For GA, migrate VMState storage on the source build, then retain the same VMs and target PVCs across the supported upgrade. TS-020 and TS-021 verify that the GA build keeps the migrated PVC active and reads its saved guest state. Qualify the builds and workflows in II.3 before execution.

- [x] **Dependencies**
  - *Details:* Legacy-source clones require the [CNV-100645](https://redhat.atlassian.net/browse/CNV-100645) fix in the tested CNV build. Other scenarios can proceed when their entry criteria are met.

- [x] **Cross Integrations**
  - *Details:* SIG Storage covers VMState across clone, snapshot restore, native storage migration, and Windows live storage migration. Backup coverage includes a full backup after adoption and incremental backup after storage migration.

**Infrastructure**

- [ ] **Cloud Testing** — Does the feature require multi-cloud platform testing? Consider cloud-specific features.
  - *Details:* Not applicable; no cloud-specific behavior is defined. Storage-class compatibility is covered on the standard test platform.

#### **3. Test Environment**

- **Cluster Topology:** Planned three control-plane nodes and three worker nodes, with at least two schedulable workers for VM live migration.
- **OCP & OpenShift Virtualization Version(s):** Developer Preview targets OCP 5.1 with OpenShift Virtualization 5.1.0. [CNV-101545](https://redhat.atlassian.net/browse/CNV-101545) tracks CI targeting this pair. The proposed Tech Preview test environment is OCP 5.2 with CNV 5.2.0. For GA upgrade testing, the proposed path goes from that pair to OCP 5.3 with CNV 5.3.0. Before scheduling, the QE owner confirms the exact builds and supported upgrade path in [CNV-79312](https://redhat.atlassian.net/browse/CNV-79312). Use a source build that supports declarative VMState.
- **CPU Virtualization:** VT-x (Intel) or AMD-V enabled
- **Compute Resources:** Minimum per worker node: 8 vCPUs, 32GB RAM
- **Special Hardware:** N/A - no special hardware needed.
- **Storage:**
  - **Live storage migration:** Use `hostpath-csi-basic` (`kubevirt.io.hostpath-provisioner`) as the source and `ocs-storagecluster-ceph-rbd-virtualization` (`openshift-storage.rbd.csi.ceph.com`) as the target for both Linux and Windows.
  - **Clone snapshots:** Use `ocs-storagecluster-ceph-rbd-virtualization` for the guest disks and VMState when verifying captured state. For TS-004 and TS-005, qualify a separate VMState storage class without snapshot support. Confirm that the snapshot is ready with all guest disk PVCs captured and VMState omitted.
- **Network:** OVN-Kubernetes, IPv4
- **Required Operators:** For Windows live storage migration, use an OpenShift Virtualization build with the KubeVirt Migration Operator, its controller, and the storage migration plan API.
- **Platform:** Planned bare-metal OpenShift cluster with ODF and HPP. Confirm the lab against the snapshot and live storage migration requirements in II.4.
- **Special Configurations:** On gated downstream builds, verify that `DeclarativeVMState` is enabled through HCO before creating declarative VM fixtures. [CNV-102716](https://redhat.atlassian.net/browse/CNV-102716) tracks HCO support. Use Fedora and Windows Server 2022 guests with persistent vTPM and EFI, reusing the guest setup in II.2. For RWO storage migration, adopt a VMState PVC from the source class and set the target class in the volume claim template. Use a KubeVirt storage migration plan to map the Windows guest disks to the target class. Reuse the existing Tier 3 Windows guest setup to enable BitLocker for TS-006, TS-021, and TS-024.
- **CBT Configurations:** Enable `IncrementalBackup` and VM-level CBT on both source and adopter. Qualify the CBT test disk with a successful incremental backup before the VMState operation. Provision backup destination storage.

#### **3.1. Testing Tools & Frameworks**

- **Test Framework:** Standard
- **CI/CD:** Run Tier 2 and Tier 3 tests in the existing Jenkins OCS and HPP storage lanes according to each scenario's storage requirements. Run cross-class migration on a cluster with both StorageClasses listed in II.3.
- **Other Tools:** N/A - no specific tools involved.

#### **4. Entry Criteria**

- [x] Requirements and design documents are **approved and merged**
- [ ] The QE owner qualifies the OCP/CNV build for each test milestone, confirms feature-gate setup where required, and qualifies the guest images, snapshot support, and shared storage pair for Linux and Windows live storage migration with declarative RWO VMState.
- [ ] For legacy-source clone variants only, confirm that the tested build for the milestone includes [CNV-100645](https://redhat.atlassian.net/browse/CNV-100645).
- [ ] For TS-011 and TS-024, the QE owner qualifies a disposable setup that keeps the original VMState volume inaccessible and target storage available through a VM stop and start.
- [ ] For TS-020 and TS-021, PM confirms the GA target and the QE owner records the supported source and target OCP/CNV builds in [CNV-79312](https://redhat.atlassian.net/browse/CNV-79312).

#### **5. Risks**

**Timeline/Schedule**

- **Mitigation:** No risk identified for the required Tier 2 and Tier 3 runs. See Dependencies for the legacy-clone fix.

**Test Coverage**

- **Risk:** Existing Windows vTPM storage migration tests can pass while VMState remains on source storage or saved guest state is lost.
  - **Mitigation:** Run TS-009 through TS-011 for native storage migration. Run TS-015, TS-017, and TS-018 for Windows saved state, target placement, and uninterrupted runtime. TS-024 checks that a fresh Windows stop/start uses the target state to unlock BitLocker automatically and read saved EFI state after storage migration while the source is inaccessible. TS-016 covers failure before handoff and verifies that the original VM can still use its saved state.
  - *Areas with reduced coverage:* Existing automation lacks VMState-specific assertions and may miss offline fallback. Execute the native and Windows storage migration success and failure cases plus the Windows clone and adoption checks before sign-off.
  - *Sign-off:* [Alvaro Romero](https://github.com/alromeros)/2026-11-25

**Test Environment**

- **Risk:** Differences in storage and snapshot capabilities across the selected configurations could produce unsupported clone or storage migration results.
  - **Mitigation:** The QE owner verifies VMState snapshot capture on the clone fixture and qualifies the shared live storage migration pair for Linux and Windows before execution.
  - *Missing resources or infrastructure:* The lab, storage pairs, and guest images still require qualification as listed in II.3.
  - *Sign-off:* [Alvaro Romero](https://github.com/alromeros)/2026-11-25

- **Risk:** The GA target or a supported upgrade path may remain unconfirmed when the lab is scheduled.
  - **Mitigation:** PM confirms the GA target. The QE owner confirms the supported OCP/CNV release pair in CNV-79312 before provisioning the upgrade lab. Keep TS-020 and TS-021 open until a supported pair is available.
  - *Missing resources or infrastructure:* A qualified source and target release pair for GA.
  - *Sign-off:* [Alvaro Romero](https://github.com/alromeros)/2026-11-25

**Untestable Aspects**

- **Risk:** Source-independence evidence may remain incomplete if the isolated fault-injection capability is not qualified before execution.
  - **Mitigation:** Qualify an isolated, disposable environment for TS-011 and TS-024. Verify that the selected fault makes the original VMState volume inaccessible while target storage stays available through a VM stop and start. Keep the entry criterion open until qualification succeeds.
  - *Alternative validation approach:* Use a scoped source-volume disconnect. If no safe scoped fault can be qualified for a scenario, leave it unexecuted and obtain an explicit coverage decision before sign-off.
  - *Sign-off:* [Alvaro Romero](https://github.com/alromeros)/2026-11-25

**Resource Constraints**

- **Mitigation:** No risk identified. No capacity gap has been identified for the required Tier 3 runs.

**Dependencies**

- **Risk:** The legacy-clone fix may miss the build selected for Tech Preview validation. See the product constraint in I.2.
  - **Mitigation:** Confirm fix inclusion before legacy-source clone execution. If the fix misses the TP build, run the declarative-source cases and carry the unexecuted legacy variants forward to a build with the fix. If the fix misses GA, record the blocked variants and obtain a Quality Owner or Product Manager scope decision before GA sign-off.
  - *Dependent teams or components:* CNV-100645 delivery in the selected build
  - *Sign-off:* [Alvaro Romero](https://github.com/alromeros)/2026-11-25

---

### **III. Test Scenarios & Traceability**

- **[CNV-98256](https://redhat.atlassian.net/browse/CNV-98256)** — As a VM owner, I want to clone a VM with usable and independent vTPM and EFI state.
  - *Shared setup* — For TS-001, TS-002, and TS-006–TS-008, clone declarative sources directly and from snapshots with captured VMState. Repeat both methods from implicit sources to declarative targets when the build includes [CNV-100645](https://redhat.atlassian.net/browse/CNV-100645). TS-003–TS-005 use ready declarative-source snapshots with all guest disk PVCs captured and VMState omitted.
  - *Test Scenario:* **TS-001**: [Tier 2] Verify Linux clones retain saved vTPM and EFI state
    - *Priority:* P0 [TP]
    - *Check* — The booted clone reads the source's saved vTPM-protected data and EFI variable.
  - *Test Scenario:* **TS-002**: [Tier 2] Verify Linux clones report a distinct active VMState PVC
    - *Priority:* P0 [TP]
    - *Check* — VM status names an active VMState PVC distinct from the source VM's PVC.
  - *Test Scenario:* **TS-003**: [Tier 2] Verify rejected Linux clone leaves source VMState usable
    - *Priority:* P1 [TP]
    - *Check* — After the TS-004 rejection, the source still reads its original vTPM and EFI values.
  - *Test Scenario:* **TS-004**: [Tier 2] Verify clone restore rejects uncaptured VMState without a template
    - *Priority:* P1 [TP]
    - *Check* — The restore reports missing VMState and no inherited claim template.
  - *Test Scenario:* **TS-005**: [Tier 2] Verify clone warns and starts fresh when VMState is uncaptured
    - *Priority:* P1 [TP]
    - *Check* — The restore warns about fresh state. The clone boots with a separate PVC from the inherited template and lacks the source's saved vTPM and EFI test values.
  - *Test Scenario:* **TS-006**: [Tier 3] Verify Windows clones unlock BitLocker and retain EFI variables
    - *Priority:* P0 [TP]
    - *Check* — The clone unlocks BitLocker automatically without recovery and reads the saved EFI variable.
  - *Test Scenario:* **TS-007**: [Tier 3] Verify Windows clone writes leave source VMState intact
    - *Priority:* P2
    - *Check* — Changes to the clone's vTPM-protected data and EFI variable leave the source values intact.
  - *Test Scenario:* **TS-008**: [Tier 3] Verify Windows clones report a distinct active VMState PVC
    - *Priority:* P0 [TP]
    - *Check* — VM status names an active VMState PVC distinct from the source VM's PVC.

- **[CNV-98256](https://redhat.atlassian.net/browse/CNV-98256)** — As a VM owner, I want to migrate RWO VMState storage and keep using saved state on the target.
  - *Shared setup* — Use the live storage migration pair in II.3 with a declarative RWO VMState source and a claim template for the target class. TS-013 starts without the template.
  - *Test Scenario:* **TS-009**: [Tier 2] Verify RWO VMState storage migration preserves vTPM and EFI state
    - *Priority:* P0 [TP]
    - *Check* — The guest reads its pre-move vTPM and EFI values.
  - *Test Scenario:* **TS-010**: [Tier 2] Verify native RWO storage migration reports the active target VMState PVC
    - *Priority:* P0 [TP]
    - *Check* — VM status names a new active PVC on the target class.
  - *Test Scenario:* **TS-011**: [Tier 2] Verify fresh VM start with the original VMState PVC inaccessible
    - *Priority:* P1 [TP]
    - *Check* — After storage migration and a full stop, the VM starts while the original VMState PVC is absent from the VM's namespace or its backing volume is disconnected and cannot be mounted. The VM still reports the same target PVC as active, and the guest reads the vTPM-protected data and EFI variable saved before storage migration.
  - *Test Scenario:* **TS-012**: [Tier 2] Verify failed native storage migration leaves source VMState usable
    - *Priority:* P1 [TP]
    - *Check* — Failure before the target becomes active leaves the original PVC active and the saved vTPM and EFI values readable.
  - *Test Scenario:* **TS-013**: [Tier 2] Verify VM live migration of source-only RWO VMState is rejected
    - *Priority:* P1 [TP]
    - *Check* — The request is rejected and VM status reports `LiveMigratable=False` with reason `VirtualMachineStateNotLiveMigratable` and a message requiring a claim template.
  - *Test Scenario:* **TS-014**: [Tier 2] Verify adding a VMState claim template enables VM live migration
    - *Priority:* P1 [TP]
    - *Check* — After adding the template and restarting the TS-013 VM, VM live migration succeeds and VM status reports the active VMState PVC on the target class.

- **[CNV-98256](https://redhat.atlassian.net/browse/CNV-98256)** — As a cluster administrator, I want live storage migration to move a running Windows VM's guest disks and VMState to target storage.
  - *Shared setup* — Use the live storage migration pair in II.3. Set the same target class in the VMState claim template and the guest disk migration plan.
  - *Test Scenario:* **TS-015**: [Tier 3] Verify Windows live storage migration preserves vTPM and EFI state
    - *Priority:* P0 [TP]
    - *Check* — Once live storage migration completes and before any restart, the running Windows guest performs a TPM-backed operation to read and unseal a test secret saved before migration and reads the saved EFI variable.
  - *Test Scenario:* **TS-016**: [Tier 3] Verify failed Windows live storage migration preserves original VMState
    - *Priority:* P1 [TP]
    - *Check* — If storage migration fails before the target VMState PVC becomes active, the original PVC stays active and Windows can read both saved values.
  - *Test Scenario:* **TS-017**: [Tier 3] Verify Windows live storage migration moves guest disks and VMState
    - *Priority:* P0 [TP]
    - *Check* — All guest disk PVCs and the active VMState PVC in VM status use the target class.
  - *Test Scenario:* **TS-018**: [Tier 3] Verify Windows stays running throughout live storage migration
    - *Priority:* P0 [TP]
    - *Check* — The guest never stops or restarts during storage migration, and its boot time is unchanged.

- **[CNV-98256](https://redhat.atlassian.net/browse/CNV-98256)** — As a VM owner, I want to keep using saved vTPM and EFI state when a Windows VM adopts released state storage.
  - *Test Scenario:* **TS-019**: [Tier 3] Verify Windows reads adopted vTPM and EFI state after reboot
    - *Priority:* P1 [TP]
    - *Check* — After reboot, the adopter reads the previous VM's vTPM-protected data and EFI variable from the released PVC.

- **[CNV-79312](https://redhat.atlassian.net/browse/CNV-79312)** — As a cluster administrator, I want to keep using VMs' saved vTPM and EFI state after a supported upgrade.
  - *Shared setup* — For these QE-derived checks, migrate VMState on the qualified source release via native Linux storage migration or Windows live storage migration.
  - *Shared check* — After upgrade, each VM reports the same migrated PVC as active and reads its saved EFI variable.
  - *Test Scenario:* **TS-020**: [Tier 2] Verify Linux retains migrated VMState across upgrade
    - *Priority:* P1
    - *Check* — Linux reads the TPM-protected secret saved before upgrade.
  - *Test Scenario:* **TS-021**: [Tier 3] Verify upgraded Windows unlocks BitLocker using migrated VMState
    - *Priority:* P1
    - *Check* — Windows unlocks the original BitLocker volume using the saved vTPM state.

- **[CNV-98256](https://redhat.atlassian.net/browse/CNV-98256)** — As a backup administrator, I want to continue the same VM's backup chain after storage migration and start a new chain when a different VM adopts the storage.
  - *Shared setup* — Record the original VM's checkpoint on the CBT test disk before each operation.
  - *Test Scenario:* **TS-022**: [Tier 2] Verify VMState adoption starts an independent backup chain
    - *Priority:* P1 [TP]
    - *Check* — A different VM adopts the released PVC. Its first backup on its own tracker reports Full for the tracked disk and records a new checkpoint. The next backup uses that checkpoint on the same tracker and reports Incremental for the same disk.
  - *Test Scenario:* **TS-023**: [Tier 2] Verify incremental backups continue after same-VM VMState storage migration
    - *Priority:* P1 [TP]
    - *Check* — The same VM reports a new active PVC on the target class. Its next backup uses the original tracker and recorded checkpoint and reports Incremental for the tracked disk.

- **[CNV-98256](https://redhat.atlassian.net/browse/CNV-98256)** — As a VM owner, I want Windows to start using its saved state on the target after live storage migration.
  - *Test Scenario:* **TS-024**: [Tier 3] Verify Windows starts from the migrated VMState PVC and unlocks BitLocker with the original PVC inaccessible
    - *Priority:* P1 [TP]
    - *Check* — Start with a Windows VM whose original OS volume uses TPM-protected BitLocker. After live storage migration completes and the VM performs a fresh stop and start while the original VMState PVC is absent from the VM's namespace or its backing volume is disconnected and cannot be mounted, VM status still reports the same target PVC as active, Windows boots and unlocks BitLocker automatically without a recovery key, and reads the EFI variable saved before storage migration.

---

### **IV. Sign-off and Approval**

This plan requires sign-off from at least one person per function.

- Feature Owner: [Alvaro Romero](https://github.com/alromeros)
- Quality Owner: [Dalia Frank](https://github.com/dalia-frank), [Jenia Peimer](https://github.com/jpeimer), [Ruth Netser](https://github.com/rnetser)
- Product Manager: [Krzysztof Majcher](https://github.com/kmajcher-rh) on behalf of [Peter Lauterbach](https://github.com/peterclauterbach)
