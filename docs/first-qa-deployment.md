# First QA deployment

The state bootstrap for QA is complete. For another deployment, choose
one bootstrap path below, inventory existing resources and identities, and resolve
ownership conflicts before applying. The operator needs permission to create
resource groups, storage and managed identities, and assign roles. Choose a
globally unique storage account name and confirm that `austriaeast` supports
Azure Container Apps in the subscription.

Authenticate and register the providers before either provisioning path:

```sh
az login
az account set --subscription '<subscription-id>'
az provider register --namespace Microsoft.App --wait
az provider register --namespace Microsoft.Storage --wait
az provider register --namespace Microsoft.ManagedIdentity --wait
```

### Existing bootstrap state in a fresh clone

Before the first local `terraform init`, sign in to the correct subscription and
check whether `bootstrap/loan-bootstrap.tfstate` already exists in the state
account. For example, with operator data access:

```sh
az storage blob exists --account-name '<state-account-name>' --container-name bootstrap --name loan-bootstrap.tfstate --auth-mode login
```

If it exists, copy `terraform/bootstrap/backend.tf.example` to
`terraform/bootstrap/backend.tf` and initialize directly against that account
from `terraform/bootstrap`:

```sh
terraform init -backend-config='storage_account_name=<state-account-name>'
terraform plan
```

Use the existing remote state for subsequent operations; never apply again with
new local state. Investigate access failures before deciding the state is absent.

### Terraform bootstrap

Copy `terraform/bootstrap/terraform.tfvars.example` to a local variables file and
fill in the subscription ID, tenant ID, globally unique storage account name and
GitHub `owner/repository`. The example account name is illustrative and may already
be taken.

