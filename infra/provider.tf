terraform {
  # 1.11+ for write-only arguments and ephemeral input variables (the GitHub PAT).
  required_version = ">= 1.11, < 2.0"

  # Remote state in Azure Storage. Values come from backend.hcl at init time:
  #   terraform init -backend-config=backend.hcl
  # Auth: OIDC from GitHub Actions (ARM_USE_OIDC, ARM_CLIENT_ID, ARM_TENANT_ID, ARM_SUBSCRIPTION_ID).
  backend "azurerm" {}

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 5.9"
    }
    fabric = {
      source  = "microsoft/fabric"
      version = "~> 1.14"
    }
    time = {
      source  = "hashicorp/time"
      version = "~> 0.13"
    }
  }
}

# Both providers sign in as the service principal with the GitHub Actions OIDC token:
# no client secret is stored anywhere.
provider "azurerm" {
  features {}
  subscription_id = var.subscription_id
  tenant_id       = var.tenant_id
  client_id       = var.client_id
  use_oidc        = true
}

provider "fabric" {
  tenant_id = var.tenant_id
  client_id = var.client_id
  use_oidc  = true
  preview   = true
}
