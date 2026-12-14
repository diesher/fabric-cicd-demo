# Release by cherry-picking from dev to main, never merging back

Developers integrate on `dev`; a release is formed by cherry-picking the selected commits from `dev` onto a `release/vX.Y.Z` branch, merging it into `main` with a pull request, and tagging the result. The Release tag is deployed unchanged to every Release workspace. Cherry-picking lets a release ship only the work that is ready while `dev` keeps moving, and the tag makes production reproducible as one unit.

## Consequences

- `main` is never merged back into `dev`, so the two histories diverge by design. Do not "fix" this with a merge.
- Every change, including a hotfix, enters through a Feature workspace and `dev`. Nothing is committed directly to `main`.
- A partial cherry-pick can leave out an item that another item depends on (for example a report without its semantic model). The Test deployment is the gate that catches it.
- Workflow files follow the same path: a change to `.github/workflows/` reaches `main` only through a Release cherry-pick.
