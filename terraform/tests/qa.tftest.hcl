mock_provider "azurerm" {
  mock_data "azurerm_resource_group" {
    defaults = {
      location = "westeurope"
    }
  }
}

variables {
  container_apps_location = "westeurope"
  image                   = "ghcr.io/pedrocrlx/campus-loan-service@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
}

run "qa_deployment" {
  command = plan

  assert {
    condition = (
      data.azurerm_resource_group.qa.name == "campus-loan-qa-rg" &&
      azurerm_container_app_environment.qa.resource_group_name == data.azurerm_resource_group.qa.name &&
      data.azurerm_resource_group.qa.location == var.container_apps_location &&
      azurerm_container_app_environment.qa.location == var.container_apps_location &&
      azurerm_container_app.loan.resource_group_name == data.azurerm_resource_group.qa.name
    )
    error_message = "QA must use the existing resource group and its region."
  }

  assert {
    condition = (
      !azurerm_container_app.loan.ingress[0].external_enabled &&
      azurerm_container_app.loan.ingress[0].target_port == 8000
    )
    error_message = "The QA app must use internal ingress on port 8000."
  }

  assert {
    condition = (
      azurerm_container_app.loan.template[0].container[0].readiness_probe[0].transport == "HTTP" &&
      azurerm_container_app.loan.template[0].container[0].readiness_probe[0].path == "/health" &&
      azurerm_container_app.loan.template[0].container[0].readiness_probe[0].port == 8000
    )
    error_message = "The web container must have an HTTP readiness probe on /health at port 8000."
  }

  assert {
    condition     = azurerm_container_app.loan.template[0].container[0].image == var.image
    error_message = "The web container must use the published GHCR digest."
  }

  assert {
    condition = alltrue([
      for env in azurerm_container_app.loan.template[0].container[0].env :
      !startswith(env.name, "PG") && env.name != "DATABASE_URL"
    ])
    error_message = "The web container must have no PostgreSQL environment variables."
  }
}

run "mismatched_qa_region" {
  command = plan

  variables {
    container_apps_location = "austriaeast"
  }

  expect_failures = [data.azurerm_resource_group.qa]
}
