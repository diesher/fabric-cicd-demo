# One-time setup

Run these steps once, in order. Commands are PowerShell; `gh` must be signed in to GitHub with admin rights on the repository, `az` to the Entra tenant of the service principal.

## 1. Fabric tenant settings

In the Fabric admin portal, enable for the service principal (or a security group that contains it), and for the developers:

- Service principals can use Fabric APIs
- Service principals can create workspaces, connections, and deployment pipelines
- Users can synchronize workspace items with GitHub repositories
- Users can create Fabric workspaces (developers, to branch out Feature workspaces)

## 2. Service principal: OIDC instead of a client secret

The workflows sign in with GitHub's OIDC token. Add one federated credential per subject they use. This repository was created after July 15, 2026, so its subjects include the numeric owner and repository IDs.

| Subject | Used by |
|---------|---------|
| `ref:refs/heads/main` | `infra` plan, run manually on `main` |
| `pull_request` | `infra` plan on pull requests |
| `environment:infra` | `infra` apply |
| `environment:sales-analytics` | `seed-items`, `update-dev-workspace` |
| `environment:test-sales-analytics` | `release`, Test job |
| `environment:prod-sales-analytics` | `release`, Prod job |

```powershell
$appId  = "<service-principal-client-id>"
$prefix = "repo:diesher@1276010/fabric-cicd-demo@1496406337"
$subjects = "ref:refs/heads/main", "pull_request", "environment:infra", "environment:sales-analytics", "environment:test-sales-analytics", "environment:prod-sales-analytics"
foreach ($s in $subjects) {
  $file = Join-Path $env:TEMP "fic.json"
  @{ name = "github-" + ($s -replace '[^a-zA-Z0-9-]', '-'); issuer = "https://token.actions.githubusercontent.com"; subject = "${prefix}:$s"; audiences = @("api://AzureADTokenExchange") } | ConvertTo-Json | Set-Content -Path $file
  az ad app federated-credential create --id $appId --parameters $file
}
```

If a run fails with `AADSTS700213` (no matching federated identity record), the error shows the subject GitHub presented: add a credential with exactly that subject.

The service principal keeps its Azure roles: Contributor on the subscription, and Storage Blob Data Contributor on the state storage account (`infra/backend.hcl` signs in to the blob with Entra ID). No workflow uses its client secret any more.

## 3. GitHub personal access token

Create a fine-grained token at https://github.com/settings/personal-access-tokens/new with access to `diesher/fabric-cicd-demo` only and **Contents: read and write**. Fabric stores it in the GitHub connection of the Dev workspace; commits made from Fabric are attributed to its owner (see `docs/adr/0001-github-pat-for-workspace-git-link.md`).

## 4. Repository variables and secret

```powershell
gh variable set AZURE_TENANT_ID --body "<tenant-id>"
```

```powershell
gh variable set AZURE_CLIENT_ID --body "<service-principal-client-id>"
```

```powershell
gh variable set AZURE_SUBSCRIPTION_ID --body "<subscription-id>"
```

```powershell
gh secret set FABRIC_GIT_PAT
```

The developer who branches out Feature workspaces gets Contributor on the Dev and Release workspaces and capacity admin. Their object ID and UPN are personal data, so they are secrets (masked in logs, redacted in the plan) rather than values in the public repository:

```powershell
gh secret set FABRIC_DEVELOPER_OBJECT_ID --body (az ad user show --id "<user@yourtenant>" --query id -o tsv)
```

```powershell
gh secret set FABRIC_DEVELOPER_UPN --body "<user@yourtenant>"
```

`gh secret set` without `--body` prompts for the value without echoing it. After rotating the token, set the secret again and raise `FABRIC_GIT_PAT_VERSION` (default 1) so Terraform writes the new token to the connection:

```powershell
gh variable set FABRIC_GIT_PAT_VERSION --body "2"
```

## 5. Make the repository public

Required reviewers on environments need a paid GitHub plan for a private repository. This sample is public:

```powershell
gh repo edit diesher/fabric-cicd-demo --visibility public --accept-visibility-change-consequences
```

## 6. Environments

| Environment | Allowed refs | Required reviewer |
|-------------|--------------|-------------------|
| `infra` | branch `main` | yes |
| `sales-analytics` | branch `dev` | no |
| `test-sales-analytics` | tags `v*` | no |
| `prod-sales-analytics` | tags `v*` | yes |

