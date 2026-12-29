# Openshift-virtualization-tests Test plan

## **CLONE - High performance networking using OVS-DPDK - Quality Engineering Plan**

### **Metadata & Tracking**

- **Enhancement(s):**
  - [CNV-88856](https://redhat.atlassian.net/browse/CNV-88856) — GA OVS-DPDK support in CNV
  - [CNV-88618](https://redhat.atlassian.net/browse/CNV-88618) — Tech Preview OVS-DPDK support in CNV
- **Feature Tracking:** [VIRTSTRAT-639](https://redhat.atlassian.net/browse/VIRTSTRAT-639)
- **Epic Tracking:** [CNV-88856](https://redhat.atlassian.net/browse/CNV-88856)
- **Feature Maturity:**
  - DP: N/A
  - TP: 5.1
  - GA: 5.2
- **QE Owner(s):** Yossi Segev
- **Owning SIG:** sig-network
- **Participating SIGs:** None — single-SIG feature
- **Child STPs:** None — single-SIG feature

**Document Conventions**

- **OVS-DPDK:** Open vSwitch with Data Plane Development Kit acceleration, used as the concrete accelerated networking implementation.
- **vhost-user:** The user-space interface used to connect a VM network adapter to OVS-DPDK.
- **PMD:** Poll Mode Driver, a Data Plane Development Kit application style that processes packets without the kernel network stack.
- **DRA:** Dynamic Resource Allocation, the Kubernetes mechanism that allocates the accelerated network device to a VM.
- **ResourceClaim:** A Kubernetes object that requests an accelerated device for one workload.
- **ResourceClaimTemplate:** A Kubernetes object that generates a ResourceClaim for each VM and is required for live migration.
- **QoS:** Quality of Service controls that limit transmit and receive bandwidth.
- **MTU:** Maximum transmission unit; the ticket defines an L3 payload range up to 9126 bytes with a 1500-byte default.

### **Feature Overview**

OpenShift Virtualization 5.2 gives VM owners an accelerated OVS-DPDK secondary network for industrial, telecom, and VNF workloads that need higher throughput and lower latency than the regular networking stack. VM owners can attach vhost-user interfaces, run PMD applications in the guest, live-migrate running VMs, and combine accelerated interfaces with other network providers. Cluster administrators can enable OVS-DPDK as an OpenShift Virtualization subcomponent, with the vhost-user binding registered automatically. The plan verifies the carried-forward 5.1 capabilities and the new 5.2 GA deployment, PMD, and upgrade commitments.

---

### **I. Motivation and Requirements Review (QE Review Guidelines)**

This section documents the mandatory QE review process. The goal is to understand the feature's value, technology, and testability before formal test planning.

#### **1. Requirement & User Story Review Checklist**

- [x] **Review Requirements**
  - Accelerated network connectivity with VLAN support.
  - Live migration with stun time no greater than five seconds and survival of open TCP sessions.
  - Upgrade continuity from 5.1 to 5.2 without VM restart, followed by live-migration upgrades.
  - VMs combining vNICs from pod, localnet, and user-space network providers.
  - Same-node and cross-node L2 connectivity.
  - Host-side active-backup bonding.
  - Transmit and receive bandwidth rate limiting.
  - Configurable MTU, including jumbo frames, with an L3 payload range up to 9126 bytes and a 1500-byte default.
  - Measurable performance improvement over the regular networking stack.
  - In-guest PMD applications over the OVS-DPDK vhost-user attachment.
  - Operator-based deployment as an OpenShift Virtualization subcomponent with automatic vhost-user binding registration.

- [x] **Understand Value and Customer Use Cases**
  - *Value:* Without accelerated VM networking, industrial controllers and VNFs may miss deterministic communication or throughput targets, and customers remain dependent on SR-IOV hardware with stricter live-migration constraints.
  - *Use cases:*
    - As an industrial automation engineer, I want deterministic communication for vPLC workloads, so that shop-floor applications run without a separate hardware appliance.
    - As a service provider operator, I want VNFs to use hypervisor-level DPDK, so that virtual appliances meet their performance contracts.
    - As a telecom platform owner, I want VMs to retain high packet throughput, so that uDNS and similar workloads are not limited by kernel networking.

- [x] **Testability**
  - *Unclear or untestable requirements:* None — all committed networking, migration, upgrade, MTU, PMD, and deployment requirements have observable outcomes. UI scope and documentation ownership remain open product decisions and are not treated as committed test requirements.

- [x] **Acceptance Criteria**
  - A VM with an OVS-DPDK VLAN attachment starts and exchanges TCP traffic.
  - A VM using accelerated networking live-migrates with stun time no greater than five seconds and an open TCP session remains active.
  - A running VM survives upgrade from 5.1 to 5.2 without restart and regains connectivity.
  - A VM can use accelerated and other network-provider interfaces together, with traffic on the intended interface.
  - VMs on the same node and on different nodes exchange TCP traffic over the accelerated L2 network.
  - Active-backup bonding continues passing traffic when the active path is withdrawn.
  - Transmit and receive bandwidth stay within configured QoS limits.
  - Payloads of 1500 (default) and 9126 bytes are delivered without fragmentation.
  - OVS-DPDK traffic meets the documented performance expectation relative to the regular networking stack.
  - A PMD application inside a guest exchanges traffic over the vhost-user attachment.
  - Enabling the OpenShift Virtualization subcomponent automatically registers the vhost-user binding.
  - *Gaps or missing criteria:* Bonding, QoS rate limiting, and performance and scale validation of the improvement are named existing coverage owned and tested by the Fast Datapath (FDP) team (see Test Strategy, Regression Testing); CNV QE does not duplicate them. UI scope and the split between product and operator documentation remain open; both are excluded from this test plan until the product owner confirms scope.

- [x] **Non-Functional Requirements (NFRs)**
  - *Applicable NFRs:*
    - Documentation: Product documentation covers GA deployment and configuration and states the manual Performance Profile prerequisite.
    - Usability: A cluster administrator can enable the subcomponent without custom node configuration.
    - Scalability: Inherited DRA allocation and live-migration parallelism limits are acknowledged; scale validation is owned by FDP.
    - Downtime: Live-migration stun time is no greater than five seconds, with a sub-second target, and upgrade from 5.1 to 5.2 does not restart the VM.
    - Connectivity: IPv4 and IPv6 TCP traffic works on the accelerated secondary network.
  - *Non-applicable or uncovered NFRs:*
    - Monitoring: No feature-specific metric or alert requirement is committed in the ticket.
    - Observability: No new feature-specific observability surface is committed beyond standard operator status and errors.
    - Security: No new security boundary is committed; standard Kubernetes RBAC governs subcomponent and ResourceClaim changes.
    - UI: No UI commitment is confirmed; the original agreement and current scope disagree, so UI testing is excluded until the product owner decides.
    - Portability: OVS-DPDK requires bare-metal hardware; cloud-platform coverage is not applicable.
    - Performance: Performance and scale validation of the improvement over the regular networking stack is named existing coverage owned and tested by FDP (see Test Strategy, Regression Testing); this plan verifies the integration only.

#### **2. Feature Limitations**

The limitations are documented to ensure alignment between development, QA, and product teams. The following are confirmed product constraints accepted before testing begins.

- **Networking for regular pods, anti-spoofing and ACL security functionality, and VDUSE are future goals**
  - *Sign-off:* [Name/Date]

- **Performance Profile configuration remains manual and is outside the OpenShift Virtualization subcomponent**
  - *Sign-off:* [Name/Date]

- **OVS-DPDK requires bare-metal hardware with IOMMU, CPU isolation, hugepages, and DPDK-capable network interfaces**
  - *Sign-off:* [Name/Date]

#### **3. Technology and Design Review**

- [ ] **Developer Handoff/QE Kickoff**
  - *Key takeaways and concerns:* No handoff record is present on the ticket. Schedule a design-phase walkthrough covering DRA allocation, binding registration, migration, MTU, QoS, bonding, PMD, performance measurement, and the 5.1-to-5.2 upgrade path before implementation freeze.

- [x] **Technology Challenges**
  - Dedicated bare-metal infrastructure is required for IOMMU, CPU isolation, hugepages, NUMA alignment, and DPDK-capable NICs.
  - In-guest PMD validation requires a supported DPDK guest image and high execution cost.
  - Live-migration stun time must be measured during the operation, not inferred from final VM state.
  - *Impact on testing approach:* Use a dedicated lane for functional coverage and a dedicated cycle for PMD validation.

- [x] **API Extensions**
  - Users create ResourceClaim or ResourceClaimTemplate objects to request an accelerated device and attach it to a VM.
  - A cluster administrator enables OVS-DPDK through the OpenShift Virtualization subcomponent control; the vhost-user binding is registered automatically.
  - Performance Profile configuration remains a manual prerequisite.
  - *Testing impact:* Validate successful enablement and registration, mixed-provider interfaces, and MTU payload delivery.

- [x] **Test Environment Needs**
  - *See environment requirements in Section II.3 and testing tools in Section II.3.1*

- [x] **Topology Considerations**
  - A 3-master/3-worker bare-metal cluster provides separate worker nodes for cross-node L2 and live-migration scenarios.
  - Workers require dual-NUMA topology, DPDK-capable NICs, IOMMU, CPU isolation, and hugepages.
  - Same-node scenarios require sufficient accelerated devices for two VMs on one worker.
  - *Impact on test design:* Scenario placement explicitly controls same-node and cross-node scheduling, and migration tests require a reachable destination with an allocatable accelerated device.

### **II. Software Test Plan (STP)**

This STP serves as the **overall roadmap for testing**, detailing the scope, approach, resources, and schedule.

#### **1. Scope of Testing**

This plan verifies the GA capability across deployment, accelerated connectivity, mixed providers, live migration, upgrade continuity, MTU, and in-guest PMD usage. It carries forward the Tech Preview functional coverage already implemented in the OVS-DPDK suite and adds the 5.2 GA commitments.

**Testing Goals**

- **[P0]** As a cluster administrator, verify that enabling the OpenShift Virtualization OVS-DPDK subcomponent automatically registers the vhost-user binding.
- **[P0] [TP]** As a VM owner, verify that a VLAN attachment starts and exchanges TCP traffic.
- **[P0] [TP]** As a VM owner, verify that VMs on the same worker node and on different worker nodes exchange TCP traffic over the accelerated L2 network.
- **[P0] [TP]** As a VM owner, verify that live migration preserves an active TCP session and keeps stun time no greater than five seconds.
- **[P0]** As a VM owner, verify that a running VM survives upgrade from 5.1 to 5.2 without restart, regains connectivity, and remains live-migratable after the upgrade.
- **[P0]** As a VM owner, verify that a PMD application inside the guest exchanges traffic over the vhost-user attachment.
- **[P1] [TP]** As a VM owner, verify that accelerated and other network-provider interfaces work together on one VM.
- **[P1] [TP]** As a VM owner, verify that supported MTU payloads are delivered without fragmentation.

**Out of Scope (Testing Scope Exclusions)**

The following items are explicitly Out of Scope for this test cycle and represent intentional exclusions. No verification activities will be performed for these items, and any related issues found will not be classified as defects for this release.

- **Failure-path validation for in-guest PMD applications**
  - *Rationale:* PMD applications are external, customer-supplied software; this plan validates that a supported PMD application exchanges traffic over the OVS-DPDK attachment, not how arbitrary PMD software handles misconfiguration or failure.
  - *Sign-off (Quality Owner or Product Manager):* Ronen Sde-Or / [Date]

- **Product documentation publishing and unresolved UI scope**
  - *Rationale:* Documentation ownership and whether GA includes UI support remain open product decisions; they are not committed QE scope in this plan.
  - *Sign-off (Quality Owner or Product Manager):* [Name/Date]

**Test Limitations**

The following are constraints imposed on QE, distinct from confirmed product limitations.

- **In-guest PMD validation requires a supported DPDK guest image and a dedicated execution cycle**
  - *Sign-off:* [Name/Date]

- **The 9126-byte maximum jumbo payload defined by the ticket cannot be validated in the current lab; lab overhead limits jumbo frames to approximately 8900–9000 bytes. TS-09 validates the largest lab-supported jumbo payload, and validation of the full 9126-byte boundary is deferred until an environment that supports it is available**
  - *Sign-off:* [Name/Date]

---

#### **2. Test Strategy**

**Functional**

- [x] **Functional Testing** — Validates that the feature works according to specified requirements and user stories
  - *Details:* Validate deployment and registration, accelerated attachment, same-node and cross-node L2 connectivity, mixed providers, live migration, upgrade continuity, MTU payload delivery, and in-guest PMD behavior.

- [x] **Automation Testing** — Confirms test automation plan is in place for CI and regression coverage (all tests are expected to be automated)
  - *Details:* Automate Tier 2 scenarios in the dedicated OVS-DPDK lane; run the in-guest PMD scenario in a dedicated cycle because of guest-image and runtime cost.

- [x] **Regression Testing** — Verifies that new changes do not break existing functionality
  - *Details:* Existing OVS-DPDK coverage already asserts basic TCP, live-migration session survival, dual-interface VLAN isolation, and post-VM-restart recovery. Existing secondary-network, Multus, and live-migration suites must continue to pass when the OVS-DPDK subcomponent is enabled. The bonding, QoS rate-limiting, and performance/scale acceptance criteria are named existing coverage owned by the Fast Datapath (FDP) team's OVS-DPDK driver-enhancement test suites; CNV QE does not duplicate them. Failure-path validation for subcomponent enablement and missing prerequisites (starting an OVS-DPDK-compatible VM when prerequisites are missing, for example no Performance Profile, is expected to be rejected; enablement failures are handled by the operator) is named existing coverage validated upstream; CNV QE does not duplicate it because it would require a deployment without a Performance Profile, consuming a dedicated lane for a single test.

- [ ] **Self-Validation Testing** — Should any of the new tests be included in the self-validation test package?
  - *Details:* Not applicable — OVS-DPDK requires special hardware, hugepages, and a dedicated lane, so it is not suitable for the self-validation package.

**Non-Functional**

- [ ] **Performance Testing** — Validates feature performance meets requirements (latency, throughput, resource usage)
  - *Details:* Not exercised in this plan — performance validation of the OVS-DPDK improvement is named existing coverage owned and tested by FDP (see Regression Testing).

- [ ] **Scale Testing** — Validates feature behavior under increased load and at production-like scale (e.g., large number of VMs, nodes, or concurrent operations)
  - *Details:* Not exercised in this plan — scale validation is named existing coverage owned and tested by FDP (see Regression Testing); inherited DRA allocation and live-migration parallelism limits are acknowledged in Section I.1.

- [ ] **Security Testing** — Verifies security requirements, RBAC, authentication, authorization, and vulnerability scanning
  - *Details:* Not applicable — the ticket commits no new security boundary; standard Kubernetes RBAC already governs subcomponent and ResourceClaim changes.

- [x] **Usability Testing** — Validates user experience and accessibility requirements
  - *Details:* Verify that an administrator can enable the subcomponent without custom node scripts.

- [ ] **Monitoring** — Does the feature require metrics and/or alerts?
  - *Details:* Not applicable — the ticket commits no feature-specific metrics or alerts.

**Integration & Compatibility**

- [x] **Compatibility Testing** — Ensures feature works across supported platforms, versions, guest operating systems (Linux, Windows, etc.), and configurations
  - *Details:* Validate IPv4 and IPv6 on the accelerated L2 network and compatibility of accelerated interfaces with pod, localnet, and user-space providers. Windows guests are not committed by the ticket and are excluded.

- [x] **Upgrade Testing** — Validates upgrade paths from previous versions, data migration, and configuration preservation
  - *Details:* Upgrade a cluster with a running accelerated VM from 5.1 to 5.2, verify no VM restart, and verify TCP connectivity returns after upgrade.

- [x] **Dependencies** — Blocked by deliverables from other components/products. Identify what we need from other teams before we can test.
  - *Details:* Testing depends on the DRA driver, vhost-user binding image, supported DPDK guest image, and the Performance Profile being available.

- [x] **Cross Integrations** — Does the feature affect other features or require testing by other teams? Identify the impact we cause.
  - *Details:* Accelerated networking integrates with DRA allocation, KubeVirt live migration, the OpenShift Virtualization subcomponent, and existing secondary networks. FDP owns performance validation and the driver enhancements for bonding, QoS, and MTU.

**Infrastructure**

- [ ] **Cloud Testing** — Does the feature require multi-cloud platform testing? Consider cloud-specific features.
  - *Details:* Not applicable — OVS-DPDK requires bare-metal hardware, and no cloud bare-metal platform is in scope.

#### **3. Test Environment**

- **Cluster Topology:** 3-master/3-worker bare-metal cluster; multi-worker topology required for cross-node and live-migration scenarios

- **OCP & OpenShift Virtualization Version(s):** OCP 5.2 with OpenShift Virtualization 5.2

- **CPU Virtualization:** VT-x (Intel) or AMD-V enabled; IOMMU enabled on worker nodes

- **Compute Resources:** Minimum per worker node: 32 physical CPUs, 64GB RAM, 1Gi hugepages, and CPU isolation suitable for OVS-DPDK

- **Special Hardware:** DPDK-capable physical NICs and dual-NUMA worker topology

- **Storage:** ocs-storagecluster-ceph-rbd-virtualization

- **Network:** OVN-Kubernetes, IPv4 and IPv6, with an OVS-DPDK-backed L2 secondary network and VLAN support

- **Required Operators:** OpenShift Virtualization, Node Tuning Operator, and NumaResources Operator/TopologyHints

- **Platform:** Bare metal

- **Special Configurations:** Performance Profile configured manually; IOMMU, CPU isolation, hugepages, OVS-DPDK, DRA driver, and automatic vhost-user binding registration enabled through the OpenShift Virtualization subcomponent

#### **3.1. Testing Tools & Frameworks**

- **Test Framework:** Standard

- **CI/CD:** Dedicated OVS-DPDK lane; standard shared lanes do not provide the required driver, hardware, and Performance Profile setup

- **Other Tools:** Supported DPDK guest image and PMD traffic application for the dedicated PMD validation cycle

#### **4. Entry Criteria**

The following conditions must be met before testing can begin:

- [ ] Requirements and design documents are **approved and merged**
- [ ] Test environment can be **set up and configured** (see Section II.3 - Test Environment)
- [ ] OCP 5.2 and OpenShift Virtualization 5.2 are confirmed
- [ ] DRA driver and vhost-user binding images are available and stable
- [ ] Performance Profile, IOMMU, CPU isolation, hugepages, and OVS-DPDK configuration are complete
- [ ] Supported DPDK guest image is available

#### **5. Risks**

**Timeline/Schedule**

- **Risk:** DRA driver, binding image, or dedicated hardware may not be ready before GA test execution.
  - **Mitigation:** Track readiness in CNV-88856, begin environment provisioning immediately, and prioritize P0 deployment, connectivity, migration, upgrade, and PMD scenarios.
  - *Estimated impact on schedule:* Late readiness delays all accelerated-network validation.
  - *Sign-off:* [Name/Date]

**Test Coverage**

- **Risk:** UI and documentation scope remain unresolved, and bonding, QoS, and performance/scale validation rely on FDP coverage.
  - **Mitigation:** Record the product decisions before approval and keep bonding, QoS, and performance/scale as named existing coverage owned by FDP (see Test Strategy, Regression Testing).
  - *Areas with reduced coverage:* UI and documentation publishing.
  - *Sign-off:* [Name/Date]

**Test Environment**

- **Risk:** DPDK-capable NICs, dual-NUMA workers, IOMMU, CPU isolation, hugepages, and multi-node capacity may be unavailable or insufficient.
  - **Mitigation:** Reserve the dedicated bare-metal lane early and validate worker prerequisites before each cycle.
  - *Missing resources or infrastructure:* Dedicated bare-metal workers with DPDK-capable NICs and allocatable accelerated devices.
  - *Sign-off:* [Name/Date]

**Untestable Aspects**

- **Risk:** In-guest PMD behavior may vary with the guest image, driver, and application version.
  - **Mitigation:** Use the supported DPDK guest image and a named PMD application, and record the validated image and application versions.
  - *Alternative validation approach:* If the preferred PMD application is unavailable, validate with the supported testpmd workload supplied for the lane.
  - *Sign-off:* [Name/Date]

**Resource Constraints**

- **Risk:** QE may lack sufficient OVS-DPDK, DRA, and performance-analysis capacity.
  - **Mitigation:** Pair network QE with FDP and DevOps experts for environment bring-up and the dedicated PMD validation cycle.
  - *Current capacity gaps:* OVS-DPDK DRA environment operation and PMD performance analysis.
  - *Sign-off:* [Name/Date]

**Dependencies**

- **Risk:** FDP driver enhancements and performance deliverables may change bonding, QoS, MTU, or expected performance behavior late in the cycle.
  - **Mitigation:** Integrate early FDP builds, track interface changes in CNV-88856, and rerun affected scenarios after each delivery.
  - *Dependent teams or components:* Fast Datapath, DRA driver, OpenShift Virtualization operator, and KubeVirt network binding teams.
  - *Sign-off:* [Name/Date]

---

### **III. Test Scenarios & Traceability**

- **[REQ-VIRTSTRAT-639-01]** — As a VM owner, I want an OVS-DPDK VLAN attachment, so that my VM can use accelerated L2 networking
  - *Test Scenario:* **TS-01** [Tier 2]: [EXISTING_COVERAGE] Verify TCP connectivity between two VMs with OVS-DPDK attachments — covered by existing test test_basic_connectivity
    - *Priority:* P0 [TP]
  - *Test Scenario:* **TS-02** [Tier 2]: Create a VM with an OVS-DPDK VLAN attachment and verify it starts and exchanges TCP traffic
    - *Priority:* P0 [TP]

- **[REQ-VIRTSTRAT-639-02]** — As a VM owner, I want live migration with bounded stun time, so that maintenance does not disrupt my service
  - *Test Scenario:* **TS-03** [Tier 2]: [EXISTING_COVERAGE] Verify an active TCP connection remains available after OVS-DPDK live migration — covered by existing test test_connectivity_is_preserved_during_live_migration
    - *Priority:* P0 [TP]
  - *Test Scenario:* **TS-04** [Tier 2]: Measure OVS-DPDK live-migration stun time and verify it is no greater than five seconds
    - *Priority:* P0 [TP]

- **[REQ-VIRTSTRAT-639-03]** — As a VM owner, I want upgrade from 5.1 to 5.2 without a VM restart, so that maintenance preserves my workload
  - *Test Scenario:* **TS-05** [Tier 2]: Upgrade a cluster with a running OVS-DPDK VM and verify the VM remains running and regains TCP connectivity without restart; after the upgrade, live-migrate the VM and verify the migration completes with an active TCP session (the ticket requires subsequent upgrades through live migration, so the upgrade must not leave the VM un-migratable)
    - *Priority:* P0

- **[REQ-VIRTSTRAT-639-04]** — As a VM owner, I want accelerated and other network-provider interfaces on one VM, so that each workload uses the intended network
  - *Test Scenario:* **TS-06** [Tier 2]: [EXISTING_COVERAGE] Verify traffic stays within its own VLAN on a VM with two OVS-DPDK interfaces — covered by existing test test_no_connectivity_across_vlans
    - *Priority:* P1 [TP]
  - *Test Scenario:* **TS-07** [Tier 2]: Start a VM with pod, localnet, and user-space interfaces and verify traffic uses the intended interface for each network
    - *Priority:* P1 [TP]

- **[REQ-VIRTSTRAT-639-05]** — As a VM owner, I want VMs on different worker nodes to communicate, so that accelerated networking is not limited to one host
  - *Test Scenario:* **TS-08** [Tier 2]: Establish TCP connectivity between two VMs with OVS-DPDK attachments on the same worker node and on different worker nodes
    - *Priority:* P0 [TP]

- **[REQ-VIRTSTRAT-639-06]** — As a VM owner, I want configurable MTU and jumbo frames, so that my workload can use its required packet size
  - *Test Scenario:* **TS-09** [Tier 2]: Exchange 1500-byte (default) payloads and the largest jumbo payload the lab supports (up to the 9126-byte maximum defined by the ticket) and verify each is delivered without fragmentation; validation of the full 9126-byte boundary is deferred (see Test Limitations)
    - *Priority:* P1 [TP]

- **[REQ-VIRTSTRAT-639-07]** — As a VM owner, I want PMD applications inside the guest, so that existing packet-processing software works over the accelerated attachment
  - *Test Scenario:* **TS-10** [Tier 2]: Run a PMD application inside a guest VM and verify it exchanges traffic over the OVS-DPDK vhost-user interface
    - *Priority:* P0

- **[REQ-VIRTSTRAT-639-08]** — As a cluster administrator, I want operator-based deployment with automatic binding registration, so that I can enable OVS-DPDK without custom scripts
  - *Test Scenario:* **TS-11** [Tier 2]: Enable the OVS-DPDK subcomponent and verify the vhost-user binding plugin is registered without a separate manual step
    - *Priority:* P0

---

### **IV. Sign-off and Approval**

This Software Test Plan requires sign-off from at least one person per function:

- Feature Owner: Orel Misan (@orelmisan)
- Quality Owner: Ruth Netser (@rnetser)
- Product Manager: Ronen Sde-Or (@ronensdeor)