The immutable OIDC subject includes numeric owner and repository IDs. The example
sets `github_owner_id` to `100964693` and `github_repository_id` to `1449613988`
for this repository; replace them when deploying another repository. See GitHub’s
[immutable subject claims documentation](https://docs.github.com/en/actions/reference/security/oidc#immutable-subject-claims).

```sh
gh api 'repos/Pedrocrlx/campus-loan-service' --jq '{github_owner_id: .owner.id, github_repository_id: .id}'
```

From `terraform/bootstrap`, initialize with local state, then run
`terraform fmt -check`, `terraform validate`, `terraform test` and
`terraform plan`; review the plan before `terraform apply`. Bootstrap owns both
`campus-loan-tfstate-rg` and `campus-loan-qa-rg`; the workload reads the latter
as a data source.

The operator needs Storage Blob Data Contributor on the state account to access
both private containers. Use the same operator identity for subsequent plans;
the operator role assignment is protected by `prevent_destroy`. The user-assigned
identity `campus-loan-qa-deployer` resides in the state
resource group. Its federated credential is `azurerm_federated_identity_credential.qa`.
Its principal ID receives Contributor on the QA resource group and Storage Blob Data Contributor only on the `tfstate` container. Allow
role assignments time to propagate. GitHub receives no management permissions on
the state resource group. State can contain sensitive information;
restrict access and do not publish it.

After applying, securely back up the local state outside Git. Copy
`backend.tf.example` to `backend.tf` in `terraform/bootstrap`, then migrate the
state using the selected account name:

```sh
terraform init -migrate-state -backend-config='storage_account_name=<state-account-name>'
terraform plan
```

Confirm the migration succeeded and the fresh plan reports no changes before
removing any local backup according to the operator's retention policy. The
bootstrap backend uses container `bootstrap` and key `loan-bootstrap.tfstate`;
the workload uses `tfstate/loan-qa.tfstate`. The copied backend file is ignored
by Git. Copy the four uppercase Terraform outputs to the matching GitHub
variables below.

### Manual alternative

The operator can provision the same resources manually instead of applying the
bootstrap root. Create `campus-loan-tfstate-rg` and `campus-loan-qa-rg` in the
chosen region, a StorageV2 account with TLS 1.2 minimum and public blob access
disabled, and private containers `tfstate` and `bootstrap`. Grant the operator
Storage Blob Data Contributor on the storage account before creating containers.
Create the user-assigned managed identity `campus-loan-qa-deployer` in the
state resource group and configure a federated credential with issuer `https://token.actions.githubusercontent.com`, audience
`api://AzureADTokenExchange`, and subject
`repo:Pedrocrlx@100964693/campus-loan-service@1449613988:environment:qa`. Assign the identity principal ID
Contributor on `campus-loan-qa-rg` and Storage Blob Data Contributor on the
`tfstate` container only. Do not grant GitHub management permissions on the state resource group.
Record the identity client ID, tenant ID,
subscription ID and storage account name for GitHub configuration.

Allow time for role assignments to propagate. Create the GitHub environment
`qa`, restrict its deployment branches to `main`, and configure these environment
variables:

| Variable | Value |
| --- | --- |
| `AZURE_CLIENT_ID` | Managed identity client ID. |
| `AZURE_TENANT_ID` | Entra tenant ID. |
| `AZURE_SUBSCRIPTION_ID` | Azure subscription ID. |
| `TF_STATE_ACCOUNT` | State storage account name. |

The GHCR image must be anonymously pullable by Azure Container Apps. Verify
anonymous access to the exact published digest before deployment; arrange access
through the package owner if it fails. Do not change package visibility as part
of this procedure.

```sh
skopeo inspect --no-creds 'docker://ghcr.io/<owner>/<image>@sha256:<digest>'
```

For local Terraform commands, set `ARM_SUBSCRIPTION_ID` to the subscription ID,
`TF_STATE_ACCOUNT` to the state account name and `TF_VAR_image` to the immutable
image reference. `make init`, `make plan` and `make apply` use `ENVIRONMENT=qa`
by default; set `ENVIRONMENT` to select another target. The checked-in
`terraform/<target>.tfvars.example` files contain nonsecret configuration. The
local backend data uses `.terraform/<environment>` and the saved plan is
`<environment>.tfplan`.

`.github/workflows/cd.yaml` passes `target: qa` to the deployment workflow,
which runs on `ubuntu-latest` and selects the corresponding GitHub environment,
`loan-<target>.tfstate`, tfvars file and resource names. The supported targets
are `qa`, `staging` and `prod`; only QA is active. Each GitHub environment uses
only the four variables above. Before enabling another target, precreate
`campus-loan-<target>-rg`, provision a distinct deployer with OIDC federation,
scoped RBAC and backend access, and configure GitHub environment gates.

For the temporary QA test, allow the exact branch `feat/qa-infrastructure`
alongside `main` in the GitHub `qa` environment. A push to that branch runs a
real QA deployment against the same state. Remove the exception after the test;
`main` remains the normal deployment policy.

The workload provisions PostgreSQL 17 with Entra-only authentication and TLS,
separate federated user-assigned identities for bootstrap and migration, and a
runtime identity. Its `AllowAzureServices` firewall rule permits connections
from Azure resources across tenants; authentication and authorization still
apply. The workflow applies database prerequisites, runs migrations and then
applies the full workload.

Before the first migration in each environment, provision the resources listed
in `Provision database prerequisites` and register the SQL principals separately.
Repeat registration if the database or identities are recreated. On a Linux
runner with access to PostgreSQL and permission to read Terraform state, use
the initialized workload backend for the target environment. From the repository
root, with `TARGET` and `ARM_TENANT_ID` set, run:

```bash
set -euo pipefail
identities=$(terraform -chdir=terraform output -json database_identities)
export APP="campus-loan-${TARGET}" TENANT="$ARM_TENANT_ID"
PGHOST=$(terraform -chdir=terraform output -raw postgresql_host)
RUNTIME_ID=$(terraform -chdir=terraform output -raw runtime_object_id)
BOOTSTRAP_USER=$(jq -er '.bootstrap.name' <<< "$identities")
PGUSER=$(jq -er '.migration.name' <<< "$identities")
MIGRATION_ID=$(jq -er '.migration.object_id' <<< "$identities")
export PGHOST RUNTIME_ID BOOTSTRAP_USER PGUSER MIGRATION_ID
# Authenticate Azure CLI as the bootstrap identity before the next command.
scripts/deploy_database.sh bootstrap
```

After bootstrap, a push to `main` triggers CI and deployment. Inspect the plan
and apply results. Azure’s readiness probe checks `/health`. To verify the image
manually, compare the digest on the latest ready revision with the published digest:

```sh
az containerapp show --resource-group campus-loan-qa-rg --name campus-loan-qa \
  --query 'properties.latestReadyRevisionName' --output tsv
az containerapp revision show --resource-group campus-loan-qa-rg --name campus-loan-qa \
  --revision '<latest-ready-revision-name>' --query 'properties.template.containers[].image' --output tsv
```

Initially there is no other application in the environment. As an optional
application-only check, open the portal console in a running replica and run:

```sh
python -c 'import urllib.request; print(urllib.request.urlopen("http://localhost:8000/health").status)'
```

This checks the app locally but does not check ingress. Once another app exists
in the same Container Apps environment, run the following there to check the
internal HTTPS endpoint:

```sh
curl --fail --show-error 'https://<internal-app-fqdn>/health'
```

Record the revision, digest and available smoke-test results. Investigate any
mismatch or failure before calling the deployment verified.
