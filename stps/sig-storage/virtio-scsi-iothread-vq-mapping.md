# Openshift-virtualization-tests Test plan

## **IOThread Virtqueue Mapping for virtio-scsi - Quality Engineering Plan**

### **Metadata & Tracking**

- **Enhancement(s):** [VEP #343: IOThread Virtqueue Mapping for virtio-scsi](https://github.com/kubevirt/enhancements/pull/343)
- **Feature Tracking:** [CNV-59316](https://redhat.atlassian.net/browse/CNV-59316)
- **Epic Tracking:** [CNV-86526](https://redhat.atlassian.net/browse/CNV-86526)
- **Feature Maturity:**

  - DP: KubeVirt v1.10 / OpenShift Virtualization 5.1
  - TP: N/A
  - GA: N/A
- **QE Owner(s):** Jose Manuel Castano (joscasta@redhat.com)
- **Owning SIG:** sig-storage
- **Participating SIGs:** sig-storage

**Document Conventions (if applicable):**

| Term | Definition |
|:-----|:-----------|
| **IOThread** | A dedicated host thread used to process disk I/O outside the main QEMU thread, reducing CPU contention |
| **Virtqueue** | A queue used by virtio devices to exchange data between the guest and the host |
| **IOThreadsPolicy** | A VM-level setting that controls how I/O threads are allocated to virtio-blk disks and to the virtio-scsi controller's virtqueues (shared, auto, or supplementalPool) |
| **SCSIMultiIOThread** | The feature gate that enables multi-threaded I/O for the virtio-scsi controller. While the feature is in Developer Preview it is not exposed as a supported configuration and must be enabled through the `kubevirt.kubevirt.io/jsonpatch` annotation on the HyperConverged CR (a patch applied directly to the KubeVirt CR is reverted by HCO reconciliation). Applying a JSON patch marks the cluster as unsupported and blocks upgrades while the annotation is present |
| **MultiIOThreadAutoPolicy** | A KubeVirt CR configuration that enables the new multi-threaded `auto` policy behavior for virtio-blk disks. It is independent of the `SCSIMultiIOThread` feature gate: the gate can be enabled without it, in which case virtio-blk disks keep the legacy single round-robin `auto` behavior. To get the multi-threaded `auto` behavior for virtio-blk, it must be enabled manually through the HCO JSON patch annotation while the feature gate is enabled. It is retained to preserve the legacy `auto` behavior for backwards compatibility once the feature gate is eventually removed |

### **Feature Overview**

This STP covers the **DP (KubeVirt v1.10 / OpenShift Virtualization 5.1)** phase of IOThread virtqueue mapping for virtio-scsi.

Virtual machines that use multiple virtio-scsi disks can experience reduced I/O throughput under heavy workloads because the SCSI controller processes all disk I/O on a single thread. This feature lets the SCSI controller distribute I/O across multiple threads, enabling parallel disk operations and reducing CPU contention on the host. It also introduces an optional change to the existing `auto` policy so that each disk, regardless of bus type, is allocated the full auto thread pool (sized at VM startup from the disks that do not request a `dedicatedIOThread`) instead of a single round-robin thread.

Users opt in by setting one of the existing I/O thread policies on the VM specification: shared (one thread for all virtio-blk disks and the SCSI controller's virtqueues), auto, or supplementalPool (suited for workloads that frequently hotplug disks). Because the feature is in Developer Preview, a cluster administrator must first enable the `SCSIMultiIOThread` feature gate through the `kubevirt.kubevirt.io/jsonpatch` annotation on the HyperConverged CR, which turns on the new behavior for the virtio-scsi controller. The multi-threaded `auto` behavior for virtio-blk disks is controlled separately by the `MultiIOThreadAutoPolicy` KubeVirt CR configuration, which must also be enabled manually through the same HCO JSON patch annotation while the feature gate is enabled; without it, virtio-blk disks keep the round-robin `auto` behavior. Applying a JSON patch marks the cluster as unsupported and blocks upgrades until the annotation is removed. When the gate is disabled, running VMs are unchanged until restart, after which they revert to the single-thread SCSI controller and the round-robin `auto` behavior.

The primary benefit is improved I/O throughput for storage-intensive workloads such as databases or analytics pipelines running on VMs with multiple virtio-scsi disks.

---

### **I. Motivation and Requirements Review (QE Review Guidelines)**

#### **1. Requirement & User Story Review Checklist**

- [x] **Review Requirements**
  - *List the key D/S requirements reviewed:*
    - The existing IOThreadsPolicy API (shared, auto, supplementalPool) must be used to allocate additional I/O threads to the virtio-scsi controller without changes to the API itself
    - The existing `auto` policy must support allocating the full auto thread pool to each disk instead of a single round-robin thread, aligning behavior across virtio-blk and virtio-scsi bus types
    - Feature must be gated behind the `SCSIMultiIOThread` feature gate. The feature is in Developer Preview, and the gate is disabled by default and not exposed as a supported configuration, so a cluster administrator must enable it manually through the `kubevirt.kubevirt.io/jsonpatch` annotation on the HyperConverged CR. Applying the JSON patch marks the cluster as unsupported and blocks upgrades while the annotation is present
    - When the `SCSIMultiIOThread` feature gate is enabled, the new multi-threaded `auto` policy must be applied to the virtio-scsi controller. For virtio-blk disks, the multi-threaded `auto` policy must be applied only when the `MultiIOThreadAutoPolicy` KubeVirt CR configuration is also enabled; it is not tied to the feature gate status and must be enabled manually through the HCO JSON patch annotation while the gate is enabled. With the gate enabled and `MultiIOThreadAutoPolicy` not set, virtio-blk disks keep the legacy single round-robin `auto` behavior. The setting is also retained to preserve the legacy behavior for virtio-blk once the feature gate is eventually removed
    - The number of I/O threads mapped to the virtio-scsi controller must not exceed its number of virtqueues (equal to vCPU count) under any policy. Under the `auto` policy, the auto thread pool (and therefore each virtio-blk disk's allocation) is also capped at the vCPU count; under the `supplementalPool` policy, the domain allocates the full requested pool and virtio-blk disks are mapped to the full pool

- [x] **Understand Value and Customer Use Cases**
  - *Describe the feature's value to customers:* Customers running database or storage-intensive workloads on VMs with multiple virtio-scsi disks can achieve higher I/O throughput by distributing I/O processing across multiple host threads, eliminating the single-thread bottleneck on the SCSI controller.
  - *List the customer use cases identified:*
    - As a VM owner, I want to dedicate multiple I/O threads for my virtio-scsi disks so that I can gain a performance increase during heavy I/O operations
    - As a VM owner, I want VMs using the auto policy to benefit from per-queue IOThread assignment regardless of bus type
    - As a cluster admin, I want to use the supplementalPool policy with hotplug-heavy workloads so that the SCSI controller has a sufficient thread pool for dynamically added disks

- [x] **Testability**
  - *Note any requirements that are unclear or untestable:* None

- [x] **Acceptance Criteria**
  - *List the acceptance criteria:*
    - When the `SCSIMultiIOThread` feature gate is enabled and IOThreadsPolicy is set, the virtio-scsi controller allocates I/O threads according to the selected policy
    - When the `SCSIMultiIOThread` feature gate and the `MultiIOThreadAutoPolicy` configuration are both enabled, the `auto` policy allocates the full thread pool to each virtio-blk disk instead of a single round-robin thread
    - When the `SCSIMultiIOThread` feature gate is enabled but `MultiIOThreadAutoPolicy` is not set, the `auto` policy allocates the full thread pool to the SCSI controller's virtqueues while virtio-blk disks retain the legacy single round-robin thread behavior
    - When the feature gate is disabled, the `auto` policy retains the legacy single round-robin thread behavior for virtio-blk disks, regardless of the `MultiIOThreadAutoPolicy` setting
    - When the feature gate is disabled, running VMs retain their current I/O thread allocation until the next restart; after restart, the virtio-scsi controller uses the existing single-thread behavior regardless of IOThreadsPolicy, and the `auto` policy reverts to assigning a single round-robin thread to virtio-blk disks
    - With the shared policy, the SCSI controller maps all its virtqueues to a single shared I/O thread
    - With the auto policy (and `MultiIOThreadAutoPolicy` enabled for virtio-blk), each virtio-blk disk and the SCSI controller's virtqueues are allocated the full pool of non-dedicated I/O threads, up to a maximum of one thread per virtqueue (one virtqueue per vCPU)
    - With the auto policy, the non-dedicated I/O thread pool itself is capped at a maximum of 8 threads regardless of the number of disks or vCPUs; workloads that require a larger pool must use the supplementalPool policy
    - With the auto policy, disks that request `dedicatedIOThread` do not contribute to the auto pool size; they receive their own exclusive I/O thread outside the auto pool
    - With the supplementalPool policy, the SCSI controller maps its virtqueues to I/O threads drawn from the supplemental pool, which is shared with the virtio-blk disks (the same supplemental pool is used for both device types; there is no separate pool reserved for the SCSI controller)
    - Hotplugging virtio-scsi disks into a running VM with IOThreadsPolicy set uses the thread pool established at VM startup; a continuous fio writer on existing disks must complete with no I/O errors
    - Live migration of a VM with IOThreadsPolicy set must preserve the policy behavior on the destination node; a continuous fio writer on all disks must complete with no I/O errors
    - VMs with mixed virtio-blk and virtio-scsi disks allocate I/O threads correctly to both device types
    - On environments with libvirt < 11.2.0 or QEMU < 10.0, creating a VM with IOThreadsPolicy and the feature gate enabled must be rejected with a validation error indicating the unsupported version
    - Setting dedicatedIOThread on a virtio-scsi disk must be rejected at the VM admitter level; dedicatedIOThread remains incompatible with SCSI disks because the SCSI controller cannot map an exclusive thread to an individual disk
  - *Note any gaps or missing criteria:* None

- [x] **Non-Functional Requirements (NFRs)**
  - *List applicable NFRs and their targets:*
    - Performance: VMs with multiple virtio-scsi disks using IOThreadsPolicy auto are expected to deliver higher aggregate IOPS than the single-thread baseline under heavy I/O. This NFR is validated by the perf team under [PERFSCALE-5979](https://redhat.atlassian.net/browse/PERFSCALE-5979) and is not executed within this QE STP
    - Monitoring: no new metrics or alerts are introduced for IOThread allocation; existing VM metrics remain sufficient for observability
    - Documentation: user-facing documentation must describe the feature gate and policy behavior for virtio-scsi
  - *Note any NFRs not covered and why:*
    - Security: no new RBAC or authentication changes; existing access controls apply
    - Scalability: no new cluster-level scale requirements; thread allocation is per-VM
    - UI: no UI changes introduced; the feature is configured entirely through the VM spec YAML and has no console integration

#### **2. Known Limitations**

- **SCSI controller maps I/O threads to virtqueues, not to individual disks**
  - Unlike virtio-blk, where each disk can get a dedicated thread, the SCSI controller distributes threads across virtqueues. Users cannot assign a specific thread to a specific disk.
  - *Sign-off:* Danny Sanatar / 2026-11-18

- **dedicatedIOThread is not supported for virtio-scsi disks**
  - Because the SCSI controller cannot map an exclusive thread to an individual disk, the dedicatedIOThread disk option is incompatible with SCSI disks and is rejected at the VM admitter level. Users needing dedicated per-disk threads must use virtio-blk.
  - *Sign-off:* Danny Sanatar / 2026-11-18

- **Hotplug with auto policy is limited by the thread pool size set at VM startup**
  - The SCSI controller's thread pool is initialized when the VM starts and cannot be modified at runtime. If many virtio-scsi disks are hotplugged later, the controller may have fewer threads than optimal. Users needing heavy hotplug should use the supplementalPool policy instead.
  - *Sign-off:* Danny Sanatar / 2026-11-18

#### **3. Technology and Design Review**

- [x] **Developer Handoff/QE Kickoff**
  - *Participants:* QE (Jose Manuel Castano), Dev (Danny Sanatar)
  - *Date:* 2026-11-03
  - *Key takeaways and concerns:*
    - Tracking: implementation/automation under CNV-59316; VEP/R&D story under CNV-86526
    - Maturity: DP in KubeVirt 1.10 (OCP 5.1)
    - The `SCSIMultiIOThread` feature gate is not exposed as a supported configuration while the feature is in Developer Preview; it is enabled through the `kubevirt.kubevirt.io/jsonpatch` annotation on the HyperConverged CR. A JSON patch applied directly to the KubeVirt CR is reverted by HCO reconciliation, and applying a JSON patch to HCO marks the cluster as unsupported and blocks upgrades while the annotation is present
    - `MultiIOThreadAutoPolicy` is a KubeVirt CR configuration (not a feature gate) that controls whether virtio-blk disks receive the multi-threaded `auto` policy. It is not tied to the `SCSIMultiIOThread` feature gate status: the gate can be enabled without it, and it must be enabled manually through the HCO JSON patch annotation while the gate is enabled to get the multi-threaded `auto` behavior for virtio-blk. It is also retained for backwards compatibility once the gate is eventually removed
    - With the gate enabled, the virtio-scsi controller always receives multi-threaded `auto`; virtio-blk receives it only when `MultiIOThreadAutoPolicy` is also enabled, otherwise it keeps the legacy single round-robin `auto` behavior
    - `dedicatedIOThread` + SCSI rejection at the VM admitter is pre-existing behavior, not introduced by this feature; it is kept in scope as a P0 negative guardrail test
    - Requires libvirt 11.2.0+ / QEMU 10.0+; unsupported versions must reject VM creation with a clear error — silent degradation to single-thread is not acceptable
    - Thread-to-virtqueue mapping is verified via domain XML inspection or guest I/O distribution, not a user-facing API
    - Under auto policy, hotplug is bounded by the startup thread-pool size; heavy-hotplug users should use `supplementalPool`
  - *Decisions:* tests enable the `SCSIMultiIOThread` feature gate and, where needed, the `MultiIOThreadAutoPolicy` configuration through the HCO JSON patch annotation; `MultiIOThreadAutoPolicy` is exercised as an independent setting (gate on with and without it); tests remove the annotation during teardown so the cluster returns to a supported, upgradable state; upgrade scenarios run the upgrade with the annotation absent and apply it only after the upgrade completes; version-unsupported rejection is an explicit negative test goal
  - *Sign-off:* Jose Manuel Castano / 2026-11-03

- [x] **Technology Challenges**
  - *List identified challenges:*
    - Requires libvirt 11.2.0+ and QEMU 10.0+ for virtio-scsi IOThread virtqueue mapping support
    - Verifying correct thread-to-virtqueue mapping requires inspecting domain XML or guest-visible I/O distribution
  - *Impact on testing approach:* Tests must validate on environments with the required libvirt/QEMU versions. On environments that do not meet the minimum versions (libvirt < 11.2.0 or QEMU < 10.0), the VM must be rejected at creation with a clear validation error indicating the unsupported version; silent degradation to single-thread behavior is not acceptable. The target OCP release ships libvirt 11.2.0+ and QEMU 10.0+; this rejection path applies only to clusters running older or mixed-version infrastructure

- [x] **API Extensions**
  - *List new or modified APIs:* The existing IOThreadsPolicy field in the VM spec is reused to control I/O thread allocation for the virtio-scsi controller's virtqueues. A new `MultiIOThreadAutoPolicy` configuration field in the KubeVirt CR controls the multi-threaded `auto` behavior for virtio-blk disks; it is independent of the feature gate status and only takes effect while the feature gate is enabled. The feature is gated behind the `SCSIMultiIOThread` feature gate. While the feature is in Developer Preview, neither the feature gate nor `MultiIOThreadAutoPolicy` is exposed as a supported configuration; both are enabled through the `kubevirt.kubevirt.io/jsonpatch` annotation on the HyperConverged CR, which marks the cluster as unsupported and blocks upgrades while the annotation is present.
  - *Testing impact:* Tests must verify that existing IOThreadsPolicy values (shared, auto, supplementalPool) produce correct virtqueue-level mapping for the virtio-scsi controller when the `SCSIMultiIOThread` feature gate is enabled, and that the modified `auto` policy allocates thread pools to virtio-blk disks only when `MultiIOThreadAutoPolicy` is also enabled. Tests enable the feature gate and `MultiIOThreadAutoPolicy` through the HCO JSON patch annotation, and cover the gate enabled both with and without `MultiIOThreadAutoPolicy`

- [x] **Test Environment Needs**
  - *See environment requirements in Section II.3 and testing tools in Section II.3.1*
    - Ability to apply the `kubevirt.kubevirt.io/jsonpatch` annotation on the HyperConverged CR to enable the `SCSIMultiIOThread` feature gate (disabled by default) and, independently, the `MultiIOThreadAutoPolicy` configuration

- [x] **Topology Considerations**
  - *Describe topology requirements:* Standard cluster topology; no multi-cluster or special network topology requirements
  - *Impact on test design:* Live migration tests require at least two schedulable worker nodes

### **II. Software Test Plan (STP)**

#### **1. Scope of Testing**

**Testing Goals**

*Functional*

- **[P0]** Verify that each IOThreadsPolicy (shared, auto, supplementalPool) produces predictable, policy-consistent I/O behavior for VMs with virtio-scsi disks when the feature gate is enabled
- **[P0]** Verify that setting dedicatedIOThread on a virtio-scsi disk is rejected at the VM admitter level with a validation error
- **[P0]** Verify that the `auto` policy allocates the full auto thread pool to the SCSI controller's virtqueues when the `SCSIMultiIOThread` feature gate is enabled
- **[P0]** Verify that the `auto` policy allocates the full auto thread pool to each virtio-blk disk when the `SCSIMultiIOThread` feature gate and the `MultiIOThreadAutoPolicy` configuration are both enabled
- **[P1]** Verify that with the `SCSIMultiIOThread` feature gate enabled and `MultiIOThreadAutoPolicy` not set, the `auto` policy allocates the full auto thread pool to the SCSI controller's virtqueues while virtio-blk disks retain the legacy single round-robin thread behavior
- **[P0]** Verify that the `auto` policy sizes the auto thread pool only from auto-eligible disks, excluding virtio-blk disks that request `dedicatedIOThread`
- **[P0]** Verify that VMs with mixed virtio-blk and virtio-scsi disks deliver correct I/O behavior for both device types under each policy
- **[P1]** Verify VM creation is rejected with a version-unsupported validation error when libvirt/QEMU are below the minimum (libvirt < 11.2.0 or QEMU < 10.0)
- **[P1]** Verify that with the `SCSIMultiIOThread` feature gate disabled, the `auto` policy retains legacy single round-robin thread behavior for virtio-blk disks, even when `MultiIOThreadAutoPolicy` is enabled
- **[P1]** Verify that hotplugging a virtio-scsi disk into a running VM with IOThreadsPolicy set uses the existing thread pool and that a continuous fio writer on existing disks completes with no I/O errors
- **[P1]** Verify that the number of I/O threads mapped to the virtio-scsi controller does not exceed its number of virtqueues (equal to vCPU count) under every policy, and that with the `supplementalPool` policy the domain still allocates the full requested pool and virtio-blk disks are mapped to the full pool
- **[P1]** Verify that the `auto` policy caps the non-dedicated I/O thread pool at a maximum of 8 threads, even on VMs with many disks and more than 8 vCPUs, and that the `supplementalPool` policy can exceed this maximum (the domain allocates the full requested pool; only the virtio-scsi controller's mapping is capped at the virtqueue/vCPU count)
- **[P1]** Verify that live migration of a VM with IOThreadsPolicy preserves the policy behavior on the destination node and that a continuous fio writer on all disks completes with no I/O errors
- **[P1]** Verify that IOThreadsPolicy (auto) produces the expected I/O thread allocation and delivers correct I/O for Windows VMs with virtio-scsi disks when the feature gate is enabled

*Upgrade*

- **[P1]** Verify that after a cluster upgrade (performed with the HCO JSON patch annotation absent, since it blocks upgrades), enabling the feature gate allows existing VMs with IOThreadsPolicy to use policy-based SCSI controller allocation on next restart, and disabling the feature gate does not disrupt running VMs and reverts behavior on restart

*Regression*

- **[P1]** Verify that disabling the feature gate on a running cluster does not disrupt existing VMs or their I/O workloads, and that restarted VMs revert to single-thread SCSI controller behavior and the `auto` policy reverts to single round-robin thread assignment

**Out of Scope (Testing Scope Exclusions)**

- **Adding new IOThreadsPolicy values**
  - *Rationale:* This feature reuses the existing IOThreadsPolicy API; no new policy values are introduced
  - *PM/Lead Agreement:* Danny Sanatar / 2026-11-18

**Test Limitations**

- **Performance benchmarking accuracy depends on consistent hardware and I/O load generation**
  - *Sign-off:* Danny Sanatar / 2026-11-18

#### **2. Test Strategy**

**Functional**

- [x] **Functional Testing** — Validates that the feature works according to specified requirements and user stories
  - *Details:* Verify each IOThreadsPolicy (shared, auto, supplementalPool) with virtio-scsi disks, feature gate behavior, `MultiIOThreadAutoPolicy` behavior for virtio-blk, mixed disk types, and thread count capping

- [x] **Automation Testing** — Confirms test automation plan is in place for CI and regression coverage (all tests are expected to be automated)
  - *Details:* All Tier 1 and Tier 2 tests will be automated and integrated into CI lanes

- [x] **Regression Testing** — Verifies that new changes do not break existing functionality
  - *Details:* Existing IOThread tests for virtio-blk must keep passing with the feature gate enabled and `MultiIOThreadAutoPolicy` not set (legacy round-robin `auto`), and must be updated to reflect the new auto policy behavior (thread pool instead of single round-robin thread) when `MultiIOThreadAutoPolicy` is enabled; sig-storage regression suite runs on the feature cluster

- [x] **Self-Validation Testing** — Should any of the new tests be included in the self-validation test package?
  - *Details:* Yes — include a basic test that verifies a VM with IOThreadsPolicy set and virtio-scsi disks starts successfully and delivers I/O when the feature gate is enabled

**Non-Functional**

- [ ] **Performance Testing** — Validates feature performance meets requirements (latency, throughput, resource usage)
  - *Details:* Not executed within this STP; performance benchmarking for this feature is owned and tracked by the perf team under [PERFSCALE-5979](https://redhat.atlassian.net/browse/PERFSCALE-5979)

- [ ] **Scale Testing** — Validates feature behavior under increased load and at production-like scale
  - *Details:* Not applicable; thread allocation is per-VM (bounded by the vCPU count and the 8-thread maximum under `auto`, and by the user-specified pool size under `supplementalPool`). No cluster-level scaling behavior is introduced.

- [ ] **Security Testing** — Verifies security requirements, RBAC, authentication, authorization, and vulnerability scanning
  - *Details:* Not applicable; no new RBAC roles, security boundaries, or authentication changes are introduced. Existing VM access controls apply.

- [ ] **Usability Testing** — Validates user experience and accessibility requirements
  - *Details:* Not applicable; the feature has no UI component and is configured entirely through the VM spec YAML. Users receive feedback through VM status conditions and events if misconfigured.

- [ ] **Monitoring** — Does the feature require metrics and/or alerts?
  - *Details:* No new metrics are introduced for IOThread allocation; existing VM metrics provide sufficient observability

**Integration & Compatibility**

- [x] **Compatibility Testing** — Ensures feature works across supported platforms, versions, and configurations
  - *Details:* Verify backward compatibility: VMs created without IOThreadsPolicy must behave identically to pre-feature behavior

- [x] **Upgrade Testing** — Validates upgrade paths from previous versions, data migration, and configuration preservation
  - *Details:* Because the HCO JSON patch annotation blocks upgrades, the upgrade is performed with the annotation absent (feature gate disabled) and the annotation is applied only after the upgrade completes. Verify that enabling the feature gate after upgrade allows existing VMs to use the IOThreadsPolicy-based SCSI controller allocation on next restart; verify that disabling the feature gate does not disrupt running VMs and that restarted VMs revert to single-thread behavior with the `auto` policy reverting to single round-robin thread assignment

- [x] **Dependencies** — Blocked by deliverables from other components/products
  - *Details:* Requires libvirt 11.2.0+ and QEMU 10.0+ in the OpenShift Virtualization stack; blocked until these versions are available in the target OCP release

- [x] **Cross Integrations** — Does the feature affect other features or require testing by other teams?
  - *Details:* Live migration must preserve IOThread policy behavior on the destination node with bounded I/O interruption (no I/O errors); snapshot and backup operations on VMs with IOThreadsPolicy set should preserve the policy field

**Infrastructure**

- [ ] **Cloud Testing** — Does the feature require multi-cloud platform testing?
  - *Details:* Not applicable; virtio-scsi with IOThreads requires bare-metal or nested virtualization with hardware passthrough, which is not available on standard cloud instances

#### **3. Test Environment**

- **Cluster Topology:** 3-master/3-worker bare-metal

- **OCP & OpenShift Virtualization Version(s):** OpenShift Virtualization 5.1

- **CPU Virtualization:** VT-x (Intel) or AMD-V enabled

- **Compute Resources:** Minimum per worker node: 8 vCPUs, 32GB RAM

- **Special Hardware:** N/A

- **Storage:** ocs-storagecluster-ceph-rbd-virtualization (RWX access mode required for live-migration scenarios)

- **Network:** OVN-Kubernetes, IPv4

- **Required Operators:** N/A

- **Platform:** Bare metal

- **Special Configurations:** `SCSIMultiIOThread` feature gate enabled through the `kubevirt.kubevirt.io/jsonpatch` annotation on the HyperConverged CR (not directly on the KubeVirt CR, where HCO reconciliation would revert it). The gate is not enabled by default, so every test run must enable it explicitly; scenarios that validate default behavior run with the gate left disabled. Scenarios that validate the multi-threaded `auto` behavior for virtio-blk disks additionally enable the `MultiIOThreadAutoPolicy` KubeVirt CR configuration through the same HCO JSON patch annotation; it is not enabled by the feature gate. While the annotation is present the cluster is unsupported and cannot be upgraded, so tests remove it during teardown.

#### **3.1. Testing Tools & Frameworks**

- **Test Framework:** Standard

- **CI/CD:** N/A

- **Other Tools:** fio (for I/O workload generation during hotplug and live-migration integrity tests)

#### **4. Entry Criteria**

The following conditions must be met before testing can begin:

- [ ] Requirements and design documents are **approved and merged**
- [x] `SCSIMultiIOThread` feature gate and the `MultiIOThreadAutoPolicy` KubeVirt CR configuration are implemented and available in the target build
- [x] Test environment has libvirt 11.2.0+ and QEMU 10.0+ available
- [ ] Test environment can be **set up and configured** (see Section II.3 - Test Environment)

#### **5. Risks**

**Timeline/Schedule**

- **Risk:** Feature depends on upstream KubeVirt v1.10 release timeline; delays in the upstream release may push downstream testing
  - **Mitigation:** Track upstream milestone progress; begin test development against development builds before formal release
  - *Estimated impact on schedule:* Up to one sprint delay if the upstream release slips
  - *Sign-off:* Danny Sanatar / 2026-11-18

**Test Coverage**

- **Risk:** Performance testing results may vary across hardware configurations, making it difficult to establish a universal baseline
  - **Mitigation:** Define performance baselines on reference hardware; document hardware specs alongside results for reproducibility
  - *Areas with reduced coverage:* Performance benchmarks may not generalize across all supported hardware
  - *Sign-off:* Danny Sanatar / 2026-11-18

**Test Environment**

- **Risk:** Required libvirt/QEMU versions may not be available in early test builds
  - **Mitigation:** Coordinate with platform team to confirm libvirt/QEMU version availability in target OCP builds; use development builds for early testing if needed
  - *Missing resources or infrastructure:* libvirt 11.2.0+ / QEMU 10.0+ in test environment
  - *Sign-off:* Danny Sanatar / 2026-11-18

- **Risk:** Enabling the `SCSIMultiIOThread` feature gate and `MultiIOThreadAutoPolicy` requires the `kubevirt.kubevirt.io/jsonpatch` annotation on the HyperConverged CR, which marks the cluster as unsupported and blocks upgrades while it is present. A leftover annotation can break later upgrade lanes on shared clusters
  - **Mitigation:** Tests remove the annotation during teardown and verify HCO reports the cluster as upgradable again; upgrade scenarios perform the upgrade with the annotation absent and apply it only afterwards
  - *Missing resources or infrastructure:* None
  - *Sign-off:* Pending

**Untestable Aspects**

- **Risk:** No untestable aspects identified
  - **Mitigation:** All functional requirements are testable in the target environment

**Resource Constraints**

- **Risk:** No resource constraints identified
  - **Mitigation:** Standard QE team capacity is sufficient for the test scope

**Dependencies**

- **Risk:** Feature depends on upstream KubeVirt changes and libvirt/QEMU versions shipping in the target OCP release
  - **Mitigation:** Monitor upstream PRs and coordinate with the platform team on dependency versions
  - *Dependent teams or components:* KubeVirt upstream, OpenShift platform (libvirt/QEMU packaging)
  - *Sign-off:* Danny Sanatar / 2026-11-18

---

### **III. Test Scenarios & Traceability**

- **[CNV-59316]** — As a VM owner, I want to dedicate multiple I/O threads for my virtio-scsi disks so that I can gain a performance increase during heavy I/O operations
  - *Test Scenario:* [Tier 1] Verify that on a default cluster (feature gate never enabled), the domain XML shows the SCSI controller mapped to a single iothread regardless of the IOThreadsPolicy value set on the VM spec
  - *Priority:* P0

- **[CNV-59316]** — As a VM owner, I want to dedicate multiple I/O threads for my virtio-scsi disks so that I can gain a performance increase during heavy I/O operations
  - *Test Scenario:* [Tier 1] Verify VM with virtio-scsi disks and feature gate explicitly disabled shows a single iothread mapped to the SCSI controller in the domain XML, regardless of IOThreadsPolicy
  - *Priority:* P0

- **[CNV-59316]** — As a VM owner, I want to dedicate multiple I/O threads for my virtio-scsi disks so that I can gain a performance increase during heavy I/O operations
  - *Test Scenario:* [Tier 1] Verify shared IOThreadsPolicy on a VM (4 vCPUs, 2 virtio-scsi disks, 1 virtio-blk disk) produces exactly 1 iothread in the domain XML, with all SCSI controller virtqueues and all virtio-blk disks mapped to that single iothread
  - *Priority:* P0

- **[CNV-59316]** — As a VM owner, I want to dedicate multiple I/O threads for my virtio-scsi disks so that I can gain a performance increase during heavy I/O operations
  - *Test Scenario:* [Tier 1] Verify auto IOThreadsPolicy on a VM (4 vCPUs, 2 virtio-scsi disks, 1 virtio-blk disk, plus 1 additional virtio-blk disk that requests `dedicatedIOThread`) with the `SCSIMultiIOThread` feature gate and `MultiIOThreadAutoPolicy` enabled shows in the domain XML that the non-dedicated virtio-blk disk and the SCSI controller's virtqueues are mapped across the auto pool, whose size is derived only from the 3 auto-eligible disks (capped at 8, fixed at startup) and matches the pool size of the same VM without the dedicated disk, while the dedicated virtio-blk disk is mapped to its own exclusive iothread outside the auto pool
  - *Priority:* P0

- **[CNV-59316]** — As a VM owner, I want to dedicate multiple I/O threads for my virtio-scsi disks so that I can gain a performance increase during heavy I/O operations
  - *Test Scenario:* [Tier 1] Verify supplementalPool IOThreadsPolicy on a VM (4 vCPUs, 2 virtio-scsi disks, 1 virtio-blk disk) shows in the domain XML that the SCSI controller virtqueues and the virtio-blk disks are mapped to iothreads drawn from the same shared supplemental pool (no separate pool is reserved for the SCSI controller)
  - *Priority:* P0

- **[CNV-59316]** — As a VM owner, I want VMs using the auto policy to benefit from per-queue IOThread assignment regardless of bus type
  - *Test Scenario:* [Tier 1] Verify auto IOThreadsPolicy on a VM (4 vCPUs, 2 virtio-blk disks, no virtio-scsi) with the `SCSIMultiIOThread` feature gate and `MultiIOThreadAutoPolicy` enabled shows in the domain XML that the virtio-blk disks are mapped across the auto pool (sized from the number of auto-eligible disks, capped at 8, fixed at startup), not a single round-robin thread
  - *Priority:* P0

- **[CNV-59316]** — As a VM owner, I want VMs using the auto policy to benefit from per-queue IOThread assignment regardless of bus type
  - *Test Scenario:* [Tier 1] Verify auto IOThreadsPolicy on a VM (4 vCPUs, 2 virtio-scsi disks, 2 virtio-blk disks) with the `SCSIMultiIOThread` feature gate enabled and `MultiIOThreadAutoPolicy` not set shows in the domain XML that the SCSI controller's virtqueues are mapped across the auto pool, while each virtio-blk disk is assigned a single round-robin iothread (legacy behavior)
  - *Priority:* P1

- **[CNV-59316]** — As a VM owner, I want the `auto` policy to fall back to legacy behavior when the feature is disabled
  - *Test Scenario:* [Tier 1] Verify auto IOThreadsPolicy on a VM (4 vCPUs, 2 virtio-blk disks, no virtio-scsi) with the `SCSIMultiIOThread` feature gate disabled and `MultiIOThreadAutoPolicy` enabled shows in the domain XML that each virtio-blk disk is assigned a single round-robin iothread (legacy behavior; `MultiIOThreadAutoPolicy` has no effect without the gate)
  - *Priority:* P1

- **[CNV-59316]** — As a VM owner, I want to dedicate multiple I/O threads for my virtio-scsi disks so that I can gain a performance increase during heavy I/O operations
  - *Test Scenario:* [Tier 2] Verify auto IOThreadsPolicy on a VM (2 vCPUs, 2 virtio-scsi disks, 2 virtio-blk disks) with the `SCSIMultiIOThread` feature gate and `MultiIOThreadAutoPolicy` enabled shows in the domain XML that the auto pool is capped at 2 iothreads (the vCPU count, below the 4 auto-eligible disks), with both virtio-blk disks and the SCSI controller's virtqueues mapped to those 2 iothreads
  - *Priority:* P0

- **[CNV-59316]** — As a cluster admin, I want to use the supplementalPool policy with hotplug-heavy workloads so that the SCSI controller has a sufficient thread pool for dynamically added disks
  - *Test Scenario:* [Tier 2] Verify hotplugging a virtio-scsi disk into a running VM with IOThreadsPolicy uses the existing thread pool and a continuous fio writer on existing disks completes with no I/O errors
  - *Priority:* P1

- **[CNV-59316]** — As a VM owner, I want to dedicate multiple I/O threads for my virtio-scsi disks so that I can gain a performance increase during heavy I/O operations
  - *Test Scenario:* [Tier 1] Verify on a VM with 2 vCPUs, 1 virtio-blk disk and 1 virtio-scsi disk, using the supplementalPool policy with a pool size of 8 and the `SCSIMultiIOThread` feature gate enabled, that the domain XML shows 8 domain iothreads, the virtio-blk disk mapped to all 8 pool iothreads, and the virtio-scsi controller mapped to only 2 iothreads (its virtqueue/vCPU count), not 8
  - *Priority:* P1

- **[CNV-59316]** — As a VM owner, I want to dedicate multiple I/O threads for my virtio-scsi disks so that I can gain a performance increase during heavy I/O operations
  - *Test Scenario:* [Tier 1] Verify that creating a VM that sets dedicatedIOThread on a virtio-scsi disk is rejected at the VM admitter level with a validation error (dedicatedIOThread is not compatible with SCSI disks, since the SCSI controller cannot map an exclusive thread to an individual disk)
  - *Priority:* P0

- **[CNV-59316]** — As a VM owner, I want VMs using the auto policy to benefit from per-queue IOThread assignment regardless of bus type
  - *Test Scenario:* [Tier 1] Verify on a VM with more than 8 vCPUs and more than 8 auto-eligible disks, using the auto policy with the `SCSIMultiIOThread` feature gate and `MultiIOThreadAutoPolicy` enabled, that the domain XML shows the non-dedicated auto thread pool capped at 8 iothreads (not scaled to the disk or vCPU count), with each virtio-blk disk and the SCSI controller's virtqueues mapped into that 8-thread pool
  - *Priority:* P1

- **[CNV-59316]** — As a cluster admin, I want to use the supplementalPool policy with hotplug-heavy workloads so that the SCSI controller has a sufficient thread pool for dynamically added disks
  - *Test Scenario:* [Tier 2] Verify on a VM with more than 8 vCPUs, at least 1 virtio-blk disk and 1 virtio-scsi disk, using the supplementalPool policy with an explicit pool size greater than 8 and the `SCSIMultiIOThread` feature gate enabled, that the domain XML shows the full requested pool of domain iothreads (more than 8, unlike the auto policy's 8-thread maximum), each virtio-blk disk mapped to the full pool, and the virtio-scsi controller mapped to the smaller of the pool size and its virtqueue/vCPU count
  - *Priority:* P1

- **[CNV-59316]** — As a VM owner, I want to dedicate multiple I/O threads for my virtio-scsi disks so that I can gain a performance increase during heavy I/O operations
  - *Test Scenario:* [Tier 2] Verify live migration preserves I/O thread allocation on the SCSI controller and a continuous fio writer on all disks completes with no I/O errors
  - *Priority:* P1

- **[CNV-59316]** — As a VM owner, I want to dedicate multiple I/O threads for my virtio-scsi disks so that I can gain a performance increase during heavy I/O operations
  - *Test Scenario:* [Tier 2] Verify disabling the feature gate does not disrupt I/O on running VMs that have IOThreadsPolicy set
  - *Priority:* P1

- **[CNV-59316]** — As a VM owner, I want to dedicate multiple I/O threads for my virtio-scsi disks so that I can gain a performance increase during heavy I/O operations
  - *Test Scenario:* [Tier 2] Verify that a VM restarted after the feature gate is disabled reverts to single-thread SCSI controller behavior and the `auto` policy reverts to single round-robin thread assignment
  - *Priority:* P1

- **[CNV-59316]** — As a VM owner, I want to dedicate multiple I/O threads for my virtio-scsi disks so that I can gain a performance increase during heavy I/O operations
  - *Test Scenario:* [Tier 2] Verify that creating a VM with IOThreadsPolicy and the feature gate enabled is rejected with a validation error on environments with libvirt < 11.2.0 or QEMU < 10.0
  - *Priority:* P1

- **[CNV-59316]** — As a VM owner, I want to dedicate multiple I/O threads for my virtio-scsi disks so that I can gain a performance increase during heavy I/O operations
  - *Test Scenario:* [Tier 2] Verify that enabling the feature gate (via the HCO JSON patch annotation) after an upgrade performed with the annotation absent allows an existing VM with IOThreadsPolicy to use the policy-based SCSI controller allocation on next restart
  - *Priority:* P1

- **[CNV-59316]** — As a VM owner, I want to dedicate multiple I/O threads for my virtio-scsi disks so that I can gain a performance increase during heavy I/O operations
  - *Test Scenario:* [Tier 2] Verify that disabling the feature gate after an upgrade does not disrupt running VMs and that restarted VMs revert to single-thread SCSI controller behavior and the `auto` policy reverts to single round-robin thread assignment
  - *Priority:* P1

- **[CNV-59316]** — As a VM owner, I want to dedicate multiple I/O threads for my virtio-scsi disks so that I can gain a performance increase during heavy I/O operations
  - *Test Scenario:* [Tier 2] Verify that snapshot and restore of a VM with IOThreadsPolicy set completes successfully and the restored VM spec preserves the IOThreadsPolicy field
  - *Priority:* P1

- **[CNV-59316]** — As a VM owner, I want to dedicate multiple I/O threads for my virtio-scsi disks so that I can gain a performance increase during heavy I/O operations
  - *Test Scenario:* [Tier 2] Verify that backup and restore of a VM with IOThreadsPolicy set completes successfully and the restored VM spec preserves the IOThreadsPolicy field
  - *Priority:* P1

- **[CNV-59316]** — As a VM owner, I want to dedicate multiple I/O threads for my virtio-scsi disks so that I can gain a performance increase during heavy I/O operations
  - *Test Scenario:* [Tier 3] Verify a Windows VM (4 vCPUs, 2 virtio-scsi disks) with IOThreadsPolicy auto and the `SCSIMultiIOThread` feature gate enabled starts successfully, shows the expected iothread-to-virtqueue assignment in the domain XML, and delivers I/O on all disks
  - *Priority:* P1

- **[CNV-59316]** — As a VM owner, I want to dedicate multiple I/O threads for my virtio-scsi disks so that I can gain a performance increase during heavy I/O operations
  - *Test Scenario:* [Tier 3] Verify a Windows VM (4 vCPUs, 2 virtio-scsi disks, 1 virtio-blk disk) with IOThreadsPolicy auto and the `SCSIMultiIOThread` feature gate and `MultiIOThreadAutoPolicy` enabled shows correct iothread-to-device assignment for both device types in the domain XML and delivers I/O on all disks
  - *Priority:* P1

---

### **IV. Sign-off and Approval**

This Software Test Plan requires approval from the following stakeholders:

* **Reviewers:**
  - QE Architect (OCP-V): Ruth Netser (@rnetser)
  - QE Members (OCP-V): Jenia Peimer (@jpeimer), Kate Shvaika (@kshvaika), Jose Manuel Castano (@joscasta)
* **Approvers:**
  - QE Lead: Ruth Netser (@rnetser)
  - Dev Lead: Danny Sanatar (@dsanatar)
  - PM: Peter Lauterbach (@pelauter)
