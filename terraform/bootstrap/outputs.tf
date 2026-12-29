output "AZURE_CLIENT_ID" {
  value = azurerm_user_assigned_identity.qa.client_id
}

output "AZURE_TENANT_ID" {
  value = var.tenant_id
}

output "AZURE_SUBSCRIPTION_ID" {
  value = var.subscription_id
}

output "TF_STATE_ACCOUNT" {
  value = azurerm_storage_account.state.name
}
