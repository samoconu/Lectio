"""PoC 3: Test delegated Microsoft Graph OAuth (Mail.Read) via Device Code Flow.

Prerequisites:
    1. Register a free multi-tenant app in your personal Azure/Entra portal
       (Supported account types: Accounts in any organizational directory and personal Microsoft accounts).
    2. Under Authentication -> Advanced settings, enable "Allow public client flows" = Yes.
    3. Under API permissions, add Microsoft Graph -> Delegated -> Mail.Read (and User.Read).
    4. Put the Application (client) ID into .env as MS_GRAPH_CLIENT_ID=...
    5. Run: python poc/graph_oauth_test.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import httpx
import msal
from dotenv import load_dotenv

AUTHORITY = "https://login.microsoftonline.com/organizations"
SCOPES = ["User.Read", "Mail.Read"]


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    load_dotenv(root / ".env")

    client_id = os.getenv("MS_GRAPH_CLIENT_ID")
    if not client_id:
        print("ERROR: MS_GRAPH_CLIENT_ID is not set in .env", file=sys.stderr)
        return 1

    app = msal.PublicClientApplication(client_id=client_id, authority=AUTHORITY)
    flow = app.initiate_device_flow(scopes=SCOPES)
    if "user_code" not in flow:
        print(f"ERROR: Failed to create device flow: {flow}", file=sys.stderr)
        return 1

    print("\n" + flow["message"] + "\n")
    print("Waiting for sign-in with your Concordia (@live.concordia.ca) account...")

    result = app.acquire_token_by_device_flow(flow)
    if "access_token" not in result:
        print("\nOAuth FAILED:")
        print(f"  Error:       {result.get('error')}")
        print(f"  Description: {result.get('error_description')}")
        return 1

    print("\nOAuth SUCCEEDED! Granted scopes:", result.get("scope"))
    headers = {"Authorization": f"Bearer {result['access_token']}"}

    with httpx.Client(timeout=20.0) as client:
        me = client.get("https://graph.microsoft.com/v1.0/me", headers=headers)
        print(f"\nGET /me -> HTTP {me.status_code}")
        if me.status_code == 200:
            data = me.json()
            print(f"  Display Name: {data.get('displayName')}")
            print(f"  UPN:          {data.get('userPrincipalName')}")

        msgs = client.get(
            "https://graph.microsoft.com/v1.0/me/messages",
            headers=headers,
            params={"$top": 3, "$select": "subject,receivedDateTime,from,bodyPreview"},
        )
        print(f"\nGET /me/messages -> HTTP {msgs.status_code}")
        if msgs.status_code == 200:
            for i, m in enumerate(msgs.json().get("value", []), start=1):
                sender = m.get("from", {}).get("emailAddress", {}).get("address", "unknown")
                print(f"  [{i}] {m.get('receivedDateTime')} | {sender} | {m.get('subject')}")
        else:
            print("  Response:", msgs.text[:400])

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
