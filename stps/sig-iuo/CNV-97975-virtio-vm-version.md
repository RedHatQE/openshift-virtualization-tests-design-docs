# Openshift-virtualization-tests Test plan

## **Report virtio Version Per VM - Observability - Quality Engineering Plan**

### **Metadata & Tracking**

- **Enhancement(s):** [VEP #385: Guest Device Info Metrics](https://github.com/kubevirt/enhancements/blob/main/veps/sig-observability/385-guest-device-info/vep.md), [v1alpha2 minimum-build redesign](https://github.com/kubevirt/enhancements/pull/532)
- **Feature Tracking:** [VIRTSTRAT-658](https://redhat.atlassian.net/browse/VIRTSTRAT-658) — parent feature covering both the observability backend (CNV-97975, this STP's scope) and UI notifications (CNV-92050, out of scope here)
- **Epic Tracking:** [CNV-97975](https://redhat.atlassian.net/browse/CNV-97975)
- **Feature Maturity:**
  - DP: 5.1 (CNV v5.1.0; `observeVMStat` feature gate is alpha/Developer Preview — must be explicitly enabled by the cluster admin)
  - TP: N/A
  - GA: N/A
- **QE Owner(s):** Alex Barker (@albarker-rh)
- **Owning SIG:** sig-iuo (Install, Upgrade, Operators)
- **Participating SIGs:** sig-compute

**Document Conventions (if applicable):**

- **VMStatsCollector:** VEP #143's pipeline for collecting guest agent stats via virt-handler
- **Observability Controller:** kubevirt-observability-controller component that processes stats and emits Prometheus metrics

### **Feature Overview**

This feature enables fleet-wide visibility into VirtIO driver versions installed in Windows guest VMs.
Cluster administrators can query per-device driver information for every Windows VM through Prometheus
and identify which VMs are running drivers below the defined minimum build — without opening sessions to individual guest machines.
An alert notifies VM owners when any device is running a driver build number below the organization's
defined minimum. The minimum build numbers are configurable at runtime via a ConfigMap managed by HCO.
CNV ships a default `drivers.yaml` downstream so no manual ConfigMap creation is needed once the feature is enabled.

This is a Developer Preview feature in CNV v5.1.0 (DP: Feb 25, 2027, Feature Freeze: Nov 30, 2026).
Cluster admins must explicitly enable the `observeVMStat` alpha feature gate in the HyperConverged CR to activate driver metric collection.

---

### **I. Motivation and Requirements Review (QE Review Guidelines)**

This section documents the mandatory QE review process. The goal is to understand the feature's value,
technology, and testability before formal test planning.

#### **1. Requirement & User Story Review Checklist**

- [x] **Review Requirements**
  - *List the key D/S requirements reviewed:*
    - Windows VM VirtIO driver versions must be queryable from Prometheus per device per VM
    - An alert must fire when a Windows VM device has a VirtIO driver build number below the defined minimum
    - Driver minimum build numbers must be configurable at runtime via ConfigMap without rebuilding KubeVirt
    - Linux VMs must produce no device series and suffer no impact to other metrics
    - The feature is active after enabling the `observeVMStat` alpha feature gate; HCO ships a default `drivers.yaml` so no manual ConfigMap creation is needed once the gate is enabled

- [x] **Understand Value and Customer Use Cases**
  - *Describe the feature's value to customers:* Checking Windows VM driver versions currently
    requires opening sessions to individual VMs, which is impractical at scale. This feature enables
    proactive driver management across VM fleets, preventing driver-related issues from being
    diagnosed reactively.
  - *List the customer use cases identified:*
    - As a Windows VM owner, I want to know from the host side whether my guest has the right VirtIO driver version
    - As a cluster admin, I want to see the VirtIO version installed in each Windows VM via a metric so I can identify VMs needing updates
    - As a VM owner, I want an alert if any of my VMs have a driver older than the one provided by virtio-win.iso
    - As a vendor distributing KubeVirt, I want to ship supported driver version definitions for out-of-box alerting

- [x] **Testability**
  - *Note any requirements that are unclear or untestable:* All requirements are testable.
    The metric and alert are verifiable through standard Prometheus queries. The ConfigMap
    behavior is testable through standard Kubernetes API operations. Windows guest agent
    availability requires Windows VM test infrastructure.

- [x] **Acceptance Criteria**
  - *List the acceptance criteria:*
    - An alert is fired for every device of a Windows VM that has a VirtIO driver build number below the defined minimum
    - VirtIO driver versions are reported when querying VMStats of a Windows VM
    - The `kubevirt_vmi_guest_device_driver_build_number` metric carries correct labels (driver_name, driver_version, device_id, guest_os_version_id)
    - The `kubevirt_guest_device_driver_minimum_build_number` reference metric is populated from ConfigMap data
    - The recording rule `vmi:kubevirt_vmi_guest_device_driver_build_number:max` correctly identifies drivers below the minimum build number
    - Linux VMs produce no device series and do not affect existing metrics
  - *Note any gaps or missing criteria:* None

- [x] **Non-Functional Requirements (NFRs)**
  - *List applicable NFRs and their targets:*
    - Monitoring: New Prometheus metric, recording rule, and alert with runbook
    - Security: ConfigMap write requires admin namespace permission; metric does not introduce new exposure class beyond existing `kubevirt_vmi_guest_os_info`
    - Scalability: Series cardinality bounded at ~6-10 per Windows VM; Linux VMs contribute zero series
    - Performance: `guest-get-devices` uses 30-minute cache TTL; minimal impact on stats poll
  - *Note any NFRs not covered and why:*
    - Usability: N/A — deferred to CNV-92050, which carries its own STP; this STP covers the observability backend only
    - Documentation: Metric and alert documentation is owned by the doc team under CNV-97845 and CNV-97849; no QE documentation deliverables for this STP
    - Portability: N/A — feature is platform-independent

#### **2. Known Limitations**

The limitations are documented to ensure alignment between development, QA, and product teams.
The following are confirmed product constraints accepted before testing begins.

- **Windows-only:** The `guest-get-devices` command is Windows-only. Linux ships VirtIO drivers in-kernel and does not expose per-device info through the guest agent. Linux VMs produce no device series.
  - *Sign-off:* [Name/Date — confirms awareness and acceptance of this limitation]

- **PCI devices only:** Only PCI devices are reported by the QEMU guest agent. Other device types (e.g., USB) are not surfaced.
  - *Sign-off:* [Name/Date — confirms awareness and acceptance of this limitation]

- **No in-guest driver updates:** KubeVirt does not manage in-guest software. The feature reports driver versions but does not update them.
  - *Sign-off:* [Name/Date — confirms awareness and acceptance of this limitation]

- **Existing VMs across upgrade:** VMs running during upgrade report no device data until live-migrated or restarted onto a new virt-launcher.
  - *Sign-off:* [Name/Date — confirms awareness and acceptance of this limitation]

- **No per-namespace/per-VM policy overrides:** Deferred; driver currency is a driver property, not a VM property.
  - *Sign-off:* [Name/Date — confirms awareness and acceptance of this limitation]

#### **3. Technology and Design Review**

- [x] **Developer Handoff/QE Kickoff**
  - *Key takeaways and concerns:*
    - Feature builds on VEP #143's VMStatsCollector pipeline
    - Four repos involved: kubevirt/kubevirt (data path), kubevirt/kubevirt-observability-controller (metrics/alerts), kubevirt/monitoring (runbook), kubevirt/hyperconverged-cluster-operator (ConfigMap creation/loader, feature gate enablement)
    - HCO enables VMStatsCollector via `kvExposedAlphaFGs` and adds `--enable-vmstats` to the observability controller deployment
    - ConfigMap `kubevirt-guest-device-drivers-config` is managed by HCO from the shipped `drivers.yaml`; it is optional upstream but CNV ships it by default for out-of-the-box alerting

- [x] **Technology Challenges**
  - *List identified challenges:*
    - Windows VM test infrastructure required for full end-to-end testing
    - Depends on CNV-93708 (VEP #143 VMStatsCollector) being available by default
  - *Impact on testing approach:* Tests requiring `guest-get-devices` response data need Windows VMs with QEMU guest agent installed and running

- [x] **API Extensions**
  - *List new or modified APIs:*
    - New user-facing ConfigMap: `kubevirt-guest-device-drivers-config` (schema version: v1alpha2), created and managed by the operator from the shipped `drivers.yaml`; cluster admins can inspect or override it
    - New Prometheus metrics, recording rule, and alert (all user-facing observability artifacts)
  - *Testing impact:* Tests must validate ConfigMap-driven reference metric population, metric label correctness, recording rule evaluation, and alert firing/resolution

- [x] **Test Environment Needs**
  - *See environment requirements in Section II.3 and testing tools in Section II.3.1*

- [x] **Topology Considerations**
  - *Describe topology requirements:* Feature is cluster-scoped and topology-independent. Standard 3-master/3-worker bare-metal topology is sufficient.
  - *Impact on test design:* No multi-cluster or special topology requirements. Windows VM images with QEMU guest agent must be reachable from the cluster.

### **II. Software Test Plan (STP)**

This STP serves as the **overall roadmap for testing**, detailing the scope, approach, resources, and schedule.

#### **1. Scope of Testing**

**Testing Goals**

- **[P0]** Verify `kubevirt_vmi_guest_device_driver_build_number` metric is emitted per VirtIO device for Windows VMs with correct labels (driver_name, driver_version, device_id, guest_os_version_id)
- **[P0]** Verify `OutdatedGuestDeviceDrivers` alert fires when a device's driver build number is below the ConfigMap-defined minimum
- **[P0]** Verify no device series are produced for Linux VMs and existing VMStatsCollector metrics are unaffected
- **[P0]** Verify ConfigMap `kubevirt-guest-device-drivers-config` correctly populates `kubevirt_guest_device_driver_minimum_build_number` reference metric
- **[P0]** Verify recording rule `vmi:kubevirt_vmi_guest_device_driver_build_number:max` correctly identifies (VMI, device) pairs with build numbers below the minimum
- **[P1]** Verify `kubevirt_guest_device_driver_config_invalid` gauge is set to 1 when ConfigMap has unrecognized schema version, and previous valid mapping is retained
- **[P1]** Verify driver monitoring capabilities are active after enabling the `observeVMStat` developer preview feature gate
- **[P1]** Verify alert fires with the default `drivers.yaml` shipped by CNV when a device's build number is below the shipped minimum
- **[P1]** Verify alert does not fire for devices not covered by the ConfigMap mapping
- **[P1]** Verify alert does not fire when a device's driver build number equals or exceeds the ConfigMap-defined minimum
- **[P1]** Verify no device metric series are produced for a Windows VM when the guest agent is not running, and existing VMStatsCollector metrics for that VM are unaffected
- **[P2]** Verify device data appears after live-migration or restart for VMs running during upgrade

**Out of Scope (Testing Scope Exclusions)**

The following items are explicitly Out of Scope for this test cycle and represent intentional exclusions.

- **UI banner/notification for outdated drivers**
  - *Rationale:* UI work tracked separately under CNV-92050 / CNV-84458; this STP covers observability backend only
  - *PM/Lead Agreement:* Martin Tessun / @mtessun (Dec 2, 2026)

**Test Limitations**

- **Windows VM availability**
  - Windows VMs with QEMU guest agent are required for end-to-end device metric validation. ConfigMap and alert logic can be tested with Linux-only clusters and synthesized metric data.
  - *Sign-off:* [Name/Date — confirms awareness and acceptance of this limitation]

#### **2. Test Strategy**

**Functional**

- [x] **Functional Testing** — Validates that the feature works according to specified requirements and user stories
  - *Details:* Core functional testing covers: metric emission from Windows VM guest agent data, ConfigMap-driven reference metric validation, recording rule evaluation, and alert firing. Alert resolution via in-guest driver update is covered by the Tier 3 alert resolution scenario (see Section III). Linux VM regression ensures no impact on existing metrics.

- [x] **Automation Testing** — Confirms test automation plan is in place for CI and regression coverage
  - *Details:* Tier 1 scenarios covered by existing upstream unit and functional tests in kubevirt and kubevirt-observability-controller. Tier 2 install-to-monitor scenario to be automated as a downstream functional test verifying the full gate-to-monitor workflow. Tier 3 Windows VM scenarios to be automated in the downstream Windows test suite.

- [x] **Regression Testing** — Verifies that new changes do not break existing functionality
  - *Details:* Verify existing VMStatsCollector metrics are unaffected by the new `guest-get-devices` category. Verify unsupported agent commands (Linux VMs) do not fail entire VMI stats responses.

- [ ] **Self-Validation Testing** — Should any of the new tests be included in the self-validation test package?
  - *Details:* Not applicable — observability feature does not affect core VM lifecycle operations.

**Non-Functional**

- [ ] **Performance Testing** — Validates feature performance meets requirements
  - *Details:* N/A for initial release. Response growth is ~1-2 KB per Windows VMI per poll (6-10 records of ~150 bytes). Cache TTL is 30 minutes for `guest-get-devices`.

- [ ] **Scale Testing** — Validates feature behavior under increased load
  - *Details:* N/A for initial release. Scale testing is deferred; see Risks section for the accepted scale risk with cardinality bounds.

- [ ] **Security Testing** — Verifies security requirements
  - *Details:* N/A — ConfigMap write requires admin namespace permission (existing Kubernetes RBAC). No new RBAC roles introduced beyond ClusterRole `list`/`watch` additions for the controller.

- [ ] **Usability Testing** — Validates user experience
  - *Details:* N/A — deferred to CNV-92050, which carries its own STP. This STP covers the observability backend only.

- [x] **Monitoring** — Does the feature require metrics and/or alerts?
  - *Details:* Yes — this feature IS the monitoring/observability implementation. New metrics: `kubevirt_vmi_guest_device_driver_build_number`, `kubevirt_guest_device_driver_minimum_build_number`, `kubevirt_guest_device_driver_config_invalid`. New recording rule: `vmi:kubevirt_vmi_guest_device_driver_build_number:max`. New alert: `OutdatedGuestDeviceDrivers` (severity: warning, for: 1h). New runbook (CNV-97834).

**Integration & Compatibility**

- [x] **Compatibility Testing** — Ensures feature works across supported platforms
  - *Details:* Feature depends on VEP #143 VMStatsCollector (CNV-93708) being available by default. Must verify backward compatibility: existing VMStatsCollector behavior unaffected.

- [x] **Upgrade Testing** — Validates upgrade paths
  - *Details:* HCO activates the VMStatsCollector feature gate automatically on upgrade. VMs running during upgrade report no device data until live-migrated or restarted onto a new virt-launcher; device data appears after the first migration or restart. Existing metric regression coverage is provided by the Tier 1 Linux VM baseline scenario.

- [x] **Dependencies** — Blocked by deliverables from other components/products
  - *Details:* Blocked on CNV-93708 (VMStatsCollector/VEP #143) being available by default. Four repos involved: kubevirt/kubevirt, kubevirt/kubevirt-observability-controller, kubevirt/monitoring, kubevirt/hyperconverged-cluster-operator.

- [x] **Cross Integrations** — Does the feature affect other features or require testing by other teams?
  - *Details:* UI team (CNV-92050) depends on these metrics for banner/notification feature. Doc team (CNV-97845, CNV-97849) documents metrics, alert, and runbook.

**Infrastructure**

- [ ] **Cloud Testing** — Does the feature require multi-cloud platform testing?
  - *Details:* N/A — feature is platform-independent. Works on any platform supporting Windows VMs with guest agent.

#### **3. Test Environment**

- **Cluster Topology:** 3-master/3-worker bare-metal

- **OCP & OpenShift Virtualization Version(s):** OCP 4.20+ with OpenShift Virtualization 5.1 (CNV v5.1.0)

- **CPU Virtualization:** VT-x (Intel) or AMD-V enabled

- **Compute Resources:** Minimum per worker node: 8 vCPUs, 32GB RAM

- **Special Hardware:** N/A

- **Storage:** ocs-storagecluster-ceph-rbd-virtualization

- **Network:** OVN-Kubernetes, IPv4

- **Required Operators:** N/A

- **Platform:** Bare metal

- **Special Configurations:** Windows VM guest images with QEMU guest agent (virtio-win drivers installed)

#### **3.1. Testing Tools & Frameworks**

- **Test Framework:** Standard

- **CI/CD:** N/A

- **Other Tools:** `promtool` for recording rule and alert unit tests

#### **4. Entry Criteria**

The following conditions must be met before testing can begin:

- [ ] Requirements and design documents are **approved and merged** (VEP #385)
- [ ] Test environment can be **set up and configured** (see Section II.3 - Test Environment)
- [ ] VMStatsCollector (VEP #143 / CNV-93708) is available by default
- [ ] HCO changes merged: VMStatsCollector feature gate, observability controller deployment flags (CNV-98903)
- [ ] Observability controller changes merged: device metric, ConfigMap loader, recording rule, alert (CNV-95504, CNV-97832, CNV-97833)
- [ ] Windows VM images with QEMU guest agent available in test infrastructure

#### **5. Risks**

**Timeline/Schedule**

- **Risk:** Feature depends on CNV-93708 (VMStatsCollector/VEP #143) being available by default. If not ready by Feature Freeze (Nov 30, 2026), observability controller cannot collect device data.
  - **Mitigation:** CNV-97975 status is GREEN per latest update (Nov 16, 2026) — work is on track. Monitor CNV-93708 dependency closely.
  - *Estimated impact on schedule:* Could delay all end-to-end testing if VMStatsCollector is not available
  - *Sign-off:* [Name/Date — confirms awareness and acceptance of this risk]

**Test Coverage**

- **Risk:** Tier 3 Windows VM tests require Windows guest images with QEMU guest agent. If Windows images are unavailable, device metric validation is limited to unit tests and synthesized data.
  - **Mitigation:** ConfigMap, reference metric, recording rule, and alert logic can be tested with synthesized metric data on Linux-only clusters. Unit tests and promtool rule tests cover core logic without Windows VMs.
  - *Areas with reduced coverage:* End-to-end `guest-get-devices` → metric emission path
  - *Sign-off:* [Name/Date — confirms awareness and acceptance of this risk]

**Test Environment**

- **Risk:** N/A — standard cluster topology sufficient. No special hardware requirements beyond Windows guest images.
  - **Mitigation:** No environment risk; standard 3-master/3-worker bare-metal cluster meets all requirements. Windows VM images are tracked under the Test Coverage risk.
  - *Missing resources or infrastructure:* None

**Untestable Aspects**

- **Risk:** Behavior of `guest-get-devices` with very old QEMU guest agent versions (pre-5.2) cannot be tested in standard CI.
  - **Mitigation:** VEP #385 handles unsupported agent commands gracefully (empty payload + successful result). Unit tests cover this path.
  - *Alternative validation approach:* Unit test for unsupported command handling
  - *Sign-off:* [Name/Date — confirms awareness and acceptance of this risk]

**Resource Constraints**

- **Risk:** N/A — no specialized hardware, large clusters, or dedicated infrastructure required beyond standard CI resources.
  - **Mitigation:** Standard CI cluster topology is sufficient; no additional resource procurement needed.

**Dependencies**

- **Risk:** Four repos must deliver changes (kubevirt/kubevirt, kubevirt/kubevirt-observability-controller, kubevirt/monitoring, kubevirt/hyperconverged-cluster-operator). Late delivery from any repo delays testing.
  - **Mitigation:** Stories across repos are tracked under CNV-97975. Multiple stories already Closed (CNV-97834, CNV-98903, CNV-99456, CNV-95504, CNV-97833). CNV-97832 (ConfigMap loader) is Release Pending.
  - *Dependent teams or components:* kubevirt/kubevirt (data path), kubevirt/kubevirt-observability-controller (metrics/alerts), kubevirt/monitoring (runbook), kubevirt/hyperconverged-cluster-operator (ConfigMap creation/loader, feature gate enablement)
  - *Sign-off:* [Name/Date — confirms awareness and acceptance of this risk]

**Scale**

- **Risk:** Series cardinality has not been validated at fleet scale.
  - **Mitigation:** VEP #385 bounds cardinality at ~6-10 series per Windows VM; zero for Linux VMs. At 100 Windows VMs this equates to 600–1,000 series — well within typical Prometheus limits. Scale testing is deferred for the initial GA release based on this analysis.
  - *Estimated impact on schedule:* None for initial release; can be revisited if fleet deployments report cardinality issues
  - *Sign-off:* [Name/Date — confirms awareness and acceptance of this risk]

**Other**

- **Risk:** Invalid ConfigMap schema versions could cause unexpected behavior in production.
  - **Mitigation:** VEP #385 specifies that unrecognized schema versions are rejected and the previous valid mapping is retained. `kubevirt_guest_device_driver_config_invalid` gauge exposes this state.
  - *Sign-off:* [Name/Date — confirms awareness and acceptance of this risk]

---

### **III. Test Scenarios & Traceability**

- **[CNV-95504](https://redhat.atlassian.net/browse/CNV-95504)** — As a cluster admin running Linux VMs, I want driver monitoring to have no impact on my existing metrics
  - *Test Scenario:* [Tier 1] Verify no device metric series are produced for Linux VMs and all existing VMStatsCollector metrics remain unaffected
  - *Priority:* P0

- **[CNV-97832](https://redhat.atlassian.net/browse/CNV-97832)** — As a cluster admin, I want the system to identify drivers below the defined minimum
  - *Test Scenario:* [Tier 1] Verify ConfigMap `kubevirt-guest-device-drivers-config` with valid v1alpha2 schema populates `kubevirt_guest_device_driver_minimum_build_number` reference metric with correct labels (device_id, guest_os_version_id, driver_version, device_name)
  - *Priority:* P0

- **[CNV-97832](https://redhat.atlassian.net/browse/CNV-97832)** — As a cluster admin, I want the system to reject invalid driver version definitions and retain the last valid configuration
  - *Test Scenario:* [Tier 1] Verify applying a ConfigMap with an unrecognized schema version is rejected, the previous valid mapping is retained, and `kubevirt_guest_device_driver_config_invalid` gauge is set to 1
  - *Priority:* P1

- **[CNV-97832](https://redhat.atlassian.net/browse/CNV-97832)** — As a cluster admin, I want the system to reject malformed driver version entries
  - *Test Scenario:* [Tier 1] Verify a ConfigMap with a `driverVersion` that does not have four 16-bit components, or with two minimums for the same (deviceID, guestOSVersionID) key, is rejected and `kubevirt_guest_device_driver_config_invalid` gauge is set to 1
  - *Priority:* P1

- **[CNV-97833](https://redhat.atlassian.net/browse/CNV-97833)** — As a cluster admin, I want to query which specific VMs and devices have drivers below the minimum
  - *Test Scenario:* [Tier 1] Verify recording rule `vmi:kubevirt_vmi_guest_device_driver_build_number:max` produces one series per below-minimum (VMI, device) pair and zero series for devices at or above the minimum or not covered by the ConfigMap
  - *Priority:* P0

- **[CNV-97833](https://redhat.atlassian.net/browse/CNV-97833)** — As a cluster admin, I want alerts only for devices covered by my driver version definitions
  - *Test Scenario:* [Tier 1] Verify alert does not fire for devices not covered by the ConfigMap mapping, and VMs without `guest_os_version_id` are not alerted
  - *Priority:* P1

- **[CNV-98903](https://redhat.atlassian.net/browse/CNV-98903)** — As a cluster admin, I want the driver monitoring capabilities enabled automatically in my cluster
  - *Test Scenario:* [Tier 1] Verify HCO adds VMStatsCollector to KubeVirt CR feature gates, adds `--enable-vmstats` and `--vmstats-cert-path` flags to observability controller deployment, and mounts the monitoring client certificate secret
  - *Priority:* P1

- **[CNV-98903](https://redhat.atlassian.net/browse/CNV-98903)** — As a cluster admin, I want only the relevant driver metrics collected to minimize overhead
  - *Test Scenario:* [Tier 1] Verify HCO configures the `--metrics-allowlist` flag with the expected metric names (kubevirt_vmi_guest_device_driver_build_number, kubevirt_guest_device_driver_minimum_build_number, kubevirt_guest_device_driver_config_invalid)
  - *Priority:* P1

- **[CNV-97834](https://redhat.atlassian.net/browse/CNV-97834)** — As a cluster admin receiving an outdated driver alert, I want a runbook to guide me through resolution
  - *Test Scenario:* [Tier 1] Verify the `OutdatedGuestDeviceDrivers` alert includes a valid runbook URL pointing to the merged runbook in kubevirt/monitoring
  - *Priority:* P1

- **[CNV-97975](https://redhat.atlassian.net/browse/CNV-97975)** — As a cluster admin, I want the full driver alerting stack to be active after enabling the developer preview feature gate, without additional manual configuration
  - *Test Scenario:* [Tier 2] Verify end-to-end that after enabling the `observeVMStat` alpha feature gate: HCO creates the `kubevirt-guest-device-drivers-config` ConfigMap from the shipped `drivers.yaml`, the observability controller populates `kubevirt_guest_device_driver_minimum_build_number` with entries matching the shipped configuration, and the recording rule `vmi:kubevirt_vmi_guest_device_driver_build_number:max` and alert `OutdatedGuestDeviceDrivers` are registered in Prometheus — no manual ConfigMap creation required
  - *Priority:* P1

- **[CNV-95504](https://redhat.atlassian.net/browse/CNV-95504)** — As a cluster admin, I want to see the VirtIO driver version per device for each Windows VM via a Prometheus metric
  - *Test Scenario:* [Tier 3] Verify `kubevirt_vmi_guest_device_driver_build_number` metric is emitted for each VirtIO device on a running Windows VM with guest agent, with correct labels (driver_name, driver_version, device_id, guest_os_version_id) and value (build number from driver version)
  - *Priority:* P0

- **[CNV-97833](https://redhat.atlassian.net/browse/CNV-97833)** — As a VM owner, I want outdated driver alerting to work with the default CNV configuration after the feature gate is enabled, without additional manual setup
  - *Test Scenario:* [Tier 3] Verify `OutdatedGuestDeviceDrivers` alert fires using the default `drivers.yaml` shipped by CNV when a Windows VM device's build number is below the shipped minimum, without manual ConfigMap creation (gate enablement assumed)
  - *Priority:* P1

- **[CNV-97833](https://redhat.atlassian.net/browse/CNV-97833)** — As a VM owner, I want to receive an alert when any of my VMs have outdated VirtIO drivers
  - *Test Scenario:* [Tier 3] Verify `OutdatedGuestDeviceDrivers` alert fires (severity: warning, for: 1h) when a Windows VM device's driver build number is below the ConfigMap-defined minimum for the VM's guest_os_version_id, and carries the expected alert labels including `vm` (identifying the affected virtual machine)
  - *Priority:* P0

- **[CNV-97833](https://redhat.atlassian.net/browse/CNV-97833)** — As a VM owner, I want no alert when my VMs have current or newer drivers
  - *Test Scenario:* [Tier 3] Verify `OutdatedGuestDeviceDrivers` alert does not fire when a Windows VM device's driver build number equals or exceeds the ConfigMap-defined minimum
  - *Priority:* P1

- **[CNV-95504](https://redhat.atlassian.net/browse/CNV-95504)** — As a cluster admin, I want driver monitoring to degrade gracefully when the guest agent is not running
  - *Test Scenario:* [Tier 3] Verify no device metric series are produced for a Windows VM when the guest agent is not running, and existing VMStatsCollector metrics for that VM are unaffected
  - *Priority:* P1

- **[CNV-97975](https://redhat.atlassian.net/browse/CNV-97975)** — As a cluster admin, I want driver data to appear for VMs that were running during a cluster upgrade
  - *Test Scenario:* [Tier 3] Verify that a Windows VM running during cluster upgrade reports device data after live-migration or restart onto a new virt-launcher
  - *Priority:* P2

- **[CNV-97833](https://redhat.atlassian.net/browse/CNV-97833)** — As a Windows VM owner who has updated VirtIO drivers, I want the outdated driver alert to clear
  - *Test Scenario:* [Tier 3] Verify that after updating the VirtIO driver in a Windows guest to a build number at or above the ConfigMap-defined minimum, the `OutdatedGuestDeviceDrivers` alert resolves within the expected time window (cache refresh up to 30 minutes, plus scrape and rule-evaluation intervals of ~1 minute each; the `for: 1h` pending duration applies only to firing, not to resolution)
  - *Priority:* P1

---

### **IV. Sign-off and Approval**

This Software Test Plan requires approval from the following stakeholders:

* **Reviewers:**
  - QE: Alex Barker / @albarker-rh
  - Development: Joao Vilaca / @jvilaca
  - Observability: Shirly Radco / @sradco
* **Approvers:**
  - QE Lead: Harel Meir / @hmeir
  - Dev Lead: Natalie Gavrilov / @ngavrilo
  - Product Manager: Martin Tessun / @mtessun
