# ---------- Passed by the workflow (do not put these in terraform.tfvars) ----------
variable "tenant_id" {
  description = "Entra tenant id of the service principal."
  type        = string
}

variable "client_id" {
  description = "Service principal (app) client id. Signs in with OIDC, no secret."
  type        = string
}

variable "subscription_id" {
  description = "Azure subscription where the Fabric capacity is created."
  type        = string
}

variable "github_pat" {
  description = "Fine-grained GitHub PAT (Contents read/write on the repository) stored in the Fabric GitHub connection."
  type        = string
  sensitive   = true
  # Ephemeral: never written to the plan file or the state.
  ephemeral = true
}

variable "github_pat_version" {
  description = "Increase by one after rotating github_pat, so Terraform writes the new token to the connection."
  type        = number
  default     = 1
}

# Personal data: passed from GitHub secrets and marked sensitive, so it stays out of the (public)
# repository, the run logs, and the plan summary.
variable "developer_object_id" {
  description = "Entra object id of the developer added as Contributor on the Dev and Release workspaces."
  type        = string
  sensitive   = true
}

variable "developer_upn" {
  description = "User principal name of the same developer, added as capacity admin so they can branch out Feature workspaces."
  type        = string
  sensitive   = true
}

# ---------- Set in terraform.tfvars ----------
variable "location" {
  description = "Azure region for the resource group and capacity. Must have Fabric capacity quota."
  type        = string
}

variable "resource_group_name" {
  description = "Resource group for the Fabric capacity (created by Terraform)."
  type        = string
}

variable "capacity_name" {
  description = "Fabric capacity name (lowercase letters and digits only, 3-63 chars)."
  type        = string
}

variable "capacity_sku" {
  description = "Fabric capacity SKU, for example F2."
  type        = string
  default     = "F2"
}

variable "dev_workspace_name" {
  description = "Dev workspace name (Git connected). The Release workspaces test-<name> and prod-<name> are created too."
  type        = string
}

variable "github_owner" {
  description = "GitHub user or organization that owns the repository."
  type        = string
}

variable "github_repository" {
  description = "GitHub repository name."
  type        = string
}

variable "git_branch" {
  description = "Branch the Dev workspace is connected to."
  type        = string
  default     = "dev"
}

variable "git_directory" {
  description = "Repository folder the Dev workspace is connected to, for example /sales-analytics."
  type        = string
}
