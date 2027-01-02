# Openshift-virtualization-tests Test plan

## **VSOCK access to VMs (CNV-87275) - Quality Engineering Plan**

### **Metadata & Tracking**

- **Enhancement(s):** [VEP 222: VSOCK network namespace isolation](https://github.com/kubevirt/enhancements/tree/main/veps/sig-compute/222-vsock-netns-vep), updated by [kubevirt/enhancements#548](https://github.com/kubevirt/enhancements/pull/548) (VSOCK access for the default admin and edit roles) and [kubevirt/enhancements#552](https://github.com/kubevirt/enhancements/pull/552) (allocated VSOCK address in both modes)
- **Feature Tracking:** N/A — the epic CNV-87275 is the tracking item
- **Epic Tracking:** [CNV-87275](https://redhat.atlassian.net/browse/CNV-87275)
- **Feature Maturity:**
  - DP: N/A
  - TP: N/A
  - GA: 5.1
- **QE Owner(s):** Geetika Kapoor (@geetikakay)
- **Owning SIG:** sig-infra
- **Participating SIGs:** None — single-SIG feature
- **Child STPs:** None — single-SIG feature

**Document Conventions**

- **VSOCK** — a host-to-VM socket channel that does not use the VM's network; a connection is addressed by the VM's VSOCK address and a port
- **VSOCK address (CID)** — the VM's address on the VSOCK channel, shown in the VM instance status
- **Local mode / global mode** — a node's VSOCK mode, set by the kernel setting `child_ns_mode` (VEP 222). In local mode each VM's pod has its own VSOCK space, so other workloads on the node cannot reach it; in global mode the node has one VSOCK space shared by all workloads
- **autoattachVSOCK** — the VM setting that turns VSOCK on for one VM
- **Out-of-band access** — access to a running VM that does not need the guest's network
- **Guest enablement** — what a guest needs to answer on VSOCK: nothing on RHEL 10 (systemd listens on VSOCK and starts SSH for each connection), a systemd socket unit and an SELinux policy module on RHEL 9 and 8, the virtio-win guest tools (VsockTcpBridge service) plus a running OpenSSH Server on Windows

### **Feature Overview**

OpenShift Virtualization 5.1 lets a VM owner turn VSOCK on for a VM and then run commands, copy files or reach other services inside it with `virtctl ssh`, `virtctl scp` and `virtctl port-forward` over VSOCK. Because VSOCK does not use the guest network, an administrator can still reach a VM whose network is misconfigured or down. Only users with the VSOCK permission can open a connection, the guest's own login still applies, and on nodes where the admin turns on local mode (opt-in), each VM's VSOCK is confined to its own pod. VSOCK is turned on per VM and takes effect after a restart. This STP targets GA in 5.1; the upstream VSOCK feature gate is still marked Beta. 4.20 and 5.0 had only an unsupported developer preview ([CNV-64172](https://redhat.atlassian.net/browse/CNV-64172)), so there is no Tech Preview phase.

---

### **I. Motivation and Requirements Review (QE Review Guidelines)**

This section documents the mandatory QE review process. The goal is to understand the feature's value, technology, and testability before formal test planning.

*This section records the quality interpretation of the feature. Its purpose is to expose misunderstandings before testing starts, so reviewers should check it against their own understanding of the feature.*

#### **1. Requirement & User Story Review Checklist**

- [x] **Review Requirements**
  - A VM owner can turn VSOCK on or off for one VM; VMs without it are unchanged and refuse VSOCK connections.
  - A user with the VSOCK permission can run commands, copy files and forward ports to a VM over VSOCK with `virtctl` (CNV-87275).
  - VSOCK access works while the VM's network is down or has no network interface.
  - Only users with the VSOCK permission can open a connection; namespace admin and edit get it by default, view does not (kubevirt#20121).
  - On nodes where the admin turns on local mode (opt-in, CNV-98874), each VM's VSOCK is confined to its own pod, so other workloads on the node cannot reach it; no warning is shown today when a node switches back to global mode; any way to turn local mode off needs a clear warning about its security impact (Feature Owner, 2026-12-15) ([Open] [CNV-103883](https://redhat.atlassian.net/browse/CNV-103883) is filed but not yet accepted for 5.1).
  - A cluster admin can reach a custom agent listening on a VSOCK port in each VM, for example a security scanner (epic user story, in 5.1 scope).
  - VSOCK keeps working after live migration, including between nodes in different modes (CNV-102444, kubevirt#20130).
  - `virtctl` VSOCK commands use the user identity and cluster context the user chooses (CNV-102150).
  - New VMs can get VSOCK from their preference (CNV-102846).
  - RHEL 10 guests answer on VSOCK with no guest changes; RHEL 9 and 8 (RHEL-94900), Windows Server 2025 and Windows 11 (RHEL-35735) answer after guest enablement. Planned coverage and open support questions are listed under Testability.
- [x] **Understand Value and Customer Use Cases**
  - *Value:* Without VSOCK, a VM whose network fails can only be reached through the interactive graphical console, or through a serial console that needs guest kernel changes. Customers moving large fleets from VMware lose the scripted out-of-band access they had there and must repair such VMs by hand, one at a time.
  - *Use cases:*
    - As a VM administrator, I want to run commands in a VM whose network has failed, so that I can repair it without a graphical console.
    - As an SRE running a fleet, I want to reach many VMs over VSOCK, so that maintenance keeps working when guest SSH over the network does not.
    - As a Windows VM administrator who cannot use VNC or RDP, I want a command line in the VM over VSOCK, so that I can manage it within audit rules.
    - As a cluster admin, I want only authorized users to open VSOCK connections and other workloads on the node unable to reach a VM's VSOCK, so that VSOCK does not become a path around tenant isolation.
    - As a cluster admin, I want to deploy a custom agent (for example a security scanner) to all VMs and reach it over VSOCK, so that I can run fleet-wide checks without the guest network.
    - As an SRE, I want to turn VSOCK on for existing VMs in batches, so that a large fleet can adopt it without hand edits.
- [x] **Testability**
  - *Unclear or untestable requirements:*
    - [Open] The 5.1 target is GA, but the upstream VSOCK feature gate is still marked Beta; the product docs need to state the support level.
    - [Open] Behaviour of running VSOCK VMs when the feature gate is turned off is described in the developer preview guide for 4.20 and 5.0: such VMs cannot be created, started, stopped or changed except by removing the VSOCK setting, they can be deleted, and running ones stay reachable until stopped. QE checks that this still holds on 5.1.
    - [Open] Security warning when local mode is turned off, for example through autopilot — required by the Feature Owner (2026-12-15), requested in [CNV-103883](https://redhat.atlassian.net/browse/CNV-103883), not yet accepted for 5.1; where the warning appears (docs, cluster or both) is not defined.
    - [Open] How the custom guest agent gets into each VM, and whether it uses the KubeVirt TLS handshake, is not specified.
    - [Open] Planned QE coverage in 5.1: RHEL 10.3, RHEL 9.9, RHEL 8.10, Windows Server 2025 and Windows 11 (all shown working in the developer preview guide). Still open: whether RHEL 9 and 8 (support exception), Windows 11 and Ubuntu 26.04 are supported, and whether Windows Server 2022, 2019, Windows 10 and arm64 need coverage. Ticked = planned QE coverage; [Open] = support decision still to be made:
      - [x] RHEL 10.3 — no guest changes; Tier 2 (supported)
      - [x] [Open] RHEL 9.9 — systemd socket unit and SELinux module; Tier 2 (support exception?)
      - [x] [Open] RHEL 8.10 — systemd socket unit and SELinux module; Tier 2 (support exception?)
      - [x] [Open] Windows Server 2025 — virtio-win guest tools and OpenSSH Server running; Tier 3 (support per RHEL-35735)
      - [x] [Open] Windows 11 Pro 25H2 — same as Server 2025; OpenSSH Server comes from Windows Update; Tier 3
      - [ ] [Open] Ubuntu 26.04 — no guest changes; worked in the developer preview guide
      - [ ] [Open] Windows Server 2022, Windows Server 2019, Windows 10 — VSOCK driver available, never tried with VSOCK SSH
      - [ ] [Open] Fedora, CentOS Stream
      - [ ] [Open] arm64 guests, any OS
- [x] **Acceptance Criteria**
  - A VM with VSOCK turned on accepts SSH, file copy and port forwarding over VSOCK from a user with the VSOCK permission; a VM without it refuses with `VSOCK is not attached.`
  - SSH over VSOCK returns command output from a VM that has no network interface, and from a VM whose guest network is turned off.
  - A user without the VSOCK permission is refused; namespace admin and edit are allowed and view is refused.
  - A user with the VSOCK permission whose key the guest does not accept, or who offers no key, is refused; the VSOCK permission alone does not open a shell (checked 2026-12-15 on RHEL 10.3).
  - With nodes in local mode, a connection to a VM's VSOCK address from another pod on the node, or from another VM, fails. The criterion fails if any such connection succeeds.
  - After live migration, including between a global-mode and a local-mode node, new VSOCK connections to the VM succeed.
  - VSOCK VMs accept VSOCK connections after a cluster upgrade.
  - SSH over VSOCK works on RHEL 10 with no guest changes, and on RHEL 9, RHEL 8, Windows Server 2025 and Windows 11 after guest enablement.
  - `virtctl ssh` and `virtctl scp` over VSOCK use the `--as`, `--kubeconfig` and `--context` the user gives.
  - A cluster admin reaches a custom agent on a VSOCK port in each VM; a view user is refused.
  - After a node switches from local to global mode, VSOCK VMs on it stay reachable (an admin warning is covered only if [CNV-103883](https://redhat.atlassian.net/browse/CNV-103883) is accepted and delivered in 5.1).
  - *Gaps or missing criteria:* [Open] the epic has no measurable acceptance criteria of its own; QE derived these from the linked bugs, pull requests and design review. To be confirmed by Martin Tessun (Product Manager) and Felix Matouschek (Feature Owner).
- [x] **Non-Functional Requirements (NFRs)**
  - *Applicable NFRs:*
    - Observability: each VSOCK connection appears in the cluster audit log with the user, namespace and VM.
    - Usability: `virtctl` names the cause when a VM has no VSOCK or a port has no listener; [Open] a clear security warning when local mode is turned off (Feature Owner, 2026-12-15), requested in [CNV-103883](https://redhat.atlassian.net/browse/CNV-103883) but not yet accepted.
    - Documentation: the product docs state guest enablement per OS, the restart needed to turn VSOCK on, the VSOCK permission, and that only local-mode nodes block other pods on the node from a VM's VSOCK, with a security warning next to any step that turns local mode off.
    - Security: only VSOCK permission holders connect; local mode blocks other workloads on the node; VM-to-VM VSOCK is blocked.
    - Scalability: each worker exposes up to 1000 VSOCK devices (seen on the 5.1 test cluster), so at most 1000 VSOCK VMs per worker; migrating many VSOCK VMs is bound by the cluster's live migration limits.
    - Portability: RHEL 10, RHEL 9, RHEL 8, Windows Server 2025 and Windows 11 guests on amd64 (see Testability).
    - Connectivity: VSOCK works with no guest network; an open session drops on live migration and a new connection succeeds right after.
  - *Non-applicable or uncovered NFRs:*
    - Monitoring: no VSOCK metrics or alerts are planned for 5.1.
    - [Open] UI: the web console part is tracked separately in CNV-76488; whether QE UI tests add customer value is to be checked with the UI team.
    - Performance: session setup time, throughput and node resource use are measured by the scale team ([CNV-103212](https://redhat.atlassian.net/browse/CNV-103212); see Test Strategy).
    - Downtime: VSOCK adds no downtime target; turning it on needs a VM restart (see Feature Limitations).
    - [Open] Portability on arm64: not evaluated.

#### **2. Feature Limitations**

The limitations are documented to ensure alignment between development, QA, and product teams. The following are confirmed product constraints accepted before testing begins.

- **Turning VSOCK on or off for an existing VM needs a VM restart** — There is no VSOCK hotplug in 5.1. Live attach was shown in plain libvirt and is tracked as [CNV-102413](https://redhat.atlassian.net/browse/CNV-102413).
  - *Sign-off:* Felix Matouschek, Martin Tessun
- **VSOCK is not turned on automatically for VMs** — It is on only when the VM or its preference turns it on; the epic lists automatic enablement as a non-requirement.
  - *Sign-off:* Felix Matouschek, Martin Tessun
- **Open VSOCK connections can drop during live migration** — A new connection works after the migration; the epic lists uninterrupted connections as a non-requirement.
  - *Sign-off:* Felix Matouschek, Martin Tessun
- **Open VSOCK sessions drop during an upgrade** — An open session ends when the virtualization API server is replaced; a new connection works right after (product owner, 2026-12-15).
  - *Sign-off:* Felix Matouschek, Martin Tessun
- **VSOCK needs a booted guest with a service listening on VSOCK** — It is not a console: a guest stuck in boot, or hung, cannot be reached over VSOCK. The graphical console or the serial console is used instead.
  - *Sign-off:* Felix Matouschek, Martin Tessun
- **VSOCK carries SSH and other guest services; there is no command or file API comparable to VMware Guest Operations**
  - *Sign-off:* Felix Matouschek, Martin Tessun
- **Guest support differs by operating system** — RHEL 10 works with no guest changes. RHEL 9 and 8 need a systemd socket unit and an SELinux policy module, and a support exception (RHEL-94900); the default RHEL 9.9 and RHEL 8.10 boot sources ship neither, and SSH over VSOCK to them fails, while the default RHEL 10.3 boot source works (checked 2026-12-15). Windows needs the virtio-win guest tools, whose VsockTcpBridge service hands VSOCK connections to the local OpenSSH Server, so OpenSSH Server must be running. Planned coverage and open support questions are listed under Testability (Section I.1).
  - *Sign-off:* Felix Matouschek, Martin Tessun
- **The VSOCK permission covers every VM and every VSOCK port in a namespace** — There is no per-VM or per-port control; the guest login decides what a connected user can do.
  - *Sign-off:* Felix Matouschek, Martin Tessun
- **VSOCK is confined per pod only on nodes in local mode** — On a node in global mode, host processes and pods whose security profile allows VSOCK sockets can reach a VM's VSOCK services; pods with the default restricted profile cannot open VSOCK sockets. Preventing other pods from reaching a VM's VSOCK is the purpose of local mode (Feature Owner, 2026-12-15). One VM cannot reach another VM's VSOCK on a global-mode node: a connection from one VM to another VM's address on the same node times out (checked 2026-12-15). [Open] The same is expected in local mode; it can be checked once a build with kubevirt#20130 gives each VM its own address inside the guest. Local mode is opt-in: nodes reach local mode through the platform rollout (CNV-98874); switching a node back needs a reboot.
  - *Sign-off:* Felix Matouschek, Martin Tessun
- **No warning when a node switches back to global mode** — VSOCK isolation turns off on that node without any message to the admin today. The Feature Owner requires a clear security warning on any way to turn local mode off, including through autopilot (2026-12-15). [Open] A warning is requested in [CNV-103883](https://redhat.atlassian.net/browse/CNV-103883), not yet accepted for 5.1.
  - *Sign-off:* Felix Matouschek, Martin Tessun
- **VSOCK cannot be turned on for many existing VMs at once** — Each VM is changed and restarted. A preference setting (CNV-102846) covers new VMs only, because existing VMs keep the copy of the preference they were created with.
  - *Sign-off:* Felix Matouschek, Martin Tessun
- **No VSOCK-specific metrics; connection errors are reported only by the platform** — When a VSOCK connection fails, `virtctl` shows only a closed connection; the cause is not shown to the user.
  - *Sign-off:* Felix Matouschek, Martin Tessun
- **Open bug [CNV-102444](https://redhat.atlassian.net/browse/CNV-102444): VSOCK stops working after a VM live-migrates between a global-mode and a local-mode node** — Fix: kubevirt#20130, planned for 5.1. Until then, the VM's VSOCK address in local mode also differs from the one in its status. After the fix, a VM that was started in local mode on a build without it (KubeVirt v1.10) keeps VSOCK address 3 until it is restarted; VSOCK still reaches it, because the host falls back to address 3 in local mode when the address in the status has no device.
  - *Sign-off:* Felix Matouschek, Martin Tessun
- **Open bug [CNV-102150](https://redhat.atlassian.net/browse/CNV-102150): `virtctl ssh` and `virtctl scp` ignore `--as`, `--kubeconfig` and `--context`** — They connect as the current login to the current cluster. Fix: kubevirt#19915, planned for 5.1.
  - *Sign-off:* Felix Matouschek, Martin Tessun
- [Open] **With the feature gate off, VMs that keep the VSOCK setting cannot be started or changed** — Only removing the setting or deleting the VM works; running VMs stay reachable until stopped (developer preview guide, 4.20 and 5.0).
  - *Sign-off:* Felix Matouschek, Martin Tessun

#### **3. Technology and Design Review**

- [x] **Developer Handoff/QE Kickoff**
  - *Key takeaways and concerns:* the kickoff was held in sprint CNV Infra 298. Further input came from reviews of kubevirt#20130, #20121, #19915 and autopilot #519 and from talks with the VSOCK developers. Takeaways: namespace admin and edit get VSOCK by default (#20121), and no dedicated VSOCK role is planned, so automation accounts use a custom role; a preference setting for VSOCK is planned for 5.1 (CNV-102846). Concern: the three KubeVirt pull requests this plan depends on (#20130, #20121, #19915) may merge late in the cycle (see Dependencies).
- [x] **Technology Challenges**
  - A node's VSOCK mode is fixed until the node reboots, so tests that need a node in a given mode run on dedicated nodes.
  - Results depend on the build: before kubevirt#20130, a VM moved between nodes in different modes lost VSOCK, and in local mode the guest's VSOCK address differed from its status. The 2026-12-07 test build did not include the fix.
  - With encryption on (the `virtctl port-forward --vsock` default), a local-mode node starts a short-lived certificate service inside the VM's pod for each connection; `virtctl ssh --vsock` turns encryption off and does not use it (seen on a local-mode node, 2026-12-07).
  - `virtctl ssh` ignores `--as` until kubevirt#19915, and `oc auth can-i` gives wrong answers for the VSOCK permission (checked 2026-12-14): the short form virtualmachineinstances/vsock says yes for view, because it checks a VM named vsock, and the full form with `--subresource=vsock` says no even for a user who can connect. Permission checks therefore use real logins or a SubjectAccessReview, which matched real access in every case.
  - Guests answer on VSOCK in different ways: on RHEL 10, systemd starts SSH for each connection, so it works with the SSH service stopped; Windows forwards to its running SSH service.
  - Pods running with the default restricted security profile cannot open VSOCK sockets, so isolation probes need a pod profile that allows them.
  - *Impact on testing approach:* run mode-dependent tests on dedicated nodes; record the build and each node's mode with every result; test permissions with real logins; test RHEL and Windows guests separately.
  - On RHEL 10, `/dev/vsock` and a VSOCK listener exist even on a VM with no VSOCK device, so checks never rely on them: they use the VSOCK address in the VM status and a real `virtctl ssh --vsock`, where `SSH_CONNECTION` shows `UNKNOWN 65535`.
- [x] **API Extensions**
  - Per-VM VSOCK setting (`autoattachVSOCK`), and the planned preference setting for new VMs (CNV-102846).
  - `--vsock` options on `virtctl ssh`, `virtctl scp` and `virtctl port-forward`, with `--vsock-tls` for port forwarding.
  - New permission for opening VSOCK connections, added to the namespace admin and edit roles (kubevirt#20121).
  - *Testing impact:* each needs positive and negative scenarios; the permission needs tests with real users of each role; the preference needs scenarios for new and existing VMs.
- [x] **Test Environment Needs**
  - *See environment requirements in Section II.3 and testing tools in Section II.3.1*
- [x] **Topology Considerations**
  - Three or more workers with VSOCK devices; at least one node in each mode for the migration scenarios; two VMs on the same node for the isolation scenarios.
  - *Impact on test design:* switching a node's mode needs a reboot; on a compact three-node cluster that reboots control-plane nodes, one at a time.

### **II. Software Test Plan (STP)**

This STP serves as the **overall roadmap for testing**, detailing the scope, approach, resources, and schedule.

#### **1. Scope of Testing**

The testing covers access to running VMs over VSOCK with `virtctl ssh`, `virtctl scp` and `virtctl port-forward`, the VSOCK permission, isolation on local-mode nodes, VM lifecycle and live migration, upgrade, and guest support for RHEL 10, RHEL 9, RHEL 8, Windows Server 2025 and Windows 11.

**Testing Goals**

- **[P0]** With VSOCK turned on, run a command, copy a file and forward a port to a RHEL 10 VM with `virtctl` over VSOCK, and get the expected output and file contents.
- **[P0]** Connect over VSOCK to a VM without VSOCK, or to a VSOCK port with no listener, and get a clear refusal instead of a hang.
- **[P0]** Run a command over VSOCK in a VM with no network interface, in a VM whose guest network is turned off, and in a RHEL 10 VM whose network and SSH service are both down, while SSH over the network fails.
- **[P0]** Connect over VSOCK as a namespace admin and edit user and succeed; as a view user and as a user without the VSOCK permission and be refused.
- **[P0]** On local-mode nodes, connect from another pod on the node and from another VM to a VM's VSOCK address and be refused, while `virtctl` VSOCK access to the same VM keeps working.
- **[P0]** Live-migrate a VSOCK VM between two local-mode nodes, and between a global-mode and a local-mode node in both directions, and connect over VSOCK after each migration.
- **[P0]** Cancel or fail a live migration of a VSOCK VM, and connect over VSOCK to the VM on its original node.
- **[P0]** Upgrade a cluster with running VSOCK VMs, and connect over VSOCK to each VM after the upgrade.
- **[P0]** During a 5.1.z upgrade, an open VSOCK session ends with an error, without hanging, when the virtualization API server is replaced; a new connection succeeds right after, and the VM keeps running.
- **[P0]** Run a command over VSOCK in RHEL 9 and RHEL 8 VMs with guest enablement and a Windows Server 2025 VM with OpenSSH, with the guest network turned off.
- **[P0]** Connect over VSOCK to a RHEL 9 VM without guest enablement and a Windows VM with the SSH service stopped, and get a refusal instead of a hang.
- **[P1]** Turn VSOCK on and off for an existing VM with a restart, and connect over VSOCK only while it is on.
- **[P1]** Create a VM with VSOCK when the feature gate is off and be rejected; running VSOCK VMs stay reachable but cannot be restarted until the VSOCK setting is removed.
- **[P1]** Create a VM from a preference that turns VSOCK on and connect over VSOCK; an existing VM using the same preference stays without VSOCK.
- **[P1]** Turn VSOCK on for a batch of existing VMs with a script, and connect over VSOCK to each one.
- **[P1]** Grant a custom role with only the VSOCK permission to a service account, connect over VSOCK with it, and be refused for console, VNC and VM start or stop.
- **[P1]** Find each VSOCK connection in the cluster audit log with the user, namespace and VM.
- **[P1]** Run a command over VSOCK in a Windows 11 VM with OpenSSH Server running.
- **[P1]** Log in over VSOCK with a key the guest does not accept, and be refused.
- **[P1]** As a cluster admin, reach a custom agent on a VSOCK port in each VM, and be refused as a view user.
- **[P1]** Turn local mode off on a worker and keep reaching its VSOCK VMs; [Open] a security warning that other pods can now reach VMs' VSOCK is shown ([CNV-103883](https://redhat.atlassian.net/browse/CNV-103883)).
- **[P1]** Use `virtctl ssh` and `virtctl scp` over VSOCK with `--as`, `--kubeconfig` and `--context`, and connect as the chosen user to the chosen cluster.
- **[P1]** Run two VSOCK VMs on one node, one with a VSOCK address above 2147483647, connect to each and get each VM's own answer.

**Out of Scope (Testing Scope Exclusions)**

The following items are explicitly Out of Scope for this test cycle and represent intentional exclusions.
No verification activities will be performed for these items, and any related issues found will not be classified as defects for this release.

- [Open] **Guest operating systems other than RHEL 10, RHEL 9, RHEL 8, Windows Server 2025 and Windows 11, and arm64**
  - *Rationale:* anything not ticked in the planned coverage list (Section I.1, Testability) is not tested in 5.1.
  - *Sign-off (Quality Owner or Product Manager):* Martin Tessun
- **Upgrade from 5.0 with VSOCK in use**
  - *Rationale:* on 5.0 VSOCK was an unsupported preview that needed an unsupported setting, which must be removed before upgrading; upgrades are tested within 5.1.z.
  - *Sign-off (Quality Owner or Product Manager):* Martin Tessun
- [Open] **Fleet automation through `virtctl port-forward --stdio --vsock` as an SSH ProxyCommand (for example Ansible)**
  - *Rationale:* not tested in 5.1; the scenario was removed from this plan.
  - *Sign-off (Quality Owner or Product Manager):* [Open] pending Martin Tessun

**Test Limitations**

- **`virtctl ssh` ignores `--as` until kubevirt#19915 ships** — Permission scenarios use real user logins until then.
  - *Sign-off:* Felix Matouschek, Martin Tessun
- [Open] **Default RHEL 9 and RHEL 8 boot sources have no VSOCK SSH setup** — Checked 2026-12-15 on the default RHEL 9.9 and RHEL 8.10 boot sources: no VSOCK socket unit, no SSH generator and no VSOCK SELinux module, and `virtctl ssh --vsock` fails; the default RHEL 10.3 boot source connects. RHEL 9 and 8 test VMs add the socket unit and SELinux module through cloud-init on top of the default boot sources; Windows test VMs set up the guest tools and OpenSSH Server during the unattended install. Whether QE keeps this approach or builds ready images: TBD.
  - *Sign-off:* Felix Matouschek, Martin Tessun

#### **2. Test Strategy**

**Functional**

- [x] **Functional Testing** — Validates that the feature works according to specified requirements and user stories
  - *Details:* end-to-end user scenarios (Tier 2) for VSOCK access, refusals, access without a guest network, permissions, isolation, lifecycle, migration, preference and guests; Windows scenarios are Tier 3 because of guest setup cost.
- [x] **Automation Testing** — Confirms test automation plan is in place for CI and regression coverage (all tests are expected to be automated)
  - *Details:* all Section III scenarios are automated in openshift-virtualization-tests before code freeze. Local-mode scenarios need a lane with local-mode workers ([Open] lane to be decided).
- [x] **Regression Testing** — Verifies that new changes do not break existing functionality
  - *Details:* upstream KubeVirt VSOCK end-to-end tests run on Fedora guests with one node mode per CI lane. They already cover: "should expose a VSOCK device" (virtio transitional and non-transitional), "should retain the CID for a live migration target" (two nodes in the **same** mode), the example guest agent "should succeed with TLS on both sides" and "should succeed without TLS on both sides", "should fail when VSOCK is confined to the Pod network namespace" and "should succeed when VSOCK is shared with the whole node" (probe pod), "should return err if the port is invalid", "should return an err if no app listens on the port", and the `virtctl ssh` and `virtctl scp` "over VSOCK" entries. They do **not** cover: live migration between global-mode and local-mode nodes (kubevirt#20130), VM-to-VM isolation, namespace admin, edit and view VSOCK permissions (kubevirt#20121), RHEL or Windows guests, or VSOCK preferences (CNV-102846); those are tested downstream in Section III. Four Section III scenarios overlap upstream checks on purpose and stay downstream on RHEL or OpenShift: `virtctl scp` file copy, `virtctl port-forward` to port 0, `virtctl port-forward` to a port with no listener (upstream calls the API directly), and the local-mode probe pod (upstream uses a privileged pod; downstream needs a security profile that allows VSOCK sockets). Existing `virtctl ssh` over the network, console and VNC suites run on the same lane to show they still work with VSOCK turned on.
- [ ] **Self-Validation Testing** — Should any of the new tests be included in the self-validation test package?
  - *Details:* [Open] proposed: "run a command over VSOCK in a RHEL 10 VM" as a fast health check, to confirm with the self-validation owner.

**Non-Functional**

- [ ] **Performance Testing** — Validates feature performance meets requirements (latency, throughput, resource usage)
  - *Details:* handed to the scale team in [CNV-103212](https://redhat.atlassian.net/browse/CNV-103212). QE's input to them: a local-mode node with encryption on starts a short-lived certificate service inside the VM's pod for each port-forward connection; `virtctl ssh` does not.
- [ ] **Scale Testing** — Validates feature behavior under increased load and at production-like scale (e.g., large number of VMs, nodes, or concurrent operations)
  - *Details:* handed to the scale team in [CNV-103212](https://redhat.atlassian.net/browse/CNV-103212); QE runs no scale scenarios. Known bounds: up to 1000 VSOCK devices per worker, and the cluster's live migration limits.
- [x] **Security Testing** — Verifies security requirements, RBAC, authentication, authorization, and vulnerability scanning
  - *Details:* VSOCK permission by role (admin, edit, view, no role, custom role) with real logins and a SubjectAccessReview; isolation from other pods and from other VMs on local-mode nodes; audit record of each connection. Isolation on global-mode nodes is not a product guarantee (see Feature Limitations).
- [x] **Usability Testing** — Validates user experience and accessibility requirements
  - *Details:* CLI only. QE checks that `virtctl` names the cause for a VM without VSOCK (`VSOCK is not attached.`) and that a port with no listener or a wrong encryption setting ends promptly instead of hanging. Web console usability is covered under CNV-76488.
- [ ] **Monitoring** — Does the feature require metrics and/or alerts?
  - *Details:* no VSOCK metrics or alerts in 5.1; audit records are covered under Security.

**Integration & Compatibility**

- [x] **Compatibility Testing** — Ensures feature works across supported platforms, versions, and configurations
  - *Details:* guests RHEL 10, RHEL 9, RHEL 8, Windows Server 2025 and Windows 11; nodes in global and local mode; VMs created before and after a preference turns VSOCK on.
- [x] **Upgrade Testing** — Validates upgrade paths from previous versions, data migration, and configuration preservation
  - *Details:* running VSOCK VMs are upgraded from an earlier 5.1.z and connected to after the upgrade; upgrade from 5.0 is not covered, because VSOCK there needed an unsupported setting that must be removed before upgrading; the local-mode rollout during a cluster with running VSOCK VMs is also covered.
- [x] **Dependencies** — Blocked by deliverables from other components/products. Identify what we need from other teams before we can test.
  - *Details:* kubevirt#20130 (migration between modes, CNV-102444), kubevirt#20121 (VSOCK permission in admin and edit), kubevirt#19915 (`virtctl` identity, CNV-102150), the local-mode rollout (CNV-98874, autopilot #519), the preference setting (CNV-102846), and guest enablement for RHEL 9 and 8 (RHEL-94900) and Windows (RHEL-35735).
- [x] **Cross Integrations** — Does the feature affect other features or require testing by other teams? Identify the impact we cause.
  - *Details:* live migration (sig-virt), node configuration rollout (sig-infra), OpenShift sandboxed containers (Kata), which also use VSOCK and might not work on workers switched to local mode; this is owned and tracked in [RFE-10001](https://redhat.atlassian.net/browse/RFE-10001), not tested by this plan, the web console (CNV-76488), and scale/performance ([CNV-103212](https://redhat.atlassian.net/browse/CNV-103212)). The local-mode rollout reboots nodes, which affects any lane sharing those nodes.

**Infrastructure**

- [ ] **Cloud Testing** — Does the feature require multi-cloud platform testing? Consider cloud-specific features.
  - *Details:* not needed; VSOCK does not depend on cloud platform features. Bare metal is used.

#### **3. Test Environment**

- **Cluster Topology:** 3-master/3-worker bare-metal; at least one worker in global mode and one in local mode for the migration scenarios
- **OCP & OpenShift Virtualization Version(s):** [Open] OCP 5.0.x with OpenShift Virtualization 5.1 (the 5.1.0 nightly was checked on OpenShift 5.0.1); an earlier 5.1.z for the upgrade scenarios
- **CPU Virtualization:** VT-x (Intel) or AMD-V enabled
- **Compute Resources:** Minimum per worker node: 8 vCPUs, 32GB RAM
- **Special Hardware:** N/A — standard hardware only; workers must expose VSOCK devices (the 5.1 test cluster showed 1000 per worker)
- **Storage:** ocs-storagecluster-ceph-rbd-virtualization
- **Network:** OVN-Kubernetes, IPv4
- **Required Operators:** N/A — standard OpenShift Virtualization operators only; the local-mode rollout is delivered by the platform as a MachineConfig from virt-platform-autopilot #519 (CNV-98874)
- **Platform:** Bare metal
- **Special Configurations:** VSOCK feature gate on (the 5.1 default); local mode set on selected workers, which needs a reboot; guests: RHEL 10 from the default boot source as shipped, RHEL 9.9 and RHEL 8.10 from the default boot sources with the VSOCK socket unit and SELinux module added through cloud-init, Windows Server 2025 and Windows 11 with the virtio-win guest tools and OpenSSH Server set up during the unattended install ([Open] or ready images instead, see Test Limitations)

#### **3.1. Testing Tools & Frameworks**

- **Test Framework:** Standard
- **CI/CD:** a lane with local-mode workers and the guest images above ([Open] lane to be decided); Windows scenarios in the Tier 3 cycle
- **Other Tools:** a probe pod whose security profile allows VSOCK sockets, used for the isolation scenarios; a small echo listener in the guest for port-forward scenarios; a script that turns VSOCK on for a list of existing VMs in batches and reports each result

#### **4. Entry Criteria**

The following conditions must be met before testing can begin:

- [ ] Requirements and design documents are **approved and merged**
- [ ] Test environment can be **set up and configured** (see Section II.3 - Test Environment)
- [x] Feature maturity for 5.1 is confirmed: GA
- [ ] The test build includes kubevirt#20130, #20121 and #19915 (all planned for 5.1)
- [ ] The local-mode rollout (CNV-98874) is available on the test lane
- [ ] Guest enablement for RHEL 9, RHEL 8, Windows Server 2025 and Windows 11 can be set up by the test automation (cloud-init on the default RHEL boot sources and the Windows unattended install, or ready images; see Test Limitations)

#### **5. Risks**

**Timeline/Schedule**

- **Risk:** the three fixes this plan depends on (kubevirt#20130, #20121, #19915) are planned for 5.1 (confirmed by Felix Matouschek) but may merge late in the cycle.
  - **Mitigation:** automate scenarios that do not need the fixes first (access, refusals, guests, isolation); run the migration-between-modes, default-role and `--as` scenarios as soon as a build has the fixes.
  - *Estimated impact on schedule:* low: as of 14 Dec all three are expected in 5.1; if one slips, its scenarios move with it.
  - *Sign-off:* Felix Matouschek, Martin Tessun

**Test Coverage**

- **Risk:** guest enablement for RHEL 9, RHEL 8 and Windows may not be final in time, leaving those guests checked by hand only.
  - **Mitigation:** automate RHEL 10 fully; run RHEL 9 and RHEL 8 scenarios on the default boot sources with guest enablement added through cloud-init, and Windows scenarios on VMs set up during the unattended install; switch to ready images if they are published.
  - *Areas with reduced coverage:* RHEL 9, RHEL 8 and Windows guests.
  - *Sign-off:* Felix Matouschek, Martin Tessun

**Test Environment**

- **Risk:** a lane with local-mode workers may not be ready, because switching a node's mode needs a reboot and changes the node for other lanes.
  - **Mitigation:** request dedicated workers for the VSOCK lane; until then, switch a test cluster by hand and run the local-mode scenarios there.
  - *Missing resources or infrastructure:* a CI lane with local-mode workers.
  - *Sign-off:* Felix Matouschek, Martin Tessun

**Untestable Aspects**

- **Risk:** behaviour at customer scale (tens of thousands of VSOCK VMs, many parallel sessions from automation) cannot be reproduced on a QE cluster.
  - **Mitigation:** hand scale and performance to the scale team ([CNV-103212](https://redhat.atlassian.net/browse/CNV-103212)) with QE's findings; QE runs no scale scenarios.
  - *Alternative validation approach:* scale team testing on a large cluster.
  - *Sign-off:* Felix Matouschek, Martin Tessun

**Resource Constraints**

- **Risk:** Windows guest setup (virtio-win VSOCK bridge plus OpenSSH) needs Windows skills and long image preparation.
  - **Mitigation:** prepare one golden Windows Server 2025 image early and reuse it; run Windows scenarios in the Tier 3 cycle.
  - *Current capacity gaps:* Windows guest image preparation.
  - *Sign-off:* Felix Matouschek, Martin Tessun

**Dependencies**

- **Risk:** the preference setting (CNV-102846) and the local-mode rollout (CNV-98874) are planned for 5.1 (confirmed 14 Dec) but could still slip.
  - **Mitigation:** keep their scenarios in the plan and mark them blocked; if either moves out of 5.1, move its scenarios to the release that delivers it, with sign-off.
  - *Dependent teams or components:* KubeVirt developers (preference), platform/autopilot team (rollout), RHEL (guest enablement), virtio-win (Windows bridge).
  - *Sign-off:* Felix Matouschek, Martin Tessun
- **Risk:** [Open] RHCOS may make local mode the default on all nodes ([RFE-10001](https://redhat.atlassian.net/browse/RFE-10001), Backlog; systemd backport [RHEL-326846](https://redhat.atlassian.net/browse/RHEL-326846), In Progress). Local mode would then no longer be opt-in, which changes the global-mode and mixed-mode scenarios.
  - **Mitigation:** track both tickets and the Node team's impact assessment; if the default changes before 5.1 GA, update Feature Limitations and the migration scenarios, and add a check that a fresh node starts in local mode.
  - *Dependent teams or components:* RHCOS / Node team, systemd (RHEL).
  - *Sign-off:* Felix Matouschek, Martin Tessun

---

### **III. Test Scenarios & Traceability**

- **[CNV-87275]** — As a VM administrator, I want to run a command in a VM over VSOCK, so that I can manage it without its network
  - *Test Scenario:* [Tier 2] Create a RHEL 10 VM with VSOCK turned on, run `hostname` with `virtctl ssh --vsock`, and get the VM's hostname back.
  - *Priority:* P0
- **[CNV-87275]** — As a VM administrator, I want to copy files to and from a VM over VSOCK, so that I can move logs and fixes without its network
  - *Test Scenario:* [Tier 2] Copy a 10 MB file into the VM and back with `virtctl scp --vsock`; the checksum of the returned file matches the original.
  - *Priority:* P0
- **[CNV-87275]** — As an application owner, I want to forward a port to a service in the VM over VSOCK, so that I can reach services other than SSH
  - *Test Scenario:* [Tier 2] Start an echo listener on a VSOCK port in the guest, run `virtctl port-forward --vsock --vsock-tls=false` to it, send a line, and get the same line back.
  - *Priority:* P0
- **[CNV-87275]** — As a VM administrator, I want a clear refusal for a VM without VSOCK, so that I know the cause at once
  - *Test Scenario:* [Tier 2] Run `virtctl ssh --vsock` to a VM without VSOCK; the command fails with `VSOCK is not attached.`
  - *Priority:* P0
- **[CNV-87275]** — As a VM administrator, I want a connection to a port with no listener to end promptly, so that my automation does not hang
  - *Test Scenario:* [Tier 2] Run `virtctl port-forward --vsock` to a VSOCK port with no listener and send data; the connection closes with an error within 30 seconds.
  - *Priority:* P0
- **[CNV-87275]** — As an application owner, I want a mismatched encryption setting to end promptly, so that I can see the setting is wrong
  - *Test Scenario:* [Tier 2] Run `virtctl port-forward --vsock` with encryption on (the default) to the plain echo listener; the connection closes with an error within 30 seconds and no data is echoed.
  - *Priority:* P1
- **[CNV-87275]** — As a VM administrator, I want an invalid VSOCK port to be refused, so that typos fail clearly
  - *Test Scenario:* [Tier 2] Run `virtctl port-forward --vsock` to port 0; the command fails with an error and no connection opens.
  - *Priority:* P2
- **[CNV-87275]** — As a cluster admin, I want to reach a custom agent in every VM over VSOCK, so that I can run fleet-wide checks such as security scans
  - *Test Scenario:* [Tier 2] [Open] Run an agent on a VSOCK port in three VMs (delivery method and TLS use still to be confirmed); as a cluster admin, `virtctl port-forward --vsock` to each returns that VM's agent response, and a namespace view user is refused as forbidden.
  - *Priority:* P1

- **[CNV-87275]** — As a VM administrator, I want VSOCK access to a VM with no network interface, so that isolated VMs can still be managed
  - *Test Scenario:* [Tier 2] Create a RHEL 10 VM with VSOCK and no network interface; `virtctl ssh --vsock` returns the hostname.
  - *Priority:* P0
- **[CNV-87275]** — As a VM administrator, I want VSOCK access while the guest network is down, so that I can repair a broken network
  - *Test Scenario:* [Tier 2] Turn the guest network off inside a RHEL 10 VM; `virtctl ssh` over the network fails, and `virtctl ssh --vsock` runs a command and turns the network back on, after which network SSH works again.
  - *Priority:* P0
- **[CNV-87275]** — As a VM administrator, I want VSOCK access while the guest's SSH service is stopped, so that I can restart it
  - *Test Scenario:* [Tier 2] Stop the SSH service in a RHEL 10 VM; network SSH is refused and `virtctl ssh --vsock` runs a command and starts the service again.
  - *Priority:* P1
- **[CNV-87275]** — As a VM administrator, I want VSOCK access while the guest's SSH service is hung, so that I can recover it
  - *Test Scenario:* [Tier 2] Freeze the SSH service process in a RHEL 10 VM; network SSH times out and `virtctl ssh --vsock` runs a command.
  - *Priority:* P1
- **[CNV-87275]** — As a VM administrator, I want a clear failure when the guest's SSH configuration is broken, so that I know to use the console
  - *Test Scenario:* [Tier 2] Break the SSH configuration file in a RHEL 10 VM; `virtctl ssh --vsock` fails within 30 seconds instead of hanging, and the graphical console still logs in.
  - *Priority:* P1
- **[CNV-87275]** — As a VM administrator, I want to know VSOCK cannot reach a guest stuck in boot, so that I use the console instead
  - *Test Scenario:* [Tier 2] Boot a RHEL 10 VM into emergency mode; `virtctl ssh --vsock` fails within 30 seconds and the serial or graphical console reaches the emergency shell.
  - *Priority:* P2
- **[CNV-87275]** — As a VM administrator, I want VSOCK access while both the guest network and the SSH service are down, so that I can recover a VM that is cut off in every other way
  - *Test Scenario:* [Tier 2] On a RHEL 10 VM, turn the guest network off and stop the SSH service; network SSH fails, and `virtctl ssh --vsock` runs a command that prints `SSH_CONNECTION` as `UNKNOWN 65535 UNKNOWN 65535` (proof the session came over VSOCK), then starts SSH and turns the network back on, after which network SSH works again.
  - *Priority:* P0

- **[CNV-87275]** — As a namespace admin, I want VSOCK access to VMs in my namespace by default, so that I need no extra role
  - *Test Scenario:* [Tier 2] Log in as a user with the namespace admin role and run a command with `virtctl ssh --vsock`; it returns the command output.
  - *Priority:* P0
- **[CNV-87275]** — As a namespace editor, I want VSOCK access to VMs in my namespace by default, so that I need no extra role
  - *Test Scenario:* [Tier 2] Log in as a user with the edit role and run a command with `virtctl ssh --vsock`; it returns the command output.
  - *Priority:* P0
- **[CNV-87275]** — As a cluster admin, I want viewers refused VSOCK access, so that read-only users cannot open a shell
  - *Test Scenario:* [Tier 2] Log in as a user with the view role; `virtctl ssh --vsock` is refused as forbidden, and a SubjectAccessReview for the VSOCK permission returns not allowed.
  - *Priority:* P0
- **[CNV-87275]** — As a cluster admin, I want users with no role refused VSOCK access, so that VSOCK is not open to everyone
  - *Test Scenario:* [Tier 2] Log in as a user with no role in the namespace; `virtctl ssh --vsock` is refused as forbidden.
  - *Priority:* P0
- **[CNV-87275]** — As an automation owner, I want a service account with only the VSOCK permission, so that automation gets no more access than it needs
  - *Test Scenario:* [Tier 2] Grant a custom role with only the VSOCK permission to a service account; with its token, `virtctl ssh --vsock` runs a command, while console, VNC, and VM start and stop are refused as forbidden.
  - *Priority:* P1
- **[CNV-87275]** — As a cluster admin, I want to know the VSOCK permission covers every VSOCK port, so that I can rely on the guest login for control
  - *Test Scenario:* [Tier 2] With the custom role, connect to both the SSH port and the echo port over VSOCK; both connect.
  - *Priority:* P2
- **[CNV-102150]** — As a cluster admin, I want `virtctl` VSOCK commands to act as the user I name, so that I can check what that user may do
  - *Test Scenario:* [Tier 2] Run `virtctl ssh --vsock` and `virtctl scp --vsock` with `--as` a view user; both are refused as forbidden.
  - *Priority:* P1
- **[CNV-102150]** — As an administrator managing several clusters, I want `virtctl` VSOCK commands to use the cluster I choose, so that I do not act on the wrong cluster
  - *Test Scenario:* [Tier 2] Run `virtctl ssh --vsock` and `virtctl scp --vsock` with `--kubeconfig` and `--context` for a second cluster; both reach the VM on the second cluster.
  - *Priority:* P1
- **[CNV-87275]** — As a security admin, I want every VSOCK connection in the audit log, so that I can show who accessed which VM
  - *Test Scenario:* [Tier 2] Open a VSOCK connection as a named user; the cluster audit log has an entry for the VSOCK request with that user, the namespace and the VM name.
  - *Priority:* P1
- **[CNV-87275]** — As a VM owner, I want the guest's own login to still apply over VSOCK, so that the VSOCK permission alone does not open a shell
  - *Test Scenario:* [Tier 2] As a user with the VSOCK permission, run `virtctl ssh --vsock` with a key that is not in the guest, and again with no key; both logins fail with `Permission denied (publickey,...)` and no command runs, while the same user with the guest's key gets the command output.
  - *Priority:* P1

- **[CNV-98874]** — As a cluster admin, I want other pods on a node unable to reach a VM's VSOCK, so that VSOCK is not a path around tenant isolation
  - *Test Scenario:* [Tier 2] On a local-mode node, from a probe pod on the same node, connect to a VSOCK VM's address on the SSH port; the connection is refused, while `virtctl ssh --vsock` to the same VM succeeds.
  - *Priority:* P0
- **[CNV-98874]** — As a cluster admin, I want to know a node in global mode lets pods reach a VM's VSOCK, so that I understand what local mode protects against
  - *Test Scenario:* [Tier 2] On a global-mode node, from the same probe pod used in the local-mode scenario, connect to a VSOCK VM's address on the SSH port; the connection succeeds. This is the control for the local-mode probe scenario.
  - *Priority:* P1
- **[CNV-87275]** — As a cluster admin, I want one VM unable to reach another VM's VSOCK on a local-mode node, so that tenants on one node stay apart
  - *Test Scenario:* [Tier 2] [Open] Run two VSOCK VMs on one local-mode node, on a build with kubevirt#20130 so each VM has its own address inside the guest; from inside the first, connect to the second VM's VSOCK address on the SSH port; the connection fails, while `virtctl ssh --vsock` to the second VM succeeds.
  - *Priority:* P0

- **[CNV-87275]** — As a cluster admin, I want one VM unable to reach another VM's VSOCK on a global-mode node too, so that tenants stay apart before local mode is rolled out
  - *Test Scenario:* [Tier 2] Run two VSOCK VMs on one global-mode node; from inside the first, connect to the second VM's VSOCK address on the SSH port; the connection fails (times out), while `virtctl ssh --vsock` to the second VM succeeds.
  - *Priority:* P0
- **[CNV-98874]** — As a cluster admin, I want running VSOCK VMs to keep working through the local-mode rollout, so that the rollout needs no VM changes
  - *Test Scenario:* [Tier 2] Roll out local mode to workers that run VSOCK VMs and let the nodes reboot; afterwards each VM answers `virtctl ssh --vsock` and the probe pod is refused.
  - *Priority:* P1
- **[CNV-98874]** — As a cluster admin, I want a clear security warning when I turn local mode off, so that I do not expose VMs' VSOCK to other pods by mistake
  - *Test Scenario:* [Tier 2] Turn local mode off on a worker that runs VSOCK VMs, through autopilot, and let it reboot; each VM answers `virtctl ssh --vsock`, and [Open] the docs and the cluster show a warning that other pods on the node can now reach VMs' VSOCK ([CNV-103883](https://redhat.atlassian.net/browse/CNV-103883); Feature Owner, 2026-12-15).
  - *Priority:* P1

- **[CNV-87275]** — As a VM administrator, I want VSOCK to keep working after live migration between local-mode nodes, so that maintenance does not cut my access
  - *Test Scenario:* [Tier 2] Live-migrate a VSOCK VM between two local-mode nodes; after it completes, `virtctl ssh --vsock` returns the hostname.
  - *Priority:* P0
- **[CNV-102444]** — As a cluster admin, I want VSOCK to keep working when a VM moves from a global-mode to a local-mode node, so that the rollout can happen while VMs run
  - *Test Scenario:* [Tier 2] Live-migrate a VSOCK VM from a global-mode node to a local-mode node; after it completes, `virtctl ssh --vsock` returns the hostname.
  - *Priority:* P0
- **[CNV-102444]** — As a cluster admin, I want VSOCK to keep working when a VM moves from a local-mode to a global-mode node, so that a node can be switched back
  - *Test Scenario:* [Tier 2] Live-migrate a VSOCK VM from a local-mode node to a global-mode node; after it completes, `virtctl ssh --vsock` returns the hostname.
  - *Priority:* P0
- **[CNV-87275]** — As a VM administrator, I want VSOCK to keep working when I cancel a migration, so that a cancelled move does not cut my access
  - *Test Scenario:* [Tier 2] Start a live migration of a VSOCK VM and cancel it; the VM stays on its original node and `virtctl ssh --vsock` returns the hostname.
  - *Priority:* P0
- **[CNV-87275]** — As a VM administrator, I want VSOCK to keep working when a migration fails, so that a failed move does not cut my access
  - *Test Scenario:* [Tier 2] Force a live migration of a VSOCK VM to fail; the VM stays on its original node and `virtctl ssh --vsock` returns the hostname.
  - *Priority:* P0
- **[CNV-87275]** — As an automation owner, I want to reconnect right after a migration, so that my jobs can retry
  - *Test Scenario:* [Tier 2] Keep a `virtctl ssh --vsock` session open while the VM live-migrates; the session closes, and a new connection right after the migration completes succeeds.
  - *Priority:* P1
- **[CNV-87275]** — As a VM administrator, I want VSOCK to keep working after a VM restart, so that routine operations do not cut access
  - *Test Scenario:* [Tier 2] Restart a VSOCK VM; `virtctl ssh --vsock` returns the hostname.
  - *Priority:* P1
- **[CNV-87275]** — As a VM administrator, I want VSOCK to keep working after I stop and start a VM, so that routine operations do not cut access
  - *Test Scenario:* [Tier 2] Stop and start a VSOCK VM; `virtctl ssh --vsock` returns the hostname.
  - *Priority:* P1
- **[CNV-97447]** — As a VM administrator, I want each VM on a node to answer only for itself, including VMs with large VSOCK addresses, so that I never land in the wrong VM
  - *Test Scenario:* [Tier 2] Run two VSOCK VMs on one node, one with a VSOCK address above 2147483647 and one below (addresses are random, so recreate a VM until it has the address needed); each VM stays Running with the same address in its status, and `virtctl ssh --vsock` to each returns that VM's own hostname.
  - *Priority:* P1
- **[CNV-87275]** — As a cluster admin, I want VSOCK VMs reachable after a cluster upgrade, so that upgrades do not cut access
  - *Test Scenario:* [Tier 2] Create VSOCK VMs on an earlier 5.1.z, upgrade the cluster to the next 5.1.z, and run `virtctl ssh --vsock` to each VM before and after it is moved to the new release; each returns its hostname. Reason this differs from a fresh VM: the VM keeps running on the previous release's VM pod while the cluster's access path is already upgraded.
  - *Priority:* P0
- **[CNV-87275]** — As an SRE, I want to know what happens to open VSOCK sessions during an upgrade, so that my automation can retry instead of hanging
  - *Test Scenario:* [Tier 2] Keep a `virtctl ssh --vsock` session open while the cluster upgrades to the next 5.1.z; when the virtualization API server is replaced, the session ends with an error within 30 seconds instead of hanging, a new connection succeeds right after, and the VM stays Running.
  - *Priority:* P0

- **[CNV-87275]** — As a VM administrator, I want to turn VSOCK on for an existing VM, so that older VMs can use it
  - *Test Scenario:* [Tier 2] Turn VSOCK on for a running VM without VSOCK; before the restart `virtctl ssh --vsock` fails with `VSOCK is not attached.`, and after the restart it returns the hostname.
  - *Priority:* P1
- **[CNV-87275]** — As a VM administrator, I want to turn VSOCK off for a VM, so that I can close the channel
  - *Test Scenario:* [Tier 2] Turn VSOCK off for a VSOCK VM and restart it; `virtctl ssh --vsock` then fails with `VSOCK is not attached.`
  - *Priority:* P1
- **[CNV-87275]** — As a cluster admin, I want VSOCK VMs rejected when the feature gate is off, so that the gate controls the feature
  - *Test Scenario:* [Tier 2] Turn the VSOCK feature gate off; creating a VM with VSOCK is rejected with `VSOCK feature gate is not enabled in kubevirt-config`.
  - *Priority:* P1
- **[CNV-87275]** — As a cluster admin, I want to know what happens to running VSOCK VMs when the gate is turned off, so that I can plan a rollback
  - *Test Scenario:* [Tier 2] [Open] Turn the feature gate off while a VSOCK VM runs, then try `virtctl ssh --vsock` and restart the VM; VSOCK still connects, the restart is rejected until the VSOCK setting is removed from the VM, and after removing it the VM restarts (expected behaviour from the developer preview guide, to be confirmed on 5.1).
  - *Priority:* P2
- **[CNV-102846]** — As a cluster admin, I want new VMs to get VSOCK from their preference, so that I do not edit each VM
  - *Test Scenario:* [Tier 2] Create a VM from a preference that turns VSOCK on; `virtctl ssh --vsock` returns the hostname.
  - *Priority:* P1
- **[CNV-102846]** — As a VM owner, I want my VM's own VSOCK setting to win over the preference, so that I can opt out
  - *Test Scenario:* [Tier 2] Create a VM from the same preference with VSOCK set off on the VM; `virtctl ssh --vsock` fails with `VSOCK is not attached.`
  - *Priority:* P1
- **[CNV-102846]** — As a cluster admin, I want to know an existing VM is not changed by a preference update, so that I plan a separate rollout for it
  - *Test Scenario:* [Tier 2] Turn VSOCK on in a preference used by an existing running VM and restart the VM; `virtctl ssh --vsock` fails with `VSOCK is not attached.`
  - *Priority:* P1
- **[CNV-87275]** — As an SRE, I want to turn VSOCK on for a batch of existing VMs, so that a large fleet can adopt it
  - *Test Scenario:* [Tier 2] Run the batch script on 20 VMs in batches of 5; the report lists each VM as changed and restarted, and `virtctl ssh --vsock` to each returns its hostname. A dry run on the same list changes no VM.
  - *Priority:* P1

- **[RHEL-94900]** — As a VM administrator with RHEL 9 VMs, I want VSOCK access after guest enablement, so that older guests get the same recovery path
  - *Test Scenario:* [Tier 2] On a RHEL 9.9 VM with guest enablement and the guest network turned off, `virtctl ssh --vsock` returns the hostname.
  - *Priority:* P0
- **[RHEL-94900]** — As a VM administrator with RHEL 8 VMs, I want VSOCK access after guest enablement, so that older guests get the same recovery path
  - *Test Scenario:* [Tier 2] On a RHEL 8.10 VM with guest enablement and the guest network turned off, `virtctl ssh --vsock` returns the hostname.
  - *Priority:* P0
- **[RHEL-94900]** — As a VM administrator, I want a prompt failure on a guest without enablement, so that I know the guest needs setup
  - *Test Scenario:* [Tier 2] On a RHEL 9 VM with VSOCK turned on but no guest enablement, `virtctl ssh --vsock` fails within 30 seconds.
  - *Priority:* P0
- **[RHEL-35735]** — As a Windows VM administrator, I want VSOCK access while the VM's network adapters are off, so that I can repair Windows networking
  - *Test Scenario:* [Tier 3] On a Windows Server 2025 VM with the virtio-win VSOCK bridge and OpenSSH, turn off all network adapters; `virtctl ssh --vsock` runs a PowerShell command and turns the adapters back on.
  - *Priority:* P0
- **[RHEL-35735]** — As a Windows VM administrator, I want a prompt failure when the SSH service is stopped, so that I know what to fix
  - *Test Scenario:* [Tier 3] Stop the OpenSSH service on the Windows VM; `virtctl ssh --vsock` fails within 30 seconds.
  - *Priority:* P0
- **[RHEL-35735]** — As a Windows VM administrator who may not use VNC or RDP, I want a command line over VSOCK, so that I meet audit rules
  - *Test Scenario:* [Tier 3] On a Windows VM with graphics and serial console turned off and the network adapters off, `virtctl ssh --vsock` runs a PowerShell command.
  - *Priority:* P1
- **[RHEL-35735]** — As a Windows 11 user, I want a command line over VSOCK, so that I can manage desktop VMs the same way as servers
  - *Test Scenario:* [Tier 3] On a Windows 11 Pro 25H2 VM with the virtio-win guest tools and OpenSSH Server running, `virtctl ssh --vsock` runs a PowerShell command and returns its output.
  - *Priority:* P1
- **[RHEL-35735]** — As a Windows 11 user, I want to copy files over VSOCK, so that I can move logs and fixes without the guest network
  - *Test Scenario:* [Tier 3] On the same Windows 11 VM, `virtctl scp --vsock` copies a file in and back; the checksum matches the original.
  - *Priority:* P1

---

### **IV. Sign-off and Approval**

This Software Test Plan requires sign-off from at least one person per function:

- Feature Owner: Felix Matouschek / @0xfelix
- Quality Owner: Geetika Kapoor / @geetikakay
- Product Manager: Martin Tessun / @mtessun
