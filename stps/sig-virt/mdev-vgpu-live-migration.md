# Openshift-virtualization-tests Test plan

## **mDev-based vGPU Live Migration - Quality Engineering Plan**

### **Metadata & Tracking**

- **Enhancement(s):** [KubeVirt VEP 109 — Implement vGPU Enabled Live Migration](https://github.com/kubevirt/enhancements/issues/109)
- **Feature Tracking:** [VIRTSTRAT-589](https://redhat.atlassian.net/browse/VIRTSTRAT-589)
- **Epic Tracking:** [CNV-88979](https://redhat.atlassian.net/browse/CNV-88979)
- **Feature Maturity:**
  - DP: v5.0.0
  - TP: v5.2.0
  - GA: v5.3.0
- **QE Owner(s):** Akriti Gupta (@akri3i)
- **Owning SIG:** sig-virt
- **Participating SIGs:** sig-virt

**Document Conventions:**

- **mdev** — Mediated device: the vGPU device type covered by this STP
- **AWD (Allow Workload Disruption)** — Existing migration policy that permits the platform to use PostCopy
  or Paused mode when standard live migration cannot converge on its own
- **vGPU** — Virtual GPU: GPU virtualization that allows a VM to consume a virtualized slice of a physical GPU

### **Feature Overview**

This feature enables live migration of VMs with one or more NVIDIA mdev-based vGPU devices attached,
allowing GPU-accelerated workloads to move between compatible nodes without shutting down the VM. It
matters to cluster operators who need to perform GPU node maintenance and hardware lifecycle operations
without disrupting GPU-accelerated workloads and to customers migrating virtual desktop and AI/ML
workloads.

This STP covers the **Tech Preview** in OpenShift Virtualization 5.2
([CNV-88979](https://redhat.atlassian.net/browse/CNV-88979)). General availability is targeted for 5.3.

---

### **I. Motivation and Requirements Review (QE Review Guidelines)**

This section documents the mandatory QE review process. The goal is to understand the feature's value,
technology, and testability before formal test planning.

#### **1. Requirement & User Story Review Checklist**

- [x] **Review Requirements**
  - *List the key D/S requirements reviewed:*
    - A VM with one or more mdev-based NVIDIA vGPU devices can be live migrated between two nodes with
      compatible GPU hardware (same GPU type, same vGPU profile/mdev type on source and target), subject
      to NVIDIA vGPU migration prerequisites: compatible Virtual GPU Manager versions, the same
      [error-correcting memory configuration](https://docs.nvidia.com/vgpu/latest/known-issues/bug-200520027-vmotion-migration-stops-part-way.html)
      on the source and target GPUs, a supported guest OS/driver for the host Virtual GPU
      Manager, and no CUDA unified memory or active GPU debugger/profiler in the guest
      ([NVIDIA docs](https://docs.nvidia.com/vgpu/latest/grid-vgpu-release-notes-red-hat-el-kvm/validated-platforms.html#red-hat-el-vgpu-migration-support)).
    - Migration completes without guest kernel crash, and the vGPU device reinitializes correctly on the
      target node after migration.
    - Migration failure scenarios (e.g., no compatible/available vGPU capacity on any target) are handled
      gracefully.
    - Because vGPU workloads maintain a persistent dirty-memory rate even when idle, vGPU migrations
      require the Allow Workload Disruption (AWD) migration policy to converge; PostCopy mode is silently
      suppressed for VFIO devices (including vGPU), so AWD convergence for vGPU migrations happens via
      Paused mode only (see [workload-disruption-migration.md](./workload-disruption-migration.md)).

- [x] **Understand Value and Customer Use Cases**
  - *Describe the feature's value to customers:* Cluster operators can maintain and replace GPU nodes
    without shutting down GPU workloads. AI/ML platform teams can hold their service level through those
    changes, and enterprises get live migration for GPU VMs on the same terms they already have for
    other VMs.

  - *List the customer use cases identified:*
    - As a cluster operator, I want to drain and perform maintenance on a GPU node without shutting down
      VMs that have a vGPU attached.
    - As an AI/ML platform team, I want to move a GPU-accelerated VM to another node while the workload
      keeps running, to maintain SLA compliance during infrastructure lifecycle events.

- [x] **Testability**
  - *Note any requirements that are unclear or untestable:* None — all acceptance criteria are observable
    via VM/guest state and migration status.

- [x] **Acceptance Criteria**
  - *List the acceptance criteria:*
    - A VM with one mdev-based vGPU live migrates between two compatible nodes, reaches Running state
      on the target, and the guest remains healthy throughout (no kernel crash during or after migration).
    - A VM with more than one mdev-based vGPU live migrates between two compatible nodes, reaches Running
      state on the target, and every vGPU is visible inside the guest after migration.
    - More than one vGPU VM live migrates at the same time between compatible nodes. Each VM reaches
      Running state on its target, and each vGPU is visible inside the guest after migration.
    - The vGPU device reinitializes correctly inside the guest post-migration.
    - A guest process/workload running before migration continues running (same PID, no restart) after
      migration completes.
    - When migration cannot succeed at all (e.g., no compatible/available vGPU capacity on any target
      node), the migration fails gracefully and the source VM remains Running and unaffected.
  - *Note any gaps or missing criteria:* None

- [x] **Non-Functional Requirements (NFRs)**
  - *List applicable NFRs and their targets:*
    - **Reliability:** vGPU device must be visible inside the guest after migration.
    - **Performance:** N/A — CNV QE performs functional testing only; performance benchmarking is out of
      scope for this STP (tracked separately in [CNV-81224](https://redhat.atlassian.net/browse/CNV-81224)).
    - **Documentation:** tracked for TP [CNV-71638](https://redhat.atlassian.net/browse/CNV-71638).
    - **Observability:** Migration failure must be observable via VM/migration status or events (validated
      by the negative Testing Goal and Section III scenario).
  - *Note any NFRs not covered and why:*
    - **Connectivity:** The VM keeps its existing primary network. vGPU migrations converge through AWD
      Paused mode, so the guest is unreachable for the pause and reachable again once the VM is Running
      on the target. That pause behavior is existing AWD migration behavior
      (see [workload-disruption-migration.md](./workload-disruption-migration.md)). The length of the gap
      is downtime benchmarking, tracked in
      [CNV-81224](https://redhat.atlassian.net/browse/CNV-81224) and out of scope here. No separate
      connectivity validation applies.
    - **Monitoring:** N/A — no new metrics or alerts introduced by this feature this cycle.
    - **Scalability:** No new scale requirements introduced by this feature.
    - **Security:** N/A — no new security surface; migration uses the existing RBAC/migration policy
      permission model.
    - **UI:** No UI component is introduced. Usability coverage for this cycle is limited to migration
      status/event feedback (see Section II.2 Usability Testing).
      *PM/UX Agreement:* Martin Tessun (@mtessun), 23 Nov 2026 — no dedicated UI testing is required. There is no new UI. Usability this cycle is migration status and event feedback.

#### **2. Known Limitations**

The limitations are documented to ensure alignment between development, QA, and product teams.
The following are confirmed product constraints accepted before testing begins.

- **PCI GPU passthrough cannot be live migrated, and SR-IOV vGPUs are not covered by this feature.**
  - *Sign-off:* Sudhakar Molli (@smolli-byte)

- **Migration is only supported between same-GPU-type nodes with the same vGPU profile/mdev type,
  compatible Virtual GPU Manager versions, and the same error-correcting memory configuration;
  cross-vendor and cross-architecture vGPU migration are not supported.** A different error-correcting
  memory configuration on the source and target stops migration before completion (NVIDIA known issue).
  Migration fails when the Virtual GPU Manager versions are incompatible or when the vGPU profile/mdev
  type does not match between source and target nodes. KubeVirt and OpenShift Virtualization do not
  verify that stack or schedule onto a compatible node, so the test environment must already meet it
  (see Entry Criteria).
  - *Sign-off:* Sudhakar Molli (@smolli-byte)

- **Guest OS and guest-side constraints.** The guest must run a supported version of
  [Windows](https://docs.nvidia.com/vgpu/latest/grid-vgpu-release-notes-red-hat-el-kvm/validated-platforms.html#red-hat-el-windows-support)
  or [Linux](https://docs.nvidia.com/vgpu/latest/grid-vgpu-release-notes-red-hat-el-kvm/validated-platforms.html#red-hat-el-linux-support)
  with NVIDIA guest drivers compatible with the host Virtual GPU Manager. Migration is disabled when
  CUDA unified memory is enabled in the guest, and cannot proceed while a GPU debugger or profiler is
  actively performing an operation that would not survive migration (NVIDIA vendor requirement).
  - *Sign-off:* Sudhakar Molli (@smolli-byte)

- **Post-copy migration is not available for vGPU-attached VMs (VFIO limitation).** Migrations that
  cannot converge via standard pre-copy require the Allow Workload Disruption (AWD) policy and converge
  only via Paused mode.
  - *Sign-off:* Sudhakar Molli (@smolli-byte)

- **vGPU live migration is gated behind HyperConverged feature gate
  `mDevVGPULiveMigration` and is not enabled by default.** It must be explicitly enabled before any vGPU VM can migrate.
  - *Sign-off:* Sudhakar Molli (@smolli-byte)

- **mdev-based vGPU support depends on the worker node's RHCOS version. On RHCOS10.x, mdev vGPU is
  available only for pre-Ampere NVIDIA GPU hardware; Ampere-generation and newer GPUs on RHCOS10.x
  require SR-IOV-based vGPU instead, which has separate live migration enablement tracked under
  [CNV-75316](https://redhat.atlassian.net/browse/CNV-75316) and is not covered by this STP. On RHCOS9.x,
  mdev vGPU remains available for Ampere-generation GPU hardware; this STP tests mdev vGPU live
  migration using an NVIDIA A2 (Ampere) GPU on RHCOS9.x, since that GPU has no mdev support on RHCOS10.x.**
  This cycle tests only an NVIDIA A2 on RHCOS9.x. On RHCOS10.x, mdev works only on older GPUs such as
  a Tesla T4, and testing that is later work. Once a cluster moves to RHCOS10.x, these A2 tests no
  longer apply. Live migration for an A2 on RHCOS10.x is tracked in
  [CNV-75316](https://redhat.atlassian.net/browse/CNV-75316).
  - *Sign-off:* Sudhakar Molli (@smolli-byte)


#### **3. Technology and Design Review**

- [ ] **Developer Handoff/QE Kickoff**
  - *Key takeaways and concerns:*
    - PostCopy is not available for VFIO/vGPU devices — AWD-driven vGPU migrations always target Paused
      mode, never PostCopy.

- [x] **Technology Challenges**
  - *List identified challenges:*
    - Requires NVIDIA mdev-capable GPU hardware — either a pre-Ampere GPU (e.g., Tesla T4) on RHCOS10.x,
      or an Ampere GPU (e.g., NVIDIA A2) on RHCOS9.x, since Ampere GPUs have no mdev support on
      RHCOS10.x — on at least two worker nodes with the NVIDIA GPU Operator configured for mdev vGPU.
    - The AWD migration policy must be configured to reliably trigger Paused mode for most vGPU migration
      scenarios.
  - *Impact on testing approach:* Tests can only execute on nodes with mdev-capable NVIDIA GPU hardware;
    standard CI nodes cannot run these tests. Test design must explicitly configure AWD migration policy
    rather than relying on default pre-copy behavior.

- [x] **API Extensions**
  - *List new or modified APIs:* The HyperConverged feature gate `mDevVGPULiveMigration` is not enabled
    by default and must be explicitly enabled before any vGPU VM is permitted to migrate. VMs continue
    to request a vGPU device the same way as existing mdev vGPU workflows, no change to VM-facing
    device request APIs. Live migration behavior for vGPU-attached VMs changes from "migration blocked"
    to "migration supported under AWD" once `mDevVGPULiveMigration` is enabled.
  - *Testing impact:* Existing vGPU VM creation tests are unaffected. New coverage is required for:
    (1) feature-gate-disabled behavior (migration remains blocked), (2) feature-gate-enabled migration
    behavior, and (3) migration-specific scenarios (see Testing Goals and Section III).

- [x] **Test Environment Needs**
  - *See environment requirements in Section II.3 and testing tools in Section II.3.1*

- [x] **Topology Considerations**
  - *Describe topology requirements:* At least two worker nodes with matching mdev-capable GPU hardware,
    so a VM can migrate from a source node to a target node that already has a compatible host stack
    (see Section II.3 for the exact GPU model, RHCOS version, and operator configuration used). The
    product does not verify that stack or choose the target from it (see Known Limitations).
  - *Impact on test design:* Tests must use node selectors/affinity to place the VM on a source GPU node
    and on a destination GPU node whose host stack is already compatible.

### **II. Software Test Plan (STP)**

This STP serves as the **overall roadmap for testing**, detailing the scope, approach, resources, and schedule.

#### **1. Scope of Testing**

This STP covers Tech Preview functional validation of mdev-based vGPU live migration for VMs with one or
more vGPUs, including more than one vGPU VM migrating at the same time: successful migration,
guest-visible GPU functionality and process preservation post-migration, AWD-driven convergence, and
graceful failure handling. CNV QE performs functional testing only; performance benchmarking is owned
separately and tracked in [CNV-81224](https://redhat.atlassian.net/browse/CNV-81224) (see Out of Scope).

**Testing Goals**

- **[P0]** Verify vGPU VM migration remains blocked while the vGPU live migration feature gate is disabled,
  and becomes permitted once the feature gate is enabled at the cluster level.
- **[P0]** With the vGPU live migration feature gate enabled and the AWD migration policy configured,
  verify a VM with a single mdev-based NVIDIA A2 vGPU and a supported Linux guest running NVIDIA
  guest drivers live migrates between two GPU nodes with the same GPU model, the same ECC setting,
  and the same vGPU Manager version, with vGPU capacity available on the
  target; the VM reaches Running state on the target, and the vGPU
  device is visible in the guest post-migration.
- **[P0]** With the vGPU live migration feature gate enabled and the AWD migration policy configured,
  verify a VM with a single mdev-based NVIDIA A2 vGPU and a supported Windows guest (Windows Server
  2019/2022 or Windows 10/11) running NVIDIA GRID guest drivers live migrates between two GPU nodes
  with the same GPU model, the same ECC setting, and the same vGPU Manager version, with vGPU capacity
  available on the target; the VM reaches Running state on the target, and the vGPU device is visible
  in the guest post-migration.
- **[P0]** With the vGPU live migration feature gate enabled and the AWD migration policy configured,
  verify a VM with more than one mdev-based NVIDIA A2 vGPU and a supported Linux guest running NVIDIA
  guest drivers live migrates between two GPU nodes with the same GPU model, the same ECC setting, and
  the same vGPU Manager version, when the target has a free vGPU for every device on the VM. The VM
  reaches Running state on the target, and every vGPU is visible in the guest post-migration.
- **[P0]** Under the same feature-gate/AWD/mdev-GPU-model/guest-driver preconditions as above, verify a
  guest process/workload running before migration continues running (same PID, no restart) after the
  vGPU VM migration completes.
- **[P0] [Negative]** With the vGPU live migration feature gate enabled and the AWD migration policy
  configured, verify a vGPU VM migration fails gracefully when no target node has a free vGPU for every
  device on the VM: the source VM remains Running, the vGPU devices are still visible inside the guest,
  and the failure is observable via VM/migration status.
- **[P0]** With the vGPU live migration feature gate enabled, the AWD migration policy configured, and
  `evictionStrategy: LiveMigrate` (or `LiveMigrateIfPossible`) set on a VM with a single mdev-based
  NVIDIA A2 vGPU, verify that draining the source GPU node live migrates the VM to a compatible target
  node via the evacuation controller, the VM reaches Running state on the target, and the drain
  completes successfully without stalling.
- **[P1]** With the vGPU live migration feature gate enabled and the AWD migration policy configured,
  verify more than one VM, each with a single mdev-based NVIDIA A2 vGPU and a supported Linux guest
  running NVIDIA guest drivers, live migrate at the same time between two GPU nodes with the same GPU
  model, the same ECC setting, and the same vGPU Manager version, when the target has a free vGPU for
  every VM. Each VM reaches Running state on the target, and each vGPU is visible in the guest
  post-migration.
- **[P1] [Regression]** With the vGPU live migration feature gate enabled cluster-wide, verify a VM with
  no GPU/vGPU device attached still live migrates normally between two nodes, confirming the
  cluster-wide virt-launcher pod change introduced by enabling the feature gate does not affect ordinary
  VM migration.

**Out of Scope (Testing Scope Exclusions)**

The following items are explicitly Out of Scope for this test cycle and represent intentional exclusions.
No verification activities will be performed for these items, and any related issues found will not be
classified as defects for this release.

- **Cross-architecture and cross-vendor vGPU migration**
  - *Rationale:* Excluded from feature scope; only same-GPU-type, same-architecture node-to-node migration
    is supported upstream.
  - *PM/Lead Agreement:* Martin Tessun (@mtessun), 23 Nov 2026

- **SR-IOV-based vGPU live migration**
  - *Rationale:* Tracked as a separate feature/epic ([CNV-75316](https://redhat.atlassian.net/browse/CNV-75316))
    targeting Ampere-generation and newer GPU hardware on RHCOS10.x, with a different underlying migration
    mechanism.
  - *PM/Lead Agreement:* Martin Tessun (@mtessun), 23 Nov 2026

- **Performance/downtime benchmarking and hypervisor tuning (multifd, compression, RDMA)**
  - *Rationale:* CNV QE performs functional testing only. Performance optimization work is owned by a
    separate team and tracked in [CNV-81224](https://redhat.atlassian.net/browse/CNV-81224).
  - *PM/Lead Agreement:* Martin Tessun (@mtessun), 23 Nov 2026

**Test Limitations**

- **Automated coverage for this STP is still being added. P0 scenarios are validated this cycle;
  automation in openshift-virtualization-tests expands as those tests land.**
  - *Sign-off:* Sudhakar Molli (@smolli-byte)

- **This cycle tests only an NVIDIA A2 on RHCOS9.x. Testing mdev on RHCOS10.x needs an older GPU
  such as a Tesla T4 and is later work. Other NVIDIA GPUs are not tested this cycle.**
  - *Sign-off:* Sudhakar Molli (@smolli-byte)

#### **2. Test Strategy**

**Functional**

- [x] **Functional Testing** — Validates that the feature works according to specified requirements and user stories
  - *Details:* Covers feature-gate enforcement, successful migration of VMs with one or more vGPUs,
    more than one vGPU VM migrating at the same time, guest-visible GPU functionality, process
    preservation post-migration, and graceful handling of migration failure (see Testing Goals).

- [ ] **Automation Testing** — Confirms test automation plan is in place for CI and regression coverage
  - *Details:* Getting started this cycle per Tech Preview entry criteria
    ([CNV-88979](https://redhat.atlassian.net/browse/CNV-88979)). Automation coverage in the
    openshift-virtualization-tests framework expands as the tests land.

- [x] **Regression Testing** — Verifies that new changes do not break existing functionality
  - *Details:* Enabling the feature gate affects every VM's virt-launcher pod cluster-wide, not only
    GPU/vGPU VMs; a smoke test migrating an ordinary non-GPU VM with the gate enabled confirms this has
    no effect on standard VM migration (see Testing Goals). Existing non-migration mdev vGPU VM
    creation/consumption tests are unaffected by this feature and are not re-run here.

- [ ] **Self-Validation Testing**
  - *Details:* N/A — requires specialized mdev-capable GPU hardware not available in self-validation
    environments.

**Non-Functional**

- [ ] **Performance Testing**
  - *Details:* N/A — CNV QE performs functional testing only. Performance benchmarking (migration
    time/downtime, hypervisor tuning) is owned by a separate team and tracked in
    [CNV-81224](https://redhat.atlassian.net/browse/CNV-81224) (see Out of Scope).

- [ ] **Scale Testing**
  - *Details:* N/A — no new scale requirements introduced by this feature.

- [ ] **Security Testing**
  - *Details:* N/A — no new security surface; migration uses the existing RBAC/migration policy
    permission model.

- [x] **Usability Testing** — Validate that VM/migration status and events provide clear feedback when a
  vGPU VM migration succeeds or fails.
  - *Details:* No UI component is introduced; usability coverage is limited to status/event clarity for
    the negative/failure-path Testing Goals.

- [ ] **Monitoring**
  - *Details:* N/A — no new metrics or alerts introduced by this feature this cycle.

**Integration & Compatibility**

- [x] **Compatibility Testing** — Ensures feature works across supported platforms, versions, and configurations
  - *Details:* Tests run on the target OCP/OpenShift Virtualization Tech Preview version with RHCOS9.x
    worker nodes and the NVIDIA GPU Operator configured for mdev vGPU. Limited to the single available
    GPU model (Ampere NVIDIA A2; see Test Limitations).

- [ ] **Upgrade Testing**
  - *Details:* N/A this cycle — the feature is new; there is no prior version to upgrade from within
    this migration capability. Upgrade path will be evaluated at GA.

- [x] **Dependencies** — Blocked by deliverables from other components/products.
  - *Details:* Depends on the NVIDIA GPU Operator/vGPU Manager driver stack and on KubeVirt mdev vGPU live
    migration, including VMs with multiple vGPUs
    ([kubevirt/kubevirt#16675](https://github.com/kubevirt/kubevirt/pull/16675),
    [kubevirt/kubevirt#19256](https://github.com/kubevirt/kubevirt/pull/19256)).

- [x] **Cross Integrations** — Does the feature affect other features or require testing by other teams?
  - *Details:* Interacts with Allow Workload Disruption
    (see [workload-disruption-migration.md](./workload-disruption-migration.md)); most vGPU migrations
    require it to converge.

**Infrastructure**

- [ ] **Cloud Testing**
  - *Details:* N/A — feature requires bare-metal nodes with NVIDIA mdev-capable GPU hardware.

#### **3. Test Environment**

- **Cluster Topology:** Bare-metal, minimum 2 worker nodes with NVIDIA mdev-capable GPU hardware
  (same GPU model on both nodes), plus standard control plane

- **OCP & OpenShift Virtualization Version(s):** OCP 5.2 with OpenShift Virtualization 5.2 (Tech Preview)

- **CPU Virtualization:** VT-x (Intel) or AMD-V enabled

- **Compute Resources:** Standard for control plane; GPU nodes sized per NVIDIA A2 requirements

- **Special Hardware:** NVIDIA A2 GPU (Ampere, mdev-capable on RHCOS9.x) on at least 2 worker nodes — same
  GPU model, same vGPU profile/mdev type, and compatible Virtual GPU Manager versions on source and target
  nodes (migration between same-GPU-type nodes only). The target must have a free vGPU for each device
  attached to the VM under test. Source and target GPUs must use the same error-correcting memory
  configuration.

- **Storage:** ocs-storagecluster-ceph-rbd-virtualization

- **Network:** OVN-Kubernetes, IPv4

- **Required Operators:** NVIDIA GPU Operator (vGPU Manager configured for mdev mode)

- **Platform:** Bare metal

- **Special Configurations:** Worker nodes hosting the vGPU must run RHCOS9.x (mdev vGPU is supported on
  RHCOS9.x for Ampere-generation GPU hardware such as the NVIDIA A2 used here; on RHCOS10.x, mdev vGPU
  support is limited to pre-Ampere GPU hardware — see Known Limitations); GPU worker nodes must have
  IOMMU enabled (e.g., `intel_iommu=on` on Intel hosts — required for VFIO/passthrough generally);
  source and target nodes must use compatible Virtual GPU Manager versions; the guest must use a
  supported OS/driver for the host Virtual GPU Manager; the HyperConverged feature gate
  `mDevVGPULiveMigration` must be explicitly enabled; Allow Workload Disruption migration policy must
  be configured to allow vGPU Live migrations

#### **3.1. Testing Tools & Frameworks**

- **Test Framework:** Standard (openshift-virtualization-tests)

- **CI/CD:** N/A — no dedicated lane exists yet

- **Other Tools:** N/A

#### **4. Entry Criteria**

The following conditions must be met before testing can begin:

- [ ] Tech Preview design for live migration of VMs with one or more mdev-based vGPUs is approved
- [ ] Test environment can be **set up and configured** (see Section II.3)
- [ ] NVIDIA GPU Operator is installed and mdev vGPU mode is configured on the target GPU nodes
- [ ] Source and target GPU nodes meet NVIDIA vGPU migration prerequisites: same GPU model, same vGPU
  profile/mdev type, compatible Virtual GPU Manager versions, the same error-correcting memory
  configuration, and IOMMU enabled on the hosts
- [ ] Guest VMs used for migration tests use a supported OS/driver for the host Virtual GPU Manager
  and do not enable CUDA unified memory or run an active GPU debugger/profiler during migration
- [ ] The HyperConverged feature gate `mDevVGPULiveMigration` is available and can be explicitly enabled
- [ ] Allow Workload Disruption migration policy is available and configurable in the target
  OCP/OpenShift Virtualization version

#### **5. Risks**

**Timeline/Schedule**

- **Risk:** Migration of VMs with multiple vGPUs depends on
  [kubevirt/kubevirt#19256](https://github.com/kubevirt/kubevirt/pull/19256), which is not merged yet.
  A late merge shortens the time to run those scenarios in the 5.2 Tech Preview.
  - **Mitigation:** Run the scenarios that are ready, and add the multiple-vGPU scenarios when that
    change is available.
  - *Estimated impact on schedule:* Multiple-vGPU scenarios may start later in the 5.2 cycle.
    Single-vGPU testing is not held for them.
  - *Sign-off:* Sudhakar Molli (@smolli-byte)

**Test Coverage**

- **Risk:** Automated coverage is still being added this cycle, so early P0 validation is manual.
  - **Mitigation:** Prioritize manual validation of P0 scenarios; expand automation coverage as
    the Tech Preview cycle progresses.
  - *Areas with reduced coverage:* SR-IOV vGPU migration (separate epic).
  - *Sign-off:* Sudhakar Molli (@smolli-byte)

**Test Environment**

- **Risk:** This cycle tests only an NVIDIA A2 on RHCOS9.x. Those tests do not cover RHCOS10.x. On
  RHCOS10.x, mdev needs an older GPU such as a Tesla T4, and an A2 uses a different vGPU path tracked
  in [CNV-75316](https://redhat.atlassian.net/browse/CNV-75316). A2 machines on RHCOS9.x are also
  harder to get time on.
  - **Mitigation:** Schedule the A2 on RHCOS9.x with DevOps QE. Getting a T4 to test mdev on RHCOS10.x
    is later work, not this cycle.
  - *Missing or unavailable environments:* More A2 machines on RHCOS9.x. mdev tests on RHCOS10.x wait
    until an older GPU such as a Tesla T4 is available.
  - *Sign-off:* Sudhakar Molli (@smolli-byte)

**Untestable Aspects**

- **Risk:** No risk identified — all acceptance criteria in scope for this cycle are observable via
  VM/guest state and migration status.
  - **Mitigation:** N/A

**Resource Constraints**

- **Risk:** None identified.
  - **Mitigation:** The specialized bare-metal GPU hardware availability constraint for this feature is
    already tracked under Test Environment; no additional QE staffing, tooling, or budget constraint
    beyond that is identified for this cycle.

**Dependencies**

- **Risk:** Tech Preview testing depends on the NVIDIA GPU Operator/driver stack and on mdev vGPU live
  migration, including VMs with multiple vGPUs
  ([kubevirt/kubevirt#19256](https://github.com/kubevirt/kubevirt/pull/19256)).
  - **Mitigation:** Track those deliverables.
  - *Third-party services or blockers:* NVIDIA GPU Operator/driver stack; mdev vGPU live migration,
    including multiple vGPUs.
  - *Sign-off:* Sudhakar Molli (@smolli-byte)

---

### **III. Test Scenarios & Traceability**

- **[CNV-36585](https://redhat.atlassian.net/browse/CNV-36585)** — As a cluster operator, I want vGPU VM
  migration to remain blocked until I explicitly opt in.
  - *Test Scenario:* [Tier 2] With the vGPU live migration feature gate disabled, attempt to migrate a VM
    with a mdev-based vGPU; verify the migration is rejected/blocked. Enable the feature gate and verify
    the same migration now proceeds and succeeds.
  - *Priority:* P0

- **[CNV-36585](https://redhat.atlassian.net/browse/CNV-36585)** — As a cluster operator, I want to live
  migrate a VM with a single mdev-based vGPU between compatible nodes so I can perform GPU node maintenance
  without shutting down the workload.
  - *Test Scenario:* [Tier 2] Start a guest workload/process on a VM with a single mdev-based vGPU and a
    supported Linux guest running NVIDIA guest drivers; migrate the VM from one compatible GPU node to
    another. Verify the VM reaches Running state on the target, the vGPU device is visible inside the
    guest post-migration, and the same guest process (PID) continues running without restart after
    migration completes.
  - *Priority:* P0

- **[CNV-36585](https://redhat.atlassian.net/browse/CNV-36585)** — As a cluster operator, I want to live
  migrate a Windows VM with a single mdev-based vGPU between compatible nodes so I can perform GPU node maintenance
  without shutting down the workload.
  - *Test Scenario:* [Tier 2] Start a guest workload/process on a VM with a single mdev-based vGPU and a
    supported Windows guest (Windows Server 2019/2022 or Windows 10/11) running NVIDIA GRID guest
    drivers; migrate the VM from one compatible GPU node to another. Verify the VM reaches Running
    state on the target, the vGPU device is visible inside the guest post-migration, and the same
    guest process (PID) continues running without restart after migration completes.
  - *Priority:* P0

- **[CNV-36585](https://redhat.atlassian.net/browse/CNV-36585)** — As a cluster operator, I want to live
  migrate a VM with more than one mdev-based vGPU between compatible nodes so I can perform GPU node
  maintenance without shutting down the workload.
  - *Test Scenario:* [Tier 2] Start a guest workload on a VM with more than one mdev-based vGPU and a
    supported Linux guest running NVIDIA guest drivers; migrate the VM from one compatible GPU node to
    another that has a free vGPU for every device on the VM. Verify the VM reaches Running state on the
    target, every vGPU is visible inside the guest post-migration, and the same guest process (PID)
    continues running without restart after migration completes.
  - *Priority:* P0

- **[CNV-36585](https://redhat.atlassian.net/browse/CNV-36585)** — As a cluster operator, when no target
  node has a free vGPU for every device on the VM, I want the migration to fail without impacting my
  running VM.
  - *Test Scenario:* [Tier 2] With no candidate target able to provide a free vGPU for every device on
    the VM, initiate migration of a vGPU VM; verify the migration fails, the source VM remains Running,
    the vGPU devices are still visible inside the guest, and the failure is observable via VM/migration
    status or events.
  - *Priority:* P0

- **[CNV-36585](https://redhat.atlassian.net/browse/CNV-36585)** — As a cluster operator, I want to drain
  a GPU node for maintenance without shutting down VMs that have a vGPU attached.
  - *Test Scenario:* [Tier 2] With the vGPU live migration feature gate enabled, the AWD migration policy
    configured, and `evictionStrategy: LiveMigrate` set on a VM with a single mdev-based vGPU, drain the
    source GPU node; verify the evacuation controller live migrates the VM to a compatible target node,
    the VM reaches Running state on the target, and the drain completes successfully without stalling.
  - *Priority:* P0

- **[CNV-36585](https://redhat.atlassian.net/browse/CNV-36585)** — As a cluster operator, I want to live
  migrate more than one vGPU VM at the same time so I can move GPU workloads together during node
  maintenance.
  - *Test Scenario:* [Tier 2] With the vGPU live migration feature gate enabled and the AWD migration
    policy configured, start more than one VM, each with a single mdev-based vGPU and a supported Linux
    guest running NVIDIA guest drivers. Migrate those VMs at the same time from one compatible GPU node
    to another that has a free vGPU for every VM. Verify each VM reaches Running state on the target
    and each vGPU is visible inside the guest post-migration.
  - *Priority:* P1

- **[CNV-36585](https://redhat.atlassian.net/browse/CNV-36585)** — As a cluster operator, I want enabling
  the vGPU live migration feature gate to have no effect on migration of VMs that do not use a vGPU.
  - *Test Scenario:* [Tier 2] With the vGPU live migration feature gate enabled cluster-wide, migrate a
    VM with no GPU/vGPU device attached between two nodes; verify the migration succeeds and the VM
    reaches Running state on the target, confirming the cluster-wide virt-launcher pod change introduced
    by the feature gate does not affect ordinary VM migration.
  - *Priority:* P1

---

### **IV. Sign-off and Approval**

This Software Test Plan requires sign-off from at least one person per function:

- Feature Owner: Daniel Sionov / @dsionov, Aseef Imran / @Aseeef
- Quality Owner: Vasiliy Sibirskiy / @vsibirsk, Denys Shchedrivyi / @dshchedr
- Product Manager: Martin Tessun / @mtessun, Sudhakar Molli / @smolli-byte
