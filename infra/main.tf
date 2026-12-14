data "azurerm_client_config" "current" {}

# ---------- Azure: resource group + Fabric capacity ----------
resource "azurerm_resource_group" "rg" {
  name     = var.resource_group_name
  location = var.location
}

resource "azurerm_fabric_capacity" "capacity" {
  name                = var.capacity_name
  resource_group_name = azurerm_resource_group.rg.name
  location            = azurerm_resource_group.rg.location

  # The service principal (object id) can assign workspaces to this capacity.
  # The developer (UPN) can too, which branching out a Feature workspace needs.
  administration_members = [
    data.azurerm_client_config.current.object_id,
    var.developer_upn,
  ]

  sku {
    name = var.capacity_sku
    tier = "Fabric"
  }
}

# Give Fabric a moment to see the new capacity before looking it up.
resource "time_sleep" "wait_for_capacity" {
  depends_on      = [azurerm_fabric_capacity.capacity]
  create_duration = "60s"
}

data "fabric_capacity" "capacity" {
  display_name = azurerm_fabric_capacity.capacity.name
  depends_on   = [time_sleep.wait_for_capacity]
}

# ---------- Fabric: Dev workspace and Release workspaces ----------
# The service principal creates the workspaces, so it is automatically Admin on each.
locals {
  workspaces = {
    dev  = var.dev_workspace_name
    test = "test-${var.dev_workspace_name}"
    prod = "prod-${var.dev_workspace_name}"
  }
}

resource "fabric_workspace" "ws" {
  for_each     = local.workspaces
  display_name = each.value
  description  = "Created by Terraform (${each.key})"
  capacity_id  = data.fabric_capacity.capacity.id
}

# The developer gets Contributor on every workspace: on the Dev workspace it is the minimum role that
# can branch out a Feature workspace; on the Release workspaces it lets them see, run and check what a
# release deployed. Deployments still run only as the service principal.
resource "fabric_workspace_role_assignment" "developer" {
  for_each     = local.workspaces
  workspace_id = fabric_workspace.ws[each.key].id
  principal = {
    id   = var.developer_object_id
    type = "User"
  }
  role = "Contributor"
}

# Keep the existing Dev workspace assignment instead of deleting and re-creating it.
moved {
  from = fabric_workspace_role_assignment.dev_developer
  to   = fabric_workspace_role_assignment.developer["dev"]
}

# ---------- Git: connect the Dev workspace to GitHub ----------
# GitHub only accepts a personal access token (see docs/adr/0001). The token is a write-only
# argument fed by an ephemeral variable, so it is not stored in the plan or the state.
resource "fabric_connection" "github" {
  display_name      = "github-${lower(var.dev_workspace_name)}-conn"
  connectivity_type = "ShareableCloud"
  privacy_level     = "Organizational"
  connection_details = {
    type            = "GitHubSourceControl"
    creation_method = "GitHubSourceControl.Contents"
    parameters = [
      {
        name  = "url"
        value = "https://github.com/${var.github_owner}/${var.github_repository}"
      }
    ]
  }
  credential_details = {
    credential_type      = "Key"
    skip_test_connection = false
    key_credentials = {
      key_wo         = var.github_pat
      key_wo_version = var.github_pat_version
    }
  }
}

# Connecting as the service principal also makes this connection its Git credential for the
# workspace, which the Dev workspace update workflow relies on.
resource "fabric_workspace_git" "dev" {
  workspace_id            = fabric_workspace.ws["dev"].id
  initialization_strategy = "PreferRemote"
  git_provider_details = {
    git_provider_type = "GitHub"
    owner_name        = var.github_owner
    repository_name   = var.github_repository
    branch_name       = var.git_branch
    directory_name    = var.git_directory
  }
  git_credentials = {
    source        = "ConfiguredConnection"
    connection_id = fabric_connection.github.id
  }
}
