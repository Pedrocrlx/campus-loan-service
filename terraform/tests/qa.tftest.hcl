mock_provider "azurerm" {
  override_during = plan

  mock_data "azurerm_resource_group" {
    defaults = {
      location = "westeurope"
    }
  }

  mock_data "azurerm_client_config" {
    defaults = {
      tenant_id = "11111111-1111-1111-1111-111111111111"
    }
  }

  mock_resource "azurerm_postgresql_flexible_server" {
    defaults = {
      id   = "/subscriptions/22222222-2222-2222-2222-222222222222/resourceGroups/campus-loan-qa-rg/providers/Microsoft.DBforPostgreSQL/flexibleServers/campus-loan-qa-psql"
      fqdn = "campus-loan-qa-psql.postgres.database.azure.com"
    }
  }

  override_resource {
    target = azurerm_user_assigned_identity.loan
    values = {
      id           = "/subscriptions/22222222-2222-2222-2222-222222222222/resourceGroups/campus-loan-qa-rg/providers/Microsoft.ManagedIdentity/userAssignedIdentities/campus-loan-qa-identity"
      client_id    = "33333333-3333-3333-3333-333333333333"
      principal_id = "44444444-4444-4444-4444-444444444444"
    }
  }

  override_resource {
    target = azurerm_user_assigned_identity.database["bootstrap"]
    values = {
      id           = "/subscriptions/22222222-2222-2222-2222-222222222222/resourceGroups/campus-loan-qa-rg/providers/Microsoft.ManagedIdentity/userAssignedIdentities/campus-loan-qa-bootstrap"
      client_id    = "55555555-5555-5555-5555-555555555555"
      principal_id = "66666666-6666-6666-6666-666666666666"
    }
  }

  override_resource {
    target = azurerm_user_assigned_identity.database["migration"]
    values = {
      id           = "/subscriptions/22222222-2222-2222-2222-222222222222/resourceGroups/campus-loan-qa-rg/providers/Microsoft.ManagedIdentity/userAssignedIdentities/campus-loan-qa-migration"
      client_id    = "77777777-7777-7777-7777-777777777777"
      principal_id = "88888888-8888-8888-8888-888888888888"
    }
  }
}

