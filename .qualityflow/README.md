# CNV QualityFlow configuration

The QualityFlow configuration for the STP and STD work, kept next to the STPs it applies to.
When working on a file, QualityFlow walks up from that file's directory to the repo root and loads
every `.qualityflow/` directory it finds along the way, so files here apply to the whole `stps/`
tree and files under `stps/sig-<sig>/.qualityflow/` apply only to that SIG's plans. Rules and precedence are
documented upstream in [Repo config layers](https://github.com/redhat-community-ai-tools/qualityflow/blob/main/config/README.md#repo-config-layers-qualityflow).

The QualityFlow deployment keeps the central project configuration in its own `config/projects/cnv/`
(including `primary_repo`, `design_docs_repo`, `repo_files`, `config_sources`, and `jira.yaml`).
Layers here deep-merge over that central configuration when the resolver runs.

## What is here

| Path | What it configures |
|---|---|
| `.qualityflow/project.yaml` | Identity marker (`version: 1`, `project_id: "cnv"`), `feature_toggles` (`test_strategy: "tier"`), and the STP header |
| `.qualityflow/repositories.yaml` | Shared read-only `additional_repos`: the Python client libraries, `kubevirt`, `kubevirt/enhancements`, and `kubev2v/forklift` |
| `.qualityflow/components.yaml` | Component (owning team) to test package and features, and the reverse path-to-feature map |
| `.qualityflow/environment.yaml` | The platform the tests run against |
| `.qualityflow/tier1.yaml` | Shared Tier 1 (Functional, Go/Ginkgo) tier definition with `enabled: false` (STP label only; no stub/test generation) |
| `.qualityflow/tier2.yaml` | Shared Tier 2 (End-to-End, Python/pytest) tier definition with `enabled: true` |
| `.qualityflow/tier3.yaml` | Shared Tier 3 (Extended Validation, Python/pytest) tier definition with `enabled: true` |
| `stps/sig-<sig>/.qualityflow/` | That SIG's `project.yaml` SIG/decorator mappings, `tier*.yaml` overrides (`description`, `default_package`, `reference_tests`), and `repositories.yaml` `additional_repos` |

## The repositories, and where each checkout is found

A repository is declared once its tests, or the product code a failure points at, need to be read.
QualityFlow's central `config/projects/cnv/repositories.yaml` declares the QE test suite
(`primary_repo`), this repository (`design_docs_repo`), `repo_files`, and `config_sources`.
This root layer adds the shared Python client libraries, `kubevirt`, `enhancements`, and `forklift`
via `additional_repos`, and each SIG layer adds the product repositories specific to its tier files.

The variable named by `local_path_env` is how a checkout is found. Only `regression-analyzer` falls
back to probing common directories (e.g. `~/src/<repo>`, `~/projects/<repo>`), checking each
candidate against the entry's `url`. `SOURCE_REPO_PATH`,
`OPENSHIFT_VIRTUALIZATION_TESTS_DESIGN_DOCS_REPO_PATH`, and other repo-aware tools (layer
discovery, LSP tracing, `/generate-tests`) require their `local_path_env` variables to be set.

## Local environment variables template

Copy this template to your shell profile or to an untracked `.env` **only at the repository root**
(`.env` is gitignored), fill in your local checkout paths, and load it with
`set -a; source .env; set +a`.

**Never place `.env` or any other extra or untracked file inside `.qualityflow/`**:
QualityFlow's `layers.py` walks `.qualityflow/` with `os.walk` ignoring `.gitignore` and rejects
any unlisted file, breaking layer loading.

Leaving an `additional_repos` variable empty falls back to the common-directory probe
(`~/src/<repo>`, `~/projects/<repo>`) **only** in `regression-analyzer`; `SOURCE_REPO_PATH`,
`OPENSHIFT_VIRTUALIZATION_TESTS_DESIGN_DOCS_REPO_PATH`, and other repo-aware tools (layer
discovery, LSP tracing, `/generate-tests`) require their environment variables to be set.

```bash
# Central repositories (config/projects/cnv/repositories.yaml)
#
# SOURCE_REPO_PATH must point at a checkout of the QE test suite,
# openshift-virtualization-tests, on the branch you are planning against: it is
# where /generate-tests writes and where `uv run pytest` runs.
SOURCE_REPO_PATH=
# The design-docs repository: STP template, STP guide, testing-tier definitions
# and the review rules are read from here. A layer anywhere in this repository
# is only discovered when this checkout is resolvable.
OPENSHIFT_VIRTUALIZATION_TESTS_DESIGN_DOCS_REPO_PATH=

# Root layer shared repositories (.qualityflow/repositories.yaml)
OPENSHIFT_PYTHON_WRAPPER_REPO_PATH=
OPENSHIFT_PYTHON_UTILITIES_REPO_PATH=
PYTHON_RRMNGMNT_REPO_PATH=
KUBEVIRT_REPO_PATH=
KUBEVIRT_ENHANCEMENTS_REPO_PATH=
FORKLIFT_REPO_PATH=

# Per-SIG context repositories - sig-infra
SSP_OPERATOR_REPO_PATH=
COMMON_INSTANCETYPES_REPO_PATH=
COMMON_TEMPLATES_REPO_PATH=
VIRT_TEMPLATE_REPO_PATH=

# sig-iuo
HCO_REPO_PATH=
VIRT_PLATFORM_AUTOPILOT_REPO_PATH=

# sig-network
KUBERNETES_NMSTATE_REPO_PATH=
SRIOV_NETWORK_OPERATOR_REPO_PATH=
OVN_KUBERNETES_REPO_PATH=
IPAM_EXTENSIONS_REPO_PATH=
BGP_CLOUD_CONNECTOR_REPO_PATH=
EVPN_GATEWAY_APPLIANCE_REPO_PATH=

# sig-storage
CDI_REPO_PATH=
KUBEVIRT_VELERO_PLUGIN_REPO_PATH=
OADP_OPERATOR_REPO_PATH=
VM_FILE_RESTORE_OPERATOR_REPO_PATH=
KUBEVIRT_MIGRATION_OPERATOR_REPO_PATH=
KUBEVIRT_MIGRATION_CONTROLLER_REPO_PATH=
HOSTPATH_PROVISIONER_OPERATOR_REPO_PATH=
HOSTPATH_PROVISIONER_REPO_PATH=

# sig-virt
NODE_HEALTHCHECK_OPERATOR_REPO_PATH=
KUBEVIRT_PLUGIN_REPO_PATH=
APPLICATION_AWARE_QUOTA_REPO_PATH=
CLUSTER_KUBE_DESCHEDULER_OPERATOR_REPO_PATH=
# (HCO_REPO_PATH and VIRT_PLATFORM_AUTOPILOT_REPO_PATH are listed under sig-iuo above)

# Credentials - deliberately empty and never committed.
GITHUB_PERSONAL_ACCESS_TOKEN=
```

## What a `.qualityflow/` may carry

QualityFlow accepts these files from a checkout: `project.yaml`, `components.yaml`,
`environment.yaml`, `coverage.yaml`, `review_rules.yaml`, `code_generation_config.yaml`,
`repositories.yaml` (`additional_repos` only, from orgs already in the central `repositories.yaml`
or listed in `config_sources.layer_repo_orgs`), `tier*.yaml`, `patterns/*.yaml`, `templates/**`,
`reference/**`, `README.md` (allowed, never loaded), and `pii_exceptions.yaml` — the last only when
the central `repositories.yaml` opts in through `config_sources.allow_sensitive`.

A checkout is untrusted input, so `jira.yaml`, `github.yaml`, `polarion-migration/`, and arbitrary
non-allowlisted files (such as `env.example`) are **not** allowed in a `.qualityflow/` layer and
fail validation. Likewise, `primary_repo`, `design_docs_repo`, `repo_files`, `pr_url_patterns`, and
`config_sources` stay in the central `repositories.yaml` so a checked-in layer cannot redirect where
tests land or where credentials are sent.

## Deployment notes

- The live CNV deployment reads this repository's `.qualityflow/` layers; merging activates
  `test_strategy: "tier"` CNV-wide (replacing `auto`).
- Central `config/projects/cnv/repositories.yaml` must allowlist the non-central GitHub orgs used
  across `additional_repos` in `config_sources.layer_repo_orgs`:
  `k8snetworkplumbingwg`, `kubev2v`, `kubevirt` (already implicitly allowed if central
  `repositories.yaml` declares `kubevirt/kubevirt`), `kubevirt-ui`, `medik8s`, `nmstate`,
  `openshift`, `openshift-virtualization`, and `rhevm-qe-automation` (`RedHatQE` is already allowed
  via central `primary_repo` and `design_docs_repo`). Jira prefixes such as `VIRTSTRAT` remain
  managed centrally in `config/projects/cnv/jira.yaml`.
- A ticket overlay `paths:` entry only supplies a local checkout path for a single run; it does not
  configure `config_sources`.
