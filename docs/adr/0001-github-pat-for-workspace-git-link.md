# Link the Dev workspace to GitHub with a personal access token

The Dev workspace is linked to GitHub through a Fabric connection that holds a fine-grained personal access token (Contents read/write, scoped to this repository), not through the service principal. Fabric's GitHub source control connector only accepts a PAT; a service principal cannot authenticate to GitHub the way it can to Azure DevOps. Terraform still creates the connection and the link as the service principal, and the same connection is the service principal's Git credential for the automated update of the Dev workspace.

## Consequences

- Commits made from Fabric workspaces are attributed to the GitHub user who owns the PAT.
- The PAT expires and must be rotated: update the secret and bump its write-only version variable, then apply Terraform.
- Microsoft's documentation is inconsistent on whether a service principal may connect a workspace to GitHub. If Fabric rejects it, the link becomes a one-time manual portal step and the Dev workspace update becomes manual.
- Every developer who branches out a Feature workspace needs a PAT of their own.