variables {
  container_apps_location   = "westeurope"
  image                     = "ghcr.io/pedrocrlx/campus-loan-service@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
  postgresql_location       = "austriaeast"
  environment               = "qa"
  github_repository_subject = "repo:Pedrocrlx@100964693/campus-loan-service@1449613988"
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
    condition = (
      azurerm_container_app.loan.template[0].container[0].startup_probe[0].transport == "HTTP" &&
      azurerm_container_app.loan.template[0].container[0].startup_probe[0].path == "/device-model/availability" &&
      azurerm_container_app.loan.template[0].container[0].startup_probe[0].port == 8000
    )
    error_message = "The web container must check database availability on startup using HTTP on port 8000."
  }

  assert {
    condition     = azurerm_container_app.loan.template[0].container[0].image == var.image
    error_message = "The web container must use the published GHCR digest."
  }

  assert {
    condition = (
      azurerm_postgresql_flexible_server.loan.resource_group_name == data.azurerm_resource_group.qa.name &&
      azurerm_postgresql_flexible_server.loan.location == var.postgresql_location &&
      azurerm_postgresql_flexible_server.loan.version == "17" &&
      azurerm_postgresql_flexible_server.loan.authentication[0].active_directory_auth_enabled &&
      !azurerm_postgresql_flexible_server.loan.authentication[0].password_auth_enabled &&
      azurerm_postgresql_flexible_server.loan.authentication[0].tenant_id == data.azurerm_client_config.current.tenant_id &&
      azurerm_postgresql_flexible_server_database.loan.name == "loan-data" &&
      azurerm_postgresql_flexible_server_database.loan.server_id == azurerm_postgresql_flexible_server.loan.id
    )
    error_message = "QA must use PostgreSQL 17 with Entra-only authentication."
  }

  assert {
    condition = (
      azurerm_postgresql_flexible_server_active_directory_administrator.loan.server_name == azurerm_postgresql_flexible_server.loan.name &&
      azurerm_postgresql_flexible_server_active_directory_administrator.loan.tenant_id == data.azurerm_client_config.current.tenant_id &&
      azurerm_postgresql_flexible_server_active_directory_administrator.loan.object_id == azurerm_user_assigned_identity.database["bootstrap"].principal_id &&
      azurerm_postgresql_flexible_server_active_directory_administrator.loan.principal_name == azurerm_user_assigned_identity.database["bootstrap"].name &&
      azurerm_postgresql_flexible_server_active_directory_administrator.loan.principal_type == "ServicePrincipal"
    )
    error_message = "The bootstrap service principal must administer the QA PostgreSQL server."
  }

  assert {
    condition = (
      azurerm_postgresql_flexible_server_firewall_rule.allowed.server_id == azurerm_postgresql_flexible_server.loan.id &&
      azurerm_postgresql_flexible_server_firewall_rule.allowed.name == "AllowAzureServices" &&
      azurerm_postgresql_flexible_server_firewall_rule.allowed.start_ip_address == "0.0.0.0" &&
      azurerm_postgresql_flexible_server_firewall_rule.allowed.end_ip_address == "0.0.0.0"
    )
    error_message = "PostgreSQL must allow Azure services using a single zero-address rule."
  }

  assert {
    condition = alltrue([
      for role in ["bootstrap", "migration"] :
      azurerm_user_assigned_identity.database[role].name == "campus-loan-qa-${role}" &&
      azurerm_federated_identity_credential.database[role].user_assigned_identity_id == azurerm_user_assigned_identity.database[role].id &&
      azurerm_federated_identity_credential.database[role].issuer == "https://token.actions.githubusercontent.com" &&
      one(azurerm_federated_identity_credential.database[role].audience) == "api://AzureADTokenExchange" &&
      azurerm_federated_identity_credential.database[role].subject == "${var.github_repository_subject}:environment:qa" &&
      output.database_identities[role].name == azurerm_user_assigned_identity.database[role].name &&
      output.database_identities[role].client_id == azurerm_user_assigned_identity.database[role].client_id &&
      output.database_identities[role].object_id == azurerm_user_assigned_identity.database[role].principal_id
    ])
    error_message = "Bootstrap and migration identities must trust the matching GitHub environment and expose their principal details."
  }

  assert {
    condition = (
      azurerm_container_app.loan.identity[0].type == "UserAssigned" &&
      one(azurerm_container_app.loan.identity[0].identity_ids) == azurerm_user_assigned_identity.loan.id &&
      output.runtime_object_id == azurerm_user_assigned_identity.loan.principal_id &&
      output.postgresql_host == azurerm_postgresql_flexible_server.loan.fqdn
    )
    error_message = "QA must attach the runtime identity and expose its object ID and the PostgreSQL host for bootstrap."
  }

  assert {
    condition = {
      for env in azurerm_container_app.loan.template[0].container[0].env :
      env.name => env.value if startswith(env.name, "PG") || contains(["DATABASE_URL", "AZURE_CLIENT_ID"], env.name)
      } == {
      AZURE_CLIENT_ID = azurerm_user_assigned_identity.loan.client_id
      PGUSER          = azurerm_user_assigned_identity.loan.name
      PGHOST          = azurerm_postgresql_flexible_server.loan.fqdn
      PGDATABASE      = "loan-data"
      PGPORT          = "5432"
      PGSSLMODE       = "verify-full"
      PGSSLROOTCERT   = "/etc/ssl/certs/ca-certificates.crt"
    }
    error_message = "The runtime identity must connect to loan-data with full TLS verification."
  }
}

run "mismatched_qa_region" {
  command = plan

  variables {
    container_apps_location = "austriaeast"
  }

  expect_failures = [data.azurerm_resource_group.qa]
}

run "prod_isolation" {
  command = plan

  variables {
    environment = "prod"
  }

  assert {
    condition = (
      data.azurerm_resource_group.qa.name == "campus-loan-prod-rg" &&
      azurerm_container_app_environment.qa.name == "campus-loan-prod-env" &&
      azurerm_container_app.loan.name == "campus-loan-prod" &&
      azurerm_user_assigned_identity.loan.name == "campus-loan-prod-identity" &&
      azurerm_postgresql_flexible_server.loan.name == "campus-loan-prod-psql" &&
      alltrue([
        for role in ["bootstrap", "migration"] :
        azurerm_user_assigned_identity.database[role].name == "campus-loan-prod-${role}" &&
        azurerm_federated_identity_credential.database[role].subject == "${var.github_repository_subject}:environment:prod"
      ])
    )
    error_message = "Production must use its own resources and GitHub environment."
  }
}

run "invalid_environment" {
  command = plan

  variables {
    environment = "dev"
  }

  expect_failures = [var.environment]
}