```powershell
$repo = "repos/diesher/fabric-cicd-demo"
$envs = @(
  @{ name = "infra";                pattern = "main"; type = "branch"; reviewers = $true },
  @{ name = "sales-analytics";      pattern = "dev";  type = "branch"; reviewers = $false },
  @{ name = "test-sales-analytics"; pattern = "v*";   type = "tag";    reviewers = $false },
  @{ name = "prod-sales-analytics"; pattern = "v*";   type = "tag";    reviewers = $true }
)
foreach ($e in $envs) {
  $body = @{ deployment_branch_policy = @{ protected_branches = $false; custom_branch_policies = $true } }
  if ($e.reviewers) { $body.reviewers = @(@{ type = "User"; id = 1276010 }) }
  $body | ConvertTo-Json -Depth 5 | gh api -X PUT "$repo/environments/$($e.name)" --input -
  gh api -X POST "$repo/environments/$($e.name)/deployment-branch-policies" -f name=$($e.pattern) -f type=$($e.type)
}
```

## 7. Terraform settings

- `infra/terraform.tfvars`: region and names.
- `infra/backend.hcl`: an existing storage account and container for the state, and the state path (`key`).

## 8. The `dev` branch

The Dev workspace connects to `dev` with "prefer remote", so `dev` must exist and contain `/sales-analytics` before the first apply. Once this setup is on `main`:

```powershell
git push origin main:dev
```

## 9. Provision

Actions > **infra** > **Run workflow** on `main`. Review the plan on the run summary, then approve the **infra** environment.

The first apply also tests `docs/adr/0001`: if `fabric_workspace_git` fails to connect, remove that resource from `infra/main.tf`, connect the Dev workspace to GitHub in the Fabric portal instead, and update the Dev workspace by hand after each merge into `dev`.

## 10. Seed the demo items

1. Actions > **seed-items** > **Run workflow** on `dev`. It publishes the items to `sales-analytics`, runs `nb_demo` to create `dbo.sales`, and refreshes `sm_demo`.
2. In the `sales-analytics` workspace, open **Source control** and **Commit**. Fabric writes the items to `sales-analytics/` on `dev`.

## 11. Branch and tag rules

Turn these on only after step 10, because they block the direct commit from the Dev workspace to `dev`. From then on, `dev` and `main` change only through pull requests (squash into `dev` gives one commit per feature to cherry-pick; merge commits into `main` keep the picked commits), and only repository admins create `v*` tags.

```powershell
@'
{"name":"dev","target":"branch","enforcement":"active",
 "conditions":{"ref_name":{"include":["refs/heads/dev"],"exclude":[]}},
 "rules":[{"type":"deletion"},{"type":"non_fast_forward"},
  {"type":"pull_request","parameters":{"required_approving_review_count":0,"dismiss_stale_reviews_on_push":false,"require_code_owner_review":false,"require_last_push_approval":false,"required_review_thread_resolution":false,"allowed_merge_methods":["squash"]}}]}
'@ | gh api -X POST repos/diesher/fabric-cicd-demo/rulesets --input -
```

```powershell
@'
{"name":"main","target":"branch","enforcement":"active",
 "conditions":{"ref_name":{"include":["refs/heads/main"],"exclude":[]}},
 "rules":[{"type":"deletion"},{"type":"non_fast_forward"},
  {"type":"pull_request","parameters":{"required_approving_review_count":0,"dismiss_stale_reviews_on_push":false,"require_code_owner_review":false,"require_last_push_approval":false,"required_review_thread_resolution":false,"allowed_merge_methods":["merge"]}}]}
'@ | gh api -X POST repos/diesher/fabric-cicd-demo/rulesets --input -
```

```powershell
@'
{"name":"release tags","target":"tag","enforcement":"active",
 "conditions":{"ref_name":{"include":["refs/tags/v*"],"exclude":[]}},
 "bypass_actors":[{"actor_id":5,"actor_type":"RepositoryRole","bypass_mode":"always"}],
 "rules":[{"type":"creation"},{"type":"update"},{"type":"deletion"}]}
'@ | gh api -X POST repos/diesher/fabric-cicd-demo/rulesets --input -
```

## 12. First release

Cherry-pick the seed commit from `dev` into a release branch, merge it into `main`, and tag it (see "Release" in the README). The `release` workflow deploys the tag to `test-sales-analytics`, then to `prod-sales-analytics` after approval.
