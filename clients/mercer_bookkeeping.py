#!/usr/bin/env python3
"""Mercer Bookkeeping: an example of third-party software using the Absaroka filing API.

It signs in with client credentials, finds the businesses whose owners have authorized
it, reads what each one owes every authority, and files what its grant covers, all in
one filing per business. It uses the same API as the portal and gets no special access:
every agency checks Mercer's grant before it acts.

    python3 clients/mercer_bookkeeping.py                    # plan only: show what it would file
    python3 clients/mercer_bookkeeping.py --file             # file it
    python3 clients/mercer_bookkeeping.py --api http://localhost:8000/api/v1

Standard library only.
"""
import argparse
import json
import sys
import urllib.error
import urllib.request

CLIENT_ID = "mercer-bookkeeping"
CLIENT_SECRET = "demo-mercer-secret"   # demonstration credentials from GET /api/v1/demo/personas


class Api:
    def __init__(self, base):
        self.base, self.token = base.rstrip("/"), None
        # Talk to the API directly, even when the environment sets a proxy for the internet.
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def call(self, method, path, body=None):
        headers = {"Accept": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        data = None
        if body is not None:
            data, headers["Content-Type"] = json.dumps(body).encode(), "application/json"
        req = urllib.request.Request(self.base + path, data=data, method=method, headers=headers)
        try:
            with self.opener.open(req, timeout=120) as r:
                return json.loads(r.read() or b"null")
        except urllib.error.HTTPError as e:
            detail = json.loads(e.read() or b"{}").get("detail")
            raise SystemExit(f"{method} {path} failed with HTTP {e.code}: {json.dumps(detail)}") from None

    def sign_in(self):
        self.token = self.call("POST", "/token", {"client_id": CLIENT_ID, "client_secret": CLIENT_SECRET})["access_token"]


def answers_for(req):
    """What Mercer fills in for each kind of requirement. A real bookkeeper would take tax
    amounts from the client's books; this example reports no tax due."""
    if req.get("periods"):
        return {"tax_cents": {p: 0 for p in req["periods"]}}
    fields = req.get("fields")
    if isinstance(fields, list) and fields and isinstance(fields[0], dict):
        return {"fields": {}}       # renewal fields the authority already has on file are reused
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--api", default="http://127.0.0.1:8000/api/v1")
    ap.add_argument("--file", action="store_true", help="submit the filings (default: plan only)")
    args = ap.parse_args()

    api = Api(args.api)
    api.sign_in()
    me = api.call("GET", "/me")
    grants = [g for g in me["grants"] if g["active"] and g["principal"].startswith("business:")]
    print(f"Signed in as {me['name']} ({me['actor']}). Active grants: {len(grants)}.")
    if not grants:
        print("No owner has authorized Mercer for a business yet.")
        return

    for g in grants:
        abi = g["principal"].removeprefix("business:")
        due = api.call("GET", f"/businesses/{abi}/requirements")
        print(f"\n{due['name']} ({abi}), state status {due['state_status']}")
        print(f"  grant {g['grant_id']} from {g['issued_by']} allows: {', '.join(g['actions'])}")
        allowed = set(g["actions"])
        mine = [r for r in due["requirements"] if r.get("action") in allowed]
        for r in due["requirements"]:
            mark = "will file" if r in mine else ("not in grant" if r.get("action") else "information")
            print(f"  - [{mark}] {r['authority']}: {r['title']} {r.get('fee', '')}")
        if not mine:
            continue
        body = {"items": [r["id"] for r in mine], "registered_agent_confirmed": True,
                "answers": {r["id"]: a for r in mine if (a := answers_for(r))}, "submit": args.file}
        filing = api.call("POST", f"/businesses/{abi}/filings", body)
        print(f"  filing {filing['application_id']}: {filing['status']}  (correlation {filing['correlation']})")
        for p in filing["parts"]:
            msgs = " ".join((p.get("receipt") or {}).get("messages", []))
            print(f"    {p['status']:<16} {p['authority']}: {msgs or p.get('title', '')}")
    if not args.file:
        print("\nNothing was sent. Run again with --file to file.")


if __name__ == "__main__":
    sys.exit(main())
