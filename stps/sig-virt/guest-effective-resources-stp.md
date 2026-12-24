# Openshift-virtualization-tests Test plan

## **AAQ GuestEffectiveResources counting mode for guest CPU/memory quota counting — Quality Engineering Plan**

### **Metadata & Tracking**

- **Enhancement(s):** [VEP 156, memory overhead on the virtual machine](https://github.com/kubevirt/enhancements/issues/156)
- **Feature Tracking:** [CNV-61868](https://issues.redhat.com/browse/CNV-61868)
- **Epic Tracking:**
  - [CNV-91264](https://issues.redhat.com/browse/CNV-91264) — KubeVirt publishes the memory overhead it reserved.
  - [CNV-73947](https://issues.redhat.com/browse/CNV-73947) — CNV 5.2. Quota CPU follows the CPU allocation ratio, and quota memory follows the memory overcommit percentage.
    - Story [CNV-91281](https://issues.redhat.com/browse/CNV-91281) — child of CNV-73947. Application Aware Quota consumes the memory overhead published by [CNV-91264](https://issues.redhat.com/browse/CNV-91264) whenever the counting mode GuestEffectiveResources is set.
- **Feature Maturity:**
  - DP: N/A
  - TP: 5.0 — published memory overhead ([CNV-88377](https://issues.redhat.com/browse/CNV-88377))
  - GA: 5.1 — published memory overhead ([CNV-91264](https://issues.redhat.com/browse/CNV-91264))
  - Target: 5.2 — guest-effective quota accounting (CPU allocation ratio and memory overcommit) ([CNV-73947](https://issues.redhat.com/browse/CNV-73947)). This STP covers that 5.2 scope.
- **QE Owner(s):** Ameya Keskar (@ameya-keskar)
- **Owning SIG:** sig-virt
- **Participating SIGs:** sig-virt

**Document Conventions:**

- **Published memory overhead** — the platform memory KubeVirt reserved for a virtual machine beyond the guest. Reported as `status.memory.memoryOverhead` ([kubevirt#16746](https://github.com/kubevirt/kubevirt/pull/16746)). During a migration the destination value is `status.migrationState.targetMemoryOverhead`.
- **Guest-effective counting** — the Application Aware Quota mode `GuestEffectiveResources`. It charges the virtual machine's compute container, then removes memory overhead. In this plan that overhead is the published value, not a separate estimate.
- **CPU allocation ratio** — cluster setting `vmiCPUAllocationRatio`. Default 10. The pod CPU request is the vCPU count divided by this ratio, unless the virtual machine sets its own CPU request or uses dedicated CPUs. The guest still sees every vCPU.
- **Memory overcommit percentage** — cluster setting `memoryOvercommitPercentage`. Default 100, minimum 10. Guest memory is scaled by `100 / percentage` into the pod memory request, unless the virtual machine sets its own memory request, uses hugepages, or uses dedicated CPUs. Overhead is added after that scaling.
- **Used quota** — the CPU and memory currently counted against the namespace ApplicationAwareResourceQuota (`status.used`).

### **Feature Overview**

ApplicationAwareResourceQuota for a virtual machine follows the CPU and memory the guest was given, after the cluster overcommit settings, and leaves out the extra memory overhead reserved for the virtual machine process. KubeVirt shows that reserved memory overhead on the running virtual machine, and guest-effective counting uses that shown value. The CPU charge follows the allocation ratio while the guest still sees the full vCPU count, and the memory charge follows the overcommit percentage. A live migration does not count the virtual machine twice. A virtual machine that does not fit the quota stays pending until the quota is raised or freed. This plan covers that behavior on CNV 5.2. [CNV-91281](https://issues.redhat.com/browse/CNV-91281) is in place; [CNV-73947](https://issues.redhat.com/browse/CNV-73947) is targeted for 5.2.

---

### **I. Motivation and Requirements Review (QE Review Guidelines)**

This section documents the mandatory QE review process. The goal is to understand the feature's value,
technology, and testability before formal test planning.

#### **1. Requirement & User Story Review Checklist**

- [x] **Review Requirements**
  - *List the key D/S requirements reviewed:*
    - A running virtual machine shows the memory overhead reserved for it
    - After a live migration, the virtual machine shows the overhead reserved on the destination pod
    - With guest-effective counting, Application Aware Quota charges memory correctly whether `overcommitGuestOverhead` is unset or set: without the flag, used memory is the compute-container memory request minus `memoryOverhead`; with the flag set, used memory is the full compute-container memory request and overhead is subtracted only from the memory limit
    - Quota CPU follows the CPU allocation ratio, and the guest still sees the full vCPU count
    - Quota memory follows the memory overcommit percentage
    - When a virtual machine uses dedicated CPUs or sets its own CPU and memory requests, guest-effective quota charges that request and does not apply the CPU allocation ratio or the memory overcommit percentage
    - When a virtual machine uses hugepages for guest memory, guest-effective quota does not apply the memory overcommit percentage; guest memory is reserved as hugepages and ordinary memory charge still leaves out published overhead
    - Changing the CPU allocation ratio or the memory overcommit percentage does not change Application Aware Quota accounting for virtual machines that are already running; the new settings apply when a new virt-launcher pod is created (live migration or a restart/power cycle)
    - A live migration does not add a second quota charge for the same virtual machine
    - A live migration of a running virtual machine still succeeds when Application Aware Quota is already full, without raising that quota
    - A virtual machine that does not fit the remaining quota stays pending, and starts after the quota is raised or freed
    - A CPU hotplug that does not fit the remaining Application Aware Quota stays pending on the new virt-launcher pod, and completes after the quota is raised

- [x] **Understand Value and Customer Use Cases**
  - *Describe the feature's value to customers:* An administrator can set a CPU and memory quota on a namespace. Each virtual machine is charged the CPU and memory reserved for the guest in its pod, after the CPU allocation ratio and the memory overcommit percentage, and is not charged the extra memory overhead reserved for the virtual machine process. A live migration does not fail the quota just because two pods exist for a short time, and that memory overhead is not part of the charge the guest owner requested.
  - *List the customer use cases identified:*
    - As a cluster administrator, I want a running virtual machine to show the memory overhead that was reserved for it, including after a live migration.
    - As a cluster administrator, I want guest-effective quota to charge memory correctly both when `overcommitGuestOverhead` is unset and when it is set.
    - As a cluster administrator, I want quota CPU to follow the CPU allocation ratio, so more virtual machines fit under the same CPU quota while the guest still sees the full vCPU count.
    - As a cluster administrator, I want quota memory to follow the memory overcommit percentage.
    - As a cluster administrator, I want guest-effective quota to charge a virtual machine that uses dedicated CPUs or sets its own CPU and memory requests without applying the CPU allocation ratio or the memory overcommit percentage.
    - As a cluster administrator, I want guest-effective quota to charge a hugepages virtual machine without applying the memory overcommit percentage, with guest memory reserved as hugepages.
    - As a cluster administrator, I want a live migration of a running virtual machine to still succeed when Application Aware Quota is already full, without raising that quota.
    - As a cluster administrator, I want a virtual machine that does not fit the quota to wait, and to start after I raise the quota, without creating it again.
    - As a cluster administrator, I want a CPU hotplug that does not fit the quota to wait on the new virt-launcher pod, and to complete after I raise the quota.

- [x] **Testability**
  - *Note any requirements that are unclear or untestable:* None. A running virtual machine reports its memory overhead. Namespace quota usage, the guest CPU count, and the scheduling gate can be read.

- [x] **Acceptance Criteria**
  - *List the acceptance criteria:*
    - A running virtual machine reports the memory overhead reserved for it. No feature gate is turned on for this.
    - During a live migration, the destination overhead is reported on its own. After the migration, the virtual machine reports the correct memory overhead for the destination pod.
    - With guest-effective counting, Application Aware Quota charges memory correctly for both values of `overcommitGuestOverhead`: when unset, used memory equals the compute-container memory request minus `memoryOverhead`; when set, used memory equals the full compute-container memory request and the reported overhead is subtracted only from the memory limit.
      - The CPU charge follows the CPU allocation ratio. The guest still sees the full vCPU count.
      - The memory charge follows the memory overcommit percentage.
      - When a virtual machine sets its own CPU and memory requests, Application Aware Quota charges that request. The CPU allocation ratio and the memory overcommit percentage do not apply. Dedicated CPUs are not exercised by this plan and remain a known, untested configuration (see [Section I.2](#2-known-limitations)).
      - When a virtual machine uses hugepages for guest memory, Application Aware Quota does not apply the memory overcommit percentage. Guest memory is reserved as hugepages, and ordinary memory charge still leaves out published overhead.
      - Changing those settings does not change Application Aware Quota accounting for virtual machines that are already running. The new settings apply when a new virt-launcher pod is created (live migration or a restart/power cycle).
      - A live migration does not add a second quota charge for the same virtual machine.
      - A live migration of a running virtual machine still succeeds when Application Aware Quota is already full, without raising that quota.
      - A CPU hotplug that does not fit Application Aware Quota leaves the new virt-launcher pod scheduling-gated. After the quota is raised, the hotplug completes and `status.used` CPU equals the compute-container CPU request for the new socket count.
  - *Note any gaps or missing criteria:* Dedicated CPUs are a known, untested configuration (see [Section I.2](#2-known-limitations)). Otherwise none — the acceptance criteria cover published overhead, guest-effective accounting including `overcommitGuestOverhead`, ratio and overcommit, an explicit CPU and memory request, hugepages, live migration including when Application Aware Quota is already full, and quota exhaustion including CPU hotplug.

- [x] **Non-Functional Requirements (NFRs)**
  - *List applicable NFRs and their targets:*
    - **Usability:** when quota is inadequate, the pod stays scheduling-gated and an event explains the refusal. When the quota is raised, the gate is removed and the virtual machine starts. That is the negative scenario in [Section III](#iii-test-scenarios--traceability). There is no new screen and no new CLI.
    - **Documentation:** No downstream documentation is required for the memory overhead a virtual machine reports.
  - *Note any NFRs not covered and why:*
    - **Monitoring:** neither epic adds an alert. Quota usage and the virtual machine memory overhead are the values the scenarios read. No separate metrics scenario.
    - **UI:** No new console or UI surfaces; administrators use existing VirtualMachine and Application Aware Quota objects. UI testing would provide no customer value. No separate UI scenario.
      - *Sign-off:* Martin Tessun / 2026-12-23
    - **Performance:** Neither epic sets a latency or throughput target for guest-effective counting or the overhead report.
    - **Security:** neither epic adds a permission. The scenarios use the existing administrator role.
    - **Scalability:** Neither epic sets a scale target (for example number of virtual machines or namespaces). Scenarios use one or two virtual machines.

#### **2. Known Limitations**

- **Dedicated CPUs skip both overcommit settings.** Neither the CPU allocation ratio nor the memory overcommit percentage is applied. Guest-effective counting then charges the resulting pod request, with memory overhead still removed.
  - *Sign-off:* Martin Tessun / 2026-12-23

- **A request set on the virtual machine replaces the calculated one.** A CPU request set there is the CPU charge, and the CPU allocation ratio does not divide it. A memory request set there is not scaled by the memory overcommit percentage. Memory overhead is still left out of the memory charge, so that charge is the memory request set on the virtual machine.
  - *Sign-off:* Martin Tessun / 2026-12-01

- **Hugepages are not scaled by the memory overcommit percentage.** The memory request stays at the hugepage size.
  - *Sign-off:* Martin Tessun / 2026-12-01

The above three configuration changes (viz. dedicated CPUs, an explicit request on the virtual machine, and hugepages) change how the pod request is calculated before guest-effective counting. An explicit CPU and memory request on the virtual machine is covered by one scenario in [Section III](#iii-test-scenarios--traceability); hugepages has its own scenario. Dedicated CPUs are not exercised by either scenario — [Section II.3](#3-test-environment) does not provision a CPU-manager static-policy node — and remain a known, untested configuration.

- **A running pod does not pick up a new overcommit value.** A memory overcommit percentage change applies after a power cycle or a live migration. The CPU allocation ratio is applied when the pod is created, so a running pod keeps that CPU request until the pod is replaced.
  - *Sign-off:* Martin Tessun / 2026-12-01

#### **3. Technology and Design Review**

- [x] **Developer Handoff/QE Kickoff**
  - *Key takeaways and concerns:*
    - Guest-effective counting uses the compute-container request. The memory overhead it subtracts is the value KubeVirt published. When `overcommitGuestOverhead` is unset, that overhead is removed from the memory request charge; when the flag is set, the memory request is charged in full and overhead is removed only from the memory limit. The CPU allocation ratio and the memory overcommit percentage are already applied in that request when the virtual machine does not set its own request or use hugepages.
    - CPU is not part of that overhead. Guest-effective CPU is the compute-container CPU request. KubeVirt has already divided it by `vmiCPUAllocationRatio` when no CPU request is set on the virtual machine.
    - Dedicated CPUs or CPU and memory requests on the virtual machine replace the calculated request, so guest-effective counting charges those values. Hugepages skip the memory overcommit percentage and reserve guest memory as hugepages.
    - CNV-91264 is labeled no-qe. The overhead on the virtual machine and the guest-effective quota that uses it are both in this plan. QE lead confirms that at sign-off.

- [x] **Technology Challenges**
  - *List identified challenges:* None. Guest-effective counting and published memory overhead do not introduce new testing challenges beyond existing Application Aware Quota behavior.
  - *Impact on testing approach:* None — no new challenge means no change to the usual Application Aware Quota test approach.

- [x] **API Extensions**
  - *List new or modified APIs:* `status.memory.memoryOverhead` and `status.migrationState.targetMemoryOverhead` on the virtual machine. Guest-effective counting, `vmiCPUAllocationRatio`, and `memoryOvercommitPercentage` already exist. No new quota object.
  - *Testing impact:* Scenarios read status fields `status.memory.memoryOverhead`, `status.migrationState.targetMemoryOverhead` and the namespace AAQ. They count the compute container only. Extra containers in the pod are not part of the charge on AAQ.

- [x] **Test Environment Needs**
  - *See environment requirements in [Section II.3](#3-test-environment) and testing tools in [Section II.3.1](#31-testing-tools--frameworks)*

- [x] **Topology Considerations**
  - *Describe topology requirements:* A compact 3-node cluster is enough. At least two nodes must be able to run virtual machines so one virtual machine can live-migrate. No secondary network and no extra storage class. Application Aware Quota is enabled through OpenShift Virtualization, and the test namespace has the [`application-aware-quota/enable-gating`](https://github.com/kubevirt/application-aware-quota/blob/main/README.md#configure-aaq-operator) label. That label selects the namespaces where the scheduling gate is applied.
  - *Impact on test design:* Migration scenarios check the overhead fields and the quota charge. Node placement, network type, and storage type are not part of the result.

### **II. Software Test Plan (STP)**

This STP serves as the **overall roadmap for testing**, detailing the scope, approach, resources, and schedule.

#### **1. Scope of Testing**

One suite on CNV 5.2. Guest-effective counting subtracts the published memory overhead. Quota CPU follows the CPU allocation ratio, and quota memory follows the memory overcommit percentage.

**Testing Goals**

- **[P0]** A running virtual machine reports published memory overhead with no feature gate enabled. This is also an entry criterion in [Section II.4](#4-entry-criteria).
- **[P0]** With guest-effective counting, Application Aware Quota memory is correct both when `overcommitGuestOverhead` is unset and when it is set: without the flag, used memory equals the compute-container memory request minus `memoryOverhead`; with the flag set, used memory equals the full compute-container memory request and `memoryOverhead` is subtracted only from the memory limit.
- **[P0]** With `vmiCPUAllocationRatio` 10, a 10-vCPU virtual machine with no CPU request, no dedicated CPUs, and no supplemental IO threads adds 1 CPU to the namespace quota. The guest still reports 10 vCPUs.
- **[P0]** With `memoryOvercommitPercentage` 150, a 3072Mi guest with no memory request, no hugepages, and no dedicated CPUs adds 2048Mi to the namespace quota.
- **[P0]** With guest-effective counting, a virtual machine that sets its own CPU and memory requests is charged without the CPU allocation ratio or the memory overcommit percentage. Dedicated CPUs are not covered by this plan (known limitation, [Section I.2](#2-known-limitations)).
- **[P0]** With guest-effective counting, a virtual machine that uses hugepages for guest memory is charged without the memory overcommit percentage. Guest memory is reserved as hugepages.
- **[P0]** After a virtual machine is running, changing `vmiCPUAllocationRatio` or `memoryOvercommitPercentage` does not change that virtual machine's contribution to used quota. The new settings apply when a new virt-launcher pod is created (live migration or a restart/power cycle). This suite verifies that with a live migration.
- **[P0]** After live migration, the virtual machine reports the correct memory overhead for the destination pod.
- **[P0]** Live migration does not double-count CPU or memory in quota. After migration, quota memory reflects the destination pod's memory request minus reported overhead.
- **[P0]** With guest-effective counting, start a virtual machine, set the Application Aware Quota (namespace ARQ) limit to exactly what that virtual machine is already using, and live-migrate it. The migration finishes successfully without raising that Application Aware Quota, the virtual machine keeps running, and Application Aware Quota usage does not jump by a second full charge while the migration is in progress.
- **[P0]** [NEGATIVE] With the hard limit set to one charge, a second identical virtual machine does not run and its pod stays scheduling-gated. An event reports that the quota does not allow the pod. After the hard limit is raised to two charges, the gate is removed and that same pod runs.
- **[P0]** [NEGATIVE] With `vmiCPUAllocationRatio` 1 and Application Aware Quota `hard` equal to the `status.used` CPU and memory of a running 1-socket virtual machine, increasing that virtual machine to 2 sockets starts a live migration whose new virt-launcher pod stays scheduling-gated. After `hard` CPU is raised to 2, the gate is removed, the hotplug completes, and `status.used` CPU equals 2.

**Out of Scope (Testing Scope Exclusions)**

- **Instance-type `overcommitPercent`**
  - *Rationale:* That percentage belongs to the instance type. It is not `memoryOvercommitPercentage`.
  - *PM/Lead Agreement:* Martin Tessun / 2026-12-01

- **Memory hotplug under guest-effective counting**
  - *Rationale:* This plan covers CPU hotplug under guest-effective counting. Memory hotplug against Application Aware Quota already has tier2 ARQ coverage and is not repeated here for guest-effective counting.
  - *PM/Lead Agreement:* Martin Tessun / 2026-12-01

- **ApplicationAwareClusterResourceQuota (ACRQ)**
  - *Rationale:* ACRQ is a cluster-scoped quota that applies to namespaces chosen by its selector. Guest-effective counting is the same AAQ VMI calculator for ARQ and ACRQ. This plan verifies that accounting on namespace ApplicationAwareResourceQuota (ARQ). Existing tier2 ACRQ tests already cover selector-based multi-namespace usage and gating and are not repeated here.
  - *PM/Lead Agreement:* Martin Tessun / 2026-12-01

- **Other guest operating systems, including Windows**
  - *Rationale:* The charge is taken from the pod request and the virtual machine status, not from the guest OS.
  - *PM/Lead Agreement:* Martin Tessun / 2026-12-01

**Test Limitations**

None — reviewed and confirmed with Martin Tessun / 2026-12-01. No test-environment or tooling constraint blocks the scenarios in [Section III](#iii-test-scenarios--traceability) on the cluster described in [Section II.3](#3-test-environment).

#### **2. Test Strategy**

**Functional**

- [x] **Functional Testing** — Validates that the feature works according to the specified requirements and user stories
  - *Details:* The goals in [Section II.1](#1-scope-of-testing) are the suite: published memory overhead with no feature gate, quota memory correct for both `overcommitGuestOverhead` unset and set, the CPU ratio, memory overcommit at 150, an explicit CPU and memory request bypassing those overcommit settings, hugepages guest memory without overcommit scaling, changing the CPU allocation ratio or memory overcommit percentage does not change used quota for a running virtual machine until a new virt-launcher pod is created (live migration or a restart/power cycle), overhead across migration, a same-size migration under quota, a live migration when Application Aware Quota is already full, the gated second virtual machine, and a CPU hotplug whose new virt-launcher pod stays gated when Application Aware Quota is too small and completes after the quota is raised. Each goal has one scenario in [Section III](#iii-test-scenarios--traceability).

- [x] **Automation Testing** — Confirms test automation plan is in place for CI and regression coverage (all tests are expected to be automated)
  - *Details:* Automation is tracked in [CNV-75339](https://issues.redhat.com/browse/CNV-75339), targeting CNV 5.2. No scenario in [Section III](#iii-test-scenarios--traceability) is manual-only.

- [x] **Regression Testing** — Verifies that new changes do not break existing functionality
  - *Details:* `DedicatedVirtualResources`, `VirtualResources`, and `VmiPodUsage` already have tests and are not repeated. Existing tests already check that `vmiCPUAllocationRatio` and `memoryOvercommitPercentage` change the pod request. Live migration when the quota is full is already covered for the default DedicatedVirtualResources mode; this suite repeats that check under guest-effective counting. Those stay. This suite adds the overhead field and the namespace quota check.

- [ ] **Self-Validation Testing** — Should any of the new tests be included in the self-validation test package?
  - *Details:* No. These scenarios change cluster overcommit settings and Application Aware Quota, and live migration needs at least two worker nodes, so they do not belong in the self-validation package.

**Non-Functional**

- [ ] **Performance Testing** — Validates feature performance meets requirements (latency, throughput, resource usage)
  - *Details:* No performance target on either epic.

- [ ] **Scale Testing** — Validates feature behavior under increased load and at production-like scale (e.g., large number of VMs, nodes, or concurrent operations)
  - *Details:* No scale target.

- [ ] **Security Testing** — Verifies security requirements, RBAC, authentication, authorization, and vulnerability scanning
  - *Details:* No new permission boundary. Out of Scope

- [ ] **Usability Testing** — Validates user experience and accessibility requirements
  - *Details:* No new UI. The gated pod and the quota event are covered under Functional Testing.

- [ ] **Monitoring** — Does the feature require metrics and/or alerts?
  - *Details:* No new alert. The scenarios read the virtual machine status and the namespace quota.

**Integration & Compatibility**

- [x] **Compatibility Testing** — Ensures feature works across supported platforms, versions, and configurations
  - *Details:* The charge does not depend on storage or network type. An explicit CPU and memory request, and hugepages, are covered under guest-effective counting in [Section III](#iii-test-scenarios--traceability); dedicated CPUs are not exercised by this plan. Their effect on the pod request is summarized in [Section I.2](#2-known-limitations).

- [ ] **Upgrade Testing** — Validates upgrade paths from previous versions, data migration, and configuration preservation
  - *Details:* N/A — this plan covers finished CNV 5.2 behavior only. Upgrade from a release that still estimated overhead is not in scope.

- [ ] **Dependencies** — Blocked by deliverables from other components/products. Identify what we need from other teams before we can test.
  - *Details:* Suite execution waits on [CNV-73947](https://issues.redhat.com/browse/CNV-73947) in the CNV 5.2 build (see entry criteria in Section II.4), including the `overcommitGuestOverhead` acceptance criterion under that epic — the under-count tracked in [CNV-103312](https://issues.redhat.com/browse/CNV-103312). [CNV-91281](https://issues.redhat.com/browse/CNV-91281) and the memory-overhead report are already merged; no further KubeVirt API work is required.

- [ ] **Cross Integrations** — Does the feature affect other features or require testing by other teams? Identify the impact we cause.
  - *Details:* sig-virt owns the scenarios. No other SIG has any involvement here.

**Infrastructure**

- [ ] **Cloud Testing** — Does the feature require multi-cloud platform testing? Consider cloud-specific features.
  - *Details:* N/A — guest-effective counting and published overhead do not depend on a cloud provider. Bare metal or PSI in [Section II.3](#3-test-environment) is enough.

#### **3. Test Environment**

- **Cluster Topology:** A regular cluster with at least 2 worker nodes is required for VM Live Migration.
- **OCP & OpenShift Virtualization Version(s):** OpenShift Virtualization 5.2, including [CNV-91281](https://issues.redhat.com/browse/CNV-91281) and [CNV-73947](https://issues.redhat.com/browse/CNV-73947).
- **CPU Virtualization:** VT-x (Intel) or AMD-V enabled
- **Compute Resources:** Minimum per worker node: 8 vCPUs, 32GB RAM
- **Special Hardware:** N/A for the default scenarios — no GPU, SR-IOV, or other special devices. The hugepages scenario needs nodes with hugepages configured.
- **Storage:** ocs-storagecluster-ceph-rbd-virtualization
- **Network:** OVN-Kubernetes, IPv4
- **Required Operators:** Application Aware Quota, enabled from OpenShift Virtualization
- **Platform:** Bare metal or PSI
- **Special Configurations:** Test namespace labeled `application-aware-quota/enable-gating`. Counting mode `GuestEffectiveResources`. `vmiCPUAllocationRatio` and `memoryOvercommitPercentage` set per scenario. `VmiMemoryOverheadReport` is not toggled. The hugepages scenario uses nodes with hugepages configured.

#### **3.1. Testing Tools & Frameworks**

- **Test Framework:** Standard (openshift-virtualization-tests)
- **CI/CD:** N/A — no new Jenkins job or lane
- **Other Tools:** N/A — scenarios use only the standard openshift-virtualization-tests framework and the cluster APIs already covered there; no extra tools are required.

#### **4. Entry Criteria**

The following conditions must be met before testing can begin:

- [x] The overhead report is merged. [kubevirt#16746](https://github.com/kubevirt/kubevirt/pull/16746) and [kubevirt#18708](https://github.com/kubevirt/kubevirt/pull/18708).
- [ ] The build under test is CNV 5.2, including [CNV-91281](https://issues.redhat.com/browse/CNV-91281) and [CNV-73947](https://issues.redhat.com/browse/CNV-73947)
- [ ] [Section III](#iii-test-scenarios--traceability) scenarios are reviewed and approved
- [x] Test environment can be **set up and configured** (see [Section II.3](#3-test-environment) - Test Environment)
- [x] A running virtual machine shows `status.memory.memoryOverhead` with no feature-gate change (also a [Section III](#iii-test-scenarios--traceability) scenario)
- [x] Sign-offs in Sections I.2, II.1, and II.5 have a name and a date

#### **5. Risks**

**Timeline/Schedule**

- **Risk:** CNV-73947 slips out of CNV 5.2, delaying execution of this suite.
  - **Mitigation:** Execution is gated by the entry criteria in Section II.4; the plan itself does not need to change if the target moves.

**Test Coverage**

- **Risk:** When the published overhead equals the estimate guest-effective counting used before CNV 5.2, the quota total does not show which value was subtracted. After a live migration, the memory charge follows the overhead then shown on the virtual machine, which can differ from the overhead shown before the migration.
  - **Mitigation:** Memory assertions subtract `memoryOverhead` from the compute-container memory request. They do not treat a matching total as proof of the source, and they do not require the post-migration memory charge to equal the pre-migration number.
  - *Areas with reduced coverage:* The overhead formula is not re-derived. Releases that still estimate the overhead are out of scope.
  - *Sign-off:* Martin Tessun / 2026-12-01

**Test Environment**

- **Risk:** N/A. [Section II.3](#3-test-environment) needs at least a compact multi-node(min. 2 nodes) cluster.
  - **Mitigation:** No extra hardware profile.

**Untestable Aspects**

- **Risk:** N/A. On CNV 5.2 the overhead on the virtual machine, quota usage, the guest CPU count, the scheduling gate, and the quota event are observable.
  - **Mitigation:** Nothing in [Section III](#iii-test-scenarios--traceability) depends on reading Application Aware Quota source at runtime.

**Resource Constraints**

- **Risk:** N/A. One owner automates the scenarios. No second cluster and no second SIG.
  - **Mitigation:** One virtual machine for the charge checks, two for quota exhaustion.

**Dependencies**

- **Risk:** N/A. The memory-overhead report and [CNV-91281](https://issues.redhat.com/browse/CNV-91281) are already merged. Delivery of [CNV-73947](https://issues.redhat.com/browse/CNV-73947) is covered under Timeline/Schedule and entry criteria above.
  - **Mitigation:** No further KubeVirt API change is required for this plan.

---

### **III. Test Scenarios & Traceability**

All of these run on CNV 5.2 with guest-effective counting. Where a scenario reads or sets a quota, that quota is the namespace ApplicationAwareResourceQuota (ARQ): `hard` is the limit, and `status.used` is the CPU and memory already consumed. Unless a scenario says otherwise, the virtual machine does not set its own CPU or memory request, does not use dedicated CPUs, hugepages, or supplemental IO threads, and does not set `overcommitGuestOverhead`.

- **[CNV-91264](https://issues.redhat.com/browse/CNV-91264)** — As a cluster administrator, I want a running virtual machine to show its reserved memory overhead without enabling a feature gate.
  - *Test Scenario:* [Tier 2] Start a virtual machine. It reports memory overhead. No feature gate is enabled for that report. This check is also an entry criterion in [Section II.4](#4-entry-criteria).
  - *Priority:* P0

- **[CNV-91281](https://issues.redhat.com/browse/CNV-91281)** / **[CNV-73947](https://issues.redhat.com/browse/CNV-73947)** — As a cluster administrator, I want guest-effective counting to charge Application Aware Quota memory correctly whether `overcommitGuestOverhead` is unset or set.
  - *Test Scenario:* [Tier 2] With guest-effective counting, run the memory charge check for both values of `overcommitGuestOverhead`. Without the flag, Application Aware Quota `status.used` memory equals the compute-container memory request minus `memoryOverhead`. With the flag set, `status.used` memory equals the full compute-container memory request, and where the quota tracks memory limits, the memory-limit used equals the compute-container memory limit minus `memoryOverhead`. Neither case under-counts or removes overhead twice.
  - *Priority:* P0

- **[CNV-73947](https://issues.redhat.com/browse/CNV-73947)** — As a cluster administrator, I want Application Aware Quota CPU to follow the CPU allocation ratio.
  - *Test Scenario:* [Tier 2] Set `vmiCPUAllocationRatio` to 10. Start a virtual machine with 10 vCPUs. Application Aware Quota `status.used` CPU increases by 1 CPU. The guest reports 10 vCPUs.
  - *Priority:* P0

- **[CNV-73947](https://issues.redhat.com/browse/CNV-73947)** — As a cluster administrator, I want Application Aware Quota memory to follow the memory overcommit percentage.
  - *Test Scenario:* [Tier 2] Set `memoryOvercommitPercentage` to 150. Start a virtual machine with 3072Mi of guest memory. Application Aware Quota `status.used` memory increases by 2048Mi.
  - *Priority:* P0

- **[CNV-73947](https://issues.redhat.com/browse/CNV-73947)** — As a cluster administrator, I want guest-effective quota to charge a virtual machine that sets its own CPU and memory requests without the CPU allocation ratio or the memory overcommit percentage.
  - *Test Scenario:* [Tier 2] Set `vmiCPUAllocationRatio` to 10 and `memoryOvercommitPercentage` to 150. Start a virtual machine that sets its own CPU and memory requests. Application Aware Quota `status.used` matches that request (memory still minus published overhead). The ratio and overcommit percentage do not apply.
  - *Priority:* P0



- **[CNV-73947](https://issues.redhat.com/browse/CNV-73947)** — As a cluster administrator, I want guest-effective quota to charge a hugepages virtual machine without the memory overcommit percentage.
  - *Test Scenario:* [Tier 2] [Markers: special_infra, hugepages] Set `memoryOvercommitPercentage` to 150. Start a virtual machine that uses hugepages for guest memory. Application Aware Quota does not apply that overcommit percentage. Guest memory is reserved as hugepages, and ordinary memory charge still leaves out published overhead.
  - *Priority:* P0



- **[CNV-73947](https://issues.redhat.com/browse/CNV-73947)** — As a cluster administrator, I want Application Aware Quota for a running virtual machine to keep the CPU allocation ratio and memory overcommit percentage that applied when it started, until a new virt-launcher pod is created.
  - *Test Scenario:* [Tier 2] Set `vmiCPUAllocationRatio` to 10 and `memoryOvercommitPercentage` to 100. Start a virtual machine with 10 vCPUs and 3072Mi of guest memory. Record Application Aware Quota `status.used` CPU and memory. Change `vmiCPUAllocationRatio` to 5 and `memoryOvercommitPercentage` to 150. `status.used` CPU and memory stay at the recorded values. Live-migrate the virtual machine. After the migration, `status.used` CPU is 2 and `status.used` memory is 2048Mi.
  - *Priority:* P0

- **[CNV-91264](https://issues.redhat.com/browse/CNV-91264)** — As a cluster administrator, I want that overhead to follow a live migration.
  - *Test Scenario:* [Tier 2] Live-migrate the virtual machine. After migration, the virtual machine reports the correct memory overhead for the destination pod (`memoryOverhead` matches the destination value reported during migration).
  - *Priority:* P0

- **[CNV-73947](https://issues.redhat.com/browse/CNV-73947)** — As a cluster administrator, I want a live migration to count the virtual machine once in Application Aware Quota.
  - *Test Scenario:* [Tier 2] Record Application Aware Quota `status.used` CPU and memory. Live-migrate the virtual machine. While both pods exist, `status.used` CPU and memory do not increase by that same CPU and memory again. After migration, quota memory reflects the destination pod's memory request minus reported `memoryOverhead`, and `status.used` CPU equals the recorded CPU.
  - *Priority:* P0

- **[CNV-73947](https://issues.redhat.com/browse/CNV-73947)** — As a cluster administrator, I want a live migration to still succeed when Application Aware Quota is already full under guest-effective counting.
  - *Test Scenario:* [Tier 2] With guest-effective counting, start a virtual machine. Set the Application Aware Quota (namespace ARQ) limit to exactly what that virtual machine is already using for CPU and memory, so there is no spare capacity. Live-migrate the virtual machine. The migration finishes successfully without raising that Application Aware Quota, and the virtual machine keeps running. Application Aware Quota usage does not jump by a second full charge while the migration is in progress.
  - *Priority:* P0

- **[CNV-73947](https://issues.redhat.com/browse/CNV-73947)** — As a cluster administrator, I want a virtual machine that does not fit in Application Aware Quota to wait, and to start after I raise the quota.
  - *Test Scenario:* [Tier 2] [NEGATIVE] Set `memoryOvercommitPercentage` to 150. Set Application Aware Quota `hard` CPU to 1 and `hard` memory to 2048Mi (the charge for a 3072Mi guest at that percentage). Start one virtual machine with 3072Mi of guest memory and wait until `status.used` shows that CPU and memory. Create a second identical virtual machine. It does not run. Its pod stays scheduling-gated, and an event says the quota does not allow the pod. Raise `hard` CPU to 2 and `hard` memory to twice that memory. The gate is removed, the same pod runs, and `status.used` shows 2 CPU and twice that memory.
  - *Priority:* P0

- **[CNV-73947](https://issues.redhat.com/browse/CNV-73947)** — As a cluster administrator, I want a CPU hotplug that does not fit in Application Aware Quota to wait, and to complete after I raise the quota.
  - *Test Scenario:* [Tier 2] [NEGATIVE] Set `vmiCPUAllocationRatio` to 1. Start a virtual machine with 1 CPU socket. Wait until Application Aware Quota `status.used` shows that virtual machine's CPU and memory. Set `hard` CPU and `hard` memory to those `status.used` values. Increase the virtual machine to 2 CPU sockets. A live migration starts for the hotplug; the new virt-launcher pod stays scheduling-gated and the hotplug does not complete. Raise `hard` CPU to 2. The gate is removed, the hotplug completes, and `status.used` CPU equals 2.
  - *Priority:* P0

---

### **IV. Sign-off and Approval**

This Software Test Plan requires approval from the following stakeholders:

* **Reviewers:**
  - Development Lead: Barak Mordehai (@Barakmor1)
  - sig-virt: Akriti Gupta (@akri3i), Denys Shchedrivyi (@dshchedr), Vasiliy Sibirskiy (@vsibirsk), Samuel Alberstein (@SamAlber)
  - QE architect: Ruth Netser (@rnetser)
* **Approvers:**
  - QE architect: Ruth Netser (@rnetser)
  - Product Manager: Martin Tessun (@mtessun)
