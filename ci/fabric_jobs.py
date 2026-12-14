"""Load the demo data in a workspace after its items are published.

Shared by items/deploy.py (Dev workspace seed) and release/deploy.py (Release workspaces):
- run_notebook: runs nb_demo, which overwrites dbo.sales in lh_demo
- refresh_sql_endpoint: makes the new table visible in the lakehouse SQL analytics endpoint
- refresh_semantic_model: frames the Direct Lake model so rpt_demo shows data
"""

import sys
import time

import requests
from azure.core.credentials import TokenCredential

FABRIC_API = "https://api.fabric.microsoft.com/v1"
PBI_API = "https://api.powerbi.com/v1.0/myorg"


def log(msg: str) -> None:
    print(f"[deploy] {msg}", flush=True)


class FabricJobs:
    def __init__(self, credential: TokenCredential, workspace_id: str):
        self.credential = credential
        self.ws_id = workspace_id

    def _headers(self, scope: str) -> dict:
        return {"Authorization": f"Bearer {self.credential.get_token(scope).token}"}

    def _fabric(self, method: str, path: str, **kwargs) -> requests.Response:
        url = path if path.startswith("http") else f"{FABRIC_API}{path}"
        resp = requests.request(
            method, url, headers=self._headers("https://api.fabric.microsoft.com/.default"), timeout=60, **kwargs
        )
        if resp.status_code >= 400:
            sys.exit(f"Fabric API {method} {url} failed: {resp.status_code} {resp.text}")
        return resp

    def _wait_for(self, url: str, done: set, failed: set, timeout_s: int, what: str) -> None:
        deadline = time.time() + timeout_s
        while time.time() < deadline:
            time.sleep(15)
            status = self._fabric("GET", url).json().get("status", "")
            log(f"{what}: {status}")
            if status in done:
                return
            if status in failed:
                sys.exit(f"{what} ended with status {status}")
        sys.exit(f"{what} timed out after {timeout_s}s")

    def find_item(self, item_type: str, name: str) -> dict:
        items = self._fabric("GET", f"/workspaces/{self.ws_id}/items?type={item_type}").json()["value"]
        for item in items:
            if item["displayName"] == name:
                return item
        sys.exit(f"{item_type} '{name}' not found in workspace")

    def run_notebook(self, name: str, timeout_s: int = 40 * 60) -> None:
        nb = self.find_item("Notebook", name)
        log(f"Running notebook {name}")
        resp = self._fabric("POST", f"/workspaces/{self.ws_id}/items/{nb['id']}/jobs/instances?jobType=RunNotebook")
        self._wait_for(resp.headers["Location"], {"Completed"}, {"Failed", "Cancelled", "Deduped"}, timeout_s, "Notebook run")

    def refresh_sql_endpoint(self, lakehouse: str) -> None:
        lh_id = self.find_item("Lakehouse", lakehouse)["id"]
        lh = self._fabric("GET", f"/workspaces/{self.ws_id}/lakehouses/{lh_id}").json()
        sql_id = lh["properties"]["sqlEndpointProperties"]["id"]
        log("Refreshing SQL analytics endpoint metadata")
        resp = self._fabric("POST", f"/workspaces/{self.ws_id}/sqlEndpoints/{sql_id}/refreshMetadata", json={})
        if resp.status_code == 202:
            self._wait_for(resp.headers["Location"], {"Succeeded"}, {"Failed"}, 10 * 60, "SQL endpoint sync")

    def refresh_semantic_model(self, name: str, timeout_s: int = 10 * 60) -> None:
        sm = self.find_item("SemanticModel", name)
        url = f"{PBI_API}/groups/{self.ws_id}/datasets/{sm['id']}/refreshes"
        headers = self._headers("https://analysis.windows.net/powerbi/api/.default")
        log(f"Refreshing semantic model {name}")
        resp = requests.post(url, headers=headers, json={"type": "full"}, timeout=60)
        if resp.status_code >= 400:
            sys.exit(f"Semantic model refresh request failed: {resp.status_code} {resp.text}")
        deadline = time.time() + timeout_s
        while time.time() < deadline:
            time.sleep(10)
            last = requests.get(f"{url}?$top=1", headers=headers, timeout=60).json()["value"][0]
            log(f"Semantic model refresh: {last['status']}")
            if last["status"] == "Completed":
                return
            if last["status"] in ("Failed", "Disabled", "Cancelled"):
                sys.exit(f"Semantic model refresh failed: {last.get('serviceExceptionJson', '')}")
        sys.exit("Semantic model refresh timed out")
