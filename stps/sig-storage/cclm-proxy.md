# Openshift-virtualization-tests Test plan

## **Multiplex CCLM traffic - Quality Engineering Plan**

### **Metadata & Tracking**

- **Enhancement(s):** [VEP 192: Decentralized Live Migration LM network proxy support](https://github.com/kubevirt/enhancements/issues/192)
- **Feature Tracking:** N/A — no parent feature is set in Jira
- **Epic Tracking:** [CNV-90642](https://redhat.atlassian.net/browse/CNV-90642)
- **Feature Maturity:**
  - DP: CNV v5.1.0
  - TP: CNV v5.1.0
  - GA: CNV v5.2.0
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

OpenShift Virtualization can migrate running virtual machines between clusters through a proxy-based CCLM path. Administrators can configure distinct in-cluster and cross-cluster migration networks, and only the proxies require addresses on the cross-cluster network. Migration channels are multiplexed over a single inter-cluster endpoint, reducing static IP allocation and allowing exposure through a Service, Ingress, or Route. Existing in-cluster migration behavior is preserved, and the feature targets GA in CNV v5.2.0.

---

### **I. Motivation and Requirements Review (QE Review Guidelines)**

#### **1. Requirement & User Story Review Checklist**

- [x] **Review Requirements**
  - *List the key D/S requirements reviewed:*
    - Proxy-based CCLM is supported for a two-cluster OpenShift Virtualization release on KubeVirt v1.10.
    - The product separates inter-cluster migration configuration from cross-cluster.
    - The cross-cluster network footprint can be reduced without DHCP or address-exclusion automation.
    - The inter-cluster path supports flexible single-port exposure and local-cluster trust boundaries.
    - Concurrency, proxy overhead, regression behavior, and release documentation are part of the downstream commitment.

- [x] **Understand Value and Customer Use Cases**
  - *Describe the feature's value to customers:* Customers with limited static IP space can connect clusters for live migration without allocating addresses for every virt-handler or automating exclusion ranges.
  - *List the customer use cases identified:*
    - As a cluster administrator, I want to configure a cross-cluster migration network with only a small static address pool.
    - As a cluster administrator, I want to define separate in-cluster and cross-cluster migration networks.
    - As a virtual machine owner, I want a running virtual machine to migrate between clusters without reboot or data loss.

- [x] **Testability**
  - *Note any requirements that are unclear or untestable:* None. The performance criterion needs an agreed baseline and measurement window before execution.

- [x] **Acceptance Criteria**
  - *List the acceptance criteria:*
    - A cluster administrator can configure distinct in-cluster and cross-cluster migration networks, and existing in-cluster migrations continue to behave as before.
    - A running virtual machine migrates between clusters over the proxy datapath without reboot, and data written before the migration is intact afterward.
    - CCLM traffic uses the configured cross-cluster migration network and stays separate from in-cluster migration traffic.
    - Connecting two clusters for CCLM requires only a small static address pool on the cross-cluster network, with no DHCP or address-exclusion automation.
    - Cross-cluster migration traffic is reachable through a single inter-cluster port exposed as a Service, Ingress, or Route.
    - Cross-cluster migration uses the local cluster's TLS trust, and an unauthorized peer is rejected.
    - An invalid migration or proxy configuration is rejected with an actionable error before a migration starts.
    - Five concurrent migrations per cluster complete without instability, and proxy overhead is measured against an agreed baseline and documented.
    - User-facing documentation and a release note describe the supported configuration, prerequisites, and the reduced static-IP allocation requirement.

- [x] **Non-Functional Requirements (NFRs)**
  - *List applicable NFRs and their targets:*
    - Monitoring: no new alert or metric.
    - Observability: implementation metrics are available for performance analysis, but no user-facing alert threshold is specified.
    - UI: no UI.
    - Performance: measure proxy overhead against an agreed baseline for a representative migration.
    - Scalability: five concurrent migrations per cluster complete without instability.
    - Security: local-cluster TLS trust is used for virt-handler-to-proxy communication, and unauthorized peers are rejected.
    - Usability: configuration errors are actionable, and documentation states prerequisites and supported endpoints.
    - Downtime: migrated workloads do not reboot and written data remains present.
    - Connectivity: one inter-cluster port works through Service, Ingress, and Route exposure.
    - Portability: bare-metal two-cluster CCLM is the initial target; other platforms are not named by the ticket.
    - Documentation: upstream user guide, downstream migration documentation, and release note are required.
  - *Note any NFRs not covered and why:* Multi-cloud and long-duration soak coverage are not named by the ticket and are not planned in this cycle.

#### **2. Feature Limitations**

- **Five concurrent migrations per cluster**
  - The configured concurrency limit is five CCLM migrations per cluster.
  - *Sign-off:* sign-off Jenia Peimer / 20.12.2026

#### **3. Technology and Design Review**

- [x] **Developer Handoff/QE Kickoff**
  - *Key takeaways and concerns:* The approved VEP and upstream implementation review define separate migration and cross-cluster networks, proxy address selection, a single inter-cluster endpoint, TLS handling, and proxy metrics. No dated QE kickoff meeting is recorded in Jira, so technical review relies on the VEP and merged implementation discussion.

- [x] **Technology Challenges**
  - *List identified challenges:*
    - Reproducing a two-cluster topology with distinct migration networks and static addresses.
    - Validating Service, Ingress, and Route exposure without hiding proxy-specific failures.
    - Measuring proxy overhead with a stable workload and baseline.
    - Testing failure paths without corrupting an active migration.
  - *Impact on testing approach:* Tests need a dedicated two-cluster lane, explicit endpoint mode selection, and pre-migration workload markers.

- [x] **API Extensions**
  - *List new or modified APIs:* User-facing migration configuration now supports distinct in-cluster and cross-cluster networks, and proxy datapath selection. HCO API extended: 'liveMigrationConfig.crossClusterNetwork' and 'liveMigrationConfig.decentralizedLiveMigrationDatapath'
  - *Testing impact:* Verify accepted configurations roll out successfully, invalid combinations are rejected with actionable errors, and existing in-cluster migration remains available.

- [x] **Test Environment Needs**
  - *See environment requirements in Section II.3 and testing tools in Section II.3.1*

- [x] **Topology Considerations**
  - *Describe topology requirements:* Two connected OpenShift clusters, each with an in-cluster migration network and a shared cross-cluster migration network.
  - *Impact on test design:* Scenarios must validate both single-cluster behavior and the complete cross-cluster workflow, including endpoint exposure and workload continuity.

---

### **II. Software Test Plan (STP)**

#### **1. Scope of Testing**

This plan covers proxy-based CCLM configuration, address allocation, traffic separation, single-port endpoint exposure, TLS trust, workload continuity, concurrency, performance, failure handling, and upgrade persistence for CNV v5.2.0. It also verifies that existing in-cluster migration behavior remains unchanged. Documentation and release-note delivery is tracked by CNV-90645 and CNV-90649.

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
- **[P1]** As a cluster administrator, verify migration fails safely without workload corruption when the peer endpoint is unavailable.
- **[P1]** As a cluster administrator, verify configured migration and proxy settings survive a cluster upgrade.
- **[P1]** As a cluster administrator, verify five concurrent migrations per cluster complete without instability.
- **[P2]** As a cluster administrator, verify proxy overhead against an agreed baseline while the service remains stable.

**Out of Scope (Testing Scope Exclusions)**

- **Replacing the per-virt-handler IP-allocation approach**
  - *Rationale:* The alternative tracked by CNV-74345 is explicitly excluded by this epic.
  - *Sign-off (Quality Owner or Product Manager):* sign-off Jenia Peimer / 20.12.2026
- **Multi-cloud platform coverage**
  - *Rationale:* The ticket names a two-cluster CCLM workflow but does not require cloud-specific validation.
  - *Sign-off (Quality Owner or Product Manager):* sign-off Jenia Peimer / 20.12.2026

**Test Limitations**

- **Dedicated two-cluster proxy CCLM lane availability**
  - The intended lane may initially share infrastructure with the existing CCLM lane.
  - *Sign-off:* sign-off Jenia Peimer / 20.12.2026

- **Performance baseline definition**
  - The ticket requires proxy-overhead measurement but does not define the baseline workload or threshold.
  - *Sign-off:* sign-off Jenia Peimer / 20.12.2026

#### **2. Test Strategy**

**Functional**

- [x] **Functional Testing** — Validates that the feature works according to specified requirements and user stories
  - *Details:* Cover network configuration, proxy CCLM workflow, static address use, endpoint exposure, TLS, and failure handling.

- [x] **Automation Testing** — Confirms test automation plan is in place for CI and regression coverage (all tests are expected to be automated)
  - *Details:* Keep upstream unit tests as the implementation gate, automate Tier 2 scenarios in the CNV pytest suite, and run the five-migration and performance scenarios in a dedicated extended cycle.

- [x] **Regression Testing** — Verifies that new changes do not break existing functionality
  - *Details:* Configure the proxy datapath and run the existing CCLM pytest suite and in-cluster live-migration suites in the CNV pytest suite.

- [ ] **Self-Validation Testing** — Should any of the new tests be included in the self-validation test package?
  - *Details:* Not applicable; proxy CCLM requires a two-cluster topology and is not a fast standalone cluster health check.

**Non-Functional**

- [x] **Performance Testing** — Validates feature performance meets requirements (latency, throughput, resource usage)
  - *Details:* Measure migration duration, throughput, transferred bytes, and proxy resource use against an agreed direct-path baseline.

- [x] **Scale Testing** — Validates feature behavior under increased load and at production-like scale (e.g., large number of VMs, nodes, or concurrent operations)
  - *Details:* Validate the configured limit of five concurrent migrations per cluster and confirm stability after completion.

- [x] **Security Testing** — Verifies security requirements, RBAC, authentication, authorization, and vulnerability scanning
  - *Details:* Verify local-cluster TLS trust, reject an unauthorized peer, and confirm no migration channel is exposed without the intended trust path.

- [x] **Usability Testing** — Validates user experience and accessibility requirements
  - *Details:* Verify actionable messages for invalid configuration; documentation and release-note delivery is tracked by CNV-90645 and CNV-90649.

- [ ] **Monitoring** — Does the feature require metrics and/or alerts?
  - *Details:* Not required by the Jira acceptance criteria; implementation metrics are available for performance analysis but no alert threshold is specified.

**Integration & Compatibility**

- [x] **Compatibility Testing** — Ensures feature works across supported platforms, versions, and configurations
  - *Details:* N/A

- [x] **Upgrade Testing** — Validates upgrade paths from previous versions, data migration, and configuration preservation
  - *Details:* Preserve configured migration, cross-cluster network, and proxy settings across an upgrade and confirm the configured CCLM path remains available without manual reconfiguration.

- [ ] **Dependencies** — Blocked by deliverables from other components/products. Identify what we need from other teams before we can test.
  - *Details:* No additional team delivery is blocking test execution; implementation is merged and remaining test work is scheduled.

- [x] **Cross Integrations** — Does the feature affect other features or require testing by other teams? Identify the impact we cause.
  - *Details:* Confirm interaction with cluster networking endpoint types.

**Infrastructure**

- [ ] **Cloud Testing** — Does the feature require multi-cloud platform testing? Consider cloud-specific features.
  - *Details:* Not applicable; 

#### **3. Test Environment**

- **Cluster Topology:** Two connected OpenShift clusters, each 3-master/3-worker

- **OCP & OpenShift Virtualization Version(s):** OCP v5.2.0 with OpenShift Virtualization CNV v5.2.0

- **CPU Virtualization:** VT-x (Intel) or AMD-V enabled

- **Compute Resources:** Minimum per worker node: 8 vCPUs, 64GB RAM

- **Special Hardware:** N/A

- **Storage:** ocs-storagecluster-ceph-rbd-virtualization

- **Network:** OVN-Kubernetes, IPv4, distinct in-cluster and cross-cluster migration networks, static cross-cluster addresses

- **Required Operators:** OpenShift Virtualization

- **Platform:** Bare metal

- **Special Configurations:** Proxy datapath and cross-cluster migration network enabled; Service, Ingress, or Route exposure configured per scenario

#### **3.1. Testing Tools & Frameworks**

- **Test Framework:** Standard

- **CI/CD:** Dedicated or shared CCLM lane that toggles the proxy configuration

- **Other Tools:** Standard performance collection tooling

#### **4. Entry Criteria**

- [ ] Requirements and design documents are **approved and merged**
- [ ] Test environment can be **set up and configured** (see Section II.3 - Test Environment)
- [ ] Target build contains the merged proxy CCLM implementation
- [ ] Performance baseline, workload, and collection window are agreed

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

- **Risk:** Concurrent-migration and performance scenarios need exclusive lane time and may compete with release testing.
  - **Mitigation:** Schedule extended cycles after P0 and P1 functional scenarios pass.
  - *Current capacity gaps:* Extended-cycle scheduling and performance-analysis capacity
  - *Sign-off:* Jenia Peimer / 20.12.2026

**Dependencies**

- **Risk:** The performance-baseline owner may not define the workload and collection window before test execution.
  - **Mitigation:** Request the baseline definition with the P0 scenario results and track it in the performance-analysis workstream.
  - *Dependent teams or components:* Performance analysis
  - *Sign-off:* Jenia Peimer / 20.12.2026

---

### **III. Test Scenarios & Traceability**

- **[CNV-90642]** — As a cluster administrator, I want proxy-based CCLM workflows that preserve workloads
  - *Test Scenario:* **TS-01**: [Tier 2] Verify proxy CCLM preserves workload using static addresses
    - *Priority:* P0
  - *Test Scenario:* **TS-02**: [Tier 2] Verify single-port Service, Ingress, and Route exposure
    - *Priority:* P0

- **[CNV-90642]** — As a cluster administrator, I want local migration and proxy configuration validated
  - *Test Scenario:* **TS-03**: [Tier 1] Verify in-cluster migration with distinct networks
    - *Priority:* P0
  - *Test Scenario:* **TS-05**: [Tier 1] Verify invalid proxy configuration rejection
    - *Priority:* P0

- **[CNV-90642]** — As a cluster administrator, I want CCLM security and failure behavior validated
  - *Test Scenario:* **TS-06**: [Tier 2] Verify TLS security and peer rejection
    - *Priority:* P1
  - *Test Scenario:* **TS-07**: [Tier 2] Verify safe failure when endpoint unavailable
    - *Priority:* P1

- **[CNV-90642]** — As a cluster administrator, I want configured migration state preserved across upgrades
  - *Test Scenario:* **TS-08**: [Tier 2] Verify proxy and migration configuration survive upgrade
    - *Priority:* P1

- **[CNV-90642]** — As a cluster administrator, I want high-cost stability and overhead validated
  - *Test Scenario:* **TS-09**: [Tier 3] Verify five concurrent proxy migrations
    - *Priority:* P1
  - *Test Scenario:* **TS-10**: [Tier 3] Measure proxy throughput and stability
    - *Priority:* P2

---

### **IV. Sign-off and Approval**

This Software Test Plan requires sign-off from at least one person per function:

- Feature Owner: Alexander Wels @awels
- Quality Owner: Jenia Peimer @jpeimer
- Product Manager: Peter Lauterbach @peterclauterbach

