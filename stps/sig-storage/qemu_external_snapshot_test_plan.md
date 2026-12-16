# Openshift-virtualization-tests Test plan

## **Online VM Snapshots (External Mode) - Quality Engineering Plan**

### **Metadata & Tracking**

- **Enhancement(s):** [VEP 321](https://github.com/kubevirt/enhancements/blob/main/veps/sig-storage/321-online-vmsnapshot-qemu-external-snapshots/vep.md), [CNV-91568](https://redhat.atlassian.net/browse/CNV-91568)
- **Feature Tracking:** [VIRTSTRAT-758](https://redhat.atlassian.net/browse/VIRTSTRAT-758)
- **Epic Tracking:** [CNV-102556](https://redhat.atlassian.net/browse/CNV-102556) (GA); [CNV-97387](https://redhat.atlassian.net/browse/CNV-97387) (Dev Preview)
- **Feature Maturity:**
  - DP: CNV v5.1.0
  - TP: CNV v5.2.0 ([CNV-100817](https://redhat.atlassian.net/browse/CNV-100817))
  - GA: CNV v5.3.0 [confirm]
- **QE Owner(s):** Adam Cinko / @acinko-rh
- **Owning SIG:** sig-storage (Storage Ecosystem)
- **Participating SIGs:** Console/UI QE owns separate GA console coverage. [CNV-101390](https://redhat.atlassian.net/browse/CNV-101390)

**Document Conventions (if applicable):**

- **External mode:** The online snapshot option that separates brief guest capture from storage snapshot completion.
- **Direct mode:** The default VM snapshot mode. For an online snapshot, if the guest filesystem is frozen, it stays frozen until storage captures the disk snapshots.
- **Crash consistency:** Recoverable disk state without a guarantee that guest applications completed their transactions.
- **VSS:** Windows Volume Shadow Copy Service, used for application-consistent guest snapshots.

### **Feature Overview**

VM owners can take, restore and delete disk snapshots captured while their VMs are running. External mode aims to keep the guest filesystem freeze brief even when storage snapshot completion is slow, reducing application interruption during backups. This Storage plan covers General Availability, including data integrity and failure recovery. Dev Preview and Tech Preview are earlier milestones. The planned GA target is CNV v5.3.0, subject to confirmation.

---

### **I. Motivation and Requirements Review (QE Review Guidelines)**

This review records the source requirements and the decisions requiring confirmation before execution.

#### **1. Requirement & User Story Review Checklist**

- [x] **Review Requirements**
  - *List the key D/S requirements reviewed:*
    - Create an External disk snapshot while the VM runs and restore the disks to their state at capture. [GA epic](https://redhat.atlassian.net/browse/CNV-102556) · [VEP 321](https://github.com/kubevirt/enhancements/blob/main/veps/sig-storage/321-online-vmsnapshot-qemu-external-snapshots/vep.md#restore-unchanged)
    - Resume guest filesystem I/O before the storage snapshot finishes, including on Windows within the VSS time limit. Verify the frozen interval against the existing 100 ms target. [VEP goals](https://github.com/kubevirt/enhancements/blob/main/veps/sig-storage/321-online-vmsnapshot-qemu-external-snapshots/vep.md#goals) · [Timing clarification](https://github.com/RedHatQE/openshift-virtualization-tests-design-docs/pull/208#discussion_r4657382205)
    - Preserve acknowledged guest writes through recovery after an interrupted capture. Release temporary storage when recovery completes. [VEP recovery](https://github.com/kubevirt/enhancements/blob/main/veps/sig-storage/321-online-vmsnapshot-qemu-external-snapshots/vep.md#crash-recovery)
    - Make External mode available according to the agreed GA enablement behavior. Document supported configurations, enablement, operational guidance and known limitations in the GA documentation and release notes. [GA epic](https://redhat.atlassian.net/browse/CNV-102556)
    - The GA console lets users select External mode and see actionable, distinguishable feedback when a snapshot fails. Console/UI QE validates that requirement separately. [Console feature epic](https://redhat.atlassian.net/browse/CNV-101389) · [Console QE epic](https://redhat.atlassian.net/browse/CNV-101390)

- [x] **Understand Value and Customer Use Cases**
  - *Describe the feature's value to customers:*
    - Slow storage completion should not extend the guest filesystem freeze for the full snapshot duration.
  - *List the customer use cases identified:*
    - As a VM owner, I want snapshots while my application runs so that backups do not require a planned shutdown.
    - As a Windows VM owner, I want application-consistent multi-disk recovery without storage-delay-induced VSS failures.

- [x] **Testability**
  - *Note any requirements that are unclear or untestable:*
    - Noam confirmed that acknowledged writes must be preserved on retained disks before temporary storage cleanup when the VM is deleted during capture ([review comment](https://github.com/RedHatQE/openshift-virtualization-tests-design-docs/pull/208#discussion_r4657342008)).
    - GA validation uses the expected outcomes documented in TS-10, TS-11 and TS-29. TS-10 uses the missing-agent fallback that Noam confirmed for Tech Preview. On Dev Preview builds, the request fails when the guest agent is missing. [Feature Owner clarification](https://github.com/RedHatQE/openshift-virtualization-tests-design-docs/pull/208#discussion_r4888787163)
    - The release owner must confirm the planned GA target before execution.
    - Confirm whether the Dev Preview limitation for persistent TPM and EFI state and files shared through virtiofs still applies in Tech Preview and what coverage is required at GA.

- [x] **Acceptance Criteria**
  - *List the acceptance criteria:*
    - A completed External snapshot restores the captured disk data, excluding writes acknowledged after capture.
    - After an External snapshot is ready and its temporary storage is released, writes acknowledged after capture remain readable on the source VM.
    - The interval from filesystem freeze completion until thaw is triggered remains below 100 ms, including representative multi-disk cases with storage completion delayed beyond five seconds.
    - Guest operations continue during the storage completion interval without a VM restart or connection loss caused by snapshotting.
    - Snapshot deletion and failed requests preserve live guest data and safely release temporary storage when recovery completes.
    - During External snapshot capture, conflicting VM operations are blocked or deferred and become usable once the snapshot is ready and temporary storage is released. An overlapping snapshot of the same VM waits, then completes without data corruption.
    - When the guest agent is missing, an External snapshot request falls back to Direct mode and produces a crash-consistent snapshot that reports Direct mode.
    - When a Linux filesystem freeze or Windows VSS freeze fails, the External snapshot request fails without producing a snapshot. The user sees a freeze error advising a retry in Direct mode.
    - The error for a Windows VSS freeze failure identifies the failed freeze. A storage capture failure reports a volume snapshot error.
    - Windows VSS writers remain healthy and restored application data is consistent across disks after delayed storage completion.
  - *Note any gaps or missing criteria:*
    - The final GA support matrix, enablement behavior and non-disk state coverage require confirmation; backup-provider integration boundaries require the agreement listed in Out of Scope.

- [x] **Non-Functional Requirements (NFRs)**
  - *List applicable NFRs and their targets:*
    - Performance and downtime: measure the below-100-ms frozen interval separately from filesystem freezing, unfreezing and overall storage completion.
    - Connectivity: Keep the existing guest workload connection active throughout delayed storage completion during an External snapshot. Verify with TS-08.
    - Security: External snapshot create, restore and delete operations follow namespace permissions. Temporary storage for External snapshots stays within the namespace storage quota.
    - Observability: success, guest quiesce errors and storage failures remain distinguishable to the requesting user.
    - Scalability: verify multi-disk capture and temporary capacity boundaries, acknowledging storage throughput, provisioner capacity and API rate limits.
    - Documentation: Before GA release, manually review the published documentation and release notes against the implemented behavior. Confirm they cover mode selection, prerequisites, errors, recovery, limitations and backup guidance. Tracked by [VIRTSTRAT-758](https://redhat.atlassian.net/browse/VIRTSTRAT-758); review owner to be confirmed.
  - *Note any NFRs not covered and why:*
    - UI: Console/UI QE owns validation of mode selection and actionable failure information for GA. [CNV-101390](https://redhat.atlassian.net/browse/CNV-101390)
    - Monitoring has no new metric or alert contract in the sources; user-facing status and errors are covered as functional observability.
    - Portability across clouds and large fleet scalability are excluded by the scope decisions below.

#### **2. Known Limitations**

- **[DP] Only VM disk data reflects the filesystem freeze point**
  - Persistent TPM and EFI state and files shared through virtiofs are captured while the guest is running. Their capture time can differ from the disk snapshot point. A fix was planned for Tech Preview. [Development clarification](https://github.com/RedHatQE/openshift-virtualization-tests-design-docs/pull/208#discussion_r4626483439)
  - *Sign-off:* Noam Assouline / 2026-11-24 ([Dev Preview LGTM](https://github.com/RedHatQE/openshift-virtualization-tests-design-docs/pull/208#issuecomment-7127383666))

- **Disk snapshots do not capture running memory state**
  - Restoring disk data does not resume CPU, memory or device execution at the capture point. Offline snapshot changes, incremental backups, scheduling and cross-cluster replication are outside the feature's stated scope.
  - *Sign-off:* Noam Assouline / 2026-12-08 ([GA approval](https://github.com/RedHatQE/openshift-virtualization-tests-design-docs/pull/208#pullrequestreview-6236485443))

- **Conflicting disk operations cannot run during active snapshot capture**
  - Migration, backup, disk removal, storage migration and disk expansion must not invalidate an active snapshot. Delayed operations must become usable again after completion or recovery.
  - *Sign-off:* Noam Assouline / 2026-12-08 ([GA approval](https://github.com/RedHatQE/openshift-virtualization-tests-design-docs/pull/208#pullrequestreview-6236485443))

#### **3. Technology and Design Review**

- [x] **Developer Handoff/QE Kickoff**
  - *Key takeaways and concerns:*
    - The Dev Preview design handoff is complete. Noam Assouline gave the Dev Preview STP an LGTM on 2026-11-24. [Dev Preview LGTM](https://github.com/RedHatQE/openshift-virtualization-tests-design-docs/pull/208#issuecomment-7127383666)
    - Noam Assouline approved the updated GA scope and Known Limitations on 2026-12-08. [GA approval](https://github.com/RedHatQE/openshift-virtualization-tests-design-docs/pull/208#pullrequestreview-6236485443)
    - Noam identified separate freezing, frozen and unfreezing durations; the 100-ms target applies to the frozen interval ([review comment](https://github.com/RedHatQE/openshift-virtualization-tests-design-docs/pull/208#discussion_r4657382205)).

- [x] **Technology Challenges**
  - *List identified challenges:*
    - Multi-disk capture, asynchronous storage completion and crash recovery can fail at different points, threatening acknowledged guest writes.
    - The VEP describes sub-second capture, while the parent feature requires below 100 ms after VSS preparation.
  - *Impact on testing approach:*
    - Observe guest writes throughout capture and recovery, and compare restored data to the capture boundary.
    - Use the stricter parent target and record filesystem freezing, frozen and unfreezing durations separately.

- [x] **API Extensions**
  - *List new or modified APIs:*
    - Snapshot requests select External mode and optional temporary storage capacity; completion and failure information is visible to users.
  - *Testing impact:*
    - Verify explicit mode selection, availability controls, invalid requests and missing guest prerequisites.

- [x] **Test Environment Needs**
  - *See environment requirements in Section II.3 and testing tools in Section II.3.1*
    - Controlled slow storage, multi-disk Linux workloads, Windows VSS and recoverable fault injection are needed.
    - The selected GA-target CNV build must support External snapshots and their temporary snapshot storage prerequisites. Confirm the supported enablement procedure and any package prerequisites before execution.

- [x] **Topology Considerations**
  - *Describe topology requirements:*
    - Use an OpenShift cluster with at least two schedulable virtualization workers and shared OCS storage for cross-worker scenarios. The HPP lane uses node-local storage.
  - *Impact on test design:*
    - Two workers permit recovery after host disruption and migration conflict checks without adding a second cluster.

### **II. Software Test Plan (STP)**

#### **1. Scope of Testing**

This GA plan covers online snapshots selected through the API, guest capture latency, restore integrity, deletion, interrupted-operation recovery and conflicting VM operations. Storage QE owns these scenarios. Windows validation uses a dedicated cycle because of guest setup cost.

**Testing Goals**

- **[P0]** As a VM owner, verify that an External snapshot of a running Linux VM on OCS Block (RWX) reaches Ready and restores capture-time disk data while later live writes remain intact on the source VM.
- **[P0]** As a VM owner, verify that an External snapshot of a running Linux VM on a snapshot-capable Filesystem storage class approved for GA reaches Ready and restores capture-time disk data without later writes.
- **[P0]** As an application owner, verify the frozen interval stays below 100 ms despite storage delays, without snapshot-induced restarts or connection loss.
- **[P1]** As a VM owner, verify failed capture or restore reports an error without replacing valid live data.
- **[P1]** As an application owner, verify that an External snapshot request produces a crash-consistent Direct snapshot when the guest agent is missing. Verify that a failed freeze rejects the request with guidance to retry in Direct mode.
- **[P1]** As an administrator, verify deletion, capacity exhaustion and interrupted recovery preserve acknowledged writes and release temporary storage only when safe.
- **[P1]** As an administrator, verify conflicting operations are refused or delayed while capture is active and become usable once the snapshot is ready and its temporary storage is released.
- **[P1]** As a VM owner, verify stopping or deleting a VM during capture and sustained guest writes preserve acknowledged data through recovery.
- **[P1]** As a VM owner, verify External mode rejects a snapshot of a stopped VM, captures persistent snapshot-capable hotplugged disks on a running VM, and excludes ephemeral disks.
- **[P1]** As a cluster administrator, verify that requests are rejected when External mode is unavailable or the snapshot mode is unsupported, and that External snapshots accept valid temporary capacity settings and reject invalid ones.
- **[P1]** As a Windows application owner, verify VSS multi-disk restore consistency with delayed storage completion and distinguish a VSS freeze error from a volume snapshot error.
- **[P1]** As a namespace administrator, verify authorized non-admin VM owners can create, restore and delete External snapshots, and users without the required permission are denied.
- **[P1]** As a namespace administrator, verify namespace storage quota applies to both default and user-requested temporary storage for External snapshots.

**Out of Scope (Testing Scope Exclusions)**

- **Third-party backup-provider workflows**
  - *Rationale:* VEP 321 excludes provider integration. This plan checks documentation guidance but does not certify external backup products.
  - *Sign-off (Quality Owner or Product Manager):* Adam Cinko (Quality Owner) / 2026-12-14

- **Cloud matrix, fleet-scale concurrency and long-running soak**
  - *Rationale:* This plan focuses on representative single-VM and multi-disk workloads, including capacity boundaries. No new cloud-specific behavior or fleet throughput target is defined; broader execution needs a separately agreed release scope.
  - *Sign-off (Quality Owner or Product Manager):* Adam Cinko (Quality Owner) / 2026-12-14

**Test Limitations**

None identified from the supplied lab information; environment readiness must be demonstrated by the Entry Criteria before execution.

#### **2. Test Strategy**

**Functional**

- [x] **Functional Testing** — Validates that the feature works according to specified requirements and user stories
  - *Details:* Validate the External snapshot lifecycle and user-visible failures. Snapshot consistency depends on whether the guest filesystem is quiesced, including in Direct mode.

- [x] **Automation Testing** — Confirms test automation plan is in place for CI and regression coverage
  - *Details:* Storage QE automates Tier 1 and Tier 2 storage scenarios in openshift-virtualization-tests. Use OCS Block for new snapshot-dependent scenarios in scheduled Tier 2 runs. Continue applicable scheduled regression coverage on HPP. The Tier 1 API rejection checks in TS-02, TS-03, TS-17 and TS-30 can run on OCS or HPP. Run TS-46 and TS-47 after the GA Filesystem configuration is confirmed. Windows Tier 3 runs in a dedicated cycle. For GA, merge the required automation and run it in release checklist jobs.

- [x] **Regression Testing** — Verifies that new changes do not break existing functionality
  - *Details:* Run the Storage SIG's existing Direct snapshot creation, restore, deletion, permission, Windows and snapshot-upgrade suites on the feature-enabled build, including offline snapshot coverage. They must retain their existing outcomes. The existing-test duplicate check ran; inspected tests do not explicitly select External mode, so they do not replace this feature's scenarios.

- [ ] **Self-Validation Testing** — Should any of the new tests be included in the self-validation test package?
  - *Details:* No self-diagnostic or product health-check capability is introduced; disruptive fault injection is unsuitable for a health-check package.

**Non-Functional**

- [x] **Performance Testing** — Validates feature performance meets requirements (latency, throughput, resource usage)
  - *Details:* Measure the below-100-ms interval from freeze completion to thaw trigger, separately from freezing and unfreezing under storage completion delays beyond five seconds, with guest activity observed throughout capture and storage completion.

- [ ] **Scale Testing** — Validates feature behavior under increased load and at production-like scale (e.g., large number of VMs, nodes, or concurrent operations)
  - *Details:* Fleet concurrency and soak are excluded in Out of Scope. Multi-disk and temporary-capacity boundary scenarios remain functional coverage; storage throughput and API rate limits constrain achievable concurrency and must be recorded rather than treated as a new scale guarantee.

- [x] **Security Testing** — Verifies security requirements, RBAC, authentication, authorization, and vulnerability scanning
  - *Details:* Verify permitted and denied External snapshot create, restore and delete operations in TS-38 through TS-43. Verify namespace storage quota enforcement for default and user-requested temporary storage in TS-44 and TS-45.

- [ ] **Usability Testing** — Validates user experience and accessibility requirements
  - *Details:* Console/UI QE owns validation of mode selection and actionable snapshot failure information. [CNV-101390](https://redhat.atlassian.net/browse/CNV-101390)

- [ ] **Monitoring** — Does the feature require metrics and/or alerts?
  - *Details:* No feature-specific metric or alert contract was supplied. Success and error visibility are tested functionally without inventing metric names.

**Integration & Compatibility**

- [x] **Compatibility Testing** — Ensures feature works across supported platforms, versions, and configurations
  - *Details:* Use Linux VMs with OCS Block volumes for capture and restore in TS-01 and TS-04. Cover Filesystem capture and restore separately in TS-46 and TS-47 once the GA configuration is confirmed. Include multi-disk configurations and Windows VSS behavior in Tier 3. Existing Direct behavior remains regression coverage.

- [x] **Upgrade Testing** — Validates upgrade paths from previous versions, data migration, and configuration preservation
  - *Details:* Run the existing Direct snapshot-upgrade regression on the supported upgrade path. It restores a snapshot created before upgrade and verifies its captured data after upgrade. Completed External snapshots follow the same restore path. TS-04 covers restoring External snapshot data on the feature build. [VEP 321 restore behavior](https://github.com/kubevirt/enhancements/blob/main/veps/sig-storage/321-online-vmsnapshot-qemu-external-snapshots/vep.md#restore-unchanged) · [Existing upgrade regression](https://github.com/RedHatQE/openshift-virtualization-tests/blob/eb788a69bf92d7f19fdb481c8a6dde3f403d6ce7/tests/storage/upgrade/test_upgrade_storage.py#L155-L188)

- [x] **Dependencies** — Blocked by deliverables from other components/products. Identify what we need from other teams before we can test.
  - *Details:* Confirm the GA build and agreed enablement behavior before executing Storage coverage. Console delivery and its QE execution are separate dependencies for GA sign-off. [CNV-101389](https://redhat.atlassian.net/browse/CNV-101389) · [CNV-101390](https://redhat.atlassian.net/browse/CNV-101390)

- [x] **Cross Integrations** — Does the feature affect other features or require testing by other teams? Identify the impact we cause.
  - *Details:* Storage QE owns snapshot interactions with migration, backup and disk operations. Console/UI QE owns console interaction coverage. [CNV-101390](https://redhat.atlassian.net/browse/CNV-101390)

**Infrastructure**

- [ ] **Cloud Testing** — Does the feature require multi-cloud platform testing? Consider cloud-specific features.
  - *Details:* No cloud-specific feature behavior is identified; the broader cloud matrix is excluded with explicit agreement above.

#### **3. Test Environment**

- **Cluster Topology:** The OCS lane needs at least two schedulable virtualization workers for cross-worker restart recovery and migration conflict validation. The HPP lane uses the worker that hosts the VM disks.
- **OCP & OpenShift Virtualization Version(s):** OpenShift Virtualization CNV v5.3.0 planned GA target and its supported OCP pairing; confirm both with the release owner. Earlier DP and TP builds may be used for interim coverage.
- **CPU Virtualization:** Hardware virtualization enabled on both workers for representative Linux and Windows guests.
- **Compute Resources:** Capacity for one active multi-disk guest, recovery placement and a concurrent workload probe; record allocated CPU, memory and disk sizes in execution evidence rather than assuming an unprovided lab inventory.
- **Special Hardware:** N/A; no device-specific snapshot requirement is stated.
- **Storage:** Use OCS (`ocs-storagecluster-ceph-rbd-virtualization`, Block/RWX) for scheduled snapshot and shared storage coverage. Filesystem capture and restore require a named snapshot-capable storage class and access mode approved for GA. Record those scenarios as blocked until the configuration is confirmed. Use the configured HPP class (`hostpath-csi-basic` or `hostpath-csi-pvc-block`) for applicable API rejection checks and regression coverage. The QE matrix lists both HPP classes without volume snapshot support. Provide sufficient capacity and quota for the temporary volume on the first disk's storage class, with a default size of up to 1.1 times the VM disk capacity. Provide controlled storage snapshot latency for timing scenarios.
- **Network:** Guest connectivity permitting continuous application probes and post-recovery access; no new network topology is required.
- **Required Operators:** OpenShift Virtualization and the supported storage operator/driver providing snapshots.
- **Platform:** Supported bare-metal OpenShift lab, with node disruption isolated from other workloads.
- **Special Configurations:** For positive tests, enable External snapshots and meet the temporary snapshot storage prerequisites. Disable External snapshot support for feature availability rejection tests. Provision a connected guest agent, Linux freeze hooks, Windows VSS, hotplugged disks and reproducible fault injection for slow storage, temporary capacity and restarts.
  - For permission checks, use an authorized non-admin VM owner and a user in the same test namespace who lacks the permission under test. For quota checks, use OCS with enough capacity for the source VM and insufficient remaining namespace storage quota for the temporary storage request.

#### **3.1. Testing Tools & Frameworks**

- **Test Framework:** Standard tooling; no additional framework required.
- **CI/CD:** Use scheduled Storage Tier 2 runs for new snapshot-dependent coverage on OCS Block and applicable existing regression on HPP. Use Tier 1 execution for HPP-eligible API rejection checks. Confirm availability of fault injection in the scheduled runs and reserve a dedicated Windows Tier 3 execution slot.
- **Other Tools:** External snapshot logs report the freezing, frozen and unfreezing durations; use the frozen duration for the 100-ms target. Use controlled storage-delay injection and a guest workload probe that detects interruptions throughout the operation.

#### **4. Entry Criteria**

- [ ] Requirements and design documents are **approved and merged**; reconcile the remaining source conflicts with the release owner.
- [ ] Test environment can be **set up and configured** (see Section II.3 - Test Environment), including recoverable fault injection and timing evidence.
- [ ] Confirm and verify the supported GA setup for External snapshots and their temporary snapshot storage prerequisites, including any required packages and agreed enablement behavior.
- [x] Record the Feature Owner’s expectations for missing-agent fallback and failed freezes in TS-10, TS-11 and TS-29. [Feature Owner clarification, 2026-12-11](https://github.com/RedHatQE/openshift-virtualization-tests-design-docs/pull/208#discussion_r4888787163)
- [ ] Confirm the GA target version, support matrix, non-disk state requirements and supported OCP pairing with the release owner.
- [ ] Confirm and record the GA-supported snapshot-capable Filesystem storage class and access mode before executing TS-46 and TS-47.
- [ ] Confirm storage-delay and workload-continuity measurement acceptance with Dev/QE.
- [ ] Collect the scope agreements, risk sign-offs and human STP approval before execution.

#### **5. Risks**

**Timeline/Schedule**

- **Risk:** Remaining recovery hardening may arrive too late for GA validation.
  - **Mitigation:** Start core lifecycle coverage now as the epic permits; require a recovery-ready build before disruptive tests, and reassess release scope at code freeze.
  - *Estimated impact on schedule:* Recovery testing could move to the next release candidate if hardening misses the agreed build.
  - *Sign-off:* Noam Assouline / 2026-12-14

**Test Coverage**

- **Risk:** Late confirmation of the GA support matrix or non-disk state requirements may leave some snapshot cases unverified at release sign-off.
  - **Mitigation:** Run the confirmed OCS Block cases while the feature owner verifies the outstanding requirements. Schedule any additional confirmed cases before GA sign-off and record any still-blocked coverage for the release owner.
  - *Areas with reduced coverage:* Filesystem capture and restore (TS-46 and TS-47) pending the approved storage class and access mode. Potential coverage for persistent TPM and EFI state and files shared through virtiofs pending confirmation of GA behavior.
  - *Sign-off:* Adam Cinko / 2026-12-14

**Test Environment**

- **Risk:** Fault injection may not reproducibly separate filesystem freeze from storage completion delay.
  - **Mitigation:** Calibrate delay injection and timestamp resolution against a baseline before using results to assess the 100-ms target.
  - *Missing resources or infrastructure:* No resource is confirmed missing; measurement fidelity and reproducibility remain unproven.
  - *Sign-off:* Adam Cinko / 2026-12-14

**Untestable Aspects**

- **Mitigation:** No risk identified beyond the product limitation and scope decisions already recorded; planned failure paths require the Entry Criteria before execution.

**Resource Constraints**

- **Risk:** Windows application-consistency expertise may not be available during the GA validation cycle.
  - **Mitigation:** Reserve a Windows/VSS reviewer and dedicated execution slot before scheduling Tier 3 validation.
  - *Current capacity gaps:* Staffing and Windows execution slot are unconfirmed.
  - *Sign-off:* Adam Cinko / 2026-12-14

**Dependencies**

- **Risk:** GA console delivery and its UI QE coverage may not be ready in time for release validation.
  - **Mitigation:** Track CNV-101389 and CNV-101390; confirm delivery and UI QE execution before GA sign-off.
  - *Dependent teams or components:* Console delivery and UI QE.
  - *Sign-off:* Adam Cinko / 2026-12-14

---

### **III. Test Scenarios & Traceability**

- **[CNV-97387]** — As a VM owner, I want to capture disk snapshots while my VM runs
  - *Test Scenario:* **TS-01**: [Tier 1] Verify an External snapshot on OCS Block (RWX) reaches Ready while the Linux VM remains running
    - *Priority:* P0

- **[CNV-102556]** — As a cluster administrator, I want External snapshot requests rejected when External mode is unavailable
  - *Test Scenario:* **TS-02**: [Tier 1] On OCS or HPP, verify an External request is rejected because External mode is unavailable and the guest is unchanged
    - *Priority:* P1

- **[CNV-97387]** — As a VM owner, I want a descriptive error when I request an unsupported snapshot mode
  - *Test Scenario:* **TS-03**: [Tier 1] On OCS or HPP, verify an unsupported snapshot mode is rejected with a descriptive error
    - *Priority:* P1

- **[CNV-97387]** — As a VM owner, I want restored disks to contain the captured data
  - *Test Scenario:* **TS-04**: [Tier 2] Restore an External snapshot of a Linux VM on OCS Block (RWX) and verify that the restored disks contain capture-time data, excluding later writes
    - *Priority:* P0
  - *Test Scenario:* **TS-05**: [Tier 1] Attempt to restore from an in-progress External snapshot and from a failed External snapshot. Verify that the restore reports that the first snapshot is not ready and that the second snapshot failed. In both cases, the restore remains incomplete and the target VM disks stay unchanged.
    - *Priority:* P1
  - *Test Scenario:* **TS-06**: [Tier 2] Verify Linux freeze-hook checkpoints match across restored disks
    - *Priority:* P1

- **[VIRTSTRAT-758]** — As an application owner, I want slow storage completion to avoid prolonged guest freezes
  - *Test Scenario:* **TS-07**: [Tier 2] Verify frozen-interval latency stays below 100 ms for a multi-disk VM when storage completion takes more than five seconds
    - *Priority:* P0
  - *Test Scenario:* **TS-08**: [Tier 2] Verify the guest workload continues through delayed storage completion without a VM restart or connection loss
    - *Priority:* P0
  - *Test Scenario:* **TS-09**: [Tier 1] Verify that a capture timeout reports failure, previously acknowledged guest writes remain readable, new guest writes succeed after recovery, and temporary storage is released once recovery completes.
    - *Priority:* P1

- **[CNV-97387]** — As a VM owner, I want snapshot results to identify fallback outcomes and storage failures
  - *Test Scenario:* **TS-10**: [Tier 1] Request an External snapshot without a guest agent and verify that it reaches Ready, is reported as crash-consistent, and reports Direct mode.
    - *Priority:* P1
  - *Test Scenario:* **TS-11**: [Tier 1] Request an External snapshot when the Linux guest filesystem freeze fails. Verify that the request produces no snapshot and reports a freeze error advising a retry in Direct mode. Verify that the VM stays running without a restart. Once the fault clears, verify that previously acknowledged writes remain readable and new writes succeed on each affected filesystem.
    - *Priority:* P1
  - *Test Scenario:* **TS-12**: [Tier 1] Trigger a storage error during capture after temporary storage is allocated. Verify that the snapshot reports the storage error and never reports Ready, and that the VM stays running and acknowledged writes stay readable. After recovery, verify that new guest writes succeed and temporary storage is released.
    - *Priority:* P1

- **[CNV-97387]** — As an administrator, I want snapshot deletion to preserve current guest data
  - *Test Scenario:* **TS-13**: [Tier 2] Verify completed snapshot deletion preserves subsequent guest writes
    - *Priority:* P1

- **[CNV-102556]** — As a VM administrator, I want snapshot deletion and cleanup to preserve guest data during retries
  - *Test Scenario:* **TS-14**: [Tier 2] Delete an External snapshot while capture is in progress and temporary storage is in use. Verify that the snapshot is removed, the VM stays running, acknowledged guest writes remain readable, and temporary storage is released after cleanup.
    - *Priority:* P1
  - *Test Scenario:* **TS-15**: [Tier 2] Verify interrupted cleanup retains recoverable data until retry succeeds
    - *Priority:* P1

- **[CNV-97387]** — As an administrator, I want bounded temporary storage use during snapshot capture
  - *Test Scenario:* **TS-16**: [Tier 1] Verify positive temporary-capacity settings are accepted for External snapshots
    - *Priority:* P1
  - *Test Scenario:* **TS-17**: [Tier 1] On OCS or HPP, verify an invalid temporary capacity is rejected with a capacity validation error
    - *Priority:* P1

- **[CNV-102556]** — As a VM owner, I want the snapshot to report failure and preserve acknowledged writes when temporary storage is exhausted
  - *Test Scenario:* **TS-18**: [Tier 2] Verify the snapshot reports failure when temporary storage is exhausted and that recovery preserves acknowledged writes and releases temporary storage
    - *Priority:* P1

- **[CNV-102556]** — As a VM owner, I want recovery from interrupted capture or cleanup to preserve acknowledged disk writes
  - *Test Scenario:* **TS-19**: [Tier 2] On OCS, make the VM’s worker unavailable while External snapshot capture is in progress. Verify that the VM restarts on another worker, writes acknowledged after the capture point remain readable, and temporary storage is released after recovery.
    - *Priority:* P1
  - *Test Scenario:* **TS-20**: [Tier 2] On OCS, make the VM’s worker unavailable after disk capture while the VM is still using temporary storage and cleanup is pending. Verify that the VM restarts on another worker and all acknowledged disk writes remain readable.
    - *Priority:* P1
  - *Test Scenario:* **TS-21**: [Tier 2] Verify failed recovery prevents startup without discarding recoverable data
    - *Priority:* P1

- **[CNV-97387]** — As an administrator, I want conflicting operations to respect an active snapshot
  - *Test Scenario:* **TS-22**: [Tier 2] Verify migration is blocked during capture and succeeds once the snapshot is ready and its temporary storage is released
    - *Priority:* P1
  - *Test Scenario:* **TS-23**: [Tier 2] Verify backup is blocked during capture and succeeds once the snapshot is ready and its temporary storage is released
    - *Priority:* P1
  - *Test Scenario:* **TS-24**: [Tier 2] Verify disk removal is blocked during capture and succeeds once the snapshot is ready and its temporary storage is released
    - *Priority:* P1
  - *Test Scenario:* **TS-25**: [Tier 2] Verify storage migration is blocked during capture and succeeds once the snapshot is ready and its temporary storage is released
    - *Priority:* P1
  - *Test Scenario:* **TS-26**: [Tier 2] Verify disk expansion waits during capture and succeeds once the snapshot is ready and its temporary storage is released
    - *Priority:* P1

  - *Test Scenario:* **TS-27**: [Tier 2] Verify overlapping same-VM snapshots wait, then complete without data corruption
    - *Priority:* P1

- **[VIRTSTRAT-758]** — As a Windows application owner, I want recoverable application-consistent snapshots
  - *Test Scenario:* **TS-28**: [Tier 3] Verify restored multi-disk VSS application data is consistent despite slow storage completion
    - *Priority:* P1
  - *Test Scenario:* **TS-29**: [Tier 3] Request an External snapshot when the Windows VSS freeze fails. Verify that the request produces no snapshot and reports a freeze error advising a retry in Direct mode. The message identifies the failed freeze and is distinguishable from the volume snapshot error reported for a storage capture failure (TS-12). Verify that the VM stays running without a restart. Once the fault clears, verify that previously healthy VSS writers respond to a status check and are no longer frozen, previously acknowledged writes remain readable, and new guest writes succeed.
    - *Priority:* P1

- **[CNV-97387]** — As a VM owner, I want capture to handle VM lifecycle and disk configuration
  - *Test Scenario:* **TS-30**: [Tier 1] On OCS or HPP, verify an explicit External snapshot request for a stopped VM is rejected with a message that the VM must be running
    - *Priority:* P1
  - *Test Scenario:* **TS-31**: [Tier 2] Verify capture includes persistent, snapshot-capable hotplugged disks and restores their captured data
    - *Priority:* P1

- **[CNV-102556]** — As a VM owner, I want acknowledged writes preserved when I stop or delete a VM during capture or when capture finishes under sustained writes
  - *Test Scenario:* **TS-32**: [Tier 2] Stop the VM during capture and start it again. Verify that acknowledged disk writes remain readable and temporary storage is released after recovery.
    - *Priority:* P1
  - *Test Scenario:* **TS-33**: [Tier 2] Verify deleting the VM during capture reports the outcome and preserves acknowledged writes on retained disks before and after temporary storage cleanup completes
    - *Priority:* P1
  - *Test Scenario:* **TS-34**: [Tier 3] With sustained guest writes while the snapshot finishes, verify the snapshot is ready, temporary storage is released, acknowledged writes remain readable, and guest I/O continues after any pause
    - *Priority:* P1

- **[VIRTSTRAT-758]** — As a Windows application owner, I want VSS writers to remain healthy
  - *Test Scenario:* **TS-35**: [Tier 3] Verify VSS writers report healthy after capture with delayed storage completion
    - *Priority:* P1

- **[CNV-97387]** — As a VM owner, I want snapshot contents to reflect supported disk types
  - *Test Scenario:* **TS-36**: [Tier 2] Verify ephemeral disks are excluded from the snapshot
    - *Priority:* P1

- **[CNV-97387]** — As a VM owner, I want the source VM to retain writes made after capture
  - *Test Scenario:* **TS-37**: [Tier 2] Verify acknowledged post-capture writes remain readable on the source VM once the snapshot is ready and its temporary storage is released
    - *Priority:* P0

- **[CNV-102556]** — As a namespace administrator, I want External snapshot operations to respect namespace permissions
  - *Test Scenario:* **TS-38**: [Tier 1] Verify an authorized non-admin VM owner creates a ready External snapshot
    - *Priority:* P1
  - *Test Scenario:* **TS-39**: [Tier 1] Verify a user without create permission is denied and no External snapshot is created
    - *Priority:* P1
  - *Test Scenario:* **TS-40**: [Tier 2] Verify an authorized non-admin VM owner restores a ready External snapshot and recovers the captured disk data
    - *Priority:* P1
  - *Test Scenario:* **TS-41**: [Tier 1] Verify a user without restore permission is denied and the target disks remain unchanged
    - *Priority:* P1
  - *Test Scenario:* **TS-42**: [Tier 1] Verify an authorized non-admin VM owner deletes the selected completed External snapshot
    - *Priority:* P1
  - *Test Scenario:* **TS-43**: [Tier 1] Verify a user without delete permission is denied and the External snapshot remains available
    - *Priority:* P1

- **[CNV-102556]** — As a namespace administrator, I want snapshot temporary storage to stay within the namespace quota
  - *Test Scenario:* **TS-44**: [Tier 2] When default temporary capacity exceeds the remaining namespace storage quota, verify that the snapshot reports a namespace storage quota error and produces no usable External snapshot. Verify that usage stays within quota, the source VM stays running, its existing data remains readable, and new guest writes succeed.
    - *Priority:* P1
  - *Test Scenario:* **TS-45**: [Tier 2] When an otherwise valid user-requested temporary capacity exceeds the remaining namespace storage quota, verify that the snapshot reports a namespace storage quota error and produces no usable External snapshot. Verify that usage stays within quota, the source VM stays running, its existing data remains readable, and new guest writes succeed.
    - *Priority:* P1

- **[CNV-102556]** — As a VM owner, I want to capture and restore disk data for a Linux VM using a GA-supported Filesystem volume
  - *Test Scenario:* **TS-46**: [Tier 1] On the confirmed snapshot-capable Filesystem storage class, verify an External snapshot reaches Ready while the Linux VM remains running
    - *Priority:* P0
  - *Test Scenario:* **TS-47**: [Tier 2] Restore an External snapshot of a Linux VM on the confirmed Filesystem storage class and verify that the restored disks contain capture-time data, excluding later writes
    - *Priority:* P0

---

### **IV. Sign-off and Approval**

This Software Test Plan requires sign-off from at least one person per function:

- Feature Owner: Noam Assouline / @noamasu — [GA approval, 2026-12-08](https://github.com/RedHatQE/openshift-virtualization-tests-design-docs/pull/208#pullrequestreview-6236485443) · [Dev Preview LGTM, 2026-11-24](https://github.com/RedHatQE/openshift-virtualization-tests-design-docs/pull/208#issuecomment-7127383666)
- Quality Owner: Adam Cinko / @acinko-rh
- Product Manager: Peter Lauterbach / @peterclauterbach
