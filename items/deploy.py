# /// script
# requires-python = ">=3.12"
# dependencies = ["fabric-cicd==1.4.0", "azure-identity", "requests"]
# ///
"""Deploy the demo items in items/workspace to a Fabric workspace with fabric-cicd.

Phase 1: Variable library, lakehouse, notebook.
Then:    Run the notebook (creates dbo.sales in lh_demo) and sync the lakehouse SQL analytics endpoint.
Phase 2: Direct Lake semantic model and paginated report, then refresh (frame) the semantic model.

Runs in GitHub Actions: uv run --script items/deploy.py
Environment variables: AZURE_TENANT_ID, AZURE_CLIENT_ID (OIDC sign-in), WORKSPACE_NAME.
"""

import os
import sys
from pathlib import Path

from fabric_cicd import FabricWorkspace, change_log_level, publish_all_items

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ci"))
from fabric_jobs import FabricJobs, log  # noqa: E402
from github_oidc import github_oidc_credential  # noqa: E402

REPO_DIR = str(Path(__file__).parent / "workspace")

NOTEBOOK = "nb_demo"
LAKEHOUSE = "lh_demo"
SEMANTIC_MODEL = "sm_demo"

credential = github_oidc_credential()
workspace_name = os.environ["WORKSPACE_NAME"]

# GitHub sets RUNNER_DEBUG=1 when a run is re-run with debug logging.
if os.environ.get("RUNNER_DEBUG") == "1":
    change_log_level()


def deploy(item_types: list) -> FabricWorkspace:
    log(f"Publishing {item_types} to '{workspace_name}'")
    ws = FabricWorkspace(
        workspace_name=workspace_name,
        environment="DEV",
        repository_directory=REPO_DIR,
        item_type_in_scope=item_types,
        token_credential=credential,
    )
    publish_all_items(ws)
    return ws


# Phase 1
ws = deploy(["VariableLibrary", "Lakehouse", "Notebook"])
jobs = FabricJobs(credential, ws.workspace_id)

# Run the notebook so the Direct Lake model has a table to bind to, then make the table visible
# in the lakehouse SQL analytics endpoint
jobs.run_notebook(NOTEBOOK)
jobs.refresh_sql_endpoint(LAKEHOUSE)

# Phase 2, then frame the Direct Lake model so the report has data
deploy(["SemanticModel", "PaginatedReport"])
jobs.refresh_semantic_model(SEMANTIC_MODEL)

log("Done")
