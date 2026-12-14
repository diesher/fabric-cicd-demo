# Fabric CI/CD end to end with Terraform, fabric-cicd, and GitHub Actions

Sample that takes a Microsoft Fabric project from an empty tenant to a tag-based release with GitHub. Every workflow signs in as one service principal with OIDC (no client secret).

| Workflow | Trigger | What it does |
|----------|---------|--------------|
| `infra` | Manual on `main` (Plan, approval, Apply); plan only on PRs that touch `infra/` | Terraform: capacity, Dev workspace `sales-analytics`, Release workspaces `test-sales-analytics` and `prod-sales-analytics`, and the GitHub link of the Dev workspace to `dev:/sales-analytics` |
| `seed-items` | Manual on `dev`, once | fabric-cicd publishes demo items to the Dev workspace: lakehouse, notebook, variable library, Direct Lake semantic model, paginated report |
| `update-dev-workspace` | Push to `dev` that changes `sales-analytics/` | Updates the Dev workspace from Git, then runs `nb_demo` and refreshes `sm_demo`; run by hand with `load_data` to reload the data only |
| `release` | Release tag `v*` on `main` | Deploys the tag to `test-sales-analytics`, then (after approval) the same commit to `prod-sales-analytics` |

Terms used here (Dev workspace, Feature workspace, Release workspace, Release tag, Release cherry-pick) are defined in [GLOSSARY.md](GLOSSARY.md); decisions are recorded in [docs/adr/](docs/adr/).

## Release flow

![Recommended Fabric release flow: dev integration, main promotes as one tag](docs/fabric-cicd-release-flow.png)

**Continuous integration** (many developers, many cycles per day):

1. A developer branches out a **Feature workspace** from the Dev workspace (Source control > Branches > Branch out to new workspace). Fabric creates a `feature/*` branch and a workspace connected to it.
2. They commit from the Feature workspace and open a pull request into `dev`.
3. After the merge, `update-dev-workspace` updates the Dev workspace from Git and loads the data. Nobody edits the Dev workspace directly.

**Continuous deployment** (service principal, a few cycles per day):

1. A **Release cherry-pick** copies the commits selected for the release from `dev` onto `main`:
   ```bash
   git switch -c release/v1.4.0 origin/main
   git cherry-pick <sha> <sha>
   git push -u origin release/v1.4.0   # then open a PR into main and merge it with a merge commit
   ```
2. A **Release tag** is created on the merged commit of `main`:
   ```bash
   git switch main && git pull
   git tag v1.4.0 && git push origin v1.4.0
   ```
3. `release` deploys the tag to `test-sales-analytics`, which is not Git connected.
4. After approval of the `prod-sales-analytics` environment, the same commit is deployed to `prod-sales-analytics`.

`main` is never merged back into `dev`, and every change, hotfixes included, enters through `dev` ([ADR 0002](docs/adr/0002-release-cherry-pick-from-dev-to-main.md)). Variable library value sets and `release/parameter.yml` carry the differences between environments.

## Repository layout

```
.github/workflows/  infra, seed-items, update-dev-workspace, release
infra/              Terraform: capacity, workspaces, role assignment, GitHub connection and Git link
                    terraform.tfvars (edit), backend.hcl (state location, edit)
items/              Demo item definitions with placeholder IDs, parameter.yml, deploy.py (seed)
release/            deploy.py (fabric-cicd bulk publish of sales-analytics/), parameter.yml
ci/                 github_oidc.py (OIDC credential for the Python scripts), update_dev_workspace.py
sales-analytics/    Git folder of the Dev workspace (written by Fabric when you commit)
docs/               setup.md, ADRs, images
```

## Setup

Follow [docs/setup.md](docs/setup.md): tenant settings, federated credentials, GitHub PAT, variables and secret, environments, the `dev` branch, provisioning, seeding, and the branch and tag rules.

Each developer who branches out needs Contributor on the Dev workspace and capacity admin (Terraform assigns both, plus Contributor on the Release workspaces, to the user in the `FABRIC_DEVELOPER_OBJECT_ID` / `FABRIC_DEVELOPER_UPN` secrets), permission to create workspaces, and their own fine-grained GitHub PAT (Contents read/write) saved as their Git credential in Fabric.

## Notes

- **Paginated reports and service principals:** paginated reports do not yet support service principals for Git integration and the bulk import API (`PrincipalTypeNotSupported`). `release/deploy.py` publishes `rpt_demo` in a second, standard pass, and `update-dev-workspace` fails when a merge changes a paginated report: then update the Dev workspace in the portal (Source control > Update all). Remove both workarounds once paginated reports support service principals.
- **GitHub PAT:** Fabric's GitHub connector only accepts a PAT ([ADR 0001](docs/adr/0001-github-pat-for-workspace-git-link.md)). It is an ephemeral Terraform variable passed to a write-only argument, so it is in neither the plan artifact nor the state. To rotate it, update the `FABRIC_GIT_PAT` secret, raise `FABRIC_GIT_PAT_VERSION`, and run `infra`.
- **Plans on pull requests** run as the same service principal. Forks get no OIDC token, but a collaborator's pull request can change the workflow and act with the service principal's rights: only give write access to people you trust with it.
- **Experimental features:** bulk publish needs fabric-cicd 1.4.0 or later and the `enable_experimental_features` and `enable_bulk_publish` feature flags.
- **Renaming sales-analytics:** the name appears in `infra/terraform.tfvars` (`dev_workspace_name`, `git_directory`), the `sales-analytics/` folder, `release/parameter.yml` (`$workspace.sales-analytics...`), `release/deploy.py` (source folder), the workflows (`TARGET_WORKSPACE`, `WORKSPACE_NAME`, environment names), and the `vl_demo` default value in `items/`.
- **Workspace admin:** the service principal creates the workspaces, so it is Admin on each; no explicit assignment is made.
- **Capacity lookup:** after creating the capacity, Terraform waits 60 seconds before looking it up in Fabric.
- **Changing region:** `location` changes force the resource group and capacity to be recreated.
