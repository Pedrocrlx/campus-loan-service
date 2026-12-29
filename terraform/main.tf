terraform {
  backend "azurerm" {
    use_azuread_auth = true
    container_name   = "tfstate"
    key              = "loan-qa.tfstate"
  }

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.0"
    }
  }
}

provider "azurerm" {
  features {}
  resource_provider_registrations = "none"
}

data "azurerm_resource_group" "qa" {
  name = "campus-loan-qa-rg"

  lifecycle {
    postcondition {
      condition     = self.location == var.container_apps_location
      error_message = "QA must use the existing resource group and its region."
    }
  }
}

resource "azurerm_container_app_environment" "qa" {
  name                = "campus-loan-qa-env"
  location            = var.container_apps_location
  resource_group_name = data.azurerm_resource_group.qa.name
}

resource "azurerm_container_app" "loan" {
  name                         = "campus-loan-qa"
  resource_group_name          = data.azurerm_resource_group.qa.name
  container_app_environment_id = azurerm_container_app_environment.qa.id
  revision_mode                = "Single"

  template {
    min_replicas = 0

    container {
      name   = "web"
      image  = var.image
      cpu    = 0.25
      memory = "0.5Gi"

      readiness_probe {
        transport = "HTTP"
        port      = 8000
        path      = "/health"
      }
    }
  }

  ingress {
    external_enabled = false
    target_port      = 8000

    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }
}

output "app_id" {
  value = azurerm_container_app.loan.id
}
