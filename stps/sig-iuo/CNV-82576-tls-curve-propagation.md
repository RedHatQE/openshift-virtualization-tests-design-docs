# Openshift-virtualization-tests Test plan

## **Centralized TLS Configuration & TLS Curve (Group) Propagation in OpenShift Virtualization - Quality Engineering Plan**

### **Metadata & Tracking**

- **Enhancement(s):**
  - [openshift/enhancements#1910 — Centralized TLS configuration and enforcement](https://github.com/openshift/enhancements/pull/1910)
  - [openshift/enhancements#1894 — TLS curves in the OpenShift API](https://github.com/openshift/enhancements/pull/1894)
  - [openshift/api#2583 — TLS Groups (curves) in TLSSecurityProfile](https://github.com/openshift/api/pull/2583)
- **Feature Tracking:**
  - [CNV-82576 — Support TLS Groups (Curves) field in HCO for OCP 5.1 (phase 2)](https://redhat.atlassian.net/browse/CNV-82576)
  - [CNV-74453 — Centralized & enforced TLS configuration throughout OpenShift (phase 1, 4.22 must-have)](https://redhat.atlassian.net/browse/CNV-74453)
- **Epic Tracking:**
  - Primary: [CNV-82576](https://redhat.atlassian.net/browse/CNV-82576) (CNV v5.1.0, In Progress)
  - Predecessor: [CNV-74453](https://redhat.atlassian.net/browse/CNV-74453) (CNV v4.22.0, Closed)
  - QE tasks: [CNV-96294](https://redhat.atlassian.net/browse/CNV-96294) (phase 2, Testing — automation in
    [PR #6653](https://github.com/RedHatQE/openshift-virtualization-tests/pull/6653)) and
    [CNV-81812](https://redhat.atlassian.net/browse/CNV-81812) / [CNV-81756](https://redhat.atlassian.net/browse/CNV-81756)
    (phase 1, Closed — automation merged in
    [PR #4162](https://github.com/RedHatQE/openshift-virtualization-tests/pull/4162))
- **Feature Maturity:**
  - DP: N/A
  - TP: N/A
  - GA: 5.1
- **QE Owner(s):** Ohad Revah
- **Owning SIG:** sig-iuo
- **Participating SIGs:** None — tested by sig-iuo only

**Document Conventions (if applicable):**
- **TLS profile** — the `TLSSecurityProfile` set cluster-wide on the APIServer CR, the single place OpenShift intends TLS to be configured. The HyperConverged CR keeps its own TLS profile for backward compatibility; when set, it overrides the APIServer CR's for CNV.
- **Groups / curves** — the TLS key-exchange group list (e.g. `X25519MLKEM768`, `X25519`, `secp256r1`) carried by the new `Groups` field in `TLSSecurityProfile`.
- **Predefined profile** — the built-in `Old`, `Intermediate` and `Modern` TLS profile types; in 5.1 all three carry the same curves.
- **PQC** — Post-Quantum Cryptography; hybrid key-exchange groups such as `X25519MLKEM768` (ML-KEM).
- **CNV services** — the services deployed in the `openshift-cnv` namespace that expose a clusterIP endpoint.

### **Feature Overview**

Centralized TLS configuration is an OpenShift requirement, not one specific to OpenShift
Virtualization: it is a new standard that every operator must apply
([OCPSTRAT-2611](https://redhat.atlassian.net/browse/OCPSTRAT-2611)). Every CNV component
(operator, operands and webhooks) inherits its TLS settings — protocols, ciphers and, from
5.1, key-exchange groups (curves) — from the cluster's centrally managed TLS security
profile, so a customer can opt into Post-Quantum-Cryptography-ready settings across the
whole platform by adjusting at most three documented knobs (APIServer, Kubelet, Ingress).
The curves field itself was added to the OpenShift TLS profile API under
[NE-2334](https://redhat.atlassian.net/browse/NE-2334).

This plan covers both phases of that effort as one feature:

- **Phase 1 (4.22, CNV-74453, Closed):** CNV has followed the cluster TLS profile for
  several releases, but adherence was not enforced and gaps remained. 4.22 closed those
  gaps: every CNV endpoint now complies with the central TLS profile and is PQC-ready
  (TLS 1.3, hybrid key exchange) where its runtime supports it.
- **Phase 2 (5.1, CNV-82576, In Progress):** HCO adopts the new `Groups` field of
  `TLSSecurityProfile` (v1beta1 and v1 of the HyperConverged API), propagates the curve
  list to every managed component CR (KubeVirt, CDI, SSP, NetworkAddonsConfig, AAQ,
  MigController), and applies it to its own pods, the console plugin (nginx), the
  apiserver-proxy, the observability controller, the network-resources-injector, autopilot
  and the metrics exporter.

Phase 1 is delivered and its tests run as regression coverage (see Test Strategy). This STP
plans the new phase-2 testing (QE task CNV-96294) and keeps phase 1 in view as the baseline
that must keep working, so the whole feature — profile enforcement and curve propagation —
is traceable in one place.

---

### **I. Motivation and Requirements Review (QE Review Guidelines)**

This section documents the mandatory QE review process. The goal is to understand the feature's value,
technology, and testability before formal test planning.

*This section records the quality interpretation of the feature. Its purpose is to expose misunderstandings
before testing starts, so reviewers should check it against their own understanding of the feature.*

#### **1. Requirement & User Story Review Checklist**

- [x] **Review Requirements**
  - *List the key D/S requirements reviewed:*
    - **[CNV-74453]** CNV components take their TLS settings (protocol versions, ciphers, curves) from the cluster's central TLS profile — the APIServer configuration by default — and no longer hardcode them.
    - **[CNV-74453]** CNV endpoints accept only the settings the configured profile permits, including custom profiles, and stay available to legitimate clients after a profile change.
    - **[CNV-74453]** CNV endpoints are ready for post-quantum cryptography: they negotiate TLS 1.3 hybrid key exchange when the profile allows it.
    - **[CNV-82576]** The HyperConverged API (v1beta1 and v1) exposes the new TLS `Groups` (curves) setting.
    - **[CNV-82576]** The configured curves apply to every CNV component HCO manages and to HCO's own endpoints.
    - **[CNV-82576]** When the HyperConverged CR has a TLS profile, even a partial one, HCO uses it as is and ignores the APIServer CR's profile.
    - **[CNV-103526]** On FIPS clusters, HCO passes the components it manages only the groups Go's FIPS mode allows (P-256, P-384, P-521, X25519MLKEM768, SecP256r1MLKEM768, SecP384r1MLKEM1024) and drops X25519; the console plugin never receives X25519 or X25519MLKEM768, which its nginx does not support.
    - **[CNV-101104]** Components that HCO does not manage — the HPP operator and HPP (and in-flight operations, if it serves TLS) — follow the APIServer CR's TLS profile directly; the HyperConverged CR's profile does not apply to them.
    - **[CNV-82576]** CNV applies the TLS profile's groups, including a predefined profile's built-in groups (filtered on FIPS clusters), whether or not the OpenShift `TLSGroupPreferences` feature gate is enabled; per the feature owner this is the CNV 5.1 requirement (see the Dependencies risk).
    - **[CNV-82576]** HCO applies the TLS profile to every CNV component it manages whatever the APIServer `tlsAdherence` state: `LegacyAdheringComponentsOnly`, `StrictAllComponents`, or unset. Unset is the state on upgraded clusters, because the installer sets an adherence value only on new installs (openshift/installer#11071). This behavior is equivalent to `StrictAllComponents`. HCO treats an unrecognized value as `StrictAllComponents` and logs a warning.

- [x] **Understand Value and Customer Use Cases**
  - *Describe the feature's value to customers:*
    - Security policy compliance: customers (and compliance scanners) expect every platform
      component to honor the cluster TLS policy; a component with its own hardcoded TLS
      settings silently violates custom profiles.
    - PQC readiness: PQC-resilient algorithms are available only in TLS 1.3+; customers
      preparing for post-quantum migration need the whole platform — CNV included — to
      negotiate hybrid key-exchange groups once they opt in.
  - *List the customer use cases identified:*
    - A security team disables algorithms their policy considers unsafe and applies a custom
      TLS profile cluster-wide; CNV endpoints must follow it (phase 1) and must negotiate
      exactly the configured key-exchange groups (phase 2).
    - A customer opts into PQC hybrid groups (e.g. `X25519MLKEM768`) via the APIServer
      profile; every CNV service endpoint must negotiate them where the runtime supports it,
      and must not offer groups the profile omits.

- [x] **Testability**
  - *Note any requirements that are unclear or untestable:* One exception: HCO's handling of an
    unknown `TLSAdherence` value cannot be produced on a cluster, because the API accepts only
    the two valid values; it is covered by HCO unit tests (see Out of Scope). All other
    requirements map to observable endpoint behavior (negotiated TLS version, cipher, and
    key-exchange group), CR fields, or pod configuration that can be probed from a worker node
    with `openssl s_client`.

- [x] **Acceptance Criteria**
  - *List the acceptance criteria:*
    - Every CNV service endpoint complies with the cluster TLS profile (version, cipher suites and groups).
    - Every curve configured in the profile is negotiated by the CNV services that support it.
    - Curves omitted from the profile are not negotiated (rejected at handshake).
    - No hardcoded TLS configuration remains in CNV components.
    - Services remain functional and reachable after a profile change is propagated.
  - *Note any gaps or missing criteria:* None.

- [x] **Non-Functional Requirements (NFRs)**
  - *List applicable NFRs and their targets:*
    - Security: TLS settings strictly inherited from the central profile (no Go/nginx defaults);
      FIPS-mode clusters keep their restrictions (PQC groups limited under FIPS).
    - Stability: profile propagation must not crash-loop operands (see CNV-97259, where an
      unsupported curve in the nginx config took the console plugin down).
    - Monitoring: metrics endpoints of new components (observability controller, metrics
      exporter) serve over TLS consistent with the profile.
  - *Note any NFRs not covered and why:* Performance — TLS handshake cost with hybrid groups
    is an OpenSSL/platform concern, not a CNV feature requirement; no CNV-specific target exists.

#### **2. Feature Limitations**

- **On FIPS-enabled clusters, CNV endpoints negotiate only the groups their FIPS-mode runtime permits. Configured groups outside that set are dropped and are never fatal. X25519 is not FIPS-approved and is never negotiated in FIPS mode; HCO drops it before configuring components (HCO filters to Go 1.27's FIPS-allowed groups, CNV-103526). Which hybrid groups a component negotiates in FIPS mode depends on its runtime: Go components on the native Go FIPS module (VMER-2530, CMVP #5247, which includes ML-KEM) may negotiate X25519MLKEM768, SecP256r1MLKEM768 and SecP384r1MLKEM1024; the nginx/OpenSSL console plugin negotiates the NIST-paired hybrids but never X25519MLKEM768; components that have not moved yet negotiate only P-256, P-384 and P-521. VMER-2530 is in progress; each component's observed state on CNV 5.1.0 is in the per-service expected groups table (Section II.2).**
  - *Sign-off:* [Name/Date — confirms awareness and acceptance of this limitation]
- **A component's runtime may not support every group the API allows. The runtime is the Go toolchain and module `go` directive, the OpenSSL version, provider and crypto-policy, or the nginx build. The component drops those groups, keeps serving the remaining configured groups, and never crash-loops. A component never falls back to groups outside the profile. Each component's supported set is listed in the per-service expected groups table (Section II.2).**
  - *Sign-off:* [Name/Date — confirms awareness and acceptance of this limitation]
- **In 5.1 the APIServer `groups` field is gated by `TLSGroupPreferences`, which is enabled only in `TechPreviewNoUpgrade` and `DevPreviewNoUpgrade`. On default clusters, a custom CNV curve list is set on the HyperConverged CR. When the HyperConverged CR has no TLS profile, CNV applies the predefined profile's groups: X25519MLKEM768, X25519, secp256r1 and secp384r1 for Old, Intermediate and Modern.**
  - *Sign-off:* [Name/Date — confirms awareness and acceptance of this limitation]

#### **3. Technology and Design Review**

- [x] **Developer Handoff/QE Kickoff**
  - *Key takeaways and concerns:*
    - Design doc: [HCO TLS curves technical implementation](https://docs.google.com/document/d/1NoHP2nZdg-xUkcB2y2BtI8469-iicdSG7xJwRad4kF0/edit?tab=t.0).
    - Curves flow: APIServer CR `TLSSecurityProfile.Groups` (the intended single source), or the
      HyperConverged CR's own TLS profile, kept for backward compatibility, which overrides it →
      HCO (new TLS reconcile controller, split out in CNV-74931) → component CRs and pod command
      lines / nginx config.
    - Phase-1 audit already found and fixed three blockers (CNV-82450 apiserver-proxy
      CurvePreferences, CNV-83219 migration-prometheus plaintext, CNV-85544 HPP CSI metrics),
      which validates the probing approach.
    - Concern: nginx-based components (console plugin) translate group names to nginx format;
      an unsupported name is fatal to nginx (CNV-97259), so the propagation must filter or
      sanitize curves the runtime cannot serve.
- [x] **Technology Challenges**
  - *List identified challenges:*
    - Probing must run from a worker node: `openssl s_client -groups ...` requires OpenSSL
      3.5+ on the node for ML-KEM hybrid groups.
    - Expected outcomes differ per service (FIPS mode, component runtime); the automation
      computes per-service expectations and xfail-gates components with open propagation Jiras.
    - On a FIPS cluster the worker node's OpenSSL refuses to offer X25519 and X25519MLKEM768,
      so checking that CNV services refuse them needs a TLS client that is not in FIPS mode.
    - The predefined profiles carry almost the same curves as Go's built-in defaults (Go also
      offers `secp521r1` and, from Go 1.26, `SecP256r1MLKEM768` and `SecP384r1MLKEM1024`).
      Negotiating ML-KEM under a predefined profile therefore does not prove CNV follows the
      profile; the proof is that those three are rejected. Checking arbitrary
      curve lists needs a custom profile.
  - *Impact on testing approach:* tests use per-service subtests with per-service expected
    negotiation results instead of one blanket assertion.
- [x] **API Extensions**
  - *List new or modified APIs:* `TLSSecurityProfile.Groups` (openshift/api), exposed in
    HyperConverged CR v1beta1 and v1; new `apiserver-proxy` and observability controller
    command-line parameters. The HyperConverged CR's TLS profile is kept for backward
    compatibility. When the HyperConverged CR has a TLS profile, HCO applies that
    profile as a whole to the components it manages; the APIServer CR's profile applies only
    when the HyperConverged CR has none. Components HCO does not manage (the HPP operator and
    HPP, and in-flight operations if it serves TLS) always follow the APIServer CR. Curves are not inherited separately (confirmed as intended by
    the feature owner): a HyperConverged Custom profile without `groups` leaves curve selection to
    each component's defaults, and a predefined profile (Old,
    Intermediate, Modern) uses that profile's predefined groups.
    The HyperConverged webhook rejects a Custom profile none of whose groups survive HCO's
    filtering (for example, only `X25519` on a FIPS cluster).
  - *Testing impact:* API-level validation of the `Groups` field, propagation verification
    through to endpoint behavior, and the precedence rule when both CRs set curves.
- [x] **Test Environment Needs**
  - *See environment requirements in Section II.3 and testing tools in Section II.3.1*
- [x] **Topology Considerations**
  - *Describe topology requirements:* Standard 3-master/3-worker cluster; worker nodes must
    run an OpenSSL that supports the probed groups. Non-FIPS for the PQC scenarios; a FIPS cluster for the FIPS scenarios.
  - *Impact on test design:* curve probes run from worker nodes; console-plugin reachability
    requires a temporary NetworkPolicy.

### **II. Software Test Plan (STP)**

This STP serves as the **overall roadmap for testing**, detailing the scope, approach, resources, and schedule.

#### **1. Scope of Testing**

**Testing Goals**

**Priority Levels:**
- **P0**: Blocks GA - must be complete before release
- **P1**: High priority - required for full feature coverage
- **P2**: Nice-to-have - can be deferred if timeline constraints exist

- **[P0]** Verify every HCO-managed CNV service negotiates each of the three PQC hybrid groups the API defines (`X25519MLKEM768`, `SecP256r1MLKEM768`, `SecP384r1MLKEM1024`) that its runtime supports when a custom profile on the HyperConverged CR lists them, not just one of them (CNV-96294)
- **[P0]** Verify CNV services follow the APIServer CR's predefined TLS profile when the HyperConverged CR has no TLS profile: they negotiate the profile's curves and stay reachable (CNV-82576)
- **[P0]** Verify CNV services reject curves outside the configured profile: `secp521r1`, `SecP256r1MLKEM768` and `SecP384r1MLKEM1024` under a predefined APIServer profile, and curves omitted from a custom profile (CNV-82576, CNV-96294)
- **[P0]** Verify that on a FIPS cluster each CNV service negotiates exactly the groups the per-service table lists for FIPS, never X25519, and no CNV pod crash-loops (CNV-82576, CNV-103526)
- **[P1]** Verify a custom TLS profile set on the HyperConverged CR (kept for backward compatibility) applies to all HCO-managed CNV services, overriding the APIServer CR's profile, while components HCO does not manage keep following the APIServer CR (CNV-82576, CNV-101104)
- **[P1]** Verify the `Groups` field is exposed in the HyperConverged CR and the configured curves reach every HCO-managed component (CNV-84874…CNV-98975)
- **[P1]** Verify OpenShift clients keep working with CNV endpoints after a curve change: kube-apiserver calling CNV admission webhooks and aggregated APIs, and cluster monitoring scraping CNV metrics (CNV-82576)

**Out of Scope (Testing Scope Exclusions)**

The following items are explicitly Out of Scope for this test cycle and represent intentional exclusions.
No verification activities will be performed for these items, and any related issues found will not be classified as defects for this release.

- **Endpoints of OpenShift core and other non-CNV operators** (router, kube-apiserver, ingress)
  - *Rationale:* Verified by their owning teams under OCPSTRAT-3145. Still in scope: interoperability between CNV endpoints and the OpenShift clients that call them, namely kube-apiserver calling CNV admission webhooks and aggregated APIs, and cluster monitoring scraping CNV metrics.
  - *Sign-off (Quality Owner or Product Manager):* [Name/Date]
- **Kubelet and Ingress profile knobs as curve sources for CNV**
  - *Rationale:* The Kubelet and Ingress TLS profiles are not curve sources for CNV components. CNV uses the HyperConverged CR profile when it is set and the APIServer CR profile otherwise. HPP and the HPP operator always use the APIServer CR. For CNV endpoints exposed through a Route (e.g. upload or export proxies), the router terminates TLS under the Ingress profile; that leg falls under the OpenShift core exclusion.
  - *Sign-off (Quality Owner or Product Manager):* [Name/Date]
- **Benchmarking of hybrid-group handshakes** (latency, CPU, throughput)
  - *Rationale:* No CNV-specific performance requirement. Functional handshake success with each hybrid group remains in scope, including the larger ClientHello key shares (SecP384r1MLKEM1024 is about 1.6 KB).
  - *Sign-off (Quality Owner or Product Manager):* [Name/Date]
- **HCO's handling of an unknown `TLSAdherence` value**
  - *Rationale:* The APIServer API accepts only `LegacyAdheringComponentsOnly` and `StrictAllComponents`, so an unknown value cannot be set on a cluster; it can only arise from version skew with a newer API. HCO's handling (treat it as `StrictAllComponents` and log a warning) is covered by HCO unit tests.
  - *Sign-off (Quality Owner or Product Manager):* [Name/Date]

**Test Limitations**

None beyond the constraints recorded in one home each: the FIPS/PQC restriction is a
Feature Limitation (Section I.2) with its untestable-aspect risk in Section II.5, and the
worker-node OpenSSL 3.5+ requirement is a Test Environment entry (Section II.3) with its
fleet-uncertainty risk in Section II.5.

#### **2. Test Strategy**

**Functional**

- [x] **Functional Testing** — Validates that the feature works according to specified requirements and user stories
  - *Details:* Profile and curve propagation verified end-to-end: set a predefined profile on the
    APIServer CR (default clusters), a custom curve list on the APIServer CR (Tech Preview
    cluster), or, for the backward-compatible override, a custom profile on the
    HyperConverged CR; wait for propagation, probe every CNV service endpoint from a worker node
    (`openssl s_client`) and assert the negotiated version, cipher and key-exchange group,
    including per-service expected outcomes and negative (omitted-curve) rejection.
    Endpoints are discovered at run time (every CNV service with a cluster IP), so a new
    endpoint is covered without changing the tests. Optional components are deployed for the
    run so their endpoints are probed too: AAQ, vm-console-proxy, the network-resources-injector
    and HPP. Expected curves follow each component's source: the HyperConverged CR's profile
    (when set) for HCO-managed components, the APIServer CR's for components HCO does not manage.
- [x] **Automation Testing** — Confirms test automation plan is in place for CI and regression coverage (all tests are expected to be automated)
  - *Details:* All scenarios are automated in the existing crypto-policy test suite. The
    phase-2 automation (curve negotiation, omitted-curve rejection, all-PQC-groups audit)
    must be merged for GA (CNV-96294). Most phase-2 checks extend the existing tests (for
    example, from "at least one PQC group is negotiated" to "every PQC group is negotiated").
    The Tier 1 scenario (CNV-84874) is covered by HCO's own functional tests: a Custom profile
    with `groups`, including PQC, on the v1 API, with HCO's endpoints verified; v1beta1 is
    covered only by the generic v1/v1beta1 conversion test. This repository covers the Tier 2
    and Tier 3 scenarios.
- [x] **Regression Testing** — Verifies that new changes do not break existing functionality
  - *Details:* Phase 1 (CNV-74453) is covered by the existing crypto-policy suite, which
    must keep passing with curves configured:
    - Every CNV endpoint negotiates PQC hybrid key exchange where its runtime supports it,
      falls back to classical groups when offered both, and rejects a PQC-only handshake
      where unsupported.
    - A Modern profile set on the APIServer propagates to every CNV endpoint: TLS 1.3 is
      enforced, older TLS versions are rejected, and services stay reachable.
    - A crypto policy set on HCO reaches the components it manages.
    - With the default profile, CNV resources are compliant and endpoints are reachable;
      older TLS versions that the profile permits keep working.
- [ ] **Self-Validation Testing** — Should any of the new tests be included in the self-validation test package?
  - *Details:* No. The scenarios require a non-default TLS profile applied cluster-wide and
    worker-node probing, which conflicts with the self-validation package's fast,
    non-invasive health-check profile.

**Non-Functional**

- [ ] **Performance Testing** — Validates feature performance meets requirements (latency, throughput, resource usage)
  - *Details:* N/A — no CNV-specific performance requirement for TLS negotiation.
- [ ] **Scale Testing** — Validates feature behavior under increased load and at production-like scale
  - *Details:* N/A — the number of CNV service endpoints does not scale with workload; the suite already iterates over all of them.
- [x] **Security Testing** — Verifies security requirements, RBAC, authentication, authorization, and vulnerability scanning
  - *Details:* The feature *is* security testing: centralized TLS enforcement, PQC
    readiness, and rejection of non-configured groups. Compliance is verified with dedicated
    functional tests that probe every CNV endpoint, rather than with tls-scanner; the PM
    (Jean-Philippe Jung) confirmed tls-scanner is not mandatory as long as the expected
    outcome holds (ML-KEM negotiated by default on non-FIPS clusters).
- [ ] **Usability Testing** — Validates user experience and accessibility requirements
  - *Details:* N/A — no UI or CLI surface changes; the `Groups` field is a CR field consumed by the operator.
- [x] **Monitoring** — Does the feature require metrics and/or alerts?
  - *Details:* The observability controller and metrics exporter receive the TLS curve IDs
    (CNV-96614/CNV-96615, CNV-98974/CNV-98975); their metrics endpoints are among the
    probed services, so curve propagation to them is verified by the same scenarios.

**Integration & Compatibility**

- [x] **Compatibility Testing** — Ensures feature works across supported platforms, versions, and configurations
  - *Details:* HyperConverged API v1beta1 and v1 both expose `Groups`; existing custom
    profiles without `Groups` must keep working. Preserving an existing TLS profile across an
    upgrade is not new in this release (the profile existed before 5.1) and is not re-tested
    here; the new curves field adds nothing to convert (see Upgrade Testing). FIPS, SNO and s390x clusters are covered by the existing suite.
- [x] **Upgrade Testing** — Validates upgrade paths from previous versions, data migration, and configuration preservation
  - *Details:* No dedicated upgrade test: the curves field is new and optional, so an upgrade
    has no stored curve configuration to convert. The scenarios carry the post-upgrade marker
    and also run on a 4.22 → 5.1 upgraded cluster in the post-upgrade lane. The Tech Preview
    cluster used for the APIServer custom-curve-list scenarios cannot be upgraded (the feature set cannot be
    undone), so it is not part of upgrade testing.
- [x] **Dependencies** — Blocked by deliverables from other components/products. Identify what we need from other teams before we can test.
  - *Details:* openshift/api#2583 (merged) and the openshift/api bump in HCO (CNV-84874)
    are prerequisites for the `Groups` field; per-component propagation stories
    (CNV-84875…CNV-98975) gate the per-service expectations — components with open Jiras
    are xfail-gated in the automation until they land.
- [x] **Cross Integrations** — Does the feature affect other features or require testing by other teams? Identify the impact we cause.
  - *Details:* A cluster-wide TLS profile change affects every CNV lane's pre-suite sanity
    (an operand crash-looping on an unsupported curve aborts whole suites — CNV-97259).
    The console plugin (nginx) and UI lanes are most sensitive; coordination with sig-virt
    and the console/UI teams is needed for profile-change windows.

**Infrastructure**

- [ ] **Cloud Testing** — Does the feature require multi-cloud platform testing? Consider cloud-specific features.
  - *Details:* N/A — TLS configuration is platform-agnostic; bare-metal coverage suffices.

**Per-service expected groups**

Observed on CNV 5.1.0 on a FIPS cluster with the test's Custom profile on the HyperConverged CR
(`secp256r1`, `secp521r1`, `X25519MLKEM768`, `SecP256r1MLKEM768`; `secp384r1` omitted). A group
listed as refused is one the profile configures but the service does not negotiate, so a check
"where its runtime supports it" cannot pass unnoticed. X25519MLKEM768 could not be probed from the
FIPS workers; per HCO's FIPS filtering (CNV-103526) it is expected on the Go components marked
"native FIPS module" and never on the console plugin.

| Component | Services | Runtime (observed) | FIPS: negotiated (observed) | Non-FIPS: expected | Gap / Jira |
|:--|:--|:--|:--|:--|:--|
| AAQ | aaq-server, aaq-prometheus-metrics | Go, native FIPS module | P-256, P-521, SecP256r1MLKEM768 | All configured groups | CNV-85522 (not closed) |
| CDI | cdi-api, cdi-prometheus-metrics, cdi-uploadproxy | Go, native FIPS module | P-256, P-521, SecP256r1MLKEM768 | All configured groups | CNV-84876 (not closed) |
| CNAO | cluster-network-addons-operator-prometheus-metrics, kubemacpool-service, kubemacpool-metrics-service, kubevirt-ipam-controller-webhook-service | Go, native FIPS module | P-256, P-521, SecP256r1MLKEM768 | All configured groups | — |
| HCO | hco-webhook-service, hyperconverged-cluster-operator-metrics-service, hyperconverged-cluster-webhook-metrics-service | Go, native FIPS module | P-256, P-521, SecP256r1MLKEM768 | All configured groups | — |
| KubeVirt | virt-api, kubevirt-operator-webhook, virt-exportproxy, virt-template-api-service, virt-template-controller-manager-metrics-service, virt-template-webhook-service | Go, native FIPS module | P-256, P-521, SecP256r1MLKEM768 | All configured groups | CNV-84875 (not closed) |
| SSP | ssp-operator-service, ssp-operator-metrics, virt-template-validator, template-validator-metrics | Go, native FIPS module | P-256, P-521, SecP256r1MLKEM768 | All configured groups | — |
| Migration controller | kubevirt-migration-prometheus | Go, native FIPS module | P-256, P-521, SecP256r1MLKEM768 | All configured groups | CNV-84877 (not closed) |
| apiserver-proxy | kubevirt-apiserver-proxy-service | Go, native FIPS module | P-256, P-521, SecP256r1MLKEM768 | All configured groups | — |
| Autopilot | virt-platform-autopilot-metrics | Go, native FIPS module | P-256, P-521, SecP256r1MLKEM768 | All configured groups | — |
| network-resources-injector | virt-network-resources-injector-service | Go, no NIST-paired hybrid | P-256, P-521 (SecP256r1MLKEM768 refused) | Configured groups except the NIST-paired hybrids (to be confirmed on a non-FIPS run) | No NIST-paired hybrid; no Jira filed yet |
| vm-console-proxy | vm-console-proxy | Go, no NIST-paired hybrid | P-256, P-521 (SecP256r1MLKEM768 refused) | Configured groups except the NIST-paired hybrids (to be confirmed on a non-FIPS run) | No NIST-paired hybrid; no Jira filed yet |
| Console plugin | kubevirt-console-plugin-service | nginx / OpenSSL | P-256, P-521, SecP256r1MLKEM768 | Configured groups except X25519 and X25519MLKEM768, which HCO always strips for this component | CNV-99597 (stale curves until the pods roll) |
| HPP | hostpath-provisioner-operator-service, hpp-prometheus-metrics | Go; follows the APIServer CR, not the HyperConverged CR | The APIServer predefined profile's set: P-256, P-384 (P-521 and SecP256r1MLKEM768 refused) | The APIServer CR profile's groups | CNV-101104 |
| Observability controller | virt-observability-controller-metrics | Not probed | Not probed | Not probed | Excluded from the curve test; coverage gap (CNV-96614 / CNV-96615) |

#### **3. Test Environment**

- **Cluster Topology:** 3-master/3-worker bare-metal

- **OCP & OpenShift Virtualization Version(s):** OCP 4.22 with OpenShift Virtualization 4.22 (phase 1, regression); OCP 5.1 with OpenShift Virtualization 5.1 (phase 2)

- **CPU Virtualization:** VT-x (Intel) or AMD-V enabled

- **Compute Resources:** Minimum per worker node: 8 vCPUs, 32GB RAM

- **Special Hardware:** N/A

- **Storage:** ocs-storagecluster-ceph-rbd-virtualization

- **Network:** OVN-Kubernetes, IPv4

- **Required Operators:** N/A

- **Platform:** Bare metal

- **Special Configurations:** Non-FIPS for the PQC scenarios, plus a 5.1 FIPS cluster for the FIPS scenarios; AAQ enabled; OpenSSL 3.5+ on worker nodes for ML-KEM group probes; default feature set for most scenarios, plus a separate cluster with the `TechPreviewNoUpgrade` feature set for the APIServer custom-curve-list scenarios — this feature set cannot be undone and blocks cluster upgrades

#### **3.1. Testing Tools & Frameworks**

- **Test Framework:** Standard; probing helpers run `openssl s_client` from worker nodes and read the negotiated key-exchange group

- **CI/CD:** Existing post-upgrade lane

- **Other Tools:** N/A

#### **4. Entry Criteria**

The following conditions must be met before testing can begin:

- [x] Requirements and design documents are **approved and merged** (openshift/api#2583 merged; HCO design doc reviewed)
- [x] Test environment can be **set up and configured** (see Section II.3 - Test Environment)
- [ ] A cluster with the `TechPreviewNoUpgrade` feature set is available for the APIServer custom-curve-list scenarios
- [ ] Phase-2 component propagation stories landed in a testable build (CNV-84875, CNV-84876, CNV-84877, CNV-85522 and CNV-101104 not yet closed at the time of writing; components with open Jiras stay xfail-gated)

#### **5. Risks**

**Timeline/Schedule**

- **Risk:** Per-component propagation stories (CDI, MigController, AAQ, KubeVirt, HPP) may land late in the 5.1 cycle, leaving curve-propagation coverage xfail-gated at Code Freeze.
  - **Mitigation:** Per-service subtests with xfail gates keyed to open Jiras; flip expectations as stories land; track remaining xfail count weekly.
  - *Estimated impact on schedule:* Low — automation is written; only expectations flip.
  - *Sign-off:* [Name/Date]

**Test Coverage**

- **Risk:** A component's runtime may silently strip unsupported groups rather than reject them, making the negative (omitted-curve) assertion per-service unpredictable.
  - **Mitigation:** The automation computes the expected outcome per service, taking FIPS mode and the component's runtime into account.
  - *Areas with reduced coverage:* Components whose runtime cannot express group rejection.
  - *Sign-off:* [Name/Date]

- **Risk:** Endpoint discovery is Service-based, so TLS listeners without a Service (the virt-handler console server, the migration proxy) are not probed by the main scenarios.
  - **Mitigation:** A P2 scenario probes these listeners directly by pod IP.
  - *Areas with reduced coverage:* TLS listeners without a Service until that scenario is automated.
  - *Sign-off:* [Name/Date]

**Test Environment**

- **Risk:** Worker-node OpenSSL older than 3.5 cannot probe ML-KEM hybrid groups, silently reducing PQC coverage.
  - **Mitigation:** The tests check the worker node's supported groups up front and fail fast with an explicit reason instead of silently reducing coverage.
  - *Missing resources or infrastructure:* None expected on the current bare-metal fleet.
  - *Sign-off:* [Name/Date]

- **Risk:** The APIServer custom-curve-list scenarios need a dedicated `TechPreviewNoUpgrade` cluster lane, which CI may not provide during the 5.1 cycle.
  - **Mitigation:** These scenarios are P1. P0 coverage runs on default clusters (predefined APIServer profile), and custom curve lists are also covered on default clusters through the HyperConverged CR.
  - *Missing resources or infrastructure:* A CI lane with the `TechPreviewNoUpgrade` feature set.
  - *Sign-off:* [Name/Date]

**Untestable Aspects**

- **Risk:** On a FIPS cluster, X25519 and X25519MLKEM768 cannot be probed from worker nodes, whose OpenSSL will not offer those groups.
  - **Mitigation:** Probe from a TLS client that is not in FIPS mode (for example, outside the cluster); the FIPS-approved groups are probed from the worker nodes as usual.
  - *Alternative validation approach:* A non-FIPS TLS client reaching the CNV services.
  - *Sign-off:* [Name/Date]

**Resource Constraints**

- **Risk:** Single QE owner (Ohad Revah) for both the phase-2 automation and the per-component expectation upkeep.
  - **Mitigation:** xfail gates keep the suite green without manual patching; component owners flip their own expectations when their story lands.
  - *Current capacity gaps:* None blocking.
  - *Sign-off:* [Name/Date]

**Dependencies**

- **Risk:** An unsupported curve reaching an nginx-based component (console plugin) can crash-loop the pod and abort entire gating suites (CNV-97259 precedent), amplifying a single propagation bug into fleet-wide CI noise.
  - **Mitigation:** Curve sanitization/filtering was fixed in the component (CNV-97259 Verified), and a Section III scenario configures a group the console plugin's nginx cannot serve and checks the plugin stays up.
  - *Dependent teams or components:* HCO (curve translation), console plugin.
  - *Sign-off:* [Name/Date]

- **Risk:** The platform initiative (OCPSTRAT-3145, openshift/enhancements#1894) expects components to apply no profile-derived groups while `TLSGroupPreferences` is disabled; CNV applies them by design, per the feature owner and the CNV 5.1 requirements. If the OCPSTRAT-3145 owners require CNV to follow the gate, the predefined-profile P0 expectations change: on default clusters CNV would apply no profile groups and its services would offer their runtime defaults.
  - **Mitigation:** Confirmation requested from the OCPSTRAT-3145 owners through the PM; the predefined-profile scenarios and the feature limitation on the gate are updated if the decision changes.
  - *Dependent teams or components:* OCPSTRAT-3145 platform owners, HCO.
  - *Sign-off:* [Name/Date]

**Other**

- **Risk:** [VMER-2530](https://redhat.atlassian.net/browse/VMER-2530) is moving CNV Go components to Go's native FIPS module (In Progress; must-have in 5.2, preferred in 5.1). On CNV 5.1.0 most Go components already negotiate the NIST-paired hybrids in FIPS mode, but the network-resources-injector and vm-console-proxy do not, so FIPS expectations can change per component during the test cycle.
  - **Mitigation:** The per-service expected groups table records each component's state; update it and the test expectations as components move.
  - *Sign-off:* [Name/Date]

---

### **III. Test Scenarios & Traceability**

- **[CNV-96294]** — As a customer preparing for post-quantum cryptography, I need every CNV endpoint to support each of the newly added PQC hybrid groups, not just one of them
  - *Test Scenario:* [Tier 2] With a Custom TLS profile on the HyperConverged CR listing `X25519MLKEM768`, `SecP256r1MLKEM768` and `SecP384r1MLKEM1024`, verify each HCO-managed CNV service negotiates every one of the three its runtime supports (extends the existing check that at least one PQC group is negotiated)
  - *Priority:* P0

- **[CNV-82576]** — As a cluster admin, I need CNV to follow the predefined TLS profile set on the APIServer
  - *Test Scenario:* [Tier 2] With no TLS profile on the HyperConverged CR, verify CNV services negotiate the curves of the APIServer CR's predefined profile and stay reachable
  - *Priority:* P0

- **[CNV-82576]** — As a cluster admin, I need CNV to refuse curves my predefined APIServer profile does not include (negative path)
  - *Test Scenario:* [Tier 2] With no TLS profile on the HyperConverged CR and a predefined profile on the APIServer CR, verify CNV services reject `secp521r1`, `SecP256r1MLKEM768` and `SecP384r1MLKEM1024`, which Go (1.26 and later for the hybrids) offers by default but the predefined profiles omit
  - *Priority:* P0

- **[CNV-96294]** — As a customer opting into specific key-exchange groups, I need every curve configured in my custom TLS profile to be negotiated by the CNV services
  - *Test Scenario:* [Tier 2] Apply a Custom TLS profile with a chosen curve set (including a non-default post-quantum hybrid) on the HyperConverged CR and verify each configured curve is negotiated by every HCO-managed CNV service whose runtime supports it, with all services staying reachable
  - *Priority:* P1

- **[CNV-82576]** — As a cluster admin, I need curves I set cluster-wide to reach CNV when the HyperConverged CR has no TLS profile of its own
  - *Test Scenario:* [Tier 3] On a Tech Preview cluster, verify CNV services negotiate a custom curve list set on the APIServer CR when the HyperConverged CR has no TLS profile
  - *Priority:* P1

- **[CNV-82576]** — As a CNV admin, I need curves I set on the HyperConverged CR to apply to CNV even when different curves are set cluster-wide
  - *Test Scenario:* [Tier 3] On a Tech Preview cluster with a Custom TLS profile on the HyperConverged CR whose curves differ from the APIServer CR's, verify HCO-managed CNV services negotiate the HyperConverged CR's curves
  - *Priority:* P1

- **[CNV-82576]** — As a CNV admin, I need a curve set only cluster-wide to be refused by CNV once the HyperConverged CR has a Custom TLS profile that lists curves without it (negative path)
  - *Test Scenario:* [Tier 3] On a Tech Preview cluster with a Custom TLS profile on the HyperConverged CR whose curves differ from the APIServer CR's, verify HCO-managed CNV services reject a curve set only on the APIServer CR
  - *Priority:* P1

- **[CNV-82576]** — As a CNV admin, I need a TLS profile I set on the HyperConverged CR to apply as is, even when it sets only some fields
  - *Test Scenario:* [Tier 2] With a predefined profile on the APIServer CR and a Custom TLS profile on the HyperConverged CR that sets ciphers but no `groups`, verify HCO-managed CNV services use their own default curves instead of the APIServer profile's (Go-based services accept `secp521r1`, which the predefined profile excludes)
  - *Priority:* P2

- **[CNV-101104]** — As a customer preparing for post-quantum cryptography, I need the CNV components HCO does not manage to support each of the PQC hybrid groups I set cluster-wide
  - *Test Scenario:* [Tier 3] On a Tech Preview cluster with a custom curve list on the APIServer CR listing `X25519MLKEM768`, `SecP256r1MLKEM768` and `SecP384r1MLKEM1024`, verify the HPP operator and HPP endpoints negotiate every one of the three their runtime supports
  - *Priority:* P1

- **[CNV-101104]** — As a cluster admin, I need CNV components that HCO does not manage to follow the TLS profile I set on the APIServer, whatever the HyperConverged CR sets
  - *Test Scenario:* [Tier 2] With a predefined profile on the APIServer CR and a Custom TLS profile on the HyperConverged CR that adds `secp521r1` (supported by the HPP runtime, excluded by the predefined profiles), verify the HPP operator and HPP endpoints negotiate the APIServer profile's curves and reject `secp521r1`
  - *Priority:* P1

- **[CNV-96294]** — As a customer whose security policy excludes certain key-exchange groups, I need curves I deliberately omitted from my profile to be rejected by the CNV services (negative path)
  - *Test Scenario:* [Tier 2] Verify a curve deliberately omitted from the Custom profile (plus curves stripped by FIPS mode or component runtime) is not negotiated by any CNV service that follows that profile
  - *Priority:* P0

- **[CNV-82576]** — As a cluster admin running a FIPS cluster, I need CNV to use only FIPS-approved curves
  - *Test Scenario:* [Tier 2] On a FIPS cluster, verify each CNV service negotiates the FIPS groups the per-service table lists for it (P-curves, plus the NIST-paired hybrids where listed)
  - *Priority:* P0

- **[CNV-82576]** — As a cluster admin running a FIPS cluster, I need CNV to refuse curves FIPS does not approve (negative path)
  - *Test Scenario:* [Tier 2] On a FIPS cluster, using a TLS client that is not in FIPS mode, verify no CNV service negotiates X25519 and the console plugin also refuses X25519MLKEM768
  - *Priority:* P0

- **[CNV-82576]** — As a cluster admin running a FIPS cluster, I need CNV to stay healthy when the TLS profile carries curves FIPS rejects
  - *Test Scenario:* [Tier 2] On a FIPS cluster under the default predefined profile, verify every CNV pod, including the console plugin, is Ready with no crash-loop
  - *Priority:* P0

- **[CNV-103526]** — As a CNV admin on a FIPS cluster, I need a TLS profile whose curves FIPS cannot use to be refused instead of silently applied
  - *Test Scenario:* [Tier 2] On a FIPS cluster, verify the HyperConverged CR rejects a Custom TLS profile whose `groups` lists only `X25519`
  - *Priority:* P1

- **[CNV-82576]** — As a cluster admin, I need OpenShift to keep calling CNV endpoints after I change the TLS curves
  - *Test Scenario:* [Tier 2] After applying a custom curve list, verify the kube-apiserver still reaches CNV admission webhooks and aggregated APIs (a VM can be created and started) and cluster monitoring still scrapes the CNV metrics endpoints (their targets are up)
  - *Priority:* P1

- **[CNV-84874]** — As a CNV admin, I need the `Groups` field exposed in the HyperConverged CR (v1beta1 and v1) so I can configure TLS curves
  - *Test Scenario:* [Tier 1] Verify a Custom TLS profile with `groups` is accepted on the HyperConverged CR and HCO's own endpoints negotiate exactly those curves
  - *Priority:* P1

- **[CNV-82576]** — As a cluster admin, I need CNV services to keep following the TLS profile whichever `TLSAdherence` value I set on the APIServer
  - *Test Scenario:* [Tier 3] Verify CNV services keep following the TLS profile with `tlsAdherence` unset, then set to `LegacyAdheringComponentsOnly`, then to `StrictAllComponents` (unset is checked first, because the field cannot be removed once set)
  - *Priority:* P2

- **[CNV-84875]** — As a CNV admin, I need the curves configuration populated in the KubeVirt CR
  - *Test Scenario:* [Tier 2] Verify a configured curve set appears in the KubeVirt CR and virt-api/virt-handler endpoints negotiate the configured curves
  - *Priority:* P1

- **[CNV-84876]** — As a CNV admin, I need the curves configuration populated in the CDI CR
  - *Test Scenario:* [Tier 2] Verify a configured curve set appears in the CDI CR and cdi-api endpoints negotiate the configured curves
  - *Priority:* P1

- **[CNV-84877]** — As a CNV admin, I need the curves configuration populated in the MigController CR
  - *Test Scenario:* [Tier 2] Verify a configured curve set appears in the MigController CR and its service endpoints negotiate the configured curves
  - *Priority:* P1

- **[CNV-84878]** — As a CNV admin, I need the curves configuration populated in the SSP CR
  - *Test Scenario:* [Tier 2] Verify a configured curve set appears in the SSP CR and ssp-operator-service/metrics endpoints negotiate the configured curves
  - *Priority:* P1

- **[CNV-84879]** — As a CNV admin, I need the curves configuration populated in the NetworkAddonsConfig CR
  - *Test Scenario:* [Tier 2] Verify a configured curve set appears in the NetworkAddonsConfig CR and kubemacpool-service endpoints negotiate the configured curves
  - *Priority:* P1

- **[CNV-85522]** — As a CNV admin, I need the curves configuration populated in the AAQ CR
  - *Test Scenario:* [Tier 2] With AAQ enabled, verify a configured curve set appears in the AAQ CR and AAQ service endpoints negotiate the configured curves
  - *Priority:* P1

- **[CNV-84880]** — As a CNV admin, I need the TLS curves set on the HCO operator and webhook pods (Prometheus and webhook endpoints)
  - *Test Scenario:* [Tier 2] Verify the HCO operator Prometheus, HCO webhook Prometheus, and HCO webhook endpoints negotiate the configured curves
  - *Priority:* P1

- **[CNV-84881]** — As a CNV admin, I need the TLS curves set in the kubevirt console plugin pod (nginx format translation)
  - *Test Scenario:* [Tier 2] Verify the console-plugin endpoint negotiates the configured curves
  - *Priority:* P1

- **[CNV-84881]** — As a CNV admin, I need the console plugin to keep working when my curve list includes a group its nginx cannot serve
  - *Test Scenario:* [Tier 2] With a custom curve list that includes a group the console plugin's nginx cannot serve, verify the plugin stays up and reachable and negotiates the groups it supports (regression of CNV-97259)
  - *Priority:* P1

- **[CNV-84882] / [CNV-84883]** — As a CNV admin, I need the apiserver-proxy to expose a curves command parameter and its pods configured from it
  - *Test Scenario:* [Tier 2] Verify kubevirt-apiserver-proxy endpoints negotiate the configured curves
  - *Priority:* P1

- **[CNV-96614] / [CNV-96615]** — As a CNV admin, I need the observability controller to receive and apply the TLS curves
  - *Test Scenario:* [Tier 2] Verify observability controller service endpoints negotiate the configured curves
  - *Priority:* P1

- **[CNV-97803]** — As a CNV admin, I need the selected TLS groups passed down to the network-resources-injector
  - *Test Scenario:* [Tier 2] With the network-resources-injector deployed, verify its endpoints negotiate the configured curves
  - *Priority:* P1

- **[CNV-98974] / [CNV-98975]** — As a CNV admin, I need TLS curve IDs supported in autopilot and the metrics exporter
  - *Test Scenario:* [Tier 2] Verify autopilot and metrics-exporter endpoints negotiate the configured curves
  - *Priority:* P1

- **[CNV-82576]** — As a CNV user, I need everyday virtualization features to keep working after a TLS profile change
  - *Test Scenario:* [Tier 2] After a TLS profile change, verify VM console and VNC access, live migration, a CDI upload and CNV webhooks still work, and the CNV ServiceMonitor targets are up
  - *Priority:* P2

- **[CNV-84875]** — As a cluster admin, I need CNV TLS listeners that have no Service to follow the TLS profile too
  - *Test Scenario:* [Tier 2] Probing by pod IP, verify the virt-handler console server and the migration proxy negotiate the configured curves
  - *Priority:* P2

- **[CNV-84874]** — As a CNV admin, I need an invalid curve name to be refused when I set it on the HyperConverged CR
  - *Test Scenario:* [Tier 2] Verify the HyperConverged CR rejects a Custom TLS profile whose `groups` contains an unknown group name
  - *Priority:* P2

- **[CNV-96294]** — As a CNV admin, I need predictable behavior when my profile allows TLS 1.2 but lists only hybrid groups
  - *Test Scenario:* [Tier 2] With a Custom TLS profile allowing TLS 1.2 whose `groups` lists only PQC hybrid groups, verify TLS 1.3 handshakes negotiate a hybrid group, TLS 1.2 handshakes are refused (no shared group), and no CNV pod crash-loops
  - *Priority:* P2

---

### **IV. Sign-off and Approval**

This Software Test Plan requires sign-off from at least one person per function:

- Feature Owner: Nahshon Unna Tsameret / @nunnatsa
- Quality Owner: Ohad Revah / @OhadRevah
- Product Manager: Jean-Philippe Jung
