# /// script
# requires-python = ">=3.12"
# dependencies = ["fabric-cicd==1.4.0", "azure-identity", "requests"]
# ///
"""Deploy the items committed in the sales-analytics folder to a Release workspace with fabric-cicd.

Phase 1 publishes every supported item type with bulk publish (one bulkImportDefinitions call per dependency batch).
Phase 2 publishes the reports with the standard per-item API, once their semantic models exist in the target workspace:
PaginatedReport, because paginated reports do not yet support service principal identities for the bulk import API
(PrincipalTypeNotSupported), and Report, so a byPath reference to a model resolves to the model published in phase 1.
Then it loads the demo data: runs nb_demo (overwrites dbo.sales), syncs the SQL analytics endpoint, and refreshes
sm_demo so rpt_demo shows data.

Runs in GitHub Actions: uv run --script release/deploy.py
Environment variables: AZURE_TENANT_ID, AZURE_CLIENT_ID (OIDC sign-in), TARGET_WORKSPACE, ENVIRONMENT.
"""

import os
import sys
from pathlib import Path

from fabric_cicd import FabricWorkspace, append_feature_flag, change_log_level, constants, publish_all_items

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "ci"))
from fabric_jobs import FabricJobs, log  # noqa: E402
from github_oidc import github_oidc_credential  # noqa: E402

BULK_ITEM_TYPES = ["Lakehouse", "VariableLibrary", "Notebook", "SemanticModel"]
STANDARD_ITEM_TYPES = ["PaginatedReport", "Report"]

# GitHub sets RUNNER_DEBUG=1 when a run is re-run with debug logging.
if os.environ.get("RUNNER_DEBUG") == "1":
    change_log_level()

credential = github_oidc_credential()


def workspace_for(item_types):
    return FabricWorkspace(
        workspace_name=os.environ["TARGET_WORKSPACE"],
        environment=os.environ.get("ENVIRONMENT", "TEST"),
        repository_directory=str(ROOT / "sales-analytics"),
        parameter_file_path=str(ROOT / "release" / "parameter.yml"),
        item_type_in_scope=item_types,
        token_credential=credential,
    )


# Phase 1: bulk publish
append_feature_flag("enable_experimental_features")
append_feature_flag("enable_bulk_publish")
ws = workspace_for(BULK_ITEM_TYPES)
publish_all_items(ws)
jobs = FabricJobs(credential, ws.workspace_id)

# Load the data: the notebook writes dbo.sales to the lakehouse it is bound to (this workspace's lh_demo,
# via parameter.yml), then the SQL analytics endpoint must pick up the table before the model is framed.
jobs.run_notebook("nb_demo")
jobs.refresh_sql_endpoint("lh_demo")

# Phase 2: standard publish of the reports, after their semantic models exist.
# PaginatedReport does not yet support service principal identities for the bulk import API
# (PrincipalTypeNotSupported). Report is here so its byPath model reference (rewritten by fabric-cicd to
# byConnection) resolves to the model deployed in phase 1.
# A new FabricWorkspace re-reads the target workspace, so
# $items.SemanticModel.sm_demo.$id resolves to the model deployed in phase 1.
constants.FEATURE_FLAG.discard("enable_bulk_publish")
publish_all_items(workspace_for(STANDARD_ITEM_TYPES))

# Frame the Direct Lake model on the data loaded above
jobs.refresh_semantic_model("sm_demo")
log("Done")
