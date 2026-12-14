# Fabric release flow

How Fabric items move from developers to production in this sample: authored in Git-connected workspaces, integrated on `dev`, promoted to `main` as a release, and deployed by tag to workspaces that are not Git connected.

## Workspaces

**Dev workspace**:
The Git-connected workspace that follows the `dev` branch and holds the integrated work of all developers (here, `sales-analytics`).
_Avoid_: Main workspace, main (dev) workspace, source workspace

**Feature workspace**:
A short-lived, Git-connected workspace branched out from the Dev workspace, where one developer authors a change on a `feature/*` branch.
_Avoid_: Personal workspace, sandbox

**Release workspace**:
A workspace that is not Git connected and only receives Release tags by automated deployment (here, the test and prod workspaces).
_Avoid_: Target workspace, deployment workspace

## Releases

**Release tag**:
A version tag (for example `v1.4.0`) on a commit of `main`; the unit that is deployed, unchanged, to every Release workspace.
_Avoid_: Build, version branch

**Release cherry-pick**:
The selection of commits from `dev` that are copied onto `main` to form the next release.
_Avoid_: Merge to main, promotion
