# /// script
# requires-python = ">=3.12"
# dependencies = ["azure-identity", "requests"]
# ///
"""Update the Dev workspace from Git after a merge into its branch.

Reads the workspace Git status; if the branch has commits the workspace does not, runs Update From Git with
Git's version winning every conflict. The Dev workspace is not edited directly (all authoring happens in
Feature workspaces), so overwriting workspace-side changes is the intended behavior.

After an update, loads the demo data the new definitions need: runs nb_demo (overwrites dbo.sales), syncs the
SQL analytics endpoint, and refreshes sm_demo. LOAD_DATA=true does this even when there was nothing to update.

Runs in GitHub Actions: uv run --script ci/update_dev_workspace.py
Environment variables: AZURE_TENANT_ID, AZURE_CLIENT_ID (OIDC sign-in), WORKSPACE_NAME, LOAD_DATA (optional).
"""

import os
import sys
import time

import requests

from fabric_jobs import FabricJobs
from github_oidc import github_oidc_credential

API = "https://api.fabric.microsoft.com/v1"
SCOPE = "https://api.fabric.microsoft.com/.default"

credential = github_oidc_credential()
workspace_name = os.environ["WORKSPACE_NAME"]
force_load = os.environ.get("LOAD_DATA", "").lower() == "true"


def log(msg: str) -> None:
    print(f"[update] {msg}", flush=True)


def fabric(method: str, url: str, **kwargs) -> requests.Response:
    if not url.startswith("http"):
        url = f"{API}{url}"
    headers = {"Authorization": f"Bearer {credential.get_token(SCOPE).token}"}
    resp = requests.request(method, url, headers=headers, timeout=60, **kwargs)
    if resp.status_code >= 400:
        fail(f"{method} {url} failed: {resp.status_code} {resp.text}")
    return resp


def fail(detail: str) -> None:
    if "PrincipalTypeNotSupported" in detail:
        log("An item in this update does not support service principals (for example a paginated report).")
        log(f"Open '{workspace_name}' in Fabric and select Source control > Update all.")
    sys.exit(f"[update] {detail}")


def wait(resp: requests.Response, what: str) -> dict:
    """Return the body of a 200 response, or follow a 202 long running operation to its result."""
    if resp.status_code != 202:
        return resp.json() if resp.content else {}
    op_url = resp.headers["Location"]
    while True:
        time.sleep(int(resp.headers.get("Retry-After") or 5))
        resp = fabric("GET", op_url)
        state = resp.json().get("status")
        log(f"{what}: {state}")
        if state in ("Succeeded", "Failed", "Undefined"):
            break
    if state != "Succeeded":
        fail(f"{what} ended with {state}: {resp.text}")
    result = requests.get(
        f"{op_url}/result",
        headers={"Authorization": f"Bearer {credential.get_token(SCOPE).token}"},
        timeout=60,
    )
    return result.json() if result.status_code == 200 and result.content else {}


def find_workspace_id(name: str) -> str:
    url = "/workspaces"
    while url:
        page = fabric("GET", url).json()
        for ws in page.get("value", []):
            if ws["displayName"] == name:
                return ws["id"]
        url = page.get("continuationUri")
    fail(f"workspace '{name}' not found or not visible to the service principal")


ws_id = find_workspace_id(workspace_name)
status = wait(fabric("GET", f"/workspaces/{ws_id}/git/status"), "Git status")
workspace_head = status.get("workspaceHead")
remote_head = status.get("remoteCommitHash")
log(f"workspace at {workspace_head}, branch at {remote_head}")


def load_data() -> None:
    jobs = FabricJobs(credential, ws_id)
    jobs.run_notebook("nb_demo")
    jobs.refresh_sql_endpoint("lh_demo")
    jobs.refresh_semantic_model("sm_demo")


if workspace_head == remote_head:
    log("Dev workspace is already up to date.")
    if force_load:
        load_data()
    sys.exit(0)

resp = fabric(
    "POST",
    f"/workspaces/{ws_id}/git/updateFromGit",
    json={
        "workspaceHead": workspace_head,
        "remoteCommitHash": remote_head,
        "conflictResolution": {"conflictResolutionType": "Workspace", "conflictResolutionPolicy": "PreferRemote"},
        "options": {"allowOverrideItems": True},
    },
)
wait(resp, "Update from Git")
log(f"Dev workspace updated to {remote_head}.")
load_data()
