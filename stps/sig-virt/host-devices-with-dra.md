# Openshift-virtualization-tests Test plan

## **HostDevicesWithDRA - Quality Engineering Plan**

### **Metadata & Tracking**

- **Enhancement(s):** [DRA framework design](https://github.com/kubevirt/enhancements/blob/main/veps/sig-compute/10-dra-devices/vep.md); [HCO gate enablement #4714](https://github.com/kubevirt/hyperconverged-cluster-operator/pull/4714). VEP #10 describes shared plumbing; it does not establish all generic-device support commitments.
- **Feature Tracking:** [VIRTSTRAT-249](https://redhat.atlassian.net/browse/VIRTSTRAT-249)
- **Epic Tracking:** [DP: CNV-100064](https://redhat.atlassian.net/browse/CNV-100064); [TP: CNV-100564](https://redhat.atlassian.net/browse/CNV-100564); [GA: CNV-100567](https://redhat.atlassian.net/browse/CNV-100567). Initial draft: [CNV-101071](https://redhat.atlassian.net/browse/CNV-101071).

- **Feature Maturity:**

  - DP: 5.1, per CNV-100064; evaluation only, not a product support level.
  - TP: 5.2, planned in CNV-100564; subject to scope and readiness agreement.
  - GA: 5.3, planned in CNV-100567; not a support or delivery commitment.
- **QE Owner(s):** Unassigned in CNV-101071 as of 2026-12-11. Lee Yarwood (lyarwood@redhat.com) is the story assignee and draft author, not an inferred QE approver.
- **Owning SIG:** sig-virt
- **Participating SIGs:** None assigned for this draft; architecture, HCO and device-driver reviewers are needed. Confirm SIG participation before approval.
- **Child STPs:** None authored. If multi-SIG ownership is agreed, add child plans before approval.

**Document Conventions**

- **DRA** - Dynamic Resource Allocation: claim-based device allocation using Kubernetes resources.
- **ResourceClaim / ResourceClaimTemplate** - User-created objects selecting devices, or describing claims generated for a workload.
- **DeviceClass** - A user-facing selection policy for devices advertised by a DRA driver.
- **hostDevicesWithDRA** - The OpenShift Virtualization Developer Preview feature-gate entry controlled by the cluster administrator; independent of CPU, GPU and network DRA gates.
- **CEX / AP queue** - IBM Crypto Express and its Adjunct Processor queue, the s390x evaluation use case tracked by MULTIARCH-6310.
- **DP / TP / GA** - Developer Preview, Tech Preview and General Availability. `[DP]` marks proposed minimum DP coverage; untagged goals target the later GA plan.

### **Feature Overview**

VM owners can request generic host devices through ResourceClaims instead of a fixed device-plugin resource name. This supports selecting devices by attributes advertised by their driver and evaluating device use inside a guest. Administrators opt in through the independent host-device DRA feature gate and provide a suitable driver. This initial draft was prepared on 2026-12-11 for CNV-101071: it proposes DP smoke coverage for 5.1 and a broader roadmap toward GA, with the full functional matrix refined for TP. It records proposed tests, not execution results or product certification; all review checkboxes and approvals remain open.

---

### **I. Motivation and Requirements Review (QE Review Guidelines)**

This section documents the mandatory QE review process. The goal is to understand the feature's value,
technology, and testability before formal test planning.

*This section records the quality interpretation of the feature. Its purpose is to expose misunderstandings
before testing starts, so reviewers should check it against their own understanding of the feature.*

#### **1. Requirement & User Story Review Checklist**

- [ ] **Review Requirements**

  - CNV-100064 REQ-1/2/3/4/5: opt-in DP enablement, explicit and template-based claims for generic host devices, request validation, smoke coverage, and DP release-note wording.
  - VIRTSTRAT-249: functional non-GPU devices in the guest, exact-device attribute selection, useful unsatisfied-claim status, and coexistence with device-plugin VMs.
  - CNV-100564: extend functional coverage and publish usage/limitations documentation for TP. Product scope, driver and device/architecture combinations require confirmation; these are not inherited wholesale from GPU DRA.

- [ ] **Understand Value and Customer Use Cases**

  - *Value:* Administrators with identical cards cannot reliably express a requirement for a particular card through a per-model resource name; the s390x CEX evaluation also needs a driver-backed host-device allocation path.
  - *Use cases:*
    - As a cluster administrator, I want to opt into host-device DRA independently, so that evaluation does not require CPU or GPU DRA enablement.
    - As a VM owner, I want to request an available device and use it in the guest, so that an application can use the selected hardware.
    - As a cluster administrator, I want to select a specific device and understand allocation failures, so that I can correct placement without handing a VM the wrong device.
    - As a VM owner, I want stopped workloads to release reservations correctly, so that another workload can use available devices.

- [ ] **Testability**

  - *Unclear or untestable requirements:* The parent feature excludes vGPU/mediated devices while CNV-100064 and CNV-100564 mention PCI/MDEV. Confirm whether CEX vfio-ap evaluation is distinct from that exclusion. The generic PCI driver, supported hardware/guest matrix, live migration, hotplug, persistent claims across VM restarts, disabling the gate with running consumers, and the GA performance workload remain undecided. Do not treat upstream capability as downstream support.

- [ ] **Acceptance Criteria**

  - Proposed DP AC1: the default cluster does not expose host-device DRA usage; explicitly enabling the gate is reflected in the administrator-visible feature status and enables the selected test workflow without enabling unrelated DRA gates.
  - Proposed DP AC2: a VM/VMI using either an explicit claim or a claim template starts with the requested device, and a device-specific guest operation succeeds. A mock-only result does not satisfy hardware functionality.
  - Proposed DP AC3: malformed requests are rejected with a field-specific error; valid but unsatisfiable requests do not start with an arbitrary device and expose the unsatisfied claim through a user-visible status or event.
  - Proposed DP AC4: after workload deletion, a released device can be allocated to a second workload; an explicitly user-owned claim is not accidentally deleted.
  - Proposed DP AC5: release notes identify Developer Preview and make no support, SLA or errata commitment.
  - Proposed GA AC6: attribute selection chooses the requested physical device among identical cards, with no placement on a nonmatching node; independent exclusive claims cannot consume the same device concurrently.
  - Proposed GA AC7: ordinary guest reboot preserves device usability; a stopped/started VM reacquires devices according to the agreed claim ownership model, without promising the same device for template-generated claims.
  - Proposed GA AC8: legacy device-plugin VMs continue working while DRA is enabled; an upgrade preserves the configured gate state and allows the documented device workflow after the upgrade.
  - Proposed GA AC9: documentation describes prerequisites, selection, claim lifecycle, errors and limitations. VM start time is within the parent feature's 5% comparison target for a matched legacy device/workload baseline, subject to an agreed measurement protocol.
  - *Gaps or missing criteria:* All criteria above are proposed quality interpretation, awaiting feature/QE review. VIRTSTRAT-249 applies a 5% start-time and GPU-throughput target; applicability of throughput to a generic-device workload needs PM/feature-owner clarification. No supported live-migration/hotplug behavior, scale ceiling or hardware matrix is inferred.

- [ ] **Non-Functional Requirements (NFRs)**

  - *Applicable NFRs:*
    - Monitoring: confirm whether new alerts/metrics are required; until resolved, missing telemetry requirements remain an approval gap.
    - Observability: a blocked claim is identifiable from user-visible status/events; the VM never silently receives another device (AC3/AC6).
    - UI: DP usage is YAML-only per CNV-100064; PM/UX must confirm whether console status and error visibility need additional coverage.
    - Usability: the documented CLI/YAML workflow succeeds and exposes actionable request errors (AC2/AC3/AC9).
    - Documentation: explicit DP release wording at 5.1; configuration and limitations documentation for TP (AC5/AC9).
    - Performance: proposed 5% VM start-time comparison inherited from VIRTSTRAT-249; hardware, workload, sampling and statistical method need agreement (AC9).
    - Security: namespace boundaries and exclusive allocation cannot be bypassed by another VM claim; hardware isolation assurance is not implied (AC3/AC6).
    - Scalability: finite device inventory bounds runnable workloads. Test exhaustion and reuse; production VM/device/claim scale targets remain unspecified.
    - Portability: execute on each approved hardware/driver/architecture and guest combination; x86 PCI results do not establish s390x CEX support.
    - Downtime: reboot and stop/start allow their expected outages. No seamless upgrade or live-migration guarantee is proposed.
    - Connectivity: verify guest access for device operations and preserve ordinary VM network access during the normal workflow; this is not NetworkDevicesWithDRA validation.
  - *Non-applicable or uncovered NFRs:*
    - No category is declared inapplicable. Monitoring, UI, performance, scale and portability need owner decisions before the GA plan can be approved.

#### **2. Feature Limitations**

The limitations are documented to ensure alignment between development, QA, and product teams.
The following source-documented constraints await explicit acceptance for this plan.

- **DP is evaluation only; driver installation is an administrator prerequisite.** This follows CNV-100064 and HCO #4714; it does not establish driver support or a certified device matrix.
  - *Sign-off:* Pending feature and quality-owner review; no acceptance recorded.

#### **3. Technology and Design Review**

- [ ] **Developer Handoff/QE Kickoff**

  - *Key takeaways and concerns:* The 2026-11-26 compute DRA meeting discussed independent CPU/GPU/host-device gates and an early draft STP. Its notes reported driver ownership and support questions. This is dated meeting evidence, not a completed QE kickoff or approval: [source notes](https://docs.google.com/document/d/1XDxjZcsbo1omPpugdJhOLPbgMjF9XQBhrFBI4UTIswU/edit). Reconfirm scope against the current epics.

- [ ] **Technology Challenges**

  - Mock drivers cannot demonstrate real device function, physical identity on actual hardware, hardware reset or CEX cryptography. Synthetic device identities can still exercise selector behavior.
  - Investigate downstream reuse of [kubevirtci fake VFIO support](https://github.com/kubevirt/kubevirtci/pull/1726): synthetic PCI/IOMMU modules plus the DRA example driver's `vfio-gpu` profile. This exercises more of VM attachment than the default container-only simulated GPU profile. As checked on 2026-12-11, [driver #218](https://github.com/kubernetes-sigs/dra-example-driver/pull/218) and [kubevirtci #1873](https://github.com/kubevirt/kubevirtci/pull/1873) are open; the merged installer uses the `Sreeja1725/dra-example-driver` fork's `kubevirt-dra-profile` branch.
  - The upstream test fixture uses the GPU API path. Downstream host-device coverage must explicitly use host-device claim references while leaving GPU and CPU DRA disabled; successful GPU tests alone do not establish HostDevicesWithDRA coverage.
  - *Impact on testing approach:* Proposed feasibility experiment: on disposable, dedicated OpenShift workers, build/load modules for the exact RHCOS kernel, install an immutable driver build, allocate a synthetic device through a host-device claim, boot a VM, observe guest PCI enumeration, then delete/reallocate successfully. Check both explicit claims and claim templates. This is proposed work; no OpenShift execution result is claimed.
  - *Impact on testing approach:* Use mock coverage for API/allocation feedback; require hardware-backed guest workloads for functional acceptance and identify the driver, firmware, guest and device used.

- [ ] **API Extensions**

  - HCO v1 `hostDevicesWithDRA` feature-gate entry; VM/VMI host-device claim references; ResourceClaim, ResourceClaimTemplate and DeviceClass resources.
  - *Testing impact:* Exercise explicit and generated claims, missing/invalid references, gate transitions and user-visible status without depending on implementation logs.

- [ ] **Test Environment Needs**

  - *See environment requirements in Section II.3 and testing tools in Section II.3.1*

- [ ] **Topology Considerations**

  - Bare-metal virtualization cluster with two eligible device-bearing workers where feasible and one nonmatching worker; a separate s390x CEX environment is required for that evaluation.
  - *Impact on test design:* Placement tests require contrasting advertised inventory. Use OVN-Kubernetes primary networking; no secondary-network DRA feature is needed.

### **II. Software Test Plan (STP)**

This STP serves as the **overall roadmap for testing**, detailing the scope, approach, resources, and schedule.

#### **1. Scope of Testing**

**Testing Goals**

- **[P0]\[DP\]** G1: independently opt into host-device DRA and complete explicit-claim and template-claim guest-device workflows (AC1/AC2).
- **[P0]\[DP\]** G2: reject malformed/disabled-gate requests and expose unsatisfied claims without granting an unintended device (AC1/AC3).
- **[P0]\[DP\]** G3: make devices reusable after deletion without deleting user-owned claims (AC4).
- **[P0]\[DP\]** G4: describe DP support level accurately in release material (AC5).
- **[P0]** G5: select an exact advertised device and prevent conflicting exclusive claims from consuming it (AC6).
- **[P0]** G6: deny cross-namespace claim access through the VM workflow (AC3/AC6).
- **[P1]** G7: retain or reacquire functional devices through reboot and stop/start according to the agreed ownership contract, including missing capacity on restart (AC7).
- **[P1]** G8: preserve explicit opt-in configuration across an approved product upgrade and report allocation failure after upgrade without an unintended device (AC8).
- **[P1]** G9: document the hardware-backed user workflow and measure start time against the agreed baseline (AC9).
- **[P1]\[DP\]** G10: evaluate s390x CEX guest device visibility and a crypto operation with the device team; this is conditional on resolving the MDEV scope discrepancy and obtaining hardware.
- **[P1]** G11: characterize loss of driver service and recovery without exposing the wrong device; agree the recovery contract before implementation.

**Out of Scope (Testing Scope Exclusions)**

No QE testing exclusion has been approved in this initial draft. The proposal below requires agreement; it must not be used to dismiss a defect.

- **Proposed DP deferral of the full functional, upgrade, performance and scale matrix to TP/GA.**
  - *Rationale:* CNV-100064 requires DP smoke coverage and explicitly defers the full functional matrix to CNV-100564. This draft retains the later-phase goals; no GA exclusion is implied. GPU, CPU and network DRA are separate product scopes, not untested host-device features.
  - *Sign-off (Quality Owner or Product Manager):* Pending Quality Owner or Product Manager agreement; no exclusion signed off.

**Test Limitations**

- **No confirmed test limitation has been accepted.** Hardware availability and automation ownership are unresolved risks in Section II.5, rather than established reasons to omit tests. This draft claims no execution evidence.
  - *Sign-off:* Pending feature and quality-owner review; no acceptance recorded.

#### **2. Test Strategy**

**Functional**

- [ ] **Functional Testing** — Validates that the feature works according to specified requirements and user stories

  - *Details:* Proposed: execute G1-G3 and conditional G10 for DP; extend the remaining approved goals for TP/GA. Each hardware test proves a guest-visible outcome.

- [ ] **Automation Testing** — Confirms test automation plan is in place for CI and regression coverage (all tests are expected to be automated)

  - *Details:* Proposed two complementary lanes: frequent synthetic-device checks for gate behavior, claims, selectors, allocation exhaustion and cleanup, plus hardware-backed guest functionality checks. Reuse the upstream driver/chart and test patterns; adapt provisioning to OpenShift instead of invoking the kubevirtci provider installer. Pin driver source/image and module build artifacts; until upstream #218 merges, any use of the fork must be explicit and reproducible. Synthetic VM boot/PCI-enumeration results are partial attachment evidence and do not satisfy AC2's real device-operation criterion. Proposed: reuse claim fixtures and downstream cluster tests; record automation links per scenario as implemented. Every selected GA scenario requires merged automation or explicit owner disposition. Retain the build and driver versions, input manifests, claim/device identities, observable status/events, guest-operation result, cleanup result and job link for each execution.

- [ ] **Regression Testing** — Verifies that new changes do not break existing functionality
  - *Details:* Reuse the sig-compute legacy host-device suites and HCO gate/reconciliation tests on the feature cluster. Existing [shared DRA tests](https://github.com/kubevirt/kubevirt/blob/66a6103a34/tests/compute/dra.go) predominantly covers GPU/CPU paths; it is not proof of generic host-device coverage. [CEX tests](https://github.com/kubevirt/kubevirt/blob/66a6103a34/tests/compute/cex_dra.go) covers guest AP visibility, not a complete crypto workload. Do not duplicate regression scenarios in Section III.

- [ ] **Self-Validation Testing** — Should any of the new tests be included in the self-validation test package?

  - *Details:* Not decided: assess adding a nondestructive claim/device smoke case after the driver and supported configuration are agreed. No new self-validation package is committed.

**Non-Functional**

- [ ] **Performance Testing** — Validates feature performance meets requirements (latency, throughput, resource usage)
  - *Details:* Proposed: G9 compares VM start time with the same guest, device, node, storage and network using the legacy path. Agree repetitions and dispersion handling before accepting the 5% target; generic-device workload throughput remains an open requirement.

- [ ] **Scale Testing** — Validates feature behavior under increased load and at production-like scale (e.g., large number of VMs, nodes, or concurrent operations)
  - *Details:* Not defined: device exhaustion/reuse are G3/G5 functional checks, not scale qualification. Agree a GA device/VM/claim target and extend Section III before claiming scale coverage.

- [ ] **Security Testing** — Verifies security requirements, RBAC, authentication, authorization, and vulnerability scanning
  - *Details:* Proposed: G5/G6 exercise exclusive allocation and cross-namespace claim references. Hardware isolation, firmware security and driver certification need separate device-team evidence; this plan does not assert those properties.

- [ ] **Usability Testing** — Validates user experience and accessibility requirements

  - *Details:* Proposed: G2/G9 check actionable status and reproducible YAML/CLI instructions. DP has no configured console workflow; PM/UX must assess console visibility value before omitting UI coverage.

- [ ] **Monitoring** — Does the feature require metrics and/or alerts?
  - *Details:* Open: decide whether new metrics/alerts are required. G2 checks user-facing events/status; any new telemetry requirement needs a corresponding goal/scenario before approval.

**Integration & Compatibility**

- [ ] **Compatibility Testing** — Ensures feature works across supported platforms, versions, and configurations

  - *Details:* Proposed: execute the approved G1/G7/G10 hardware and guest matrix; legacy coexistence is covered by the named regression suites. Record all versions; do not generalize from one driver.

- [ ] **Upgrade Testing** — Validates upgrade paths from previous versions, data migration, and configuration preservation
  - *Details:* Proposed: G8 uses the release-approved OCP/CNV upgrade pair and driver compatibility matrix. Check explicit opt-in preservation and guest device function after the upgrade; a node-bound allocation is a concrete upgrade/eviction risk. No uninterrupted operation is promised.

- [ ] **Dependencies** — Blocked by deliverables from other components/products. Identify what we need from other teams before we can test.

  - *Details:* Open: selected DRA driver, OCP/runtime integration and device inventory are prerequisites. CNV-97789 supplies shared plumbing; MULTIARCH-6310 owns CEX driver evaluation. A simulated driver is not a hardware substitute.

- [ ] **Cross Integrations** — Does the feature affect other features or require testing by other teams? Identify the impact we cause.

  - *Details:* Proposed: HCO enablement plus VM lifecycle and claim allocation are covered here. CPU, GPU and network DRA have separate gates/scopes. Coordinate device-specific checks with IBM Z/device owners; assign child STPs only if multi-SIG ownership is agreed.

**Infrastructure**

- [ ] **Cloud Testing** — Does the feature require multi-cloud platform testing? Consider cloud-specific features.
  - *Details:* Not proposed for the initial DP smoke matrix: physical passthrough requires suitable hardware access, and no cloud target is specified in CNV-100064. Confirm the GA platform matrix with the Quality Owner; this is not an approved exclusion.

#### **3. Test Environment**

- **Cluster Topology:** 3-master/3-worker bare-metal

- **OCP & OpenShift Virtualization Version(s):** CNV 5.1 DP, 5.2 TP and 5.3 GA planning baselines from the phase epics; record the actual compatible OCP, Kubernetes, CNV and driver builds with each result. Exact OCP pairings are not yet selected.

- **CPU Virtualization:** VT-x/AMD-V for x86 PCI evaluation; supported IBM Z virtualization for the separate s390x CEX evaluation.

- **Compute Resources:** Minimum per worker node: 8 vCPUs, 32GB RAM

- **Special Hardware:** The proposed synthetic lane needs virtualization-capable dedicated workers and compatible test modules, rather than physical passthrough cards; this setup is unvalidated on OpenShift. Hardware acceptance still requires non-GPU passthrough devices with a usable DRA driver; at least two identical devices for exact-device tests. Separate IBM Z CEX/AP hardware for the conditional CEX case.

- **Storage:** ocs-storagecluster-ceph-rbd-virtualization

- **Network:** OVN-Kubernetes, IPv4

- **Required Operators:** OpenShift Virtualization; the selected device-driver delivery mechanism must be identified. No GPU/CPU operator dependency is implied.

- **Platform:** Bare metal

- **Special Configurations:** Synthetic lane investigation must validate module builds/loading for the exact RHCOS kernel, applicable module-signing/Secure Boot policy, SCC/RBAC and SELinux access to kubelet plugin/CDI directories, sysfs and VFIO nodes, and CRI-O device/metadata delivery. Privileged pod-security namespace labels from kubevirtci alone do not establish OpenShift SCC authorization. Restrict deployment to labelled disposable test workers; verify teardown. Hardware lane: IOMMU/passthrough preparation appropriate to the device, independently enabled host-device gate, eligible DeviceClass and claim permissions. IBM Z uses its device-team prerequisites. FIPS/disconnected configuration coverage remains a review question.

#### **3.1. Testing Tools & Frameworks**

- **Test Framework:** Standard

- **CI/CD:** Investigate a dedicated synthetic-device lane on disposable OpenShift workers alongside a hardware-capable lane. Both need owners; neither is committed by this draft. The upstream installer assumes kubevirtci provider configuration, SSH, a local registry and node build tools. Downstream packaging must supply pinned images/charts, a module build/load approach appropriate to RHCOS (evaluate Kernel Module Management or prebuilt module images), explicit SCC permissions, node selection and reliable cleanup. Attach job links and build/device identities when executing.

- **Other Tools:** Candidate reusable tooling: [kubevirtci VFIO setup](https://github.com/kubevirt/kubevirtci/tree/main/cluster-up/cluster/vfio-gpu) and the [proposed example-driver VFIO profile](https://github.com/kubernetes-sigs/dra-example-driver/pull/218). The profile advertises PCI functions already bound to VFIO; the default simulated GPU profile does not provide a guest-attachable PCI device. Guest device-identification and functional exerciser agreed with the device team; for CEX use guest AP inspection plus an agreed crypto workload. A guest device listing alone does not prove cryptographic operation.

#### **4. Entry Criteria**

The following conditions must be met before testing can begin:

- [ ] Requirements and design documents are **approved and merged**
- [ ] Test environment can be **set up and configured** (see Section II.3 - Test Environment)
- [ ] Named QE owner, phase-specific device/guest/architecture matrix and driver installation owner agreed.
- [ ] HCO gate, claim APIs, selected DRA driver and prepared devices are available in the chosen release build.
- [ ] MDEV/CEX boundaries, claim lifetime, gate-disable behavior and performance measurement protocol resolved.
- [ ] Synthetic-lane feasibility report records exact OpenShift/kernel/driver builds, host-device API usage, CRI-O/CDI/metadata delivery, boot/guest-enumeration result, repeated cleanup/reallocation, and teardown. Failures are reported as infrastructure gaps rather than replacing hardware acceptance.
- [ ] Scenario-specific wait bounds and failure/recovery oracles agreed before automation; no latency SLA invented by this draft.

#### **5. Risks**

**Timeline/Schedule**

- **Risk:** The DP draft is due in sprint 298; hardware validation and TP/GA scope may not be ready in that window.
  - **Mitigation:** Deliver this initial draft against CNV-101071, then refine with QE under the phase epics. Track execution separately; drafting does not imply the feature passed.
  - *Estimated impact on schedule:* Drafting can complete independently; hardware/ownership gaps may block subsequent execution. No duration estimate is available.
  - *Sign-off:* Pending owner review; no risk acceptance recorded.

**Test Coverage**

- **Risk:** Generic PCI, MDEV and s390x AP devices may require distinct contracts; the parent and phase epics differ on mediated-device scope.
  - **Mitigation:** Resolve scope with the feature owner, then enumerate driver/device/guest cases; retain conditional coverage until the decision is recorded.
  - *Areas with reduced coverage:* No measured hardware or architecture coverage is established by this document.
  - *Sign-off:* Pending owner review; no risk acceptance recorded.

**Test Environment**

- **Risk:** Matching device pairs, a generic driver or an IBM Z CEX test environment may be unavailable.
  - **Mitigation:** Agree reservations with device owners and use mock API tests only for the behaviors they demonstrate.
  - *Missing resources or infrastructure:* Availability is unconfirmed, not known absent; host-device and CEX inventories need reservation.
  - *Sign-off:* Pending owner review; no risk acceptance recorded.

**Untestable Aspects**

- **Risk:** A reference-driver environment may not reproduce physical reset, device failure or device-specific isolation behavior.
  - **Mitigation:** Use vendor-supported fault injection where available; record unexecuted cases and require owner agreement before accepting reduced coverage.
  - *Alternative validation approach:* Hardware-backed normal/recovery workflows plus device-team evidence; no claim of equivalent fault coverage.
  - *Sign-off:* Pending owner review; no risk acceptance recorded.

**Resource Constraints**

- **Risk:** No QE owner or device-driver test owner is assigned in the story.
  - **Mitigation:** Assign QE and hardware contacts before implementing the DP scenarios; share claim-level automation across devices.
  - *Current capacity gaps:* QE review, generic-driver support and s390x CEX workload expertise are not committed here.
  - *Sign-off:* Pending owner review; no risk acceptance recorded.

**Dependencies**

- **Risk:** A usable driver and supported product integration may not arrive in the same build. The synthetic VFIO driver is currently fork-based, and kernel API or OpenShift permission differences may prevent reuse.
  - **Mitigation:** Track CNV-97789 and MULTIARCH-6310 alongside the phase epics; verify installed builds before execution and distinguish mock results from real hardware results. Track driver #218 and kubevirtci #1873, pin the evaluated revisions, and prototype on a disposable cluster before making the synthetic lane voting. Kernel compatibility code for RHEL 9/10 is encouraging source evidence, not a measured RHCOS compatibility result.
  - *Dependent teams or components:* HCO, OpenShift DRA/runtime, selected device-driver team and IBM Z/CEX team.
  - *Sign-off:* Pending owner review; no risk acceptance recorded.

**Other**

- **Risk:** None additionally identified in this initial draft; broader review has not completed.
  - **Mitigation:** Revisit during the QE kickoff and phase refinement.
  - *Sign-off:* Pending owner review; no risk acceptance recorded.

---

### **III. Test Scenarios & Traceability**

- **[CNV-100064](https://redhat.atlassian.net/browse/CNV-100064)** - As a cluster administrator, I want to keep preview usage unavailable until explicitly enabled, so that device allocation is predictable for my workload.
  - *Test Scenario:* [Tier 1] On a fresh default configuration, submit an otherwise valid host-device DRA VMI request. It is rejected for the disabled feature; ordinary non-DRA VM creation still works. G2/AC1.
  - *Priority:* P0 [DP]

- **[CNV-100064](https://redhat.atlassian.net/browse/CNV-100064)** - As a cluster administrator, I want to enable only host-device DRA, so that device allocation is predictable for my workload.
  - *Test Scenario:* [Tier 1] Enable the documented HCO gate and observe its feature status. Preserve all prior gate entries; CPU, GPU and network DRA enablement states are unchanged. G1/AC1.
  - *Priority:* P0 [DP]

- **[CNV-100064](https://redhat.atlassian.net/browse/CNV-100064)** - As a VM owner, I want to use a pre-created claim, so that device allocation is predictable for my workload.
  - *Test Scenario:* [Tier 1] Create a namespaced claim for a prepared non-GPU device and a VM/VMI referencing it. The guest identifies the allocated device and completes an agreed device operation. G1/AC2.
  - *Priority:* P0 [DP]

- **[CNV-100064](https://redhat.atlassian.net/browse/CNV-100064)** - As a VM owner, I want to use a claim template, so that device allocation is predictable for my workload.
  - *Test Scenario:* [Tier 1] Create a template-backed VM/VMI and observe a generated claim. The guest receives a matching device and completes the same device operation. G1/AC2.
  - *Priority:* P0 [DP]

- **[CNV-100064](https://redhat.atlassian.net/browse/CNV-100064)** - As a VM owner, I want to receive feedback for an undeclared local claim alias, so that I can correct the request before starting the VM.
  - *Test Scenario:* [Tier 1] Use a host-device claim alias that is absent from the workload claim declarations. The request fails with a field-specific error. G2/AC3.
  - *Priority:* P0 [DP]

- **[CNV-100064](https://redhat.atlassian.net/browse/CNV-100064)** - As a VM owner, I want to receive feedback for ambiguous claim sources, so that I can correct the request before starting the VM.
  - *Test Scenario:* [Tier 1] Specify both an explicit claim and a claim template in one claim declaration. The request fails with a field-specific error. G2/AC3.
  - *Priority:* P0 [DP]

- **[CNV-100064](https://redhat.atlassian.net/browse/CNV-100064)** - As a VM owner, I want to receive feedback for missing claim sources, so that I can correct the request before starting the VM.
  - *Test Scenario:* [Tier 1] Specify neither an explicit claim nor a template in a claim declaration. The request fails with a field-specific error. G2/AC3.
  - *Priority:* P0 [DP]

- **[CNV-100064](https://redhat.atlassian.net/browse/CNV-100064)** - As a VM owner, I want to receive feedback for ambiguous host-device sources, so that I can correct the request before starting the VM.
  - *Test Scenario:* [Tier 1] Specify both the legacy resource name and a DRA claim request for the same host-device entry. The request fails with a field-specific error. G2/AC3.
  - *Priority:* P0 [DP]

- **[CNV-100064](https://redhat.atlassian.net/browse/CNV-100064)** - As a VM owner, I want to identify a missing claim, so that I can correct a blocked workload.
  - *Test Scenario:* [Tier 1] Request a nonexistent claim. The VMI does not run with an arbitrary device; status/event identifies the blocked claim. G2/AC3.
  - *Priority:* P0 [DP]

- **[CNV-100064](https://redhat.atlassian.net/browse/CNV-100064)** - As a VM owner, I want to identify unavailable device capacity, so that I can correct a blocked workload.
  - *Test Scenario:* [Tier 1] Request a valid claim whose selectors match no device. The VMI does not run with an arbitrary device; status/event identifies the blocked claim. G2/AC3.
  - *Priority:* P0 [DP]

- **[CNV-100064](https://redhat.atlassian.net/browse/CNV-100064)** - As a VM owner, I want to reuse a released device, so that device allocation is predictable for my workload.
  - *Test Scenario:* [Tier 1] Delete a template-backed workload, wait for its claim lifecycle to finish, then run a second workload requesting the released capacity. Its guest can use the device. G3/AC4.
  - *Priority:* P0 [DP]

- **[CNV-100064](https://redhat.atlassian.net/browse/CNV-100064)** - As a VM owner, I want to retain a user-owned claim after deleting a workload, so that device allocation is predictable for my workload.
  - *Test Scenario:* [Tier 1] Delete a workload using an explicit claim. The claim remains; after release of its consumer reservation, a replacement workload using that claim can use its device. G3/AC4.
  - *Priority:* P0 [DP]

- **[CNV-100064](https://redhat.atlassian.net/browse/CNV-100064)** - As a cluster administrator, I want to understand DP support boundaries, so that device allocation is predictable for my workload.
  - *Test Scenario:* [Tier 1] Review the release note and opt-in instructions for the tested build: they state Developer Preview, disabled by default, driver prerequisite, and no support/SLA/errata commitment. G4/AC5.
  - *Priority:* P0 [DP]

- **[VIRTSTRAT-249](https://redhat.atlassian.net/browse/VIRTSTRAT-249)** - As a cluster administrator, I want to assign the intended device among identical cards, so that device allocation is predictable for my workload.
  - *Test Scenario:* [Tier 1] With two identical non-GPU devices and a nonmatching node, select one unique driver-advertised attribute. The guest obtains that exact device and never starts on the nonmatching node. If identity is not guest-visible, agree an independent physical-device identity oracle before execution. G5/AC6.
  - *Priority:* P0

- **[VIRTSTRAT-249](https://redhat.atlassian.net/browse/VIRTSTRAT-249)** - As a VM owner, I want to avoid conflicting exclusive allocations, so that device allocation is predictable for my workload.
  - *Test Scenario:* [Tier 1] With one exclusive device available, request it through two independent claims. One workload uses it; the other reports unsatisfied allocation. Release the first and verify the second obtains a functional device. G5/AC6.
  - *Priority:* P0

- **[VIRTSTRAT-249](https://redhat.atlassian.net/browse/VIRTSTRAT-249)** - As a namespace administrator, I want to keep another namespace from borrowing my claim, so that device allocation is predictable for my workload.
  - *Test Scenario:* [Tier 1] As a restricted identity in namespace B, submit a VM referencing an alias backed only by a claim in namespace A. The VM cannot consume A's device; A's allocation remains unchanged. G6/AC3.
  - *Priority:* P0

- **[CNV-100564](https://redhat.atlassian.net/browse/CNV-100564)** - As a VM owner, I want to continue using a device after guest reboot, so that device allocation is predictable for my workload.
  - *Test Scenario:* [Tier 1] Reboot the guest without deleting its VMI; after reboot the allocated device remains usable by the guest workload. G7/AC7.
  - *Priority:* P1

- **[CNV-100564](https://redhat.atlassian.net/browse/CNV-100564)** - As a VM owner, I want to restart a stopped VM using its documented claim lifetime, so that device allocation is predictable for my workload.
  - *Test Scenario:* [Tier 1] Stop/start an explicit-claim VM, and separately a template-claim VM. Assert user-owned claim retention and generated-claim behavior against the agreed lifecycle contract, then verify guest device function; do not require stable hardware identity for a regenerated claim. G7/AC7.
  - *Priority:* P1

- **[CNV-100564](https://redhat.atlassian.net/browse/CNV-100564)** - As a VM owner, I want to understand why a device-backed VM cannot restart, so that device allocation is predictable for my workload.
  - *Test Scenario:* [Tier 1] Release template-backed capacity on stop, allocate the available device to another workload, then start the original VM. It stays blocked with the unsatisfied claim identified and never receives an unintended device. Execute only after confirming this claim-lifetime contract. G7/AC3/AC7.
  - *Priority:* P1

- **[CNV-100567](https://redhat.atlassian.net/browse/CNV-100567)** - As a cluster administrator, I want to retain opted-in device use through a product upgrade, so that device allocation is predictable for my workload.
  - *Test Scenario:* [Tier 2] Using an approved source/target release and compatible driver, upgrade with host-device DRA explicitly enabled and a device-backed VM configured. The gate choice persists and the documented restart/eviction workflow ends with the guest device operation succeeding. Record expected interruption rather than claiming zero downtime. G8/AC8.
  - *Priority:* P1

- **[CNV-100567](https://redhat.atlassian.net/browse/CNV-100567)** - As a VM owner, I want to receive actionable allocation errors after an upgrade, so that device allocation is predictable for my workload.
  - *Test Scenario:* [Tier 2] Repeat the upgrade workflow with no matching capacity at restart. The VM does not receive another device, and its unsatisfied claim is identifiable. G8/AC3/AC8.
  - *Priority:* P1

- **[CNV-100564](https://redhat.atlassian.net/browse/CNV-100564)** - As a VM owner, I want to follow complete usage and troubleshooting instructions, so that device allocation is predictable for my workload.
  - *Test Scenario:* [Tier 2] On the approved device/driver baseline, follow the published prerequisite, claim, start, stop/delete and error-recovery instructions. Each described guest outcome is reproducible and the documented limitations match the tested contract. G9/AC9.
  - *Priority:* P1

- **[VIRTSTRAT-249](https://redhat.atlassian.net/browse/VIRTSTRAT-249)** - As a cluster administrator, I want to compare VM startup with legacy assignment, so that device allocation is predictable for my workload.
  - *Test Scenario:* [Tier 3] After agreeing the measurement protocol, compare repeated starts of otherwise equivalent DRA and legacy VMs on the same prepared hardware. Evaluate the 5% start-time criterion using that protocol and retain samples and failures. G9/AC9.
  - *Priority:* P1

- **[CNV-100064](https://redhat.atlassian.net/browse/CNV-100064)** - As an IBM Z VM owner, I want to evaluate CEX-backed applications, so that device allocation is predictable for my workload.
  - *Test Scenario:* [Tier 3] Conditional on scope agreement and an available CEX driver, obtain an AP queue via a claim template. Verify guest AP visibility and an agreed crypto workload succeeds; repeat cleanup/reuse. Visibility alone is partial evidence. G10/AC2/AC4.
  - *Priority:* P1 [DP]

- **[CNV-100564](https://redhat.atlassian.net/browse/CNV-100564)** - As a VM owner, I want to recover after device-driver service is restored, so that device allocation is predictable for my workload.
  - *Test Scenario:* [Tier 2] With a free device, interrupt the driver service, then request a new device-backed VM. It must not receive an unintended device. Restore service and verify the agreed recovery action leads to a functional guest device; keep expected existing-VM behavior as an unresolved contract until the driver owner confirms it. G11/AC3.
  - *Priority:* P1

---

### **IV. Sign-off and Approval**

This Software Test Plan requires sign-off from at least one person per function:

- Feature Owner: pending nomination and review; no sign-off recorded.
- Quality Owner: pending assignment; no sign-off recorded.
- Product Manager: pending review of scope and phase commitments; no sign-off recorded.
