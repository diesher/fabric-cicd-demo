"""Service principal credential for GitHub Actions, signed in with the job's OIDC token (no client secret).

A fresh GitHub ID token is requested every time Entra needs a client assertion, so long jobs (a notebook
run, a semantic model refresh) can still get tokens for new scopes after the first ID token has expired.

Needs: permissions id-token: write on the job, and AZURE_TENANT_ID / AZURE_CLIENT_ID in the environment.
"""

import json
import os
import urllib.parse
import urllib.request

from azure.identity import ClientAssertionCredential

AUDIENCE = "api://AzureADTokenExchange"


def _github_id_token() -> str:
    try:
        url = os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"]
        bearer = os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]
    except KeyError:
        raise SystemExit("No GitHub OIDC token available: the job needs 'permissions: id-token: write'.")
    req = urllib.request.Request(
        f"{url}&audience={urllib.parse.quote(AUDIENCE, safe='')}",
        headers={"Authorization": f"Bearer {bearer}"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)["value"]


def github_oidc_credential() -> ClientAssertionCredential:
    return ClientAssertionCredential(
        tenant_id=os.environ["AZURE_TENANT_ID"],
        client_id=os.environ["AZURE_CLIENT_ID"],
        func=_github_id_token,
    )
