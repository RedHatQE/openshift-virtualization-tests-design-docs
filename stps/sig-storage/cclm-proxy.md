# Openshift-virtualization-tests Test plan

## **Multiplex CCLM traffic - Quality Engineering Plan**

### **Metadata & Tracking**

- **Enhancement(s):** [VEP 192: Decentralized Live Migration LM network proxy support](https://github.com/kubevirt/enhancements/issues/192)
- **Feature Tracking:** N/A — no parent feature is set in Jira
- **Epic Tracking:** [CNV-90642](https://redhat.atlassian.net/browse/CNV-90642)
- **Feature Maturity:**
  - DP: CNV v5.1.0
  - TP: CNV v5.2.0
  - GA: CNV v5.3.0
- **QE Owner(s):** Jenia Peimer @jpeimer
- **Owning SIG:** sig-storage
- **Participating SIGs:** None — single-SIG feature
- **Child STPs:** None — single-SIG feature

**Document Conventions (if applicable):**

- **CCLM:** Cross-cluster live migration
- **Proxy datapath:** The configured migration mode that forwards CCLM traffic through synchronization-controller proxies
- **In-cluster migration network:** The network used for live migration within one cluster
- **Cross-cluster migration network:** The network that connects participating clusters for CCLM
- **Single-port endpoint:** A Service, Ingress, or Route that exposes the inter-cluster migration path on one port

### **Feature Overview**

OpenShift Virtualization can migrate running virtual machines between clusters through a proxy-based CCLM path. Administrators can configure distinct in-cluster and cross-cluster migration networks, and only the proxies require addresses on the cross-cluster network. Migration channels are multiplexed over a single inter-cluster endpoint, reducing static IP allocation and allowing exposure through a Service, Ingress, or Route. Existing in-cluster migration behavior is preserved, and the feature targets GA in CNV v5.3.0.

---

### **I. Motivation and Requirements Review (QE Review Guidelines)**

#### **1. Requirement & User Story Review Checklist**

- [x] **Review Requirements**
  - *List the key D/S requirements reviewed:*
    - Proxy-based CCLM is supported for a two-cluster OpenShift Virtualization release on KubeVirt v1.10.
    - The product separates inter-cluster migration configuration from cross-cluster.
    - The cross-cluster network footprint can be reduced without DHCP or address-exclusion automation.
    - The inter-cluster path supports flexible single-port exposure and local-cluster trust boundaries.
    - Five concurrent CCLM migrations per cluster complete without instability.
    - Proxy-overhead measurement is a downstream commitment (owned by the dedicated performance team; out of scope for this STP).
    - Existing in-cluster migration behavior is preserved (regression testing).
    - Release documentation and a release note describe the supported configuration and prerequisites.

- [x] **Understand Value and Customer Use Cases**
  - *Describe the feature's value to customers:* Customers with limited static IP space can connect clusters for live migration without allocating addresses for every virt-handler or automating exclusion ranges.
  - *List the customer use cases identified:*
    - As a cluster administrator, I want to configure a cross-cluster migration network with only a small static address pool.
    - As a cluster administrator, I want to define separate in-cluster and cross-cluster migration networks.
    - As a virtual machine owner, I want a running virtual machine to migrate between clusters without reboot or data loss.

- [x] **Testability**
  - *Note any requirements that are unclear or untestable:* None — all requirements this STP covers are testable and unambiguous. Proxy-overhead measurement needs an agreed baseline and measurement window, but performance testing is out of scope for this STP.

- [x] **Acceptance Criteria**
  - *List the acceptance criteria:*
    - A cluster administrator can configure distinct in-cluster and cross-cluster migration networks, and existing in-cluster migrations continue to behave as before.
    - A running virtual machine migrates between clusters over the proxy datapath without reboot, and data written before the migration is intact afterward.
    - CCLM traffic uses the configured cross-cluster migration network and stays separate from in-cluster migration traffic.
    - When a dedicated cross-cluster migration network is configured (`crossClusterNetwork` set), connecting two clusters for CCLM requires only a small static address pool on that network, with no DHCP or address-exclusion automation, and peer proxy traffic uses the `crosscluster0` interface.
    - When no cross-cluster migration network is configured (`crossClusterNetwork` unset), cross-cluster migration traffic travels over the pod network and is reachable through a single inter-cluster port exposed as a Service, Ingress, or Route.
    - Cross-cluster migration uses the local cluster's TLS trust, and an unauthorized peer is rejected.
    - An invalid migration or proxy configuration is rejected with an actionable error before a migration starts.
    - Five concurrent migrations per cluster complete without instability.
    - User-facing documentation and a release note describe the supported configuration, prerequisites, and the reduced static-IP allocation requirement.

- [x] **Non-Functional Requirements (NFRs)**
  - *List applicable NFRs and their targets:*
    - Monitoring: no new user-facing alert or metric is introduced.
    - Observability: no new user-facing alert or metric is introduced.
    - UI: This feature is configured through HCO API fields with no dedicated UI surface. Whether UI testing adds customer value is a PM/UX determination; pending that input, no UI testing is planned.
    - Scalability: five concurrent migrations per cluster complete without instability.
    - Security: local-cluster TLS trust is used for virt-handler-to-proxy communication, and unauthorized peers are rejected.
    - Usability: configuration errors are actionable, and documentation states prerequisites and supported endpoints.
    - Downtime: migrated workloads do not reboot and written data remains present.
    - Connectivity: one inter-cluster port works through Service, Ingress, and Route exposure.
    - Portability: bare-metal two-cluster CCLM is the initial target; other platforms are not named by the ticket.
    - Documentation: upstream user guide, downstream migration documentation, and release note are required.
  - *Note any NFRs not covered and why:* Performance (proxy-overhead measurement) should be owned by the dedicated team. Multi-cloud and long-duration soak coverage are not named by the ticket and are not planned in this cycle.

#### **2. Feature Limitations**

- **Five concurrent migrations per cluster**
  - The configured concurrency limit is five CCLM migrations per cluster.
  - *Sign-off:* sign-off Jenia Peimer / 20.12.2026

#### **3. Technology and Design Review**

- [x] **Developer Handoff/QE Kickoff**
  - *Key takeaways and concerns:* The approved VEP and upstream implementation review define separate migration and cross-cluster networks, proxy address selection, a single inter-cluster endpoint, and TLS handling. No dated QE kickoff meeting is recorded in Jira, so technical review relies on the VEP and merged implementation discussion.

- [x] **Technology Challenges**
  - *List identified challenges:*
    - Reproducing a two-cluster topology with distinct migration networks and static addresses.
    - Validating Service, Ingress, and Route exposure without hiding proxy-specific failures.
  - *Impact on testing approach:* Tests need a dedicated two-cluster lane, explicit endpoint mode selection, and pre-migration workload markers.

- [x] **API Extensions**
  - *List new or modified APIs:* The HCO `liveMigrationConfig` is extended with two user-facing fields:
    - **`liveMigrationConfig.crossClusterNetwork`** — selects the dedicated cross-cluster migration network. *Testing impact:* verify a valid value rolls out and routes peer traffic to `crosscluster0`; verify existing in-cluster migration is unaffected when it is unset.
    - **`liveMigrationConfig.decentralizedLiveMigrationDatapath`** — selects the proxy datapath (`Proxy` vs `Direct`). *Testing impact:* verify `Proxy` enables the proxy CCLM path and that invalid combinations (e.g., `crossClusterNetwork` set with a non-`Proxy` datapath) are rejected with an actionable error before migration starts.

- [x] **Test Environment Needs**
  - *See environment requirements in Section II.3 and testing tools in Section II.3.1*

- [x] **Topology Considerations**
  - *Describe topology requirements:* Two connected OpenShift clusters, each with an in-cluster migration network and a shared cross-cluster migration network.
  - *Impact on test design:* Scenarios must validate both single-cluster behavior and the complete cross-cluster workflow, including endpoint exposure and workload continuity.

---

### **II. Software Test Plan (STP)**

#### **1. Scope of Testing**

This plan covers proxy-based CCLM configuration, address allocation, traffic separation, single-port endpoint exposure, TLS trust, workload continuity, concurrency, configuration and peer-trust rejection, and upgrade persistence for CNV v5.1.0. It also verifies that existing in-cluster migration behavior remains unchanged. Documentation and release-note delivery is tracked by CNV-90645 and CNV-90649.

**Testing Goals**

**Priority Levels:**
- **P0**: Blocks GA - must be complete before release
- **P1**: High priority - required for full feature coverage
- **P2**: Nice-to-have - can be deferred if timeline constraints exist

- **[P0]** As a cluster administrator, verify a running VM migrates between clusters through the proxy datapath without reboot or data loss.
- **[P0]** As a cluster administrator, verify distinct in-cluster and cross-cluster migration networks preserve existing in-cluster migration behavior.
- **[P0]** As a cluster administrator, verify multiplexed migration channels remain reachable through one Service, Ingress, or Route port.
- **[P0]** As a cluster administrator, verify invalid proxy configurations are rejected with actionable errors before migration starts.
- **[P1]** As a cluster administrator, verify local-cluster TLS trust is used and unauthorized peers are rejected.
- **[P1]** As a cluster administrator, verify configured migration and proxy settings survive a cluster upgrade.
- **[P1]** As a cluster administrator, verify five concurrent migrations per cluster complete without instability.

**Out of Scope (Testing Scope Exclusions)**

- **Replacing the per-virt-handler IP-allocation approach**
  - *Rationale:* The alternative tracked by CNV-74345 is explicitly excluded by this epic.
  - *Sign-off (Quality Owner or Product Manager):* sign-off Jenia Peimer / 20.12.2026
- **Multi-cloud platform coverage**
  - *Rationale:* The ticket names a two-cluster CCLM workflow but does not require cloud-specific validation.
  - *Sign-off (Quality Owner or Product Manager):* sign-off Jenia Peimer / 20.12.2026
- **Performance and proxy-overhead measurement**
  - *Rationale:* Proxy-overhead and throughput measurement should be owned by the dedicated team; this STP performs no performance testing.
  - *Sign-off (Quality Owner or Product Manager):* sign-off Jenia Peimer / 20.12.2026

**Test Limitations**

- **Dedicated two-cluster proxy CCLM lane availability**
  - The intended lane may initially share infrastructure with the existing CCLM lane.
  - *Sign-off:* sign-off Jenia Peimer / 20.12.2026

#### **2. Test Strategy**

**Functional**

- [x] **Functional Testing** — Validates that the feature works according to specified requirements and user stories
  - *Details:* Cover network configuration, proxy CCLM workflow, static address use, endpoint exposure, TLS, and rejection of invalid configuration and untrusted peers.

- [x] **Automation Testing** — Confirms test automation plan is in place for CI and regression coverage (all tests are expected to be automated)
  - *Details:* Keep upstream unit tests as the implementation gate, automate Tier 2 scenarios in the CNV pytest suite, and run the five-migration concurrency scenario in a dedicated extended cycle.

- [x] **Regression Testing** — Verifies that new changes do not break existing functionality
  - *Details:* Configure the proxy datapath and run the existing CCLM pytest suite and in-cluster live-migration suites in the CNV pytest suite.

- [ ] **Self-Validation Testing** — Should any of the new tests be included in the self-validation test package?
  - *Details:* Not applicable; proxy CCLM requires a two-cluster topology and is not a fast standalone cluster health check.

**Non-Functional**

- [ ] **Performance Testing** — Validates feature performance meets requirements (latency, throughput, resource usage)
  - *Details:* Out of scope for this QE team — proxy-overhead and throughput measurement should be owned by the dedicated team.

- [x] **Scale Testing** — Validates feature behavior under increased load and at production-like scale (e.g., large number of VMs, nodes, or concurrent operations)
  - *Details:* Validate the configured limit of five concurrent migrations per cluster and confirm stability after completion.

- [x] **Security Testing** — Verifies security requirements, RBAC, authentication, authorization, and vulnerability scanning
  - *Details:* Verify local-cluster TLS trust, reject an unauthorized peer, and confirm no migration channel is exposed without the intended trust path.

- [x] **Usability Testing** — Validates user experience and accessibility requirements
  - *Details:* Verify actionable messages for invalid configuration; documentation and release-note delivery is tracked by CNV-90645 and CNV-90649.

- [ ] **Monitoring** — Does the feature require metrics and/or alerts?
  - *Details:* Not required by the Jira acceptance criteria.

**Integration & Compatibility**

- [x] **Compatibility Testing** — Ensures feature works across supported platforms, versions, and configurations
  - *Details:* N/A — the initial target is a bare-metal two-cluster topology on a single CNV version; no cross-platform or cross-version matrix is named by the ticket.

- [x] **Upgrade Testing** — Validates upgrade paths from previous versions, data migration, and configuration preservation
  - *Details:* Preserve configured migration, cross-cluster network, and proxy settings across an upgrade and confirm the configured CCLM path remains available without manual reconfiguration.

- [x] **Dependencies** — Blocked by deliverables from other components/products. Identify what we need from other teams before we can test.
  - *Details:* MTV (Migration Toolkit for Virtualization) is the migration orchestrator for CCLM — it reads the target cluster's `status.synchronizationAddresses` and sets `connectURL` on the source migration to drive the cross-cluster migration.

- [x] **Cross Integrations** — Does the feature affect other features or require testing by other teams? Identify the impact we cause.
  - *Details:* Confirm interaction with cluster networking endpoint types.

**Infrastructure**

- [ ] **Cloud Testing** — Does the feature require multi-cloud platform testing? Consider cloud-specific features.
  - *Details:* Not applicable.

#### **3. Test Environment**

- **Cluster Topology:** Two connected OpenShift clusters, each 3-master/3-worker

- **OCP & OpenShift Virtualization Version(s):** OCP v5.1.0 with OpenShift Virtualization v5.1.0

- **CPU Virtualization:** VT-x (Intel) or AMD-V enabled

- **Compute Resources:** Minimum per worker node: 8 vCPUs, 64GB RAM

- **Special Hardware:** N/A

- **Storage:** ocs-storagecluster-ceph-rbd-virtualization

- **Network:** OVN-Kubernetes, IPv4. Two configurations are exercised because exposure depends on the cross-cluster network mode:
  - **Configuration A (exposure mode, `crossClusterNetwork` unset):** peer proxy traffic on the pod network exposed through a Service and Ingress/Route; an optional distinct in-cluster migration network carries virt-handler ↔ proxy traffic.
  - **Configuration B (dedicated-network mode, `crossClusterNetwork` set):** distinct in-cluster and cross-cluster migration networks with a small static cross-cluster address pool; peer proxy traffic uses the `crosscluster0` interface (no Ingress or Route).

- **Required Operators:** OpenShift Virtualization; MTV (Migration Toolkit for Virtualization) deployed on a cluster in the lane to orchestrate CCLM (no new MTV build required)

- **Platform:** Bare metal

- **Special Configurations:** Proxy datapath enabled (`decentralizedLiveMigrationDatapath: Proxy`). Configuration A uses `crossClusterNetwork` unset with Service, Ingress, or Route exposure per scenario; Configuration B uses `crossClusterNetwork` set with peer traffic on `crosscluster0`

#### **3.1. Testing Tools & Frameworks**

- **Test Framework:** Standard

- **CI/CD:** Dedicated or shared CCLM lane that toggles the proxy configuration

- **Other Tools:** N/A — no extra tooling needed

#### **4. Entry Criteria**

- [x] Requirements and design documents are **approved and merged**
- [x] Test environment can be **set up and configured** (see Section II.3 - Test Environment)
- [x] Target build contains the merged proxy CCLM implementation

#### **5. Risks**

**Timeline/Schedule**

- **Risk:** Test automation remains after the upstream implementation merge and may not finish before code freeze.
  - **Mitigation:** Prioritize P0 workflow and configuration scenarios first; reuse the existing CCLM suite for baseline assertions.
  - *Estimated impact on schedule:* 1-2 weeks if the dedicated lane is delayed
  - *Sign-off:* Jenia Peimer / 20.12.2026

**Test Coverage**

- **Risk:** The Jira ticket has no linked implementation PR, so code-level traceability relies on repository search and the VEP rather than a PR diff.
  - **Mitigation:** Trace the checked-out implementation symbols and validate every acceptance criterion against a scenario or documented exclusion.
  - *Areas with reduced coverage:* PR-specific regression impact
  - *Sign-off:* Jenia Peimer / 20.12.2026

**Test Environment**

- **Risk:** A two-cluster lane with distinct migration networks and static addresses may not be available on demand.
  - **Mitigation:** Share the existing CCLM lane initially and add a configuration toggle for proxy mode.
  - *Missing resources or infrastructure:* Dedicated two-cluster proxy CCLM lane
  - *Sign-off:* Jenia Peimer / 20.12.2026

**Untestable Aspects**

- **Risk:** Every possible inter-cluster network topology cannot be reproduced in the available lab.
  - **Mitigation:** Test Service, Ingress, and Route exposure on the supported lane and document the tested topology.
  - *Alternative validation approach:* Use upstream unit and integration results for topologies outside the downstream lane.
  - *Sign-off:* Jenia Peimer / 20.12.2026

**Resource Constraints**

- **Risk:** Concurrent-migration scenarios need exclusive lane time and may compete with release testing.
  - **Mitigation:** Schedule extended cycles after P0 and P1 functional scenarios pass.
  - *Current capacity gaps:* Extended-cycle scheduling capacity
  - *Sign-off:* Jenia Peimer / 20.12.2026

**Dependencies**

- **Risk:** MTV (Migration Toolkit for Virtualization) must be deployed on one of the clusters in the two-cluster test lane to orchestrate CCLM. No new MTV code or build is required.
  - **Mitigation:** Include MTV deployment in environment setup.
  - *Dependent teams or components:* MTV (Migration Toolkit for Virtualization)
  - *Sign-off:* Jenia Peimer / 20.12.2026

---

### **III. Test Scenarios & Traceability**

- **[CNV-90642]** — As a cluster administrator, I want proxy-based CCLM workflows that preserve workloads
  - *Test Scenario:* **TS-01**: [Tier 2] In Configuration B (`crossClusterNetwork` set), migrate a running VM between clusters over the proxy datapath using the static `crosscluster0` address pool. Pass: the VM reaches Running on the target cluster without reboot (boot ID/uptime unchanged), `status.synchronizationAddresses` advertises the `crosscluster0` address, and a data marker written before migration is present and intact afterward.
    - *Priority:* P0
  - *Test Scenario:* **TS-02**: [Tier 2] In Configuration A (`crossClusterNetwork` unset), for each exposure type (Service, Ingress, and Route), migrate a VM between clusters over the single inter-cluster port. Pass: `status.synchronizationAddresses` advertises the Ingress/Route URL (or pod-network endpoint when no Ingress/Route is present), and the VM migrates to completion over that single port for each exposure type.
    - *Priority:* P0

- **[CNV-90642]** — As a cluster administrator, I want local migration and proxy configuration validated
  - *Test Scenario:* **TS-03**: [Tier 1] With distinct in-cluster and cross-cluster migration networks configured, run an in-cluster live migration. Pass: the in-cluster migration completes over the in-cluster migration network (`migration0`) with the VM Running, and existing in-cluster migration behavior is unchanged (no reboot, no data loss).
    - *Priority:* P0
  - *Test Scenario:* **TS-04**: [Tier 1] Apply an invalid proxy configuration (for example, `crossClusterNetwork` set while the datapath is `Direct` or unset). Pass: actionable error before any migration starts, and already-running VMs are unaffected.
    - *Priority:* P0

- **[CNV-90642]** — As a cluster administrator, I want CCLM security validated
  - *Test Scenario:* **TS-05**: [Tier 2] Perform CCLM between two trusted peers. Pass: the migration succeeds using the local cluster's TLS trust and the VM reaches Running on the target cluster with data intact.
    - *Priority:* P1
  - *Test Scenario:* **TS-06**: [Tier 2] Attempt CCLM against an unauthorized/untrusted peer. Pass: the peer is rejected at connection time, no migration channel is established, and the source VM is unaffected.
    - *Priority:* P1

- **[CNV-90642]** — As a cluster administrator, I want configured migration state preserved across upgrades
  - *Test Scenario:* **TS-07**: [Tier 2] Upgrade a cluster that has the proxy datapath, cross-cluster network, and in-cluster migration network configured. Pass: after the upgrade the `decentralizedLiveMigrationDatapath`, `crossClusterNetwork`, and `network` settings are preserved without manual reconfiguration, and a CCLM completes successfully post-upgrade.
    - *Priority:* P1

- **[CNV-90642]** — As a cluster administrator, I want high-cost stability validated
  - *Test Scenario:* **TS-08**: [Tier 3] Start five concurrent CCLM migrations on one cluster over the proxy datapath. Pass: all five migrations complete successfully, the synchronization controllers show no instability (no crashes or restarts), and each migrated VM is Running with data intact.
    - *Priority:* P1

---

### **IV. Sign-off and Approval**

This Software Test Plan requires sign-off from at least one person per function:

- Feature Owner: Alexander Wels @awels
- Quality Owner: Jenia Peimer @jpeimer
- Product Manager: Peter Lauterbach @peterclauterbach
