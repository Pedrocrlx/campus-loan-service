terraform {
  required_version = ">= 1.9"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.0"
    }
  }
}

provider "azurerm" {
  features {}
  subscription_id                 = var.subscription_id
  tenant_id                       = var.tenant_id
  resource_provider_registrations = "none"
  storage_use_azuread             = true
}

data "azurerm_client_config" "operator" {}

resource "azurerm_resource_group" "state" {
  name     = "campus-loan-tfstate-rg"
  location = var.location

  lifecycle {
    prevent_destroy = true
  }
}

resource "azurerm_resource_group" "qa" {
  name     = "campus-loan-qa-rg"
  location = var.location

  lifecycle {
    prevent_destroy = true
  }
}

resource "azurerm_storage_account" "state" {
  name                            = var.storage_account_name
  resource_group_name             = azurerm_resource_group.state.name
  location                        = azurerm_resource_group.state.location
  account_tier                    = "Standard"
  account_replication_type        = "LRS"
  min_tls_version                 = "TLS1_2"
  https_traffic_only_enabled      = true
  allow_nested_items_to_be_public = false
  shared_access_key_enabled       = false

  lifecycle {
    prevent_destroy = true
  }
}

resource "azurerm_storage_container" "state" {
  for_each              = toset(["tfstate", "bootstrap"])
  name                  = each.key
  storage_account_id    = azurerm_storage_account.state.id
  container_access_type = "private"

  lifecycle {
    prevent_destroy = true
  }
}

resource "azurerm_role_assignment" "operator" {
  scope                = azurerm_storage_account.state.id
  role_definition_name = "Storage Blob Data Contributor"
  principal_id         = data.azurerm_client_config.operator.object_id

  lifecycle {
    prevent_destroy = true
  }
}

resource "azurerm_user_assigned_identity" "qa" {
  name                = "campus-loan-qa-deployer"
  resource_group_name = azurerm_resource_group.state.name
  location            = azurerm_resource_group.state.location
}

locals {
  github_slug = split("/", var.github_repository)
}

resource "azurerm_federated_identity_credential" "qa" {
  user_assigned_identity_id = azurerm_user_assigned_identity.qa.id
  name                      = "github-qa"
  issuer                    = "https://token.actions.githubusercontent.com"
  audience                  = ["api://AzureADTokenExchange"]
  subject                   = "repo:${local.github_slug[0]}@${var.github_owner_id}/${local.github_slug[1]}@${var.github_repository_id}:environment:qa"
}

resource "azurerm_role_assignment" "qa_state" {
  scope                = azurerm_storage_container.state["tfstate"].id
  role_definition_name = "Storage Blob Data Contributor"
  principal_id         = azurerm_user_assigned_identity.qa.principal_id
  principal_type       = "ServicePrincipal"
}

resource "azurerm_role_assignment" "qa" {
  scope                = azurerm_resource_group.qa.id
  role_definition_name = "Contributor"
  principal_id         = azurerm_user_assigned_identity.qa.principal_id
  principal_type       = "ServicePrincipal"
}
