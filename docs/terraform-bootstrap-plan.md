# Terraform bootstrap plan

On 29 December 2026, bootstrap was verified in `austriaeast` with 10 managed
resources. Local state was backed up before successful migration to
`bootstrap/loan-bootstrap.tfstate`; a fresh plan showed no changes, and all eight
Terraform mock tests passed. State bootstrap is complete; do not repeat
`terraform/bootstrap` for QA. The [manual bootstrap](first-qa-deployment.md)
is an alternative for other deployments; use one provisioning path per deployment.

## 1. Bootstrap Azure locally
- [x] Sign in with `az login` as an operator authorized to provision resources,
  create managed identities and assign roles. Confirm the tenant, subscription,
  repository, region and registration of `Microsoft.App`, `Microsoft.Storage`
  and `Microsoft.ManagedIdentity`.
- [x] Inventory existing Azure resources, Entra identities and state keys.
  Import matching unmanaged resources or reuse those managed elsewhere. Resolve
  ownership conflicts before applying a plan.
- [x] Start with local state. Create an isolated state resource group, a storage
  account with public blob access disabled and two private containers, `tfstate`
  for QA and `bootstrap` for the operator.
  Protect the backend resources against destruction and keep state files out of Git.
- [x] Create the user-assigned managed identity `campus-loan-qa-deployer` in the
  state resource group and `azurerm_federated_identity_credential.qa`
  with issuer `https://token.actions.githubusercontent.com`, audience
  `api://AzureADTokenExchange` and subject `repo:Pedrocrlx@100964693/campus-loan-service@1449613988:environment:qa`. The
  owner and repository IDs default to `100964693` and `1449613988`; update them
  for another repository. See [GitHub immutable subject claims](https://docs.github.com/en/actions/reference/security/oidc#immutable-subject-claims).
- [x] Grant the deployer Storage Blob Data Contributor on the QA container.
  Grant Contributor on `campus-loan-qa-rg` only. Bootstrap owns both resource
  groups; the workload reads the QA group as a data source. Grant the operator
  Storage Blob Data Contributor on the state account, and reserve bootstrap state
  for operators.
- [x] Run formatting, validation and a plan. Review the proposed changes before
  applying locally. Back up the state securely, configure the Azure backend for
  `bootstrap/loan-bootstrap.tfstate` and run `terraform init -migrate-state`.
  Confirm a fresh plan reports no changes.

## 2. Configure GitHub manually

- [x] Create the GitHub environment `qa` and restrict deployments to `main`.
- [x] Copy the four bootstrap outputs into the corresponding environment variables.
  Use the managed identity client ID for `AZURE_CLIENT_ID`, tenant ID for `AZURE_TENANT_ID`,
  subscription ID for `AZURE_SUBSCRIPTION_ID` and storage account name for `TF_STATE_ACCOUNT`.

## 3. Verify the existing QA deployment

- [x] Confirm anonymous access to the GHCR image. On the next push to `main`,
  verify CI passes, CD publishes the digest and GitHub authenticates to Azure via OIDC.
- [x] Confirm the workload root uses `tfstate/loan-qa.tfstate` and deploys the
  internal Container App without PostgreSQL. Record the ready revision, matching
  digest and HTTP 200 from `/health` using the [QA verification steps](first-qa-deployment.md).
  Check internal ingress from another app in the same environment when available.

## 4. Add PostgreSQL after QA verification

- [ ] Provision a fresh PostgreSQL 17 server and database with Entra-only
  authentication and TLS. `AllowAzureServices` permits connections from Azure
  resources across tenants; database authentication and authorization remain
  necessary. The workload creates separate bootstrap and migration user-assigned
  identities with OIDC federation, plus a separate runtime identity.
- [ ] Configure only the four existing GitHub environment variables listed in
  [the deployment guide](first-qa-deployment.md). Use the GitHub-hosted
  `ubuntu-latest` runner and checked-in nonsecret per-environment tfvars.
- [ ] The caller `.github/workflows/cd.yaml` passes `target: qa` to
  `deploy-environment.yml`. The target selects the GitHub environment,
  `loan-<target>.tfstate`, `terraform/<target>.tfvars.example` and resource
  names. Supported targets are `qa`, `staging` and `prod`; only QA is active.
  The `deploy-environment.yml` pipeline plans and applies only `terraform/`,
  with application resources in `terraform/main.tf`. It first performs a scoped
  Terraform apply for the database and its prerequisites, then
  `scripts/deploy_database.sh migrate`, followed by the full Terraform apply.
  Register SQL principals separately with `scripts/deploy_database.sh bootstrap`
  before the first migration. This is separate from Terraform state bootstrap.
  `make plan` and `make apply`
  remain available for local workload use. Keep runtime and migration permissions
  separate.
- [ ] For the temporary QA test, allow the exact branch
  `feat/qa-infrastructure` alongside `main` in the GitHub `qa` environment.
  A push to that branch runs a real QA deployment against the same state.
  Remove the branch exception after the test; `main` remains the normal policy.
- [ ] Before enabling another environment, precreate its
  `campus-loan-<target>-rg`, provision a distinct federated deployer with scoped
  RBAC and backend access, and configure its GitHub environment gates.
- [ ] Verify the startup probe uses `GET /device-model/availability` and that
  the deployed service can access the database through that endpoint. Record
  the deployment evidence.

## 5. Optional GitHub automation

- [x] Adopt the existing `qa` environment, branch restrictions and variables
  through the GitHub provider after reviewing the required permissions and plan.
