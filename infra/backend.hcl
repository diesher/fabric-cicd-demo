# Terraform state location (existing storage account + container).
# Used as: terraform init -backend-config=backend.hcl
resource_group_name  = "rg-tf-gitfabric-cicd"
storage_account_name = "stgittffabriccicd"
container_name       = "gittfcicd"
key                  = "fabric_cicd_demo/terraform.tfstate"

# Sign in to the blob with Entra ID (the service principal has Storage Blob Data Contributor)
# instead of reading the storage account key.
use_azuread_auth = true
