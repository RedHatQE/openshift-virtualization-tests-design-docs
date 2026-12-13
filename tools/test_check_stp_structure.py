#!/usr/bin/env python3
"""Unit tests for tools/check_stp_structure.py."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from check_stp_structure import (
    HUNK_HEADER_RE,
    _deletion_affected_head_ranges,
    _map_base_line_to_head,
    fixture_git_env,
    git_env,
    load_legacy_stps,
    load_schemas,
    validate,
    validate_stp_content,
    validate_stp_file,
)

REPO_ROOT = Path(__file__).resolve().parent.parent

VALID_PARENT_STP = """# Openshift-virtualization-tests Test plan

## **Live Migration Bandwidth Control - Quality Engineering Plan**

### **Metadata & Tracking**

- **Enhancement(s):** [KubeVirt VEP 123](https://example.com/vep-123)
- **Feature Tracking:** [CNV-10001](https://issues.redhat.com/browse/CNV-10001)
- **Epic Tracking:** [CNV-10002](https://issues.redhat.com/browse/CNV-10002)
- **Feature Maturity:**
  - DP: N/A
  - TP: 4.22
  - GA: 5.0
- **QE Owner(s):** Alice Smith (@asmith)
- **Owning SIG:** sig-virt
- **Participating SIGs:** None — single-SIG feature
- **Child STPs:** None — single-SIG feature

**Document Conventions**
- **Bandwidth cap** — Maximum network throughput allowed during VM live migration.

### **Feature Overview**

This feature lets cluster administrators cap VM live migration bandwidth so migrations do not saturate production networks.

---

### **I. Motivation and Requirements Review (QE Review Guidelines)**

#### **1. Requirement & User Story Review Checklist**

- [x] **Review Requirements**
  - Cluster administrators can configure a per-migration bandwidth cap that caps live migration traffic without dropping active workloads.

- [x] **Understand Value and Customer Use Cases**
  - *Value:* Without bandwidth caps, concurrent migrations saturate node links and degrade co-located production VMs.
  - *Use cases:*
    - As a cluster admin, I want to cap live migration bandwidth, so that production traffic remains unaffected during node maintenance.

- [x] **Testability**
  - *Unclear or untestable requirements:* None — all requirements are testable and unambiguous.

- [x] **Acceptance Criteria**
  - Live migration obeys the configured bandwidth cap within 10% tolerance while keeping guest traffic responsive.
  - *Gaps or missing criteria:* None — acceptance criteria cover all requirements and value claims.

- [x] **Non-Functional Requirements (NFRs)**
  - *Applicable NFRs:*
    - Monitoring: Prometheus metric reports active migration bandwidth rate.
    - Observability: Migration status reflects applied bandwidth cap.
    - Performance: Migration throughput stays within 10% of the configured cap.
    - Security: Only cluster admins may edit cluster-wide migration bandwidth settings.
    - Downtime: Guest cutover downtime stays under 500ms.
    - Connectivity: Guest TCP connections stay established throughout migration.
  - *Non-applicable or uncovered NFRs:*
    - UI, Usability: Not applicable — API-only setting with no console changes.
    - Documentation: Verified by docs team release notes review.
    - Scalability, Portability: Not applicable — single-node migration rate control without platform variance.

#### **2. Feature Limitations**

- **Bandwidth caps do not apply to post-copy migration phases.**
  - *Sign-off:* Bob Jones (@bjones)

#### **3. Technology and Design Review**

- [x] **Developer Handoff/QE Kickoff**
  - *Key takeaways and concerns:* Bandwidth throttling relies on libvirt migration parameters; zero-value disables throttling.

- [x] **Technology Challenges**
  - Measuring steady-state migration throughput requires sustained memory dirtying in the guest.
  - *Impact on testing approach:* Run a deterministic guest memory workload during migration tests.

- [x] **API Extensions**
  - Added bandwidth limit field on VirtualMachineInstanceMigration policy.
  - *Testing impact:* Add API validation and end-to-end live migration tests.

- [x] **Test Environment Needs**
  - *See environment requirements in Section II.3 and testing tools in Section II.3.1*

- [x] **Topology Considerations**
  - Multi-node cluster with at least two schedulable workers on a shared migration network.
  - *Impact on test design:* Schedule source and target pods on separate worker nodes.

### **II. Software Test Plan (STP)**

#### **1. Scope of Testing**

**Testing Goals**

- **[P0][TP]** Live migration respects the configured bandwidth cap without disrupting guest workloads
- **[P0]** Invalid bandwidth cap values are rejected by API validation without affecting running VMs
- **[P1]** Cluster upgrade preserves configured migration bandwidth policies

**Out of Scope (Testing Scope Exclusions)**

- **Windows guest OS validation**
  - *Rationale:* Bandwidth throttling is guest-OS agnostic; Linux guests provide full coverage.
  - *Sign-off (Quality Owner or Product Manager):* Carol White (@cwhite)

**Test Limitations**

- **None — reviewed and confirmed that no test limitations apply for this release.**
  - *Sign-off:* Alice Smith (@asmith)

#### **2. Test Strategy**

**Functional**

- [x] **Functional Testing** — Validates that the feature works according to specified requirements and user stories
  - *Details:* Verify valid caps throttle migration and invalid caps are rejected.

- [x] **Automation Testing** — Confirms test automation plan is in place for CI and regression coverage
  - *Details:* All Tier 1 and Tier 2 scenarios automated in nightly CI.

- [x] **Regression Testing** — Verifies that new changes do not break existing functionality
  - *Details:* Run existing sig-virt live migration regression suite.

- [ ] **Self-Validation Testing** — Should any of the new tests be included in the self-validation test package?
  - *Details:* Not applicable — specialized tuning option rather than baseline cluster health.

**Non-Functional**

- [x] **Performance Testing** — Validates feature performance meets requirements
  - *Details:* Measure migration throughput against configured cap.

- [ ] **Scale Testing** — Validates feature behavior under increased load
  - *Details:* Not applicable — no cluster-wide scale changes.

- [x] **Security Testing** — Verifies security requirements
  - *Details:* Verify RBAC blocks non-admin updates to cluster policy.

- [ ] **Usability Testing** — Validates user experience
  - *Details:* Not applicable — no UI or CLI changes.

- [x] **Monitoring** — Does the feature require metrics and/or alerts?
  - *Details:* Verify migration bandwidth Prometheus metric updates during throttled migrations.

**Integration & Compatibility**

- [x] **Compatibility Testing** — Ensures feature works across supported platforms
  - *Details:* Verify existing migration policies without caps continue to work.

- [x] **Upgrade Testing** — Validates upgrade paths from previous versions
  - *Details:* Verify configured cap persists across cluster upgrade.

- [ ] **Dependencies** — Blocked by deliverables from other components/products
  - *Details:* None — all libvirt dependencies are merged.

- [ ] **Cross Integrations** — Does the feature affect other features
  - *Details:* None — isolated to sig-virt live migration.

**Infrastructure**

- [ ] **Cloud Testing** — Does the feature require multi-cloud platform testing?
  - *Details:* Not applicable — bare-metal migration behavior applies uniformly.

#### **3. Test Environment**

- **Cluster Topology:** 3-master/3-worker bare-metal
- **OCP & OpenShift Virtualization Version(s):** OCP 4.22 with OpenShift Virtualization 4.22
- **CPU Virtualization:** VT-x (Intel) or AMD-V enabled
- **Compute Resources:** Minimum per worker node: 8 vCPUs, 32GB RAM
- **Special Hardware:** N/A — standard hardware only
- **Storage:** ocs-storagecluster-ceph-rbd-virtualization
- **Network:** OVN-Kubernetes, IPv4
- **Required Operators:** N/A — standard OpenShift Virtualization operators only
- **Platform:** Bare metal
- **Special Configurations:** N/A — standard connected cluster

#### **3.1. Testing Tools & Frameworks**

- **Test Framework:** Standard
- **CI/CD:** N/A — standard CI lanes cover this feature
- **Other Tools:** N/A — no extra tooling needed

#### **4. Entry Criteria**

The following conditions must be met before testing can begin:

- [x] Requirements and design documents are **approved and merged**
- [ ] Test environment can be **set up and configured** (see Section II.3 - Test Environment)
- [x] None — the two criteria above cover this feature

#### **5. Risks**

**Timeline/Schedule**

- **Risk:** Late merge of Prometheus metric changes may compress monitoring test execution.
  - **Mitigation:** Run functional bandwidth tests first and stage metric validation once merged.
  - *Estimated impact on schedule:* Up to 3 days delay for monitoring tests.
  - *Sign-off:* Carol White (@cwhite)

**Test Coverage**

- **Risk:** None — all acceptance criteria are covered by automated Tier 1/2 tests.
  - **Mitigation:** Not applicable — no coverage gap expected.

**Test Environment**

- **Risk:** None — standard 3-master/3-worker bare-metal lab clusters are reserved.
  - **Mitigation:** Not applicable — lab capacity is confirmed.

**Untestable Aspects**

- **Risk:** None — all scenarios are reproducible on standard bare-metal clusters.
  - **Mitigation:** Not applicable — no untestable scenarios identified.

**Resource Constraints**

- **Risk:** None — assigned QE engineer has full bandwidth for this release.
  - **Mitigation:** Not applicable — staffing is confirmed.

**Dependencies**

- **Risk:** None — no external team dependencies remain open.
  - **Mitigation:** Not applicable — all dependencies are resolved.

**Other**

- **Risk:** None — no additional risks identified beyond the categories above.
  - **Mitigation:** Not applicable — no other risks apply.

---

### **III. Test Scenarios & Traceability**

- **[CNV-10001]** — As a cluster admin, I want to cap live migration bandwidth, so that production traffic stays unaffected
  - *Test Scenario:* [Tier 1] Configure a 100MiB/s bandwidth cap, live migrate a memory-dirtying VM, and verify migration completes with observed throughput within 10% of the cap
  - *Priority:* P0 [TP]
- **[CNV-10001](https://issues.redhat.com/browse/CNV-10001)** — As a cluster admin, I want invalid bandwidth caps rejected, so that misconfiguration does not break running VMs
  - *Test Scenario:* [Tier 2] Submit a negative bandwidth cap value and verify the API returns a validation error while leaving running VMs unchanged
  - *Priority:* P0

---

### **IV. Sign-off and Approval**

This Software Test Plan requires sign-off from at least one person per function:

- Feature Owner: Bob Jones (@bjones)
- Quality Owner: Alice Smith (@asmith)
- Product Manager: Carol White (@cwhite)
"""

VALID_CHILD_STP = """# Openshift-virtualization-tests Test plan

## **Dual-Stream RHCOS — Network Scope - Quality Engineering Plan**

### **Metadata & Tracking**

- **Parent STP:** [Parent STP](./stp.md)
- **Feature Tracking:** [CNV-20001](https://issues.redhat.com/browse/CNV-20001)
- **Epic Tracking:** Same as parent
- **QE Owner(s):** Dana Lee (@dlee)
- **SIG:** sig-network

### **Feature Overview**

This child STP covers sig-network live migration and secondary network connectivity across RHCOS 9 and RHCOS 10 workers.

---

### **I. Motivation and Requirements Review (QE Review Guidelines)**

#### **1. Requirement & User Story Review Checklist**

- [x] **Review Requirements**
  - VMs attached to secondary bridge networks keep connectivity after migrating between RHCOS 9 and RHCOS 10 workers.

- [x] **Testability**
  - *Unclear or untestable requirements:* None — all SIG-specific requirements are testable and unambiguous.

- [x] **Acceptance Criteria**
  - Secondary network traffic resumes with zero manual reconfiguration after cross-stream live migration.
  - *Gaps or missing criteria:* None — SIG-specific acceptance criteria cover all SIG-specific requirements.

- [x] **Non-Functional Requirements (NFRs)**
  - *SIG-specific NFRs:*
    - Connectivity: Secondary network packet loss stays within expected live migration cutover window.
  - *NFRs not covered or N/A:*
    - All other NFRs are covered by the parent STP.

#### **2. Feature Limitations**

- **None — reviewed and confirmed that no SIG-specific feature limitations apply**
  - *Sign-off:* Dana Lee (@dlee)

#### **3. Technology and Design Review**

- [x] **Developer Handoff/QE Kickoff**
  - *Key takeaways and concerns:* OVS bridge configuration matches across RHCOS 9 and RHCOS 10 worker nodes.

- [x] **Technology Challenges**
  - Ensuring consistent MTU across mixed worker OS images.
  - *Impact on testing approach:* Verify MTU on both worker streams before starting migration tests.

- [x] **API Extensions**
  - N/A — see parent STP
  - *Testing impact:* N/A — see parent STP

- [x] **Test Environment Needs**
  - *See environment requirements in Section II.3 and testing tools in Section II.3.1*

- [x] **Topology Considerations**
  - Cluster with at least one RHCOS 9 worker and one RHCOS 10 worker connected to the same secondary VLAN.
  - *Impact on test design:* Pin source and destination VMs across opposite RHCOS streams.

### **II. Software Test Plan (STP)**

#### **1. Scope of Testing**

**Testing Goals**

- **[P0]** VMs with secondary bridge networks preserve connectivity across RHCOS 9 and RHCOS 10 live migration
- **[P0]** Cross-stream migration fails cleanly when target worker lacks the required bridge network

**Out of Scope (Testing Scope Exclusions)**

- **SR-IOV dual-stream validation**
  - *Rationale:* SR-IOV hardware is not allocated to dual-stream network lanes this cycle.
  - *Sign-off (Quality Owner or Product Manager):* Carol White (@cwhite)

**Test Limitations**

- **None — reviewed and confirmed that no SIG-specific test limitations apply.**
  - *Sign-off:* Dana Lee (@dlee)

#### **2. Test Strategy**

**Functional**

- [x] **Functional Testing**
  - *Details:* Validate secondary bridge connectivity before and after cross-stream migration.

- [x] **Automation Testing**
  - *Details:* Automated in sig-network dual-stream Tier 2 lane.

- [x] **Regression Testing**
  - *Details:* Run existing sig-network bridge regression tests on dual-stream cluster.

- [ ] **Self-Validation Testing** — Tests to include in the self-validation package
  - *Details:* Covered by parent STP.

**Non-Functional**

- [ ] **Performance Testing**
  - *Details:* Covered by parent STP.

- [ ] **Scale Testing**
  - *Details:* Covered by parent STP.

- [ ] **Security Testing**
  - *Details:* Covered by parent STP.

- [ ] **Usability Testing**
  - *Details:* Covered by parent STP.

- [ ] **Monitoring**
  - *Details:* Covered by parent STP.

**Integration & Compatibility**

- [x] **Compatibility Testing**
  - *Details:* Verify bridge CNI compatibility between RHCOS 9 and RHCOS 10 workers.

- [ ] **Upgrade Testing**
  - *Details:* Covered by parent STP.

- [ ] **Dependencies**
  - *Details:* None — NMState operator supports both RHCOS streams.

- [ ] **Cross Integrations**
  - *Details:* Covered by parent STP.

**Infrastructure**

- [ ] **Cloud Testing**
  - *Details:* N/A — bare-metal secondary VLANs only.

#### **3. Test Environment**

- Dual-stream cluster with NMState secondary bridge configured on both RHCOS 9 and RHCOS 10 workers.

#### **3.1. Testing Tools & Frameworks**

- **Test Framework:** Standard
- **CI/CD:** Dual-stream sig-network nightly lane
- **Other Tools:** N/A — no extra tooling beyond parent STP

#### **4. Entry Criteria**

- [x] Secondary bridge network is configured across both RHCOS 9 and RHCOS 10 workers

#### **5. Risks**

Feature-wide risks are stated in the parent STP ([Risks](./stp.md#5-risks)) and are not repeated here.

None beyond the parent STP.

---

### **III. Test Scenarios & Traceability**

- **[CNV-20001]** — As a VM owner, I want secondary network traffic to survive cross-stream migration, so that worker upgrades do not disrupt applications
  - *Test Scenario:* [Tier 2] Live migrate a VM attached to a secondary bridge from RHCOS 9 to RHCOS 10 and verify continuous ping reachability
  - *Priority:* P0

---

### **IV. Sign-off and Approval**

This Software Test Plan requires sign-off from at least one person per function:

- Feature Owner: Bob Jones (@bjones)
- Quality Owner: Dana Lee (@dlee)
- Product Manager: Carol White (@cwhite)
"""


def _isolated_fixture_git_env() -> dict[str, str]:
    env = fixture_git_env()
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    return env


class CheckStpStructureTest(unittest.TestCase):
    def setUp(self) -> None:
        env_patch = patch.dict(os.environ, _isolated_fixture_git_env(), clear=True)
        env_patch.start()
        self.addCleanup(env_patch.stop)

    def make_repo(self, extra_files: dict[str, str] | None = None) -> Path:
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        tmpl_dir = root / "stps/stp-template"
        tmpl_dir.mkdir(parents=True)
        shutil.copy2(REPO_ROOT / "stps/stp-template/stp.md", tmpl_dir / "stp.md")
        shutil.copy2(REPO_ROOT / "stps/stp-template/child-stp.md", tmpl_dir / "child-stp.md")
        for rel, content in (extra_files or {}).items():
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        return root

    @staticmethod
    def git(root: Path, *args: str) -> str:
        cmd = ["git", *args]
        if args and args[0] == "commit":
            empty_hooks = root / ".git" / "empty-hooks"
            empty_hooks.mkdir(parents=True, exist_ok=True)
            cmd = ["git", "-c", "commit.gpgSign=false", "-c", f"core.hooksPath={empty_hooks}", *args]
        res = subprocess.run(cmd, cwd=root, check=True, capture_output=True, text=True, env=_isolated_fixture_git_env())
        return res.stdout.strip()

    def init_git(self, root: Path) -> str:
        self.git(root, "init")
        self.git(root, "config", "user.email", "test@example.com")
        self.git(root, "config", "user.name", "Test")
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "initial")
        return self.git(root, "rev-parse", "HEAD")

    def test_valid_parent_and_child_stps_pass(self) -> None:
        root = self.make_repo(
            {
                "stps/sig-virt/bandwidth.md": VALID_PARENT_STP,
                "stps/sig-virt/dual-stream/stp.md": VALID_PARENT_STP,
                "stps/sig-virt/dual-stream/network.md": VALID_CHILD_STP,
            }
        )
        self.assertEqual(validate(root, legacy_stps=frozenset()), [])

    def test_live_repo_passes_offline_and_legacy_set_is_minimal(self) -> None:
        self.assertEqual(validate(REPO_ROOT), [])
        parent_schema, child_schema = load_schemas(REPO_ROOT)
        stps_dir = REPO_ROOT / "stps"
        for rel in load_legacy_stps(REPO_ROOT):
            path = REPO_ROOT / rel
            self.assertTrue(path.is_file(), f"LEGACY_STPS entry missing: {rel}")
            diags, is_filled = validate_stp_file(path, REPO_ROOT, stps_dir, parent_schema, child_schema)
            self.assertTrue(is_filled, f"LEGACY_STPS entry is exempt and should be removed: {rel}")
            self.assertTrue(diags, f"LEGACY_STPS entry already passes and should be removed: {rel}")

    def test_schema_is_derived_dynamically_from_template(self) -> None:
        # Adding a new Section IV role in stp.md enforces it without code changes
        root = self.make_repo({"stps/sig-virt/bandwidth.md": VALID_PARENT_STP})
        tmpl = root / "stps/stp-template/stp.md"
        base_tmpl = tmpl.read_text(encoding="utf-8")
        tmpl.write_text(
            base_tmpl.replace(
                "- Product Manager: [Name / @github-handle]",
                "- Product Manager: [Name / @github-handle]\n- Security Reviewer: [Name / @github-handle]",
            ),
            encoding="utf-8",
        )
        errors = validate(root, legacy_stps=frozenset())
        self.assertTrue(any("Security Reviewer" in e for e in errors), errors)

        # Adding a new NFR category in stp.md enforces it without code changes
        tmpl.write_text(
            base_tmpl.replace(
                "    - Connectivity: [Target, or move below with reason]",
                "    - Connectivity: [Target, or move below with reason]\n    - Compliance: [Target, or move below with reason]",
            ),
            encoding="utf-8",
        )
        errors_nfr = validate(root, legacy_stps=frozenset())
        self.assertTrue(any("missing NFR category 'Compliance'" in e for e in errors_nfr), errors_nfr)

        # Adding a new risk category in stp.md enforces it without code changes
        tmpl.write_text(
            base_tmpl.replace(
                "**Other**\n",
                "**Compliance**\n\n"
                "- **Risk:** [Compliance risk]\n"
                "  - **Mitigation:** [Plan]\n"
                "  - *Sign-off:* [Name]\n\n"
                "**Other**\n",
            ),
            encoding="utf-8",
        )
        errors_risk = validate(root, legacy_stps=frozenset())
        self.assertTrue(any("missing required subheading 'Compliance'" in e for e in errors_risk), errors_risk)

    def test_moved_stub_is_exempt_and_smuggling_is_caught(self) -> None:
        stub = "<!-- STP-MOVED-TO: stps/sig-virt/bandwidth.md -->\n\n# MOVED\n\nMoved to [new](bandwidth.md).\n"
        root = self.make_repo(
            {
                "stps/sig-virt/old.md": stub,
                "stps/sig-virt/bandwidth.md": VALID_PARENT_STP,
            }
        )
        self.assertEqual(validate(root, legacy_stps=frozenset()), [])

        # Smuggling: a filled STP containing # MOVED + STP-MOVED-TO marker alongside STP sections must NOT be exempt
        smuggled = (
            "<!-- STP-MOVED-TO: stps/sig-virt/bandwidth.md -->\n\n# MOVED\n\n"
            + VALID_PARENT_STP.replace("#### **3.1. Testing Tools & Frameworks**", "#### **3.1. Wrong Heading**")
        )
        root_smuggle = self.make_repo({"stps/sig-virt/smuggled.md": smuggled})
        errors = validate(root_smuggle, legacy_stps=frozenset())
        self.assertTrue(errors, "smuggled moved-stub STP must not be treated as exempt")
        self.assertTrue(any("Wrong Heading" in e for e in errors), errors)

    def test_symlinks_are_rejected(self) -> None:
        root = self.make_repo({"stps/sig-virt/bandwidth.md": VALID_PARENT_STP})
        os.symlink("bandwidth.md", root / "stps/sig-virt/link.md")
        errors = validate(root, legacy_stps=frozenset())
        self.assertTrue(any("symlinked STP" in e for e in errors), errors)

        root2 = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root2, ignore_errors=True)
        real = root2 / "real-stps"
        real.mkdir()
        os.symlink("real-stps", root2 / "stps")
        self.assertTrue(any("symlinked STP roots" in e for e in validate(root2, legacy_stps=frozenset())))

        # Symlinked stps/stp-template directory pointing outside repo is rejected (validate and load_schemas)
        outside_tmpl = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, outside_tmpl, ignore_errors=True)
        shutil.copy2(REPO_ROOT / "stps/stp-template/stp.md", outside_tmpl / "stp.md")
        shutil.copy2(REPO_ROOT / "stps/stp-template/child-stp.md", outside_tmpl / "child-stp.md")
        root3 = self.make_repo({"stps/sig-virt/bandwidth.md": VALID_PARENT_STP})
        shutil.rmtree(root3 / "stps/stp-template")
        os.symlink(outside_tmpl, root3 / "stps/stp-template")
        errors_tmpl = validate(root3, legacy_stps=frozenset())
        self.assertTrue(any("stps/stp-template" in e and "symlink" in e for e in errors_tmpl), errors_tmpl)
        with self.assertRaisesRegex(ValueError, "symlinked template is not allowed"):
            load_schemas(root3)

        # Symlinked subdirectory under stps/ (e.g. stps/sig-virt -> ../outside) rejected offline AND under --base-ref
        outside_sig = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, outside_sig, ignore_errors=True)
        (outside_sig / "bandwidth.md").write_text(VALID_PARENT_STP, encoding="utf-8")
        root4 = self.make_repo()
        base4 = self.init_git(root4)
        os.symlink(outside_sig, root4 / "stps/sig-virt")
        errors_offline = validate(root4, legacy_stps=frozenset())
        self.assertTrue(any("stps/sig-virt" in e and "symlink" in e for e in errors_offline), errors_offline)
        self.git(root4, "add", "stps/sig-virt")
        self.git(root4, "commit", "-m", "add symlinked sig dir")
        errors_pr = validate(root4, base_ref=base4)
        self.assertTrue(any("stps/sig-virt" in e and "symlink" in e for e in errors_pr), errors_pr)

    def test_heading_missing_extra_reordered(self) -> None:
        bad = VALID_PARENT_STP.replace(
            "### **III. Test Scenarios & Traceability**",
            "### **III. Test Scenarios & Traceability**\n\n#### **III.1. Extra Subsection**",
        )
        root = self.make_repo({"stps/sig-virt/bad.md": bad})
        errors = validate(root, legacy_stps=frozenset())
        self.assertTrue(any("III.1. Extra Subsection" in e for e in errors), errors)

    def test_metadata_feature_maturity_and_document_conventions(self) -> None:
        # Missing TP under Feature Maturity
        bad_maturity = VALID_PARENT_STP.replace("  - TP: 4.22\n", "")
        root = self.make_repo({"stps/sig-virt/bad.md": bad_maturity})
        errors = validate(root, legacy_stps=frozenset())
        self.assertTrue(any("missing required sub-key 'TP'" in e for e in errors), errors)

        # Document Conventions omitted -> valid
        no_conv = VALID_PARENT_STP.replace(
            "**Document Conventions**\n- **Bandwidth cap** — Maximum network throughput allowed during VM live migration.\n\n",
            "",
        )
        root2 = self.make_repo({"stps/sig-virt/ok.md": no_conv})
        self.assertEqual(validate(root2, legacy_stps=frozenset()), [])

        # Document Conventions with Markdown table (both with and without blank line) -> rejected
        for replacement in (
            "\n| Term | Definition |\n| --- | --- |\n| Bandwidth cap | Max throughput |",
            "| Term | Definition |\n| --- | --- |\n| Bandwidth cap | Max throughput |",
        ):
            table_conv = VALID_PARENT_STP.replace(
                "- **Bandwidth cap** — Maximum network throughput allowed during VM live migration.",
                replacement,
            )
            root3 = self.make_repo({"stps/sig-virt/table.md": table_conv})
            errors3 = validate(root3, legacy_stps=frozenset())
            self.assertTrue(any("table" in e.lower() or "bullets only" in e.lower() for e in errors3), errors3)

    def test_parent_nfrs_must_cover_all_template_categories(self) -> None:
        missing_nfr = VALID_PARENT_STP.replace("    - Connectivity: Guest TCP connections stay established throughout migration.\n", "")
        root = self.make_repo({"stps/sig-virt/bad.md": missing_nfr})
        errors = validate(root, legacy_stps=frozenset())
        self.assertTrue(any("missing NFR category 'Connectivity'" in e for e in errors), errors)

    def test_testing_goals_ordering_and_phase_tags(self) -> None:
        out_of_order = VALID_PARENT_STP.replace(
            "- **[P0][TP]** Live migration respects the configured bandwidth cap without disrupting guest workloads\n"
            "- **[P0]** Invalid bandwidth cap values are rejected by API validation without affecting running VMs\n"
            "- **[P1]** Cluster upgrade preserves configured migration bandwidth policies",
            "- **[P1]** Cluster upgrade preserves configured migration bandwidth policies\n"
            "- **[P0][TP]** Live migration respects the configured bandwidth cap without disrupting guest workloads",
        )
        root = self.make_repo({"stps/sig-virt/bad.md": out_of_order})
        errors = validate(root, legacy_stps=frozenset())
        self.assertTrue(any("out of order" in e for e in errors), errors)

    def test_risks_parent_and_child_rules(self) -> None:
        # Parent "Risk: None — ..." omitting supplemental + Sign-off -> passes
        parent_all_none = VALID_PARENT_STP.replace(
            "- **Risk:** Late merge of Prometheus metric changes may compress monitoring test execution.\n"
            "  - **Mitigation:** Run functional bandwidth tests first and stage metric validation once merged.\n"
            "  - *Estimated impact on schedule:* Up to 3 days delay for monitoring tests.\n"
            "  - *Sign-off:* Carol White (@cwhite)",
            "- **Risk:** None — Prometheus metric changes are already merged.\n"
            "  - **Mitigation:** Not applicable — no schedule delay expected.",
        )
        self.assertEqual(validate(self.make_repo({"stps/sig-virt/none.md": parent_all_none}), legacy_stps=frozenset()), [])

        # Parent real risk missing Sign-off -> fails
        bad_parent = VALID_PARENT_STP.replace("  - *Sign-off:* Carol White (@cwhite)\n", "", 1)
        errors = validate(self.make_repo({"stps/sig-virt/bad.md": bad_parent}), legacy_stps=frozenset())
        self.assertTrue(any("missing required risk sub-key 'Sign-off'" in e for e in errors), errors)

        # Parent real risk omitting supplemental field -> fails
        missing_supp = VALID_PARENT_STP.replace(
            "  - *Estimated impact on schedule:* Up to 3 days delay for monitoring tests.\n",
            "",
        )
        errors_supp = validate(self.make_repo({"stps/sig-virt/bad-supp.md": missing_supp}), legacy_stps=frozenset())
        self.assertTrue(
            any("missing required risk sub-key 'Estimated impact on schedule'" in e for e in errors_supp),
            errors_supp,
        )

        # Parent real risk under Other (no supplemental field) passes with Mitigation + Sign-off, fails without Sign-off
        other_real = VALID_PARENT_STP.replace(
            "**Other**\n\n"
            "- **Risk:** None — no additional risks identified beyond the categories above.\n"
            "  - **Mitigation:** Not applicable — no other risks apply.",
            "**Other**\n\n"
            "- **Risk:** Third-party lab maintenance window could interrupt long-running soak tests.\n"
            "  - **Mitigation:** Reschedule soak run outside lab maintenance window.\n"
            "  - *Sign-off:* Carol White (@cwhite)",
        )
        self.assertEqual(validate(self.make_repo({"stps/sig-virt/other-ok.md": other_real}), legacy_stps=frozenset()), [])
        other_no_signoff = other_real.replace(
            "  - **Mitigation:** Reschedule soak run outside lab maintenance window.\n"
            "  - *Sign-off:* Carol White (@cwhite)",
            "  - **Mitigation:** Reschedule soak run outside lab maintenance window.",
        )
        errors_other = validate(self.make_repo({"stps/sig-virt/other-bad.md": other_no_signoff}), legacy_stps=frozenset())
        self.assertTrue(any("Risks -> 'Other': missing required risk sub-key 'Sign-off'" in e for e in errors_other), errors_other)

        # Child collapsing Section II.5 to "None beyond the parent STP" -> passes; omitting both -> fails
        self.assertEqual(
            validate(self.make_repo({"stps/sig-virt/feat/network.md": VALID_CHILD_STP}), legacy_stps=frozenset()),
            [],
        )
        child_empty_risks = VALID_CHILD_STP.replace("None beyond the parent STP.", "See parent.")
        errors_empty = validate(
            self.make_repo({"stps/sig-virt/feat/network.md": child_empty_risks}), legacy_stps=frozenset()
        )
        self.assertTrue(any("None beyond the parent STP" in e for e in errors_empty), errors_empty)

        # Child with a subset of template risk categories -> passes
        child_with_risk = VALID_CHILD_STP.replace(
            "None beyond the parent STP.",
            "**Dependencies**\n\n"
            "- **Risk:** NMState bridge plugin update could slip.\n"
            "  - **Mitigation:** Test against previous NMState release while waiting.\n"
            "  - *Dependent teams or components:* NMState operator team.\n"
            "  - *Sign-off:* Carol White (@cwhite)\n\n"
            "**Other**\n\n"
            "- **Risk:** Secondary VLAN switch maintenance may interrupt nightly runs.\n"
            "  - **Mitigation:** Re-run failed lane on next window.\n"
            "  - *Sign-off:* Dana Lee (@dlee)",
        )
        self.assertEqual(
            validate(self.make_repo({"stps/sig-virt/feat/network.md": child_with_risk}), legacy_stps=frozenset()),
            [],
        )

        # Child with present category missing Sign-off -> fails
        child_bad_risk = child_with_risk.replace("  - *Sign-off:* Carol White (@cwhite)\n", "")
        errors3 = validate(self.make_repo({"stps/sig-virt/feat/network.md": child_bad_risk}), legacy_stps=frozenset())
        self.assertTrue(any("missing required risk sub-key 'Sign-off'" in e for e in errors3), errors3)

        # Parent "Risk: None — ..." with bare "Mitigation: N/A" fails, while continuation justification passes
        bare_na = VALID_PARENT_STP.replace(
            "  - **Mitigation:** Not applicable — no other risks apply.",
            "  - **Mitigation:** N/A",
            1,
        )
        errors_bare_na = validate(self.make_repo({"stps/sig-virt/bare-na.md": bare_na}), legacy_stps=frozenset())
        self.assertTrue(any("requires a short justification" in e for e in errors_bare_na), errors_bare_na)

        na_with_continuation = VALID_PARENT_STP.replace(
            "  - **Mitigation:** Not applicable — no other risks apply.",
            "  - **Mitigation:** N/A\n\n    Covered by acceptance tests.",
            1,
        )
        self.assertEqual(
            validate(self.make_repo({"stps/sig-virt/na-cont.md": na_with_continuation}), legacy_stps=frozenset()),
            [],
        )

        # Child with unknown risk category -> fails
        child_custom = VALID_CHILD_STP.replace(
            "None beyond the parent STP.",
            "**Custom Risk**\n\n- **Risk:** Foo\n  - **Mitigation:** Bar\n  - *Sign-off:* Alice",
        )
        errors4 = validate(self.make_repo({"stps/sig-virt/feat/network.md": child_custom}), legacy_stps=frozenset())
        self.assertTrue(any("unexpected bold subheading 'Custom Risk'" in e for e in errors4), errors4)

    def test_section_iii_exact_keys_tier_and_priority(self) -> None:
        # Extra sub-keys (e.g. *Tier:*, *Test ID:*) rejected
        for extra_name, extra_val in (("Tier", "Tier 1"), ("Test ID", "T-101")):
            extra_key = VALID_PARENT_STP.replace(
                "  - *Priority:* P0 [TP]\n",
                f"  - *Priority:* P0 [TP]\n  - *{extra_name}:* {extra_val}\n",
            )
            errors = validate(self.make_repo({"stps/sig-virt/bad.md": extra_key}), legacy_stps=frozenset())
            self.assertTrue(any(f"unexpected sub-key '{extra_name}'" in e for e in errors), (extra_name, errors))

        # Missing Tier prefix rejected
        no_tier = VALID_PARENT_STP.replace("[Tier 1] Configure", "Configure")
        errors2 = validate(self.make_repo({"stps/sig-virt/bad2.md": no_tier}), legacy_stps=frozenset())
        self.assertTrue(any("[Tier 1]" in e for e in errors2), errors2)

        # Invalid Priority or invalid phase tag rejected
        for bad_val in ("High", "P0 [BETA]"):
            bad_prio = VALID_PARENT_STP.replace("*Priority:* P0 [TP]", f"*Priority:* {bad_val}")
            errors3 = validate(self.make_repo({"stps/sig-virt/bad3.md": bad_prio}), legacy_stps=frozenset())
            self.assertTrue(any("Priority" in e for e in errors3), (bad_val, errors3))

    def test_surviving_html_comments_and_code_exemption(self) -> None:
        # Real HTML comment flagged with exact 1-based line number
        with_comment = VALID_PARENT_STP.replace(
            "### **Feature Overview**\n\n",
            "### **Feature Overview**\n\n<!-- leftover guidance -->\n\n",
        )
        root = self.make_repo({"stps/sig-virt/comment.md": with_comment})
        errors = validate(root, legacy_stps=frozenset())
        expected_line = with_comment.splitlines().index("<!-- leftover guidance -->") + 1
        self.assertTrue(any(f"stps/sig-virt/comment.md:{expected_line}:" in e and "HTML comment" in e for e in errors), errors)

        # Short HTML comments <!--> and <!---> are flagged on their single line without swallowing the rest of the file
        for short_comment in ("<!-->", "<!--->"):
            with_short = VALID_PARENT_STP.replace(
                "### **Feature Overview**\n\n",
                f"### **Feature Overview**\n\n{short_comment}\n\n",
            )
            short_line = with_short.splitlines().index(short_comment) + 1
            short_errors = validate(
                self.make_repo({"stps/sig-virt/short.md": with_short}),
                legacy_stps=frozenset(),
            )
            self.assertEqual(len(short_errors), 1, (short_comment, short_errors))
            self.assertIn(f"stps/sig-virt/short.md:{short_line}:", short_errors[0])
            self.assertIn("HTML comment", short_errors[0])

        # Unclosed `<!--` in a paragraph is flagged on its exact 1-based line number
        with_unclosed = VALID_PARENT_STP.replace(
            "This feature lets cluster administrators",
            "Inline `<!--` is fine, then\nThis feature lets cluster administrators <!-- leftover",
        )
        unclosed_line = next(
            i for i, line in enumerate(with_unclosed.splitlines(), start=1) if "<!-- leftover" in line
        )
        unclosed_errors = validate(
            self.make_repo({"stps/sig-virt/unclosed.md": with_unclosed}),
            legacy_stps=frozenset(),
        )
        self.assertEqual(len(unclosed_errors), 1, unclosed_errors)
        self.assertIn(f"stps/sig-virt/unclosed.md:{unclosed_line}:", unclosed_errors[0])
        self.assertIn("HTML comment", unclosed_errors[0])

        # Comment (closed or unclosed) inside inline code, backtick/tilde fenced code block, or 4-space indented code block NOT flagged
        with_code_comment = VALID_PARENT_STP.replace(
            "This feature lets cluster administrators",
            "Inline `<!-- not a comment -->` and `<!--` example.\n\n"
            "```markdown\n<!-- also ignored -->\n<!-- unclosed fenced ignored\n```\n\n"
            "~~~html\n<!-- tilde fence ignored -->\n~~~\n\n"
            "    <!-- 4-space indented code block ignored -->\n\n"
            "This feature lets cluster administrators",
        )
        root2 = self.make_repo({"stps/sig-virt/code.md": with_code_comment})
        self.assertEqual(validate(root2, legacy_stps=frozenset()), [])

    def test_placeholders_detected_without_false_positives(self) -> None:
        # Real links, reference links, checkboxes (- [ ] / - [x]), [P0][TP], [Tier 2], [CNV-12345],
        # and multi-line inline code spans containing [TBD] must NOT trigger
        with_refs = VALID_PARENT_STP.replace(
            "This feature lets cluster administrators",
            "See [docs](https://example.com), [KubeVirt docs][kv], [CNV-12345], and `foo\n[TBD]` for details. "
            "This feature lets cluster administrators\n\n[kv]: https://kubevirt.io",
        )
        self.assertIn("[P0][TP]", with_refs)
        self.assertIn("[Tier 2]", with_refs)
        self.assertIn("- [ ]", with_refs)
        self.assertIn("- [x]", with_refs)
        root = self.make_repo({"stps/sig-virt/ok.md": with_refs})
        self.assertEqual(validate(root, legacy_stps=frozenset()), [])

        # Real [TBD] after a multi-line inline code span still reports exact 1-based line number
        after_multiline = VALID_PARENT_STP.replace(
            "This feature lets cluster administrators",
            "Code `foo\n[TBD]` then real [TBD] placeholder.\n\nThis feature lets cluster administrators",
        )
        expected_after_line = next(
            i for i, line in enumerate(after_multiline.splitlines(), start=1) if "then real [TBD]" in line
        )
        errors_after = validate(self.make_repo({"stps/sig-virt/after.md": after_multiline}), legacy_stps=frozenset())
        self.assertTrue(
            any(
                f"stps/sig-virt/after.md:{expected_after_line}:" in e and "unreplaced template placeholder [TBD]" in e
                for e in errors_after
            ),
            (expected_after_line, errors_after),
        )

        # Unmatched '[' on an earlier line of a multi-line paragraph must NOT shift the line number of [Name] on the next line
        unmatched_bracket = VALID_PARENT_STP.replace(
            "This feature lets cluster administrators",
            "Unmatched [ bracket on line one\nand real [Name] placeholder on line two.\n\nThis feature lets cluster administrators",
        )
        expected_unmatched_line = next(
            i for i, line in enumerate(unmatched_bracket.splitlines(), start=1) if "and real [Name]" in line
        )
        errors_unmatched = validate(
            self.make_repo({"stps/sig-virt/unmatched.md": unmatched_bracket}),
            legacy_stps=frozenset(),
        )
        self.assertEqual(len(errors_unmatched), 1, errors_unmatched)
        self.assertIn(f"stps/sig-virt/unmatched.md:{expected_unmatched_line}:", errors_unmatched[0])
        self.assertIn("unreplaced template placeholder [Name]", errors_unmatched[0])

        # Unreplaced placeholders MUST trigger with exact 1-based line numbers
        for token in ("[TBD]", "[Name]", "[Add details]", "[version or N/A]", "[Jira-ID]", "[Tier N]", "[sig-xyz]"):
            bad = VALID_PARENT_STP.replace("Alice Smith (@asmith)", token, 1)
            expected_line = next(i for i, line in enumerate(bad.splitlines(), start=1) if token in line)
            root_bad = self.make_repo({"stps/sig-virt/ph.md": bad})
            errors = validate(root_bad, legacy_stps=frozenset())
            self.assertTrue(
                any(
                    f"stps/sig-virt/ph.md:{expected_line}:" in e and "unreplaced template placeholder" in e and token in e
                    for e in errors
                ),
                (token, expected_line, errors),
            )

    def test_pr_bundling_gate_rejects_mixed_pr_and_allows_split_or_stub(self) -> None:
        stub_text = "<!-- STP-MOVED-TO: stps/sig-virt/existing.md -->\n# MOVED\n[existing](existing.md)\n"
        root = self.make_repo(
            {
                "README.md": "# Repo\n",
                "AGENTS.md": "# Rules\n",
                "docs/stp-guide.md": "# Guide\n",
                "tools/check_stp_structure.py": "# validator\n",
                "tools/test_check_stp_structure.py": "# validator tests\n",
                "tools/check_stp_moves.py": "# move checker\n",
                "tools/test_check_stp_moves.py": "# move checker tests\n",
                "tools/requirements-stp-structure.txt": "markdown-it-py==3.0.0\n",
                "stps/sig-virt/existing.md": VALID_PARENT_STP,
                "stps/sig-virt/moved.md": stub_text,
            }
        )
        base = self.init_git(root)

        # Modifying a filled STP + template / docs / validator / tests / requirements / README -> rejected
        for gov_rel, gov_update in (
            (
                "stps/stp-template/stp.md",
                (root / "stps/stp-template/stp.md").read_text(encoding="utf-8") + "\n<!-- note -->\n",
            ),
            ("README.md", "# Updated Repo\n"),
            ("docs/stp-guide.md", "# Updated Guide\n"),
            ("tools/check_stp_structure.py", "# updated validator\n"),
            ("tools/test_check_stp_structure.py", "# updated validator tests\n"),
            ("tools/check_stp_moves.py", "# updated move checker\n"),
            ("tools/test_check_stp_moves.py", "# updated move checker tests\n"),
            ("tools/requirements-stp-structure.txt", "markdown-it-py==3.0.0\n# comment\n"),
            ("AGENTS.md", "# Updated Rules\n"),
        ):
            self.git(root, "reset", "--hard", base)
            (root / gov_rel).write_text(gov_update, encoding="utf-8")
            (root / "stps/sig-virt/existing.md").write_text(
                VALID_PARENT_STP.replace("production networks.", "production cluster networks."),
                encoding="utf-8",
            )
            self.git(root, "add", ".")
            self.git(root, "commit", "-m", f"bundled with {gov_rel}")
            errors = validate(root, base_ref=base)
            self.assertTrue(any("split into separate PRs" in e and gov_rel in e for e in errors), (gov_rel, errors))

        # Modifying a moved-STP stub + docs -> allowed
        self.git(root, "reset", "--hard", base)
        (root / "docs/stp-guide.md").write_text("# Updated Guide\n", encoding="utf-8")
        (root / "stps/sig-virt/moved.md").write_text(
            "<!-- STP-MOVED-TO: stps/sig-virt/existing.md -->\n# MOVED\nMoved to [existing](existing.md).\n",
            encoding="utf-8",
        )
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "stub + docs only")
        self.assertEqual(validate(root, base_ref=base), [])

    def test_base_ref_new_vs_modified_legacy_stp(self) -> None:
        # Start with a legacy STP (missing several sections, wrong h4 name, etc.)
        legacy_text = VALID_PARENT_STP.replace(
            "#### **2. Feature Limitations**",
            "#### **2. Known Limitations**",
        )
        root = self.make_repo(
            {
                "stps/sig-virt/legacy.md": legacy_text,
                "tools/legacy_stps.txt": "stps/sig-virt/legacy.md\n",
            }
        )
        base = self.init_git(root)

        # Edit ONLY a valid Section III scenario in the legacy STP -> untouched legacy heading must NOT be flagged
        modified_ok = legacy_text.replace(
            "  - *Priority:* P0\n",
            "  - *Priority:* P0\n- **[CNV-10009]** — As a VM owner, I want capped migration, so that apps stay healthy\n"
            "  - *Test Scenario:* [Tier 1] Migrate a VM with a 50MiB/s cap and confirm success\n"
            "  - *Priority:* P1\n",
        )
        (root / "stps/sig-virt/legacy.md").write_text(modified_ok, encoding="utf-8")
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "add valid scenario to legacy STP")
        self.assertEqual(validate(root, base_ref=base), [])

        # Now add a BROKEN scenario (extra key) in the same legacy STP -> ONLY the touched scenario is flagged!
        modified_bad = modified_ok.replace(
            "  - *Priority:* P1\n",
            "  - *Priority:* P1\n  - *Test ID:* T-99\n",
        )
        (root / "stps/sig-virt/legacy.md").write_text(modified_bad, encoding="utf-8")
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "add extra key")
        errors = validate(root, base_ref=base)
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("unexpected sub-key 'Test ID'", errors[0])
        self.assertFalse(any("Known Limitations" in e for e in errors), errors)

        # Adding a brand-new STP (even if its path were in legacy_stps) is validated in FULL!
        (root / "stps/sig-virt/legacy.md").write_text(legacy_text, encoding="utf-8")
        (root / "stps/sig-virt/brand-new.md").write_text(legacy_text, encoding="utf-8")
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "add brand-new broken STP")
        errors_new = validate(root, base_ref=base, legacy_stps=frozenset({"stps/sig-virt/brand-new.md"}))
        self.assertTrue(any("stps/sig-virt/brand-new.md:" in e and "Known Limitations" in e for e in errors_new), errors_new)

    def test_legacy_stps_lifecycle_and_anti_abuse_guard(self) -> None:
        legacy_text = VALID_PARENT_STP.replace(
            "#### **2. Feature Limitations**",
            "#### **2. Known Limitations**",
        )
        root = self.make_repo(
            {
                "stps/sig-virt/legacy.md": legacy_text,
                "stps/sig-virt/compliant.md": VALID_PARENT_STP,
                "tools/legacy_stps.txt": "stps/sig-virt/legacy.md\n",
            }
        )
        base = self.init_git(root)

        # 1. Modernizing a legacy STP AND removing its line from tools/legacy_stps.txt in the SAME PR passes (no bundling deadlock)
        (root / "stps/sig-virt/legacy.md").write_text(VALID_PARENT_STP, encoding="utf-8")
        (root / "tools/legacy_stps.txt").write_text("# empty\n", encoding="utf-8")
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "modernize legacy STP and drop from legacy list")
        self.assertEqual(validate(root, base_ref=base), [])

        # 2. Adding a new path to tools/legacy_stps.txt without modifying stps/stp-template/** FAILS --base-ref
        self.git(root, "reset", "--hard", base)
        (root / "tools/legacy_stps.txt").write_text(
            "stps/sig-virt/legacy.md\nstps/sig-virt/compliant.md\n",
            encoding="utf-8",
        )
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "attempt to add legacy entry outside template PR")
        errors_abuse = validate(root, base_ref=base)
        self.assertTrue(
            any("Only template PRs may add entries to tools/legacy_stps.txt" in e and "stps/sig-virt/compliant.md" in e for e in errors_abuse),
            errors_abuse,
        )

        # 3. Adding a path to tools/legacy_stps.txt in a template PR (modifying stps/stp-template/stp.md) PASSES --base-ref
        self.git(root, "reset", "--hard", base)
        tmpl_path = root / "stps/stp-template/stp.md"
        tmpl_path.write_text(
            tmpl_path.read_text(encoding="utf-8").replace(
                "- Product Manager: [Name / @github-handle]",
                "- Product Manager: [Name / @github-handle]\n- Security Reviewer: [Name / @github-handle]",
            ),
            encoding="utf-8",
        )
        (root / "tools/legacy_stps.txt").write_text(
            "stps/sig-virt/legacy.md\nstps/sig-virt/compliant.md\n",
            encoding="utf-8",
        )
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "template PR updates schema and grandfathers existing compliant STP")
        self.assertEqual(validate(root, base_ref=base), [])

        # 4. Removing an entry from tools/legacy_stps.txt WITHOUT modernizing the STP FAILS --base-ref
        self.git(root, "reset", "--hard", base)
        (root / "tools/legacy_stps.txt").write_text("# empty\n", encoding="utf-8")
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "remove unmodernized legacy entry")
        errors_unmod = validate(root, base_ref=base)
        self.assertTrue(
            any(
                "cannot remove legacy entry 'stps/sig-virt/legacy.md' while it still fails full validation" in e
                for e in errors_unmod
            ),
            errors_unmod,
        )
        self.assertTrue(any("Known Limitations" in e for e in errors_unmod), errors_unmod)

        # 5. Deleting tools/legacy_stps.txt altogether without modernizing the STP FAILS --base-ref
        self.git(root, "reset", "--hard", base)
        (root / "tools/legacy_stps.txt").unlink()
        self.git(root, "add", "-A")
        self.git(root, "commit", "-m", "delete legacy_stps.txt")
        errors_deleted = validate(root, base_ref=base)
        self.assertTrue(
            any(
                "cannot remove legacy entry 'stps/sig-virt/legacy.md' while it still fails full validation" in e
                for e in errors_deleted
            ),
            errors_deleted,
        )
        self.assertTrue(any("Known Limitations" in e for e in errors_deleted), errors_deleted)

        # 6. Adding an already-compliant STP to tools/legacy_stps.txt in a template PR FAILS --base-ref
        self.git(root, "reset", "--hard", base)
        tmpl_path.write_text(tmpl_path.read_text(encoding="utf-8") + "\n<!-- note -->\n", encoding="utf-8")
        (root / "tools/legacy_stps.txt").write_text(
            "stps/sig-virt/legacy.md\nstps/sig-virt/compliant.md\n",
            encoding="utf-8",
        )
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "template PR adds already-compliant STP to legacy list")
        errors_compliant = validate(root, base_ref=base)
        self.assertTrue(
            any(
                "already passes full validation under the current template" in e and "stps/sig-virt/compliant.md" in e
                for e in errors_compliant
            ),
            errors_compliant,
        )

        # 7. A template PR that breaks a compliant non-legacy STP WITHOUT adding it to tools/legacy_stps.txt FAILS --base-ref
        self.git(root, "reset", "--hard", base)
        tmpl_path.write_text(
            tmpl_path.read_text(encoding="utf-8").replace(
                "- Product Manager: [Name / @github-handle]",
                "- Product Manager: [Name / @github-handle]\n- Security Reviewer: [Name / @github-handle]",
            ),
            encoding="utf-8",
        )
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "template PR breaks compliant STP without grandfathering")
        errors_broken_nonlegacy = validate(root, base_ref=base)
        self.assertTrue(
            any(
                "stps/sig-virt/compliant.md: template change breaks non-legacy STP; add it to tools/legacy_stps.txt in this PR"
                in e
                for e in errors_broken_nonlegacy
            ),
            errors_broken_nonlegacy,
        )
        self.assertTrue(any("Security Reviewer" in e for e in errors_broken_nonlegacy), errors_broken_nonlegacy)

    def test_deletion_detection_under_base_ref(self) -> None:
        # Compliant (non-legacy) STP: deleting any required item fails --base-ref
        root = self.make_repo({"stps/sig-virt/compliant.md": VALID_PARENT_STP})
        base = self.init_git(root)

        deletions = (
            ("- **Owning SIG:** sig-virt\n", "Owning SIG"),
            ("- Product Manager: Carol White (@cwhite)\n", "Product Manager"),
            (
                "#### **3.1. Testing Tools & Frameworks**\n\n"
                "- **Test Framework:** Standard\n"
                "- **CI/CD:** N/A — standard CI lanes cover this feature\n"
                "- **Other Tools:** N/A — no extra tooling needed\n\n",
                "3.1. Testing Tools & Frameworks",
            ),
            (
                "- [x] **Security Testing** — Verifies security requirements\n"
                "  - *Details:* Verify RBAC blocks non-admin updates to cluster policy.\n\n",
                "Security Testing",
            ),
            (
                "**Timeline/Schedule**\n\n"
                "- **Risk:** Late merge of Prometheus metric changes may compress monitoring test execution.\n"
                "  - **Mitigation:** Run functional bandwidth tests first and stage metric validation once merged.\n"
                "  - *Estimated impact on schedule:* Up to 3 days delay for monitoring tests.\n"
                "  - *Sign-off:* Carol White (@cwhite)\n\n",
                "Timeline/Schedule",
            ),
        )
        for snippet, expected_substr in deletions:
            self.assertIn(snippet, VALID_PARENT_STP)
            self.git(root, "reset", "--hard", base)
            (root / "stps/sig-virt/compliant.md").write_text(
                VALID_PARENT_STP.replace(snippet, "", 1),
                encoding="utf-8",
            )
            self.git(root, "add", ".")
            self.git(root, "commit", "-m", f"delete {expected_substr}")
            errors = validate(root, base_ref=base)
            self.assertTrue(any(expected_substr in e for e in errors), (expected_substr, errors))

        # Legacy STP: deleting a required item fails via baseline multiset-diff, while untouched legacy defect stays silent
        legacy_text = VALID_PARENT_STP.replace(
            "#### **2. Feature Limitations**",
            "#### **2. Known Limitations**",
        )
        root_leg = self.make_repo(
            {
                "stps/sig-virt/legacy.md": legacy_text,
                "tools/legacy_stps.txt": "stps/sig-virt/legacy.md\n",
            }
        )
        base_leg = self.init_git(root_leg)

        for snippet, expected_substr in (
            ("- **Owning SIG:** sig-virt\n", "Owning SIG"),
            ("- Product Manager: Carol White (@cwhite)\n", "Product Manager"),
        ):
            self.git(root_leg, "reset", "--hard", base_leg)
            (root_leg / "stps/sig-virt/legacy.md").write_text(
                legacy_text.replace(snippet, "", 1),
                encoding="utf-8",
            )
            self.git(root_leg, "add", ".")
            self.git(root_leg, "commit", "-m", f"delete {expected_substr} from legacy STP")
            errors_leg = validate(root_leg, base_ref=base_leg)
            self.assertEqual(len(errors_leg), 1, (expected_substr, errors_leg))
            self.assertIn(expected_substr, errors_leg[0])
            self.assertFalse(any("Known Limitations" in e for e in errors_leg), errors_leg)

    def test_ast_hygiene_nested_tables_ordered_lists_subkeys_and_colon_outside(self) -> None:
        # 1. Table nested inside **Mitigation:**, *Rationale:*, or *Test Scenario:* fails
        nested_table_cases = (
            (
                "  - **Mitigation:** Run functional bandwidth tests first and stage metric validation once merged.\n",
                "  - **Mitigation:** Run functional bandwidth tests first and stage metric validation once merged.\n\n"
                "    | Col | Val |\n    | --- | --- |\n    | A | B |\n",
            ),
            (
                "  - *Rationale:* Bandwidth throttling is guest-OS agnostic; Linux guests provide full coverage.\n",
                "  - *Rationale:* Bandwidth throttling is guest-OS agnostic; Linux guests provide full coverage.\n\n"
                "    | OS | Covered |\n    | --- | --- |\n    | Linux | Yes |\n",
            ),
            (
                "  - *Test Scenario:* [Tier 1] Configure a 100MiB/s bandwidth cap, live migrate a memory-dirtying VM, and verify migration completes with observed throughput within 10% of the cap\n",
                "  - *Test Scenario:* [Tier 1] Configure a 100MiB/s bandwidth cap, live migrate a memory-dirtying VM, and verify migration completes with observed throughput within 10% of the cap\n\n"
                "    | Cap | Expected |\n    | --- | --- |\n    | 100MiB/s | Pass |\n",
            ),
        )
        for old, new in nested_table_cases:
            self.assertIn(old, VALID_PARENT_STP)
            errors = validate(
                self.make_repo({"stps/sig-virt/bad.md": VALID_PARENT_STP.replace(old, new, 1)}),
                legacy_stps=frozenset(),
            )
            self.assertTrue(any("table" in e.lower() for e in errors), (old, errors))

        # 2. Ordered list inside Feature Overview or inside a field fails
        ol_overview = VALID_PARENT_STP.replace(
            "This feature lets cluster administrators cap VM live migration bandwidth so migrations do not saturate production networks.",
            "This feature lets cluster administrators cap VM live migration bandwidth.\n\n1. Step one\n2. Step two",
        )
        errors_ol_ov = validate(self.make_repo({"stps/sig-virt/bad.md": ol_overview}), legacy_stps=frozenset())
        self.assertTrue(any("ordered list" in e.lower() for e in errors_ol_ov), errors_ol_ov)

        ol_field = VALID_PARENT_STP.replace(
            "- **Owning SIG:** sig-virt\n",
            "- **Owning SIG:** sig-virt\n  1. First owner\n",
        )
        errors_ol_field = validate(self.make_repo({"stps/sig-virt/bad.md": ol_field}), legacy_stps=frozenset())
        self.assertTrue(any("ordered sublist" in e.lower() for e in errors_ol_field), errors_ol_field)

        # 3. Unexpected nested child sub-key under flat Metadata field, Section II.4 Entry Criteria, or Section III *Priority:* fails
        nested_subkey_cases = (
            (
                "- **Owning SIG:** sig-virt\n",
                "- **Owning SIG:** sig-virt\n  - *Extra:* not allowed\n",
                "nested bullet",
            ),
            (
                "- [x] Requirements and design documents are **approved and merged**\n",
                "- [x] Requirements and design documents are **approved and merged**\n  - *Extra:* not allowed\n",
                "nested bullet",
            ),
            (
                "  - *Priority:* P0 [TP]\n",
                "  - *Priority:* P0 [TP]\n    - *Extra:* not allowed\n",
                "nested bullet",
            ),
        )
        for old, new, expected_msg in nested_subkey_cases:
            self.assertIn(old, VALID_PARENT_STP)
            errors = validate(
                self.make_repo({"stps/sig-virt/bad.md": VALID_PARENT_STP.replace(old, new, 1)}),
                legacy_stps=frozenset(),
            )
            self.assertTrue(any(expected_msg in e.lower() for e in errors), (old, errors))

        # 4. Unexpected bullet list before the first bold subheading (**Testing Goals**) fails
        stray_before_goals = VALID_PARENT_STP.replace(
            "**Testing Goals**\n",
            "- Stray bullet before first bold subheading\n\n**Testing Goals**\n",
        )
        errors_stray = validate(self.make_repo({"stps/sig-virt/bad.md": stray_before_goals}), legacy_stps=frozenset())
        self.assertTrue(any("before first bold subheading" in e for e in errors_stray), errors_stray)

        # 5. Colon-outside-emphasis (**Key**: value) inside plain-bullet item is rejected
        colon_outside_checklist = VALID_PARENT_STP.replace(
            "  - Cluster administrators can configure a per-migration bandwidth cap that caps live migration traffic without dropping active workloads.\n",
            "  - **Invented**: extra key with colon outside emphasis\n",
        )
        errors_co_chk = validate(
            self.make_repo({"stps/sig-virt/bad.md": colon_outside_checklist}),
            legacy_stps=frozenset(),
        )
        self.assertTrue(any("unexpected sub-key 'Invented'" in e for e in errors_co_chk), errors_co_chk)

        colon_outside_child_env = VALID_CHILD_STP.replace(
            "- Dual-stream cluster with NMState secondary bridge configured on both RHCOS 9 and RHCOS 10 workers.\n",
            "- **Topology**: Dual-stream cluster with NMState secondary bridge.\n",
        )
        errors_co_env = validate(
            self.make_repo({"stps/sig-virt/dual-stream/network.md": colon_outside_child_env}),
            legacy_stps=frozenset(),
        )
        self.assertTrue(any("plain bullets, not keyed fields" in e for e in errors_co_env), errors_co_env)

        # 6. Invented styled sub-key inside allow_flat_children (*Use cases:*) fails while plain unstyled NFR bullets pass
        self.assertIn("- Monitoring: Prometheus metric reports active migration bandwidth rate.", VALID_PARENT_STP)
        self.assertEqual(
            validate(self.make_repo({"stps/sig-virt/nfr-ok.md": VALID_PARENT_STP}), legacy_stps=frozenset()),
            [],
        )
        styled_under_use_cases = VALID_PARENT_STP.replace(
            "    - As a cluster admin, I want to cap live migration bandwidth, so that production traffic remains unaffected during node maintenance.\n",
            "    - As a cluster admin, I want to cap live migration bandwidth, so that production traffic remains unaffected during node maintenance.\n"
            "    - **Upstream coverage:** yes\n",
        )
        errors_flat_styled = validate(
            self.make_repo({"stps/sig-virt/bad.md": styled_under_use_cases}),
            legacy_stps=frozenset(),
        )
        self.assertTrue(
            any("unexpected styled sub-key 'Upstream coverage' under flat bullet list" in e for e in errors_flat_styled),
            errors_flat_styled,
        )

        # 7. Markdown pipe table or ordered list inside a blockquote fails
        bq_table = VALID_PARENT_STP.replace(
            "This feature lets cluster administrators cap VM live migration bandwidth so migrations do not saturate production networks.",
            "This feature lets cluster administrators cap VM live migration bandwidth.\n\n"
            "> | A | B |\n> | --- | --- |\n> | 1 | 2 |",
        )
        errors_bq_table = validate(self.make_repo({"stps/sig-virt/bad.md": bq_table}), legacy_stps=frozenset())
        self.assertTrue(any("table" in e.lower() for e in errors_bq_table), errors_bq_table)

        bq_ol = VALID_PARENT_STP.replace(
            "This feature lets cluster administrators cap VM live migration bandwidth so migrations do not saturate production networks.",
            "This feature lets cluster administrators cap VM live migration bandwidth.\n\n"
            "> 1. Step one\n> 2. Step two",
        )
        errors_bq_ol = validate(self.make_repo({"stps/sig-virt/bad.md": bq_ol}), legacy_stps=frozenset())
        self.assertTrue(any("ordered list" in e.lower() for e in errors_bq_ol), errors_bq_ol)

    def test_remaining_sections_negative_coverage_and_invalid_path_layout(self) -> None:
        parent_cases = (
            # Section I.2: Feature Limitations missing *Sign-off:*
            (
                "  - *Sign-off:* Bob Jones (@bjones)\n",
                "",
                "missing required sub-key 'Sign-off'",
            ),
            # Section I.3: Technology and Design Review missing required checklist item
            (
                "- [x] **Topology Considerations**\n"
                "  - Multi-node cluster with at least two schedulable workers on a shared migration network.\n"
                "  - *Impact on test design:* Schedule source and target pods on separate worker nodes.\n",
                "",
                "missing required checklist item 'Topology Considerations'",
            ),
            # Section II.2: Test Strategy missing required item
            (
                "- [x] **Security Testing** — Verifies security requirements\n"
                "  - *Details:* Verify RBAC blocks non-admin updates to cluster policy.\n\n",
                "",
                "missing required checklist item 'Security Testing'",
            ),
            # Section II.3: Test Environment missing required field
            (
                "- **Storage:** ocs-storagecluster-ceph-rbd-virtualization\n",
                "",
                "missing required field 'Storage'",
            ),
            # Section II.3.1: Testing Tools & Frameworks missing required field
            (
                "- **CI/CD:** N/A — standard CI lanes cover this feature\n",
                "",
                "missing required field 'CI/CD'",
            ),
            # Section II.4: Entry Criteria plain bullet instead of checkbox
            (
                "- [x] Requirements and design documents are **approved and merged**\n",
                "- Requirements and design documents are approved and merged\n",
                "non-empty checkbox",
            ),
            # Section IV: Sign-off and Approval missing Product Manager
            (
                "- Product Manager: Carol White (@cwhite)\n",
                "",
                "missing required field 'Product Manager'",
            ),
        )
        for old, new, expected_msg in parent_cases:
            self.assertIn(old, VALID_PARENT_STP)
            errors = validate(
                self.make_repo({"stps/sig-virt/bad.md": VALID_PARENT_STP.replace(old, new, 1)}),
                legacy_stps=frozenset(),
            )
            self.assertTrue(any(expected_msg in e for e in errors), (expected_msg, errors))

        # Invalid STP path layouts (too shallow / too deep)
        for bad_rel in ("stps/top-level.md", "stps/sig-virt/feature/nested/too-deep.md"):
            errors_path = validate(
                self.make_repo({bad_rel: VALID_PARENT_STP}),
                legacy_stps=frozenset(),
            )
            self.assertTrue(
                any(bad_rel in e and "invalid STP path layout" in e for e in errors_path),
                (bad_rel, errors_path),
            )

    def test_invalid_base_ref_and_git_env_isolation(self) -> None:
        root = self.make_repo({"stps/sig-virt/ok.md": VALID_PARENT_STP})
        self.init_git(root)
        self.assertIn("must not be empty", validate(root, base_ref="")[0])
        self.assertIn("must not start", validate(root, base_ref="--bad")[0])
        self.assertIn("control characters", validate(root, base_ref="bad\0ref")[0])
        self.assertIn("control characters", validate(root, base_ref="bad\x7fref")[0])
        self.assertIn("whitespace", validate(root, base_ref="bad ref")[0])
        self.assertIn("^{", validate(root, base_ref="HEAD^{/foo}")[0])
        missing_ref_errors = validate(root, base_ref="nonexistent-commit-12345")
        self.assertEqual(len(missing_ref_errors), 1, missing_ref_errors)
        self.assertIn("cannot inspect base ref nonexistent-commit-12345", missing_ref_errors[0])

        ambient = {
            "GIT_DIR": "/elsewhere/.git",
            "GIT_WORK_TREE": "/elsewhere",
            "GIT_INDEX_FILE": "/elsewhere/.git/index",
            "GIT_ALTERNATE_OBJECT_DIRECTORIES": "/shared/objects",
        }
        with patch.dict(os.environ, ambient):
            self.assertNotIn("GIT_DIR", git_env())
            self.assertEqual(git_env()["GIT_ALTERNATE_OBJECT_DIRECTORIES"], "/shared/objects")
            self.assertNotIn("GIT_ALTERNATE_OBJECT_DIRECTORIES", fixture_git_env())

    def test_base_ref_in_alternate_object_store_works(self) -> None:
        root = self.make_repo({"stps/sig-virt/ok.md": VALID_PARENT_STP})
        base = self.init_git(root)
        (root / "stps/sig-virt/new.md").write_text(VALID_PARENT_STP, encoding="utf-8")
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "add valid STP")
        alt = root.parent / f"{root.name}-alt-objects"
        self.addCleanup(shutil.rmtree, alt, ignore_errors=True)
        (root / ".git/objects").rename(alt)
        (root / ".git/objects").mkdir()
        with patch.dict(os.environ, {"GIT_ALTERNATE_OBJECT_DIRECTORIES": str(alt)}):
            self.assertEqual(validate(root, base_ref=base), [])

    def test_embedded_inline_field_labels_rejected_outside_code_and_links(self) -> None:
        bad_cases = (
            (
                "- **Owning SIG:** sig-virt\n",
                "- **Owning SIG:** sig-virt **Implementation PR:** example\n",
                "Implementation PR",
            ),
            (
                "- **Owning SIG:** sig-virt\n",
                "- **Owning SIG:** sig-virt *Extra Field:* example\n",
                "Extra Field",
            ),
            (
                "- **Owning SIG:** sig-virt\n",
                "- **Owning SIG:** sig-virt **Implementation PR**: example\n",
                "Implementation PR",
            ),
            (
                "- Product Manager: Carol White (@cwhite)\n",
                "- Product Manager: Carol White (@cwhite) **Backup PM:** Dave\n",
                "Backup PM",
            ),
            (
                "  - *Details:* Verify valid caps throttle migration and invalid caps are rejected.\n",
                "  - *Details:* Verify valid caps throttle migration. *Extra Note:* also check logs.\n",
                "Extra Note",
            ),
            (
                "- **Risk:** Late merge of Prometheus metric changes may compress monitoring test execution.\n",
                "- **Risk:** Late merge **Owner:** Alice may compress monitoring test execution.\n",
                "Owner",
            ),
            # Plain-bullet checklist item (Section I.1 Review Requirements)
            (
                "  - Cluster administrators can configure a per-migration bandwidth cap that caps live migration traffic without dropping active workloads.\n",
                "  - Cluster administrators can configure a cap **Owner:** Alice without dropping active workloads.\n",
                "Owner",
            ),
            # Testing Goals (leading **[P0]** allowed; embedded label rejected)
            (
                "- **[P0]** Invalid bandwidth cap values are rejected by API validation without affecting running VMs\n",
                "- **[P0]** Invalid bandwidth cap values are rejected **Owner:** Alice without affecting running VMs\n",
                "Owner",
            ),
            # Entry Criteria
            (
                "- [x] Requirements and design documents are **approved and merged**\n",
                "- [x] Requirements and design documents are **approved and merged** **Owner:** Alice\n",
                "Owner",
            ),
            # Feature Overview paragraph
            (
                "This feature lets cluster administrators cap VM live migration bandwidth so migrations do not saturate production networks.\n",
                "This feature lets cluster administrators cap bandwidth **Implementation PR:** #123 so migrations do not saturate networks.\n",
                "Implementation PR",
            ),
            # Feature Overview bullet (and nested bullet)
            (
                "This feature lets cluster administrators cap VM live migration bandwidth so migrations do not saturate production networks.\n",
                "This feature caps migration bandwidth:\n\n- Per-migration cap\n  - Nested detail *Extra Note:* hidden field\n",
                "Extra Note",
            ),
        )
        for old, new, expected_label in bad_cases:
            self.assertIn(old, VALID_PARENT_STP)
            errors = validate(
                self.make_repo({"stps/sig-virt/bad.md": VALID_PARENT_STP.replace(old, new, 1)}),
                legacy_stps=frozenset(),
            )
            self.assertTrue(
                any("embedded field label" in e and expected_label in e for e in errors),
                (expected_label, errors),
            )

        # Child Test Environment plain bullet with embedded field label
        child_env_bad = VALID_CHILD_STP.replace(
            "- Dual-stream cluster with NMState secondary bridge configured on both RHCOS 9 and RHCOS 10 workers.\n",
            "- Dual-stream cluster with NMState secondary bridge **Owner:** Dana configured on both workers.\n",
            1,
        )
        child_env_errors = validate(
            self.make_repo({"stps/sig-virt/dual-stream/network.md": child_env_bad}),
            legacy_stps=frozenset(),
        )
        self.assertTrue(
            any("embedded field label" in e and "Owner" in e for e in child_env_errors),
            child_env_errors,
        )

        # Inline code spans and markdown links containing bold/italic colons are NOT flagged
        ok_code = VALID_PARENT_STP.replace(
            "- **Owning SIG:** sig-virt\n",
            "- **Owning SIG:** sig-virt (see `**Implementation PR:**` in docs)\n",
            1,
        )
        self.assertEqual(validate(self.make_repo({"stps/sig-virt/ok-code.md": ok_code}), legacy_stps=frozenset()), [])

        ok_link = VALID_PARENT_STP.replace(
            "- **Feature Tracking:** [CNV-10001](https://issues.redhat.com/browse/CNV-10001)\n",
            "- **Feature Tracking:** [**CNV-10001:**](https://issues.redhat.com/browse/CNV-10001)\n",
            1,
        )
        self.assertEqual(validate(self.make_repo({"stps/sig-virt/ok-link.md": ok_link}), legacy_stps=frozenset()), [])

    def test_one_column_markdown_tables_are_rejected(self) -> None:
        for sep in ("| --- |", "|:---|", "|---:|", "|:---:|"):
            ov_table = VALID_PARENT_STP.replace(
                "This feature lets cluster administrators cap VM live migration bandwidth so migrations do not saturate production networks.",
                f"This feature caps live migration bandwidth.\n\n| Result |\n{sep}\n| Pass |",
            )
            errors_ov = validate(self.make_repo({"stps/sig-virt/ov.md": ov_table}), legacy_stps=frozenset())
            self.assertTrue(any("table" in e.lower() for e in errors_ov), (sep, errors_ov))

            bq_table = VALID_PARENT_STP.replace(
                "This feature lets cluster administrators cap VM live migration bandwidth so migrations do not saturate production networks.",
                f"This feature caps live migration bandwidth.\n\n> | Result |\n> {sep}\n> | Pass |",
            )
            errors_bq = validate(self.make_repo({"stps/sig-virt/bq.md": bq_table}), legacy_stps=frozenset())
            self.assertTrue(any("table" in e.lower() for e in errors_bq), (sep, errors_bq))

    def test_multiple_supplemental_risk_fields_from_template_are_enforced(self) -> None:
        root = self.make_repo({"stps/sig-virt/bandwidth.md": VALID_PARENT_STP})
        tmpl = root / "stps/stp-template/stp.md"
        orig_tmpl = tmpl.read_text(encoding="utf-8")
        target = "  - *Estimated impact on schedule:* [Delay or schedule impact]\n"
        self.assertIn(target, orig_tmpl)
        tmpl.write_text(
            orig_tmpl.replace(
                target,
                target + "  - *Escalation trigger:* [Threshold that triggers escalation]\n",
                1,
            ),
            encoding="utf-8",
        )

        # Real risk missing the 2nd supplemental field -> fails
        errors_missing = validate(root, legacy_stps=frozenset())
        self.assertTrue(any("missing required risk sub-key 'Escalation trigger'" in e for e in errors_missing), errors_missing)

        # Real risk with both supplemental fields in template order -> passes
        with_both = VALID_PARENT_STP.replace(
            "  - *Estimated impact on schedule:* Up to 3 days delay for monitoring tests.\n",
            "  - *Estimated impact on schedule:* Up to 3 days delay for monitoring tests.\n"
            "  - *Escalation trigger:* Metric PR remains unmerged 5 days before code freeze.\n",
            1,
        )
        (root / "stps/sig-virt/bandwidth.md").write_text(with_both, encoding="utf-8")
        self.assertEqual(validate(root, legacy_stps=frozenset()), [])

        # Real risk with supplemental fields out of order -> fails
        swapped = VALID_PARENT_STP.replace(
            "  - *Estimated impact on schedule:* Up to 3 days delay for monitoring tests.\n",
            "  - *Escalation trigger:* Metric PR remains unmerged 5 days before code freeze.\n"
            "  - *Estimated impact on schedule:* Up to 3 days delay for monitoring tests.\n",
            1,
        )
        (root / "stps/sig-virt/bandwidth.md").write_text(swapped, encoding="utf-8")
        errors_order = validate(root, legacy_stps=frozenset())
        self.assertTrue(any("out of order" in e for e in errors_order), errors_order)

        # Explicit no-risk entry still waives both supplemental fields and Sign-off -> passes
        no_risk = VALID_PARENT_STP.replace(
            "- **Risk:** Late merge of Prometheus metric changes may compress monitoring test execution.\n"
            "  - **Mitigation:** Run functional bandwidth tests first and stage metric validation once merged.\n"
            "  - *Estimated impact on schedule:* Up to 3 days delay for monitoring tests.\n"
            "  - *Sign-off:* Carol White (@cwhite)\n",
            "- **Risk:** None — all dependencies are already merged.\n"
            "  - **Mitigation:** N/A — no schedule risk identified.\n",
            1,
        )
        (root / "stps/sig-virt/bandwidth.md").write_text(no_risk, encoding="utf-8")
        self.assertEqual(validate(root, legacy_stps=frozenset()), [])

    def test_nfr_mentioned_only_in_another_category_rationale_does_not_count(self) -> None:
        # Remove Documentation entry and mention "documentation" only in UI, Usability rationale
        missing_doc = VALID_PARENT_STP.replace(
            "    - UI, Usability: Not applicable — API-only setting with no console changes.\n"
            "    - Documentation: Verified by docs team release notes review.\n",
            "    - UI, Usability: Not applicable — The documentation describes the API.\n",
            1,
        )
        errors = validate(self.make_repo({"stps/sig-virt/bad.md": missing_doc}), legacy_stps=frozenset())
        self.assertTrue(any("missing NFR category 'Documentation'" in e for e in errors), errors)

        # A non-category prose line mentioning Documentation also does not count
        prose_mention = VALID_PARENT_STP.replace(
            "    - Documentation: Verified by docs team release notes review.\n",
            "    - Not applicable: The documentation describes the API.\n",
            1,
        )
        errors_prose = validate(self.make_repo({"stps/sig-virt/bad2.md": prose_mention}), legacy_stps=frozenset())
        self.assertTrue(any("missing NFR category 'Documentation'" in e for e in errors_prose), errors_prose)

        # Grouped labels with &, /, and, and hyphen delimiter still work
        for replacement in (
            "    - UI & Usability: Not applicable — API-only setting with no console changes.\n",
            "    - UI / Usability — Not applicable, API-only setting with no console changes.\n",
            "    - UI and Usability - Not applicable, API-only setting with no console changes.\n",
        ):
            grouped = VALID_PARENT_STP.replace(
                "    - UI, Usability: Not applicable — API-only setting with no console changes.\n",
                replacement,
                1,
            )
            self.assertEqual(
                validate(self.make_repo({"stps/sig-virt/ok.md": grouped}), legacy_stps=frozenset()),
                [],
                replacement,
            )

    def test_risk_none_of_sentence_still_requires_supplemental_and_signoff(self) -> None:
        orig_risk = (
            "- **Risk:** Late merge of Prometheus metric changes may compress monitoring test execution.\n"
            "  - **Mitigation:** Run functional bandwidth tests first and stage metric validation once merged.\n"
            "  - *Estimated impact on schedule:* Up to 3 days delay for monitoring tests.\n"
            "  - *Sign-off:* Carol White (@cwhite)\n"
        )
        # Bare None, empty em-dash, hyphen without trailing space, and "None of ..." must NOT waive supplemental or Sign-off
        for non_waiving in (
            "None",
            "None —",
            "None -foo",
            "None of the replacement hosts may arrive before the deadline.",
        ):
            bad_risk = VALID_PARENT_STP.replace(
                orig_risk,
                f"- **Risk:** {non_waiving}\n"
                "  - **Mitigation:** Reuse existing lab hosts for initial bandwidth validation.\n",
                1,
            )
            errors = validate(self.make_repo({"stps/sig-virt/bad.md": bad_risk}), legacy_stps=frozenset())
            self.assertTrue(any("Estimated impact on schedule" in e for e in errors), (non_waiving, errors))
            self.assertTrue(any("Sign-off" in e for e in errors), (non_waiving, errors))

        # Explicit no-risk forms with a reason (em-dash, en-dash, spaced hyphen) DO waive supplemental and Sign-off
        for none_val in (
            "None — all dependencies are merged",
            "None – all dependencies are merged",
            "None - all dependencies are merged",
        ):
            ok_none = VALID_PARENT_STP.replace(
                orig_risk,
                f"- **Risk:** {none_val}\n"
                "  - **Mitigation:** N/A — no schedule risk.\n",
                1,
            )
            self.assertEqual(
                validate(self.make_repo({"stps/sig-virt/ok.md": ok_none}), legacy_stps=frozenset()),
                [],
                none_val,
            )

    def test_section_iii_scenario_requires_jira_key_in_plain_and_linked_forms(self) -> None:
        orig_line = "- **[CNV-10001]** — As a cluster admin, I want to cap live migration bandwidth, so that production traffic stays unaffected\n"
        self.assertIn(orig_line, VALID_PARENT_STP)

        for valid_label in (
            "**[CNV-10001]**",
            "**[CNV-10001, CNV-10002]**",
            "**[[CNV-10001](https://issues.redhat.com/browse/CNV-10001), [CNV-10002](https://issues.redhat.com/browse/CNV-10002)]**",
            "**[Jira-123]**",
            "**[JIRA-456]**",
            "**[[CNV-10001](https://issues.redhat.com/browse/CNV-10001)]**",
            "**[CNV-10001](https://issues.redhat.com/browse/CNV-10001)**",
            "[**[CNV-10001]**](https://issues.redhat.com/browse/CNV-10001)",
        ):
            text = VALID_PARENT_STP.replace("**[CNV-10001]**", valid_label, 1)
            self.assertEqual(
                validate(self.make_repo({"stps/sig-virt/ok.md": text}), legacy_stps=frozenset()),
                [],
                valid_label,
            )

        for bad_label in (
            "**[migration]**",
            "**[A-1]**",
            "**[live_migration-1]**",
            "**[Create VM]**",
            "**[[migration](https://example.com/migration)]**",
            "**[Create VM](https://example.com/create-vm)**",
            "[**[migration]**](https://example.com/migration)",
        ):
            text = VALID_PARENT_STP.replace("**[CNV-10001]**", bad_label, 1)
            errors = validate(self.make_repo({"stps/sig-virt/bad.md": text}), legacy_stps=frozenset())
            self.assertTrue(
                any("scenario bullet must start with" in e for e in errors),
                (bad_label, errors),
            )

    def test_h1_and_h2_heading_order_is_enforced(self) -> None:
        h1 = "# Openshift-virtualization-tests Test plan\n"
        h2 = "## **Live Migration Bandwidth Control - Quality Engineering Plan**\n"
        self.assertIn(f"{h1}\n{h2}", VALID_PARENT_STP)

        # Swapped H1 and H2 must fail
        swapped = VALID_PARENT_STP.replace(f"{h1}\n{h2}", f"{h2}\n{h1}", 1)
        errors_swap = validate(self.make_repo({"stps/sig-virt/swapped.md": swapped}), legacy_stps=frozenset())
        self.assertTrue(any("h2 heading must appear after h1 heading" in e for e in errors_swap), errors_swap)

        # H2 placed after first H3 section must fail
        h2_after_h3 = VALID_PARENT_STP.replace(f"\n{h2}\n", "\n", 1).replace(
            "### **Metadata & Tracking**\n",
            f"### **Metadata & Tracking**\n\n{h2}",
            1,
        )
        errors_h2_pos = validate(self.make_repo({"stps/sig-virt/h2-after-h3.md": h2_after_h3}), legacy_stps=frozenset())
        self.assertTrue(any("h2 heading must appear before the first section heading" in e for e in errors_h2_pos), errors_h2_pos)

    def test_deletion_only_hunk_does_not_flag_untouched_legacy_heading(self) -> None:
        legacy_text = VALID_PARENT_STP.replace(
            "#### **2. Feature Limitations**\n\n",
            "#### **2. Known Limitations**\n\n",
            1,
        )
        root = self.make_repo(
            {
                "stps/sig-virt/legacy.md": legacy_text,
                "tools/legacy_stps.txt": "stps/sig-virt/legacy.md\n",
            }
        )
        base = self.init_git(root)

        # Delete ONLY the blank line after the untouched non-template heading -> must pass
        (root / "stps/sig-virt/legacy.md").write_text(
            legacy_text.replace("#### **2. Known Limitations**\n\n", "#### **2. Known Limitations**\n", 1),
            encoding="utf-8",
        )
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "delete blank line after untouched legacy heading")
        self.assertEqual(validate(root, base_ref=base), [])

        # Deleting a required field in the same legacy STP still fails via baseline multiset diff
        (root / "stps/sig-virt/legacy.md").write_text(
            legacy_text.replace("- **Owning SIG:** sig-virt\n", "", 1),
            encoding="utf-8",
        )
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "delete Owning SIG")
        errors = validate(root, base_ref=base)
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("Owning SIG", errors[0])

    def test_base_ref_reads_committed_head_not_working_tree(self) -> None:
        root = self.make_repo({"stps/sig-virt/existing.md": VALID_PARENT_STP})
        base = self.init_git(root)

        # Commit a broken new STP (missing Owning SIG)
        broken = VALID_PARENT_STP.replace("- **Owning SIG:** sig-virt\n", "", 1)
        (root / "stps/sig-virt/new.md").write_text(broken, encoding="utf-8")
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "commit broken STP")

        # Fix it ONLY in the working tree (uncommitted)
        (root / "stps/sig-virt/new.md").write_text(VALID_PARENT_STP, encoding="utf-8")

        # Offline mode checks working tree -> passes
        self.assertEqual(validate(root, legacy_stps=frozenset()), [])
        # PR mode (--base-ref) checks committed HEAD -> MUST still fail!
        errors_pr = validate(root, base_ref=base)
        self.assertTrue(any("Owning SIG" in e for e in errors_pr), errors_pr)

        # Also verify uncommitted template edits do not leak into --base-ref
        self.git(root, "reset", "--hard", base)
        (root / "stps/sig-virt/clean.md").write_text(VALID_PARENT_STP, encoding="utf-8")
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "commit valid STP")
        tmpl = root / "stps/stp-template/stp.md"
        tmpl.write_text(
            tmpl.read_text(encoding="utf-8").replace(
                "- Product Manager: [Name / @github-handle]",
                "- Product Manager: [Name / @github-handle]\n- Security Reviewer: [Name / @github-handle]",
            ),
            encoding="utf-8",
        )
        self.assertEqual(validate(root, base_ref=base), [])

    def test_moving_listed_legacy_stp_preserves_legacy_status(self) -> None:
        legacy_text = VALID_PARENT_STP.replace(
            "#### **2. Feature Limitations**",
            "#### **2. Known Limitations**",
        )
        root = self.make_repo(
            {
                "stps/sig-virt/old-legacy.md": legacy_text,
                "stps/sig-virt/compliant.md": VALID_PARENT_STP,
                "tools/legacy_stps.txt": "stps/sig-virt/old-legacy.md\n",
            }
        )
        base = self.init_git(root)
        stub = (
            "<!-- STP-MOVED-TO: stps/sig-virt/moved-legacy/stp.md -->\n\n"
            "# MOVED\n\n"
            "Moved to [new location](moved-legacy/stp.md).\n"
        )

        # 1. Move unchanged AND update tools/legacy_stps.txt (remove old stub, add new destination) without template change -> PASSES
        (root / "stps/sig-virt/old-legacy.md").write_text(stub, encoding="utf-8")
        (root / "stps/sig-virt/moved-legacy").mkdir(parents=True, exist_ok=True)
        (root / "stps/sig-virt/moved-legacy/stp.md").write_text(legacy_text, encoding="utf-8")
        (root / "tools/legacy_stps.txt").write_text("stps/sig-virt/moved-legacy/stp.md\n", encoding="utf-8")
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "move legacy STP and update legacy list")
        self.assertEqual(validate(root, base_ref=base), [])

        # 2. Move unchanged WITHOUT updating tools/legacy_stps.txt -> FAILS (would break offline pre-commit post-merge)
        self.git(root, "reset", "--hard", base)
        (root / "stps/sig-virt/old-legacy.md").write_text(stub, encoding="utf-8")
        (root / "stps/sig-virt/moved-legacy").mkdir(parents=True, exist_ok=True)
        (root / "stps/sig-virt/moved-legacy/stp.md").write_text(legacy_text, encoding="utf-8")
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "move legacy STP unchanged without updating legacy list")
        errors_no_update = validate(root, base_ref=base)
        self.assertTrue(
            any(
                "tools/legacy_stps.txt" in e
                and "stps/sig-virt/old-legacy.md" in e
                and "stps/sig-virt/moved-legacy/stp.md" in e
                for e in errors_no_update
            ),
            errors_no_update,
        )

        # 2b. Move unchanged, add dst to tools/legacy_stps.txt, but leave stale old stub listed -> FAILS
        self.git(root, "reset", "--hard", base)
        (root / "stps/sig-virt/old-legacy.md").write_text(stub, encoding="utf-8")
        (root / "stps/sig-virt/moved-legacy").mkdir(parents=True, exist_ok=True)
        (root / "stps/sig-virt/moved-legacy/stp.md").write_text(legacy_text, encoding="utf-8")
        (root / "tools/legacy_stps.txt").write_text(
            "stps/sig-virt/old-legacy.md\nstps/sig-virt/moved-legacy/stp.md\n",
            encoding="utf-8",
        )
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "move legacy STP leaving stale old stub in legacy list")
        errors_stale_old = validate(root, base_ref=base)
        self.assertTrue(
            any("old redirect stub" in e and "stps/sig-virt/old-legacy.md" in e for e in errors_stale_old),
            errors_stale_old,
        )

        # 2c. Move AND modernize dst (passes full validation):
        #     - removing old stub and not listing dst -> PASSES
        self.git(root, "reset", "--hard", base)
        (root / "stps/sig-virt/old-legacy.md").write_text(stub, encoding="utf-8")
        (root / "stps/sig-virt/moved-legacy").mkdir(parents=True, exist_ok=True)
        (root / "stps/sig-virt/moved-legacy/stp.md").write_text(VALID_PARENT_STP, encoding="utf-8")
        (root / "tools/legacy_stps.txt").write_text("# empty\n", encoding="utf-8")
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "move and modernize legacy STP")
        self.assertEqual(validate(root, base_ref=base), [])

        #     - leaving old stub in tools/legacy_stps.txt -> FAILS
        self.git(root, "reset", "--hard", base)
        (root / "stps/sig-virt/old-legacy.md").write_text(stub, encoding="utf-8")
        (root / "stps/sig-virt/moved-legacy").mkdir(parents=True, exist_ok=True)
        (root / "stps/sig-virt/moved-legacy/stp.md").write_text(VALID_PARENT_STP, encoding="utf-8")
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "move and modernize legacy STP but leave stale stub in legacy list")
        errors_mod_stale = validate(root, base_ref=base)
        self.assertTrue(
            any("old redirect stub" in e and "stps/sig-virt/old-legacy.md" in e for e in errors_mod_stale),
            errors_mod_stale,
        )

        #     - adding modernized dst to tools/legacy_stps.txt -> FAILS
        self.git(root, "reset", "--hard", base)
        (root / "stps/sig-virt/old-legacy.md").write_text(stub, encoding="utf-8")
        (root / "stps/sig-virt/moved-legacy").mkdir(parents=True, exist_ok=True)
        (root / "stps/sig-virt/moved-legacy/stp.md").write_text(VALID_PARENT_STP, encoding="utf-8")
        (root / "tools/legacy_stps.txt").write_text("stps/sig-virt/moved-legacy/stp.md\n", encoding="utf-8")
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "move and modernize legacy STP but list dst in legacy list")
        errors_mod_listed = validate(root, base_ref=base)
        self.assertTrue(
            any("already passes full validation" in e and "stps/sig-virt/moved-legacy/stp.md" in e for e in errors_mod_listed),
            errors_mod_listed,
        )

        # 3. Move legacy STP while introducing a NEW violation -> FAILS with ONLY the new violation
        self.git(root, "reset", "--hard", base)
        (root / "stps/sig-virt/old-legacy.md").write_text(stub, encoding="utf-8")
        (root / "stps/sig-virt/moved-legacy").mkdir(parents=True, exist_ok=True)
        (root / "stps/sig-virt/moved-legacy/stp.md").write_text(
            legacy_text.replace("- **Owning SIG:** sig-virt\n", "", 1),
            encoding="utf-8",
        )
        (root / "tools/legacy_stps.txt").write_text("stps/sig-virt/moved-legacy/stp.md\n", encoding="utf-8")
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "move legacy STP with new violation")
        errors_new_viol = validate(root, base_ref=base)
        self.assertEqual(len(errors_new_viol), 1, errors_new_viol)
        self.assertIn("Owning SIG", errors_new_viol[0])
        self.assertFalse(any("Known Limitations" in e for e in errors_new_viol), errors_new_viol)

        # 4. Adding a genuinely new broken STP AND trying to add an unmoved path to legacy_stps.txt still FAILS
        self.git(root, "reset", "--hard", base)
        (root / "stps/sig-virt/brand-new.md").write_text(legacy_text, encoding="utf-8")
        (root / "tools/legacy_stps.txt").write_text(
            "stps/sig-virt/old-legacy.md\nstps/sig-virt/brand-new.md\n",
            encoding="utf-8",
        )
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "add non-moved broken STP and legacy entry")
        errors_brand_new = validate(root, base_ref=base)
        self.assertTrue(any("Only template PRs may add entries" in e for e in errors_brand_new), errors_brand_new)
        self.assertTrue(any("Known Limitations" in e for e in errors_brand_new), errors_brand_new)

    def test_fixture_git_commits_ignore_user_global_hooks(self) -> None:
        env = _isolated_fixture_git_env()
        self.assertEqual(env["GIT_CONFIG_GLOBAL"], os.devnull)
        self.assertEqual(env["GIT_CONFIG_NOSYSTEM"], "1")

        fake_home = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, fake_home, ignore_errors=True)
        hooks_dir = fake_home / "global-hooks"
        hooks_dir.mkdir()
        hook = hooks_dir / "commit-msg"
        hook.write_text("#!/bin/sh\necho 'rejected by user global hook' >&2\nexit 1\n", encoding="utf-8")
        hook.chmod(0o755)
        tmpl_dir = fake_home / "git-template"
        (tmpl_dir / "hooks").mkdir(parents=True)
        sentinel = tmpl_dir / "hooks" / "post-checkout"
        sentinel.write_text("#!/bin/sh\necho 'rejected by template hook' >&2\nexit 1\n", encoding="utf-8")
        sentinel.chmod(0o755)
        (fake_home / ".gitconfig").write_text(
            f"[core]\n\thooksPath = {hooks_dir}\n[init]\n\ttemplateDir = {tmpl_dir}\n",
            encoding="utf-8",
        )

        root = self.make_repo({"stps/sig-virt/ok.md": VALID_PARENT_STP})
        with patch.dict(os.environ, {"HOME": str(fake_home)}):
            head = self.init_git(root)
            self.git(root, "reset", "--hard", head)
        self.assertTrue(head)
        self.assertFalse((root / ".git/hooks/post-checkout").exists())

    def test_legacy_minimality_recognizes_moved_stub_as_exempt(self) -> None:
        stub = (
            "<!-- STP-MOVED-TO: stps/sig-virt/bandwidth.md -->\n\n"
            "# MOVED\n\n"
            "Moved to [bandwidth](bandwidth.md).\n"
        )
        root = self.make_repo(
            {
                "stps/sig-virt/old.md": stub,
                "stps/sig-virt/bandwidth.md": VALID_PARENT_STP,
            }
        )
        parent_schema, child_schema = load_schemas(root)
        diags, is_filled = validate_stp_file(
            root / "stps/sig-virt/old.md",
            root,
            root / "stps",
            parent_schema,
            child_schema,
        )
        self.assertFalse(is_filled)
        self.assertEqual(diags, [])

    def test_markdown_table_detection_short_delimiters_one_col_and_mismatched_widths(self) -> None:
        overview_line = (
            "This feature lets cluster administrators cap VM live migration bandwidth so migrations "
            "do not saturate production networks."
        )
        # #1: Short delimiter cells accepted by GFM / markdown-it-py are rejected as tables
        short_delim = VALID_PARENT_STP.replace(
            overview_line,
            "This feature caps migration bandwidth.\n\n| A | B |\n:-: | ---:\n| 1 | 2 |",
            1,
        )
        errors_short = validate(self.make_repo({"stps/sig-virt/short.md": short_delim}), legacy_stps=frozenset())
        self.assertTrue(any("table" in e.lower() for e in errors_short), errors_short)

        # #4: Genuine 1-column tables (with or without data rows) are rejected as tables
        for tbl in ("| Result |\n| --- |\n| Pass |", "| Result |\n| --- |"):
            one_col = VALID_PARENT_STP.replace(
                overview_line,
                f"This feature caps migration bandwidth.\n\n{tbl}",
                1,
            )
            errors_one = validate(self.make_repo({"stps/sig-virt/one.md": one_col}), legacy_stps=frozenset())
            self.assertTrue(any("table" in e.lower() for e in errors_one), (tbl, errors_one))

        # #4: Mismatched header/delimiter widths are left as paragraphs by markdown-it-py -> NOT rejected as tables
        mismatched = VALID_PARENT_STP.replace(
            overview_line,
            "This feature caps migration bandwidth.\n\n| A | B |\n| --- |\n| 1 |",
            1,
        )
        self.assertEqual(
            validate(self.make_repo({"stps/sig-virt/mismatch.md": mismatched}), legacy_stps=frozenset()),
            [],
        )

    def test_emphasized_inline_code_not_flagged_as_field_label(self) -> None:
        overview_line = (
            "This feature lets cluster administrators cap VM live migration bandwidth so migrations "
            "do not saturate production networks."
        )
        # #2: Emphasized inline-code-only spans followed by a colon are NOT embedded field labels
        for prose in (
            "**`virtctl`**: use this command to inspect the VM migration bandwidth cap.",
            "**`virtctl:`** use this command to inspect the VM migration bandwidth cap.",
            "**`virtctl`:** use this command to inspect the VM migration bandwidth cap.",
            "**`a` `b`:** use these commands to inspect the VM migration bandwidth cap.",
        ):
            ok_stp = VALID_PARENT_STP.replace(overview_line, prose, 1)
            self.assertEqual(
                validate(self.make_repo({"stps/sig-virt/ok.md": ok_stp}), legacy_stps=frozenset()),
                [],
                prose,
            )

        # Real bold field label is still rejected
        bad_stp = VALID_PARENT_STP.replace(
            overview_line,
            "**Owner:** Alice inspects the VM migration bandwidth cap.",
            1,
        )
        errors = validate(self.make_repo({"stps/sig-virt/bad.md": bad_stp}), legacy_stps=frozenset())
        self.assertTrue(any("embedded field label" in e and "Owner" in e for e in errors), errors)

    def test_nested_emphasis_field_labels_inspected_independently(self) -> None:
        overview_line = (
            "This feature lets cluster administrators cap VM live migration bandwidth so migrations "
            "do not saturate production networks."
        )
        # #3: Nested emphasis spans with field labels are rejected
        for bad_prose in (
            "*Use **Owner:** Alice to coordinate migration testing.*",
            "*Use **Owner**: Alice to coordinate migration testing.*",
        ):
            bad_stp = VALID_PARENT_STP.replace(overview_line, bad_prose, 1)
            errors = validate(self.make_repo({"stps/sig-virt/bad.md": bad_stp}), legacy_stps=frozenset())
            self.assertTrue(any("embedded field label" in e and "Owner" in e for e in errors), (bad_prose, errors))

        # Link and inline-code exclusions remain intact inside outer emphasis
        for ok_prose in (
            "*Use [**Owner:** Alice](https://example.com/owner) to coordinate migration testing.*",
            "*Use **`virtctl`**: inspect live migration status.*",
        ):
            ok_stp = VALID_PARENT_STP.replace(overview_line, ok_prose, 1)
            self.assertEqual(
                validate(self.make_repo({"stps/sig-virt/ok.md": ok_stp}), legacy_stps=frozenset()),
                [],
                ok_prose,
            )

    def test_template_missing_section_iii_priority_reports_schema_error(self) -> None:
        # #5: Removing *Priority:* from Section III in the template fails cleanly with template error (no IndexError)
        root = self.make_repo({"stps/sig-virt/bandwidth.md": VALID_PARENT_STP})
        base = self.init_git(root)

        tmpl = root / "stps/stp-template/stp.md"
        orig = tmpl.read_text(encoding="utf-8")
        target = "  - *Priority:* [P0/P1/P2; add phase tag such as P0 [TP] only if needed]\n"
        self.assertIn(target, orig)
        tmpl.write_text(orig.replace(target, "", 1), encoding="utf-8")

        offline_errors = validate(root, legacy_stps=frozenset())
        self.assertEqual(len(offline_errors), 1, offline_errors)
        self.assertIn("template error:", offline_errors[0])
        self.assertIn("Priority", offline_errors[0])

        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "drop Priority from parent template")
        pr_errors = validate(root, base_ref=base)
        self.assertEqual(len(pr_errors), 1, pr_errors)
        self.assertIn("template error:", pr_errors[0])
        self.assertIn("Priority", pr_errors[0])

    def test_continuation_paragraph_embedded_field_label_rejected(self) -> None:
        # #6: Blank line + indented embedded field label under a keyed bullet is rejected
        bad_stp = VALID_PARENT_STP.replace(
            "- **Owning SIG:** sig-virt\n",
            "- **Owning SIG:** sig-virt\n\n  **Implementation PR:** #123\n",
            1,
        )
        errors = validate(self.make_repo({"stps/sig-virt/bad.md": bad_stp}), legacy_stps=frozenset())
        self.assertTrue(
            any("embedded field label" in e and "Implementation PR" in e for e in errors),
            errors,
        )

        # Ordinary continuation paragraph without embedded field labels is allowed
        ok_stp = VALID_PARENT_STP.replace(
            "- **Owning SIG:** sig-virt\n",
            "- **Owning SIG:** sig-virt\n\n  Additional context about live migration ownership.\n",
            1,
        )
        self.assertEqual(validate(self.make_repo({"stps/sig-virt/ok.md": ok_stp}), legacy_stps=frozenset()), [])

    def test_nfr_category_requires_nonempty_target_or_reason(self) -> None:
        # #7: Bare `Documentation:` without a target or reason does not count toward NFR coverage
        bare_doc = VALID_PARENT_STP.replace(
            "    - Documentation: Verified by docs team release notes review.\n",
            "    - Documentation:\n",
            1,
        )
        errors_bare = validate(self.make_repo({"stps/sig-virt/bare.md": bare_doc}), legacy_stps=frozenset())
        self.assertTrue(any("missing NFR category 'Documentation'" in e for e in errors_bare), errors_bare)

        # Continuation paragraph supplies the reason -> passes
        cont_doc = VALID_PARENT_STP.replace(
            "    - Documentation: Verified by docs team release notes review.\n",
            "    - Documentation:\n\n      Verified by docs team release notes review.\n",
            1,
        )
        self.assertEqual(
            validate(self.make_repo({"stps/sig-virt/cont.md": cont_doc}), legacy_stps=frozenset()),
            [],
        )

        # Whole-prefix match before splitting handles multi-word categories with '&'
        root = self.make_repo({"stps/sig-virt/multi.md": VALID_PARENT_STP})
        tmpl = root / "stps/stp-template/stp.md"
        tmpl.write_text(
            tmpl.read_text(encoding="utf-8").replace(
                "    - Connectivity: [Target, or move below with reason]\n",
                "    - Connectivity: [Target, or move below with reason]\n    - UI & UX: [Target, or move below with reason]\n",
                1,
            ),
            encoding="utf-8",
        )
        (root / "stps/sig-virt/multi.md").write_text(
            VALID_PARENT_STP.replace(
                "    - Documentation: Verified by docs team release notes review.\n",
                "    - Documentation: Verified by docs team release notes review.\n    - UI & UX: API-only feature.\n",
                1,
            ),
            encoding="utf-8",
        )
        self.assertEqual(validate(root, legacy_stps=frozenset()), [])

    def test_flat_checklist_bullets_reject_embedded_field_labels(self) -> None:
        # #8: Embedded field label inside a flat child bullet under *Use cases:* is rejected
        use_case_line = (
            "    - As a cluster admin, I want to cap live migration bandwidth, so that production traffic "
            "remains unaffected during node maintenance.\n"
        )
        bad_inline = VALID_PARENT_STP.replace(
            use_case_line,
            "    - As a cluster admin **Owner:** Alice, I want to cap live migration bandwidth.\n",
            1,
        )
        errors_inline = validate(self.make_repo({"stps/sig-virt/bad.md": bad_inline}), legacy_stps=frozenset())
        self.assertTrue(any("embedded field label" in e and "Owner" in e for e in errors_inline), errors_inline)

        # Also caught in continuation paragraph under a flat child bullet
        bad_cont = VALID_PARENT_STP.replace(
            use_case_line,
            use_case_line + "\n      **Owner:** Alice\n",
            1,
        )
        errors_cont = validate(self.make_repo({"stps/sig-virt/bad-cont.md": bad_cont}), legacy_stps=frozenset())
        self.assertTrue(any("embedded field label" in e and "Owner" in e for e in errors_cont), errors_cont)

    def test_no_risk_mitigation_rejects_bare_na_without_restoring_waived_fields(self) -> None:
        # #9: Bare N/A in Mitigation under a no-risk entry is rejected without demanding waived fields
        orig_mit = "  - **Mitigation:** Not applicable — no coverage gap expected.\n"
        for bare in ("N/A", "n/a", "N/A.", "N/A —", "N/A -", "N/A :"):
            bad_stp = VALID_PARENT_STP.replace(orig_mit, f"  - **Mitigation:** {bare}\n", 1)
            errors = validate(self.make_repo({"stps/sig-virt/na.md": bad_stp}), legacy_stps=frozenset())
            self.assertEqual(len(errors), 1, (bare, errors))
            self.assertIn("justification", errors[0])
            self.assertNotIn("Sign-off", errors[0])
            self.assertNotIn("Areas not covered", errors[0])

        # N/A with a short justification passes
        ok_stp = VALID_PARENT_STP.replace(
            orig_mit,
            "  - **Mitigation:** N/A — all acceptance criteria are covered by automated tests.\n",
            1,
        )
        self.assertEqual(validate(self.make_repo({"stps/sig-virt/ok.md": ok_stp}), legacy_stps=frozenset()), [])

    def test_base_ref_decodes_utf8_under_c_locale(self) -> None:
        # #10: --base-ref blob reads explicitly decode UTF-8 even under LC_ALL=C PYTHONUTF8=0
        root = self.make_repo({"stps/sig-virt/existing.md": VALID_PARENT_STP})
        base = self.init_git(root)
        (root / "stps/sig-virt/new.md").write_text(VALID_PARENT_STP, encoding="utf-8")
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "add STP with UTF-8 em-dash")

        env = _isolated_fixture_git_env()
        env["LC_ALL"] = "C"
        env["PYTHONUTF8"] = "0"
        proc = subprocess.run(
            [sys.executable, str(REPO_ROOT / "tools/check_stp_structure.py"), "--root", str(root), "--base-ref", base],
            capture_output=True,
            text=True,
            check=False,
            env=env,
        )
        self.assertEqual(proc.returncode, 0, (proc.stdout, proc.stderr))

    def test_legacy_diff_ignores_inter_hunk_context_config(self) -> None:
        # #11: diff.interHunkContext=4 must not merge separate edits across an untouched legacy heading
        legacy_text = VALID_PARENT_STP.replace(
            "#### **2. Feature Limitations**",
            "#### **2. Known Limitations**",
            1,
        )
        root = self.make_repo(
            {
                "stps/sig-virt/legacy.md": legacy_text,
                "tools/legacy_stps.txt": "stps/sig-virt/legacy.md\n",
            }
        )
        base = self.init_git(root)
        self.git(root, "config", "diff.interHunkContext", "4")

        edited = legacy_text.replace(
            "    - Scalability, Portability: Not applicable — single-node migration rate control without platform variance.",
            "    - Scalability, Portability: Not applicable — single-node control without platform variance.",
            1,
        ).replace(
            "- **Bandwidth caps do not apply to post-copy migration phases.**",
            "- **Bandwidth caps do not apply to post-copy live migration phases.**",
            1,
        )
        (root / "stps/sig-virt/legacy.md").write_text(edited, encoding="utf-8")
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "edit lines on both sides of untouched legacy heading")

        self.assertEqual(validate(root, base_ref=base), [])

    def test_deletion_only_edit_inside_surviving_legacy_entry_is_caught(self) -> None:
        # #12: Deleting broken Scenario A AND deleting only Scenario B's *Priority:* line catches Scenario B
        scenario_a_broken = (
            "- **[CNV-10001]** — As a cluster admin, I want to cap live migration bandwidth, so that production traffic stays unaffected\n"
            "  - *Test Scenario:* [Tier 1] Configure a 100MiB/s bandwidth cap, live migrate a memory-dirtying VM, and verify migration completes with observed throughput within 10% of the cap\n"
        )
        scenario_b_ok = (
            "- **[CNV-10001](https://issues.redhat.com/browse/CNV-10001)** — As a cluster admin, I want invalid bandwidth caps rejected, so that misconfiguration does not break running VMs\n"
            "  - *Test Scenario:* [Tier 2] Submit a negative bandwidth cap value and verify the API returns a validation error while leaving running VMs unchanged\n"
            "  - *Priority:* P0\n"
        )
        legacy_text = VALID_PARENT_STP.replace("  - *Priority:* P0 [TP]\n", "", 1)
        self.assertIn(scenario_a_broken, legacy_text)
        self.assertIn(scenario_b_ok, legacy_text)

        root = self.make_repo(
            {
                "stps/sig-virt/legacy.md": legacy_text,
                "tools/legacy_stps.txt": "stps/sig-virt/legacy.md\n",
            }
        )
        base = self.init_git(root)

        # (a) Delete broken Scenario A and delete only Scenario B's *Priority:* line -> MUST fail on Scenario B
        edited_a = legacy_text.replace(scenario_a_broken, "", 1).replace("  - *Priority:* P0\n", "", 1)
        (root / "stps/sig-virt/legacy.md").write_text(edited_a, encoding="utf-8")
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "delete Scenario A and strip Priority from Scenario B")
        errors_a = validate(root, base_ref=base)
        self.assertEqual(len(errors_a), 1, errors_a)
        self.assertIn("Priority", errors_a[0])

        # (b) Delete only an entire sibling (Scenario B) adjacent to pre-existing broken Scenario A -> MUST pass
        self.git(root, "reset", "--hard", base)
        edited_b = legacy_text.replace(scenario_b_ok, "", 1)
        (root / "stps/sig-virt/legacy.md").write_text(edited_b, encoding="utf-8")
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "delete sibling Scenario B next to untouched broken Scenario A")
        self.assertEqual(validate(root, base_ref=base), [])

        # (c) Delete only a blank line after an untouched broken legacy heading -> MUST still pass
        self.git(root, "reset", "--hard", base)
        legacy_heading = VALID_PARENT_STP.replace(
            "#### **2. Feature Limitations**\n\n",
            "#### **2. Known Limitations**\n\n\n",
            1,
        )
        (root / "stps/sig-virt/legacy.md").write_text(legacy_heading, encoding="utf-8")
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "seed legacy heading with extra blank line")
        base_blank = self.git(root, "rev-parse", "HEAD")
        (root / "stps/sig-virt/legacy.md").write_text(
            legacy_heading.replace("#### **2. Known Limitations**\n\n\n", "#### **2. Known Limitations**\n\n", 1),
            encoding="utf-8",
        )
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "delete blank line after untouched legacy heading")
        self.assertEqual(validate(root, base_ref=base_blank), [])

    def test_moving_legacy_stp_across_template_kinds_validates_in_full(self) -> None:
        # #13: Moving a listed legacy parent STP to a child STP path cannot preserve legacy status
        legacy_parent = VALID_PARENT_STP.replace(
            "#### **2. Feature Limitations**",
            "#### **2. Known Limitations**",
            1,
        )
        root = self.make_repo(
            {
                "stps/sig-virt/old-parent.md": legacy_parent,
                "tools/legacy_stps.txt": "stps/sig-virt/old-parent.md\n",
            }
        )
        base = self.init_git(root)

        stub = (
            "<!-- STP-MOVED-TO: stps/sig-virt/feature/network.md -->\n\n"
            "# MOVED\n\n"
            "Moved to [network child STP](feature/network.md).\n"
        )
        (root / "stps/sig-virt/old-parent.md").write_text(stub, encoding="utf-8")
        (root / "stps/sig-virt/feature").mkdir(parents=True, exist_ok=True)
        (root / "stps/sig-virt/feature/network.md").write_text(legacy_parent, encoding="utf-8")
        (root / "tools/legacy_stps.txt").write_text("stps/sig-virt/feature/network.md\n", encoding="utf-8")
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "move legacy parent STP to child path and transfer legacy entry")

        errors = validate(root, base_ref=base)
        self.assertTrue(any("Only template PRs may add entries" in e for e in errors), errors)
        self.assertTrue(any("Parent STP" in e for e in errors), errors)

        # Moving to child path while converting into a valid child STP WITHOUT removing old legacy entry fails
        self.git(root, "reset", "--hard", base)
        (root / "stps/sig-virt/old-parent.md").write_text(stub, encoding="utf-8")
        (root / "stps/sig-virt/feature").mkdir(parents=True, exist_ok=True)
        (root / "stps/sig-virt/feature/network.md").write_text(VALID_CHILD_STP, encoding="utf-8")
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "move legacy parent STP to valid child STP leaving stale legacy entry")
        errors_stale_stub = validate(root, base_ref=base)
        self.assertEqual(len(errors_stale_stub), 1, errors_stale_stub)
        self.assertIn("remove stale entry 'stps/sig-virt/old-parent.md'", errors_stale_stub[0])

        # Moving to child path while converting into a valid child STP and removing old legacy entry passes
        (root / "tools/legacy_stps.txt").write_text("# empty\n", encoding="utf-8")
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "remove stale legacy entry after cross-kind move")
        self.assertEqual(validate(root, base_ref=base), [])

        # Deleting a listed legacy STP without removing it from tools/legacy_stps.txt fails, then passes once removed
        self.git(root, "reset", "--hard", base)
        (root / "stps/sig-virt/old-parent.md").unlink()
        self.git(root, "add", "-A")
        self.git(root, "commit", "-m", "delete legacy STP without updating legacy_stps.txt")
        errors_stale_del = validate(root, base_ref=base)
        self.assertEqual(len(errors_stale_del), 1, errors_stale_del)
        self.assertIn("remove stale entry 'stps/sig-virt/old-parent.md'", errors_stale_del[0])

        (root / "tools/legacy_stps.txt").write_text("# empty\n", encoding="utf-8")
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "remove deleted legacy STP from legacy_stps.txt")
        self.assertEqual(validate(root, base_ref=base), [])

    def test_first_line_deletion_in_surviving_paragraph_and_mixed_hunks(self) -> None:
        # (a) Deleting line 1 of a 2-line surviving paragraph in a legacy STP marks the surviving paragraph as edited
        two_line_legacy = VALID_PARENT_STP.replace(
            "This feature lets cluster administrators cap VM live migration bandwidth so migrations do not saturate production networks.",
            "Intro context line.\n[TBD] bandwidth control overview.",
            1,
        )
        root = self.make_repo(
            {
                "stps/sig-virt/legacy.md": two_line_legacy,
                "tools/legacy_stps.txt": "stps/sig-virt/legacy.md\n",
            }
        )
        base = self.init_git(root)

        edited = two_line_legacy.replace("Intro context line.\n", "", 1)
        (root / "stps/sig-virt/legacy.md").write_text(edited, encoding="utf-8")
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "delete first line of 2-line paragraph in legacy STP")
        errors = validate(root, base_ref=base)
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("placeholder", errors[0].lower())

        # (b) Mixed insertion hunk before a deletion hunk accumulates delta cleanly in _map_base_line_to_head
        #     and _deletion_affected_head_ranges maps the surviving paragraph at its shifted HEAD line
        base_doc = "Heading\n\nFirst line.\nSecond line.\n"
        head_doc = "Heading\n\nInserted one.\nInserted two.\n\nSecond line.\n"
        # Insertion of 3 lines after base line 2 (@@ -2,0 +3,3 @@), then deletion of base line 3 (@@ -3,1 +5,0 @@)
        hunks = [(2, 0, 3, 3), (3, 1, 5, 0)]
        self.assertEqual(_map_base_line_to_head(1, hunks), 1)
        self.assertEqual(_map_base_line_to_head(2, hunks), 2)
        self.assertIsNone(_map_base_line_to_head(3, hunks))
        self.assertEqual(_map_base_line_to_head(4, hunks), 6)
        self.assertEqual(_deletion_affected_head_ranges(hunks, base_doc, head_doc), [(6, 6)])

        # End-to-end git diff with an insertion hunk above and first-line deletion below
        self.git(root, "reset", "--hard", base)
        mixed = two_line_legacy.replace(
            "- **Bandwidth cap** — Maximum network throughput allowed during VM live migration.\n",
            "- **Bandwidth cap** — Maximum network throughput allowed during VM live migration.\n"
            "- **Post-copy** — Live migration phase after guest execution moves to target.\n",
            1,
        ).replace("Intro context line.\n", "", 1)
        (root / "stps/sig-virt/legacy.md").write_text(mixed, encoding="utf-8")
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "insert convention bullet above and delete first line of overview paragraph")
        mixed_errors = validate(root, base_ref=base)
        self.assertEqual(len(mixed_errors), 1, mixed_errors)
        self.assertIn("placeholder", mixed_errors[0].lower())

    def test_mixed_hunk_on_nested_child_bullet_does_not_flag_untouched_sibling(self) -> None:
        legacy_nfr = VALID_PARENT_STP.replace(
            "    - Monitoring: Prometheus metric reports active migration bandwidth rate.",
            "    - Monitoring: [TBD]",
            1,
        )
        root = self.make_repo(
            {
                "stps/sig-virt/legacy.md": legacy_nfr,
                "tools/legacy_stps.txt": "stps/sig-virt/legacy.md\n",
            }
        )
        base = self.init_git(root)

        # Mixed hunk editing a sibling child bullet must not flag the untouched Monitoring [TBD] bullet
        edited = legacy_nfr.replace(
            "    - Observability: Migration status reflects applied bandwidth cap.",
            "    - Observability: Migration status reports applied bandwidth cap.",
            1,
        )
        (root / "stps/sig-virt/legacy.md").write_text(edited, encoding="utf-8")
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "edit sibling NFR child bullet in legacy STP")
        self.assertEqual(validate(root, base_ref=base), [])

        # Deleting a sibling NFR category still flags the enclosing NFR checklist item, not the untouched [TBD]
        self.git(root, "reset", "--hard", base)
        deleted_cat = legacy_nfr.replace(
            "    - Observability: Migration status reflects applied bandwidth cap.\n",
            "",
            1,
        )
        (root / "stps/sig-virt/legacy.md").write_text(deleted_cat, encoding="utf-8")
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "delete Observability NFR bullet in legacy STP")
        del_errors = validate(root, base_ref=base)
        self.assertEqual(len(del_errors), 1, del_errors)
        self.assertIn("Observability", del_errors[0])

    def test_parent_item_edit_spares_untouched_first_child_tbd(self) -> None:
        # Editing a legacy parent list item's opening line (checkbox toggle) must not flag the
        # untouched first child bullet's [TBD]
        legacy = VALID_PARENT_STP.replace(
            "  - *Details:* Not applicable — specialized tuning option rather than baseline cluster health.",
            "  - *Details:* [TBD]",
            1,
        )
        root = self.make_repo(
            {
                "stps/sig-virt/legacy.md": legacy,
                "tools/legacy_stps.txt": "stps/sig-virt/legacy.md\n",
            }
        )
        base = self.init_git(root)

        toggled = legacy.replace("- [ ] **Self-Validation Testing**", "- [x] **Self-Validation Testing**", 1)
        (root / "stps/sig-virt/legacy.md").write_text(toggled, encoding="utf-8")
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "toggle self-validation checkbox in legacy STP")
        self.assertEqual(validate(root, base_ref=base), [])

    def test_child_bullet_edit_spares_untouched_parent_header_tbd(self) -> None:
        # Editing a nested child bullet in-place must not flag the untouched parent header's [TBD]
        legacy = VALID_PARENT_STP.replace(
            "- **Risk:** None — all acceptance criteria are covered by automated Tier 1/2 tests.\n"
            "  - **Mitigation:** Not applicable — no coverage gap expected.",
            "- **Risk:** [TBD]\n"
            "  - **Mitigation:** Not applicable — no coverage gap expected.\n"
            "  - *Areas with reduced coverage:* None — no reduced coverage expected.\n"
            "  - *Sign-off:* Carol White (@cwhite)",
            1,
        )
        root = self.make_repo(
            {
                "stps/sig-virt/legacy.md": legacy,
                "tools/legacy_stps.txt": "stps/sig-virt/legacy.md\n",
            }
        )
        base = self.init_git(root)

        edited = legacy.replace(
            "  - **Mitigation:** Not applicable — no coverage gap expected.",
            "  - **Mitigation:** Staged coverage validation once automated tests land.",
            1,
        )
        (root / "stps/sig-virt/legacy.md").write_text(edited, encoding="utf-8")
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "edit mitigation child bullet in legacy STP")
        self.assertEqual(validate(root, base_ref=base), [])

        # Deletion-only analogue: base carries a two-line Mitigation child bullet; deleting only
        # its second line (deletion-only hunk, h_count == 0) spares the untouched [TBD] on the
        # parent header line
        two_line = legacy.replace(
            "  - **Mitigation:** Not applicable — no coverage gap expected.",
            "  - **Mitigation:** Not applicable — no coverage gap expected;\n"
            "    staged coverage validation once automated tests land.",
            1,
        )
        root = self.make_repo(
            {
                "stps/sig-virt/legacy.md": two_line,
                "tools/legacy_stps.txt": "stps/sig-virt/legacy.md\n",
            }
        )
        base = self.init_git(root)
        deleted = two_line.replace(
            "    staged coverage validation once automated tests land.\n",
            "",
            1,
        )
        (root / "stps/sig-virt/legacy.md").write_text(deleted, encoding="utf-8")
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "delete mitigation continuation line in legacy STP")
        self.assertEqual(validate(root, base_ref=base), [])

        # CodeRabbit PRRT_kwDOP-apP87DckZB: deleting the Risk item's OWN continuation paragraph
        # while editing a child bullet in the SAME commit must still surface the parent's [TBD] —
        # the child edit must not hide the parent own-body deletion
        with_para = legacy.replace(
            "- **Risk:** [TBD]\n",
            "- **Risk:** [TBD]\n"
            "\n"
            "  Legacy bandwidth cap risk narrative before the child list.\n"
            "\n",
            1,
        )
        root = self.make_repo(
            {
                "stps/sig-virt/legacy.md": with_para,
                "tools/legacy_stps.txt": "stps/sig-virt/legacy.md\n",
            }
        )
        base = self.init_git(root)
        both = with_para.replace(
            "- **Risk:** [TBD]\n"
            "\n"
            "  Legacy bandwidth cap risk narrative before the child list.\n"
            "\n"
            "  - **Mitigation:** Not applicable — no coverage gap expected.\n"
            "  - *Areas with reduced coverage:* None — no reduced coverage expected.\n"
            "  - *Sign-off:* Carol White (@cwhite)",
            "- **Risk:** [TBD]\n"
            "  - **Mitigation:** Not applicable — no coverage gap expected.\n"
            "  - *Areas with reduced coverage:* None — no reduced coverage expected.\n"
            "  - *Sign-off:* Debra Blue (@dblue)",
            1,
        )
        (root / "stps/sig-virt/legacy.md").write_text(both, encoding="utf-8")
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "delete risk narrative and edit sign-off child together")
        errors = validate(root, base_ref=base)
        risk_line = both.splitlines().index("- **Risk:** [TBD]") + 1
        self.assertTrue(
            any(
                f"stps/sig-virt/legacy.md:{risk_line}:" in e
                and "unreplaced template placeholder [TBD]" in e
                for e in errors
            ),
            errors,
        )

    def test_code_span_colon_in_command_prose_not_field_label(self) -> None:
        # CodeRabbit PRRT_kwDOP-apP87CejQV: a colon inside an inline code span within an emphasized
        # command phrase is prose, not an embedded field label
        overview_line = (
            "This feature lets cluster administrators cap VM live migration bandwidth so migrations "
            "do not saturate production networks."
        )
        for ok_prose in (
            "Run **the command `oc:`** before testing.",
            "Run **the command *`oc:`*** before testing.",
        ):
            ok_stp = VALID_PARENT_STP.replace(overview_line, ok_prose, 1)
            self.assertEqual(
                validate(self.make_repo({"stps/sig-virt/ok.md": ok_stp}), legacy_stps=frozenset()),
                [],
                ok_prose,
            )

        # Genuine field labels — including a bold span whose colon follows inline code — are rejected
        for bad_prose, expected_label in (
            ("**Owner:** Alice runs the migration bandwidth cap tests.", "Owner"),
            ("**Owner**: Alice runs the migration bandwidth cap tests.", "Owner"),
            ("**The command `oc`:** run this before testing.", "The command oc"),
        ):
            bad_stp = VALID_PARENT_STP.replace(overview_line, bad_prose, 1)
            errors = validate(self.make_repo({"stps/sig-virt/bad.md": bad_stp}), legacy_stps=frozenset())
            self.assertTrue(
                any("embedded field label" in e and expected_label in e for e in errors),
                (bad_prose, errors),
            )

    def test_bare_na_nfr_entry_does_not_count_toward_coverage(self) -> None:
        # CodeRabbit PRRT_kwDOP-apP87CejQe: bare N/A under *Non-applicable or uncovered NFRs:* is
        # not a covered category; an explanation (inline or continuation) makes it count
        # PRRT_kwDOP-apP87DckY5: repeated bare N/A tokens still read as bare
        doc_line = "    - Documentation: Verified by docs team release notes review.\n"
        for bare in ("N/A", "n/a.", "Not applicable", "N/A / Not applicable."):
            bare_stp = VALID_PARENT_STP.replace(doc_line, f"    - Documentation: {bare}\n", 1)
            errors = validate(self.make_repo({"stps/sig-virt/bare.md": bare_stp}), legacy_stps=frozenset())
            self.assertEqual(len(errors), 1, (bare, errors))
            self.assertIn("missing NFR category 'Documentation'", errors[0])

        # Soft-wrapped bare N/A — a continuation line inside the same bullet — is still bare
        soft_wrapped = VALID_PARENT_STP.replace(doc_line, "    - Documentation:\n      N/A\n", 1)
        errors_soft = validate(
            self.make_repo({"stps/sig-virt/soft-wrapped.md": soft_wrapped}), legacy_stps=frozenset()
        )
        self.assertEqual(len(errors_soft), 1, errors_soft)
        self.assertIn("missing NFR category 'Documentation'", errors_soft[0])

        # PRRT_kwDOP-apP87DckY5: soft-wrapped "N/A\n      N/A" joins to "N/A N/A" — still bare
        repeated = VALID_PARENT_STP.replace(doc_line, "    - Documentation: N/A\n      N/A\n", 1)
        errors_repeat = validate(
            self.make_repo({"stps/sig-virt/repeated.md": repeated}), legacy_stps=frozenset()
        )
        self.assertEqual(len(errors_repeat), 1, errors_repeat)
        self.assertIn("missing NFR category 'Documentation'", errors_repeat[0])

        inline_ok = VALID_PARENT_STP.replace(
            doc_line,
            "    - Documentation: N/A — covered by release-note review.\n",
            1,
        )
        self.assertEqual(
            validate(self.make_repo({"stps/sig-virt/inline.md": inline_ok}), legacy_stps=frozenset()),
            [],
        )

        cont_ok = VALID_PARENT_STP.replace(
            doc_line,
            "    - Documentation: N/A\n\n      Covered by release-note review.\n",
            1,
        )
        self.assertEqual(
            validate(self.make_repo({"stps/sig-virt/cont.md": cont_ok}), legacy_stps=frozenset()),
            [],
        )

        # Bare N/A as an indented paragraph after a blank line, or as a grandchild bullet, is still bare
        for bare_shape in (
            "    - Documentation:\n\n      N/A\n",
            "    - Documentation:\n      - N/A\n",
        ):
            shaped = VALID_PARENT_STP.replace(doc_line, bare_shape, 1)
            errors_shape = validate(
                self.make_repo({"stps/sig-virt/shaped.md": shaped}), legacy_stps=frozenset()
            )
            self.assertTrue(
                any("missing NFR category 'Documentation'" in e for e in errors_shape),
                (bare_shape, errors_shape),
            )

    def test_section_iii_scenario_key_bound_by_name_across_template_edits(self) -> None:
        # CodeRabbit PRRT_kwDOP-apP87CejQs: Test Scenario binds by name, so an extra sub-key inserted
        # before it keeps the [Tier N] requirement, and a template without Test Scenario fails loudly
        root = self.make_repo({"stps/sig-virt/bandwidth.md": VALID_PARENT_STP})
        tmpl = root / "stps/stp-template/stp.md"
        base_tmpl = tmpl.read_text(encoding="utf-8")
        scenario_key = "  - *Test Scenario:* [Tier N] [scenario, with an observable pass criterion]\n"
        self.assertIn(scenario_key, base_tmpl)
        tmpl.write_text(
            base_tmpl.replace(scenario_key, "  - *Automation:* [Yes/No]\n" + scenario_key, 1),
            encoding="utf-8",
        )

        # Scenario supplies the new Automation sub-key plus a valid [Tier 1] Test Scenario -> passes
        with_automation = VALID_PARENT_STP.replace(
            "  - *Test Scenario:",
            "  - *Automation:* Automated\n  - *Test Scenario:",
        )
        (root / "stps/sig-virt/bandwidth.md").write_text(with_automation, encoding="utf-8")
        self.assertEqual(validate(root, legacy_stps=frozenset()), [])

        # Missing '[Tier N]' on Test Scenario still fails via the name-bound scenario key
        no_tier = with_automation.replace(
            "  - *Test Scenario:* [Tier 1] Configure",
            "  - *Test Scenario:* Configure",
            1,
        )
        (root / "stps/sig-virt/bandwidth.md").write_text(no_tier, encoding="utf-8")
        errors = validate(root, legacy_stps=frozenset())
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("must start with '[Tier 1]', '[Tier 2]', or '[Tier 3]'", errors[0])

        # Template Section III missing *Test Scenario:* entirely fails schema loading with a template error
        tmpl.write_text(base_tmpl.replace(scenario_key, "", 1), encoding="utf-8")
        with self.assertRaises(ValueError) as ctx:
            load_schemas(root)
        self.assertIn("Test Scenario", str(ctx.exception))
        tmpl_errors = validate(root, legacy_stps=frozenset())
        self.assertEqual(len(tmpl_errors), 1, tmpl_errors)
        self.assertIn("template error:", tmpl_errors[0])
        self.assertIn("Test Scenario", tmpl_errors[0])

    def test_mixed_hunk_field_replacement_in_surviving_scenario_is_caught(self) -> None:
        # CodeRabbit PRRT_kwDOP-apP87CejQ2: replacing Scenario B's *Priority:* line with a new
        # scenario in one mixed hunk (b_count > 0, h_count > 0) must still flag Scenario B
        scenario_a_broken = (
            "- **[CNV-10001]** — As a cluster admin, I want to cap live migration bandwidth, so that production traffic stays unaffected\n"
            "  - *Test Scenario:* [Tier 1] Configure a 100MiB/s bandwidth cap, live migrate a memory-dirtying VM, and verify migration completes with observed throughput within 10% of the cap\n"
        )
        scenario_b_priority = "  - *Priority:* P0\n"
        scenario_c = (
            "- **[CNV-10003]** — As a cluster admin, I want the cap policy preserved across node restarts, so that tuning survives reboots\n"
            "  - *Test Scenario:* [Tier 3] Restart a node with the cap configured and verify the policy is reapplied to in-progress migrations\n"
            "  - *Priority:* P1\n"
        )
        legacy_text = VALID_PARENT_STP.replace("  - *Priority:* P0 [TP]\n", "", 1)
        root = self.make_repo(
            {
                "stps/sig-virt/legacy.md": legacy_text,
                "tools/legacy_stps.txt": "stps/sig-virt/legacy.md\n",
            }
        )
        base = self.init_git(root)

        # Delete broken Scenario A and replace Scenario B's *Priority:* line with new Scenario C
        edited = legacy_text.replace(scenario_a_broken, "", 1).replace(scenario_b_priority, scenario_c, 1)
        (root / "stps/sig-virt/legacy.md").write_text(edited, encoding="utf-8")
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "delete Scenario A and replace Scenario B Priority with Scenario C")

        # The Scenario B *Priority:* -> Scenario C replacement is a single mixed hunk in `git diff -U0`
        diff = self.git(root, "diff", "-U0", "--inter-hunk-context=0", base, "--", "stps/sig-virt/legacy.md")
        hunks = [
            (int(m.group(1)), int(m.group(2) or "1"), int(m.group(3)), int(m.group(4) or "1"))
            for line in diff.splitlines()
            if (m := HUNK_HEADER_RE.match(line))
        ]
        self.assertEqual(len(hunks), 2, diff)
        mixed = [(bc, hc) for _, bc, _, hc in hunks if bc > 0 and hc > 0]
        self.assertEqual(mixed, [(1, 3)], diff)

        # Scenario B lost its only *Priority:* line inside the mixed hunk and must be flagged
        errors = validate(root, base_ref=base)
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("Priority", errors[0])

    def test_fixture_git_isolation_ignores_host_global_config(self) -> None:
        # #14: Bogus diff.orderFile in host GIT_CONFIG_GLOBAL does not break isolated fixture validation
        root = self.make_repo({"stps/sig-virt/ok.md": VALID_PARENT_STP})
        base = self.init_git(root)
        (root / "stps/sig-virt/new.md").write_text(VALID_PARENT_STP, encoding="utf-8")
        self.git(root, "add", ".")
        self.git(root, "commit", "-m", "add valid STP")

        bad_cfg_dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, bad_cfg_dir, ignore_errors=True)
        bad_cfg = bad_cfg_dir / "bad.gitconfig"
        bad_cfg.write_text("[diff]\n\torderFile = /nonexistent/stp-orderfile\n", encoding="utf-8")

        # Un-isolated global config with broken diff.orderFile breaks git diff
        with patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": str(bad_cfg)}):
            unisolated_errors = validate(root, base_ref=base)
            self.assertTrue(unisolated_errors, "expected bogus diff.orderFile to fail without isolation")
            # Re-applying isolated env restores clean fixture validation
            with patch.dict(os.environ, _isolated_fixture_git_env(), clear=True):
                self.assertEqual(validate(root, base_ref=base), [])


if __name__ == "__main__":
    unittest.main()
