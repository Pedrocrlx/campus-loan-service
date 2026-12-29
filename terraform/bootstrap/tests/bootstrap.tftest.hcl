mock_provider "azurerm" {
  override_during = plan

  mock_data "azurerm_client_config" {
    defaults = {
      object_id = "33333333-3333-3333-3333-333333333333"
    }
  }

  mock_resource "azurerm_storage_account" {
    defaults = {
      id = "/subscriptions/11111111-1111-1111-1111-111111111111/resourceGroups/campus-loan-tfstate-rg/providers/Microsoft.Storage/storageAccounts/loanstate123"
    }
  }

  mock_resource "azurerm_user_assigned_identity" {
    defaults = {
      client_id    = "44444444-4444-4444-4444-444444444444"
      principal_id = "66666666-6666-6666-6666-666666666666"
      id           = "/subscriptions/11111111-1111-1111-1111-111111111111/resourceGroups/campus-loan-tfstate-rg/providers/Microsoft.ManagedIdentity/userAssignedIdentities/campus-loan-qa-deployer"
    }
  }
}

override_resource {
  target          = azurerm_resource_group.qa
  override_during = plan
  values = {
    id = "/subscriptions/11111111-1111-1111-1111-111111111111/resourceGroups/campus-loan-qa-rg"
  }
}

override_resource {
  target          = azurerm_storage_container.state["tfstate"]
  override_during = plan
  values = {
    id = "/subscriptions/11111111-1111-1111-1111-111111111111/resourceGroups/campus-loan-tfstate-rg/providers/Microsoft.Storage/storageAccounts/loanstate123/blobServices/default/containers/tfstate"
  }
}

variables {
  subscription_id      = "11111111-1111-1111-1111-111111111111"
  tenant_id            = "22222222-2222-2222-2222-222222222222"
  location             = "austriaeast"
  storage_account_name = "loanstate123"
  github_repository    = "Pedrocrlx/campus-loan-service"
}

run "private_state_storage" {
  command = plan

  assert {
    condition = (
      azurerm_resource_group.state.name == "campus-loan-tfstate-rg" &&
      azurerm_resource_group.qa.name == "campus-loan-qa-rg" &&
      azurerm_resource_group.qa.location == var.location &&
      azurerm_storage_account.state.resource_group_name == azurerm_resource_group.state.name &&
      azurerm_storage_account.state.location == var.location &&
      azurerm_storage_account.state.name == var.storage_account_name
    )
    error_message = "State storage must use the dedicated state group in the selected QA region."
  }

  assert {
    condition = (
      !azurerm_storage_account.state.allow_nested_items_to_be_public &&
      !azurerm_storage_account.state.shared_access_key_enabled &&
      azurerm_storage_account.state.https_traffic_only_enabled &&
      azurerm_storage_account.state.min_tls_version == "TLS1_2"
    )
    error_message = "State storage must disable public blob access and shared keys and require HTTPS with TLS 1.2."
  }

  assert {
    condition = (
      toset([for container in azurerm_storage_container.state : container.name]) == toset(["tfstate", "bootstrap"]) &&
      alltrue([for container in azurerm_storage_container.state :
        container.container_access_type == "private" && container.storage_account_id == azurerm_storage_account.state.id
      ])
    )
    error_message = "The state account must contain private tfstate and bootstrap containers."
  }
}

run "qa_oidc" {
  command = plan

  assert {
    condition = (
      azurerm_user_assigned_identity.qa.resource_group_name == azurerm_resource_group.state.name &&
      azurerm_federated_identity_credential.qa.user_assigned_identity_id == azurerm_user_assigned_identity.qa.id &&
      azurerm_federated_identity_credential.qa.issuer == "https://token.actions.githubusercontent.com" &&
      one(azurerm_federated_identity_credential.qa.audience) == "api://AzureADTokenExchange" &&
      azurerm_federated_identity_credential.qa.subject == "repo:Pedrocrlx@100964693/campus-loan-service@1449613988:environment:qa"
    )
    error_message = "The managed identity in the state group must trust GitHub Actions for the configured repository's qa environment."
  }
}

run "custom_github_subject" {
  command = plan

  variables {
    github_repository    = "example/loan-service"
    github_owner_id      = "1234"
    github_repository_id = "5678"
  }

  assert {
    condition     = azurerm_federated_identity_credential.qa.subject == "repo:example@1234/loan-service@5678:environment:qa"
    error_message = "The QA subject must include the configured GitHub owner and repository IDs."
  }
}

run "scoped_permissions" {
  command = plan

  assert {
    condition = (
      azurerm_role_assignment.qa_state.principal_id == azurerm_user_assigned_identity.qa.principal_id &&
      azurerm_role_assignment.qa_state.role_definition_name == "Storage Blob Data Contributor" &&
      azurerm_role_assignment.qa_state.scope == azurerm_storage_container.state["tfstate"].id
    )
    error_message = "The deployer must have Storage Blob Data Contributor on the tfstate container only."
  }

  assert {
    condition = (
      azurerm_role_assignment.qa.principal_id == azurerm_user_assigned_identity.qa.principal_id &&
      azurerm_role_assignment.qa.role_definition_name == "Contributor" &&
      azurerm_role_assignment.qa.scope == azurerm_resource_group.qa.id
    )
    error_message = "The deployer must have Contributor on the QA resource group only."
  }

  assert {
    condition = (
      azurerm_role_assignment.operator.principal_id == data.azurerm_client_config.operator.object_id &&
      azurerm_role_assignment.operator.role_definition_name == "Storage Blob Data Contributor" &&
      azurerm_role_assignment.operator.scope == azurerm_storage_account.state.id
    )
    error_message = "The operator must have Storage Blob Data Contributor on the state account."
  }
}

run "github_variables" {
  command = plan

  assert {
    condition = (
      output.AZURE_CLIENT_ID == azurerm_user_assigned_identity.qa.client_id &&
      output.AZURE_TENANT_ID == var.tenant_id &&
      output.AZURE_SUBSCRIPTION_ID == var.subscription_id &&
      output.TF_STATE_ACCOUNT == var.storage_account_name
    )
    error_message = "Bootstrap outputs must supply the four GitHub QA environment variables."
  }
}

run "invalid_storage_account" {
  command = plan

  variables {
    storage_account_name = "Loan-State"
  }

  expect_failures = [var.storage_account_name]
}

run "invalid_repository" {
  command = plan

  variables {
    github_repository = "loan-service"
  }

  expect_failures = [var.github_repository]
}

run "invalid_github_owner_id" {
  command = plan

  variables {
    github_owner_id = "example"
  }

  expect_failures = [var.github_owner_id]
}

run "invalid_github_repository_id" {
  command = plan

  variables {
    github_repository_id = "0"
  }

  expect_failures = [var.github_repository_id]
}
