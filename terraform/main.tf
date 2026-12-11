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
}

variable "image_tag" {
  type        = string
  description = "Tag of the published GHCR image to deploy."
}

resource "azurerm_resource_group" "qa" {
  name     = "campus-loan-qa-rg"
  location = "austriaeast"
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
