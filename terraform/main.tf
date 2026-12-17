terraform {
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.0"
    }
  }
}

provider "azurerm" {
  features {}
  subscription_id = var.subscription_id
}

resource "azurerm_resource_group" "qa" {
  name     = "campus-loan-qa-rg"
  location = var.container_apps_location
}

resource "azurerm_postgresql_flexible_server" "loan" {
  name                = "campus-loan-qa-psql"
  resource_group_name = azurerm_resource_group.qa.name
  location            = var.postgresql_location
  version             = "17"

  administrator_login    = var.postgresql_admin_login
  administrator_password = var.postgresql_admin_password

  sku_name     = "B_Standard_B1ms"
  storage_mb   = 32768
  storage_tier = "P4"

  public_network_access_enabled = true
}

resource "azurerm_container_app_environment" "qa" {
  name                = "campus-loan-qa-env"
  location            = azurerm_resource_group.qa.location
  resource_group_name = azurerm_resource_group.qa.name
}

resource "azurerm_container_app" "loan" {
  name                         = "campus-loan-qa"
  resource_group_name          = azurerm_resource_group.qa.name
  container_app_environment_id = azurerm_container_app_environment.qa.id
  revision_mode                = "Single"

  template {
    min_replicas = 0

    container {
      name   = "web"
      image  = "ghcr.io/pedrocrlx/campus-loan-service:${var.image_tag}"
      cpu    = 0.25
      memory = "0.5Gi"
    }
  }

  ingress {
    external_enabled = true
    target_port      = 8000

    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }
}

output "url" {
  value = "https://${azurerm_container_app.loan.ingress[0].fqdn}"
}
