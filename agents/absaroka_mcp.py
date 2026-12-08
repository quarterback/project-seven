#!/usr/bin/env python3
"""Absaroka Business Exchange MCP server: the lane for AI agents.

An AI agent connects to this server over MCP (stdio). The server is one more client of
the public filing API: it signs in with its own client credentials and acts only under
grants that owners have issued to it. It has no other access. Every agency checks its
grant with the authority register before acting, exactly as for a bookkeeper's software.

    agent (MCP host) --stdio--> this server --HTTPS--> gateway --exchange (X-Road)--> agencies

Reading is free. Filing takes two steps: prepare_filing sends nothing to any agency and
returns the plan, and submit_filing sends only a filing this server prepared in the same
session. The agent is told to show the plan to the owner and submit only when the owner
says so.

Configuration (environment):
    ABX_API            filing API base URL (default http://127.0.0.1:8000/api/v1)
    ABX_CLIENT_ID      client id (default kestrel-assistant, a demonstration agent)
    ABX_CLIENT_SECRET  client secret (default its demonstration secret)

Example MCP host configuration:
    {"mcpServers": {"absaroka": {"command": "python3", "args": ["agents/absaroka_mcp.py"],
                                 "env": {"ABX_API": "http://127.0.0.1:8000/api/v1"}}}}

Standard library only.
"""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

SERVER = {"name": "absaroka-exchange", "title": "Absaroka Business Exchange", "version": "0.1.0"}
PROTOCOL_VERSIONS = ["2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"]

INSTRUCTIONS = """\
You act for business owners on the Absaroka Business Exchange, under grants they have given you.
- Call whoami first. It lists your grants: for each business, the actions its owner allowed. You can
  do nothing else, and every agency checks the grant again before it acts.
- Filing is two steps. prepare_filing sends nothing; show the owner its plan (each authority, what it
  will file, the expected fees, and anything left out because your grant does not cover it). Call
  submit_filing only after the owner has said to file that plan.
- Never invent tax amounts. Ask the owner for them. Answers an authority already has (such as
  employee counts on a license) are reused unless the owner gives new ones.
- Fees are shown but not collected in this environment.
"""


class ApiError(Exception):
    def __init__(self, status, detail):
        super().__init__(detail.get("message") if isinstance(detail, dict) else str(detail))
        self.status, self.detail = status, detail


class Api:
    """The filing API, signed in with client credentials."""

    def __init__(self, base, client_id, client_secret):
        self.base, self.client_id, self.client_secret = base.rstrip("/"), client_id, client_secret
        self.token = None
        # Talk to the API directly, even when the environment sets a proxy for the internet.
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def _send(self, method, path, body=None, query=None):
        url = self.base + path + ("?" + urllib.parse.urlencode({k: v for k, v in query.items() if v not in (None, "")})
                                  if query else "")
        headers = {"Accept": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        data = None
        if body is not None:
            data, headers["Content-Type"] = json.dumps(body).encode(), "application/json"
        req = urllib.request.Request(url, data=data, method=method, headers=headers)
        try:
            with self.opener.open(req, timeout=180) as r:
                return json.loads(r.read() or b"null")
        except urllib.error.HTTPError as e:
            try:
                detail = json.loads(e.read() or b"{}").get("detail")
            except ValueError:
                detail = None
            raise ApiError(e.code, detail or {"message": f"HTTP {e.code}"}) from None
        except urllib.error.URLError as e:
            raise ApiError(503, {"type": "Unavailable", "message": f"The filing API at {self.base} did not answer: {e.reason}"}) from None

    def sign_in(self):
        self.token = None
        self.token = self._send("POST", "/token", {"client_id": self.client_id, "client_secret": self.client_secret})["access_token"]

    def call(self, method, path, body=None, query=None):
        if not self.token:
            self.sign_in()
        try:
            return self._send(method, path, body, query)
        except ApiError as e:
            if e.status != 401:
                raise
            self.sign_in()          # the token expired: sign in again once
            return self._send(method, path, body, query)


# --- Tools ------------------------------------------------------------------------------

ABI = {"type": "string", "description": "Absaroka Business Identifier, e.g. 8313374-8", "pattern": r"^\d{7}-\d$"}


def tool(name, title, description, properties=None, required=(), read_only=True, **hints):
    return {"name": name, "title": title, "description": description,
            "inputSchema": {"type": "object", "properties": properties or {}, "required": list(required),
                            "additionalProperties": False},
            "annotations": {"title": title, "readOnlyHint": read_only, "openWorldHint": True, **hints}}


TOOLS = [
    tool("whoami", "Who am I and what may I do",
         "Your identity on the exchange and the grants owners have given you: for each business, the actions "
         "allowed and when the grant expires. Call this first."),
    tool("find_businesses", "Search the business registry",
         "Search Absaroka's public business registry by name or ABI, optionally by place id or status "
         "(active, delinquent, admin_dissolved, dissolved). Public information; no grant needed.",
         {"query": {"type": "string"}, "place": {"type": "string", "description": "Place id, e.g. kettle-butte"},
          "status": {"type": "string"}, "limit": {"type": "integer", "minimum": 1, "maximum": 50, "default": 10}}),
    tool("get_business", "One business across every authority",
         "The public view of a business, assembled from the Secretary of State, the Department of Revenue and "
         "the local licensing authority. Each part says which authority it came from.",
         {"abi": ABI}, ["abi"]),
    tool("resolve_address", "Which place and local authority an address is in",
         "Many Absaroka places share a five-digit ZIP code. A ZIP+4 (e.g. 57805-8850) names exactly one place. "
         "Returns the place, its county and the local licensing authority, or the candidate places if the "
         "ZIP alone is ambiguous.",
         {"zip": {"type": "string", "description": "ZIP or ZIP+4"}, "place_id": {"type": "string"}}, ["zip"]),
    tool("list_requirements", "What a business owes every authority",
         "Everything outstanding for a business you hold a grant for: annual report, tax returns, local license "
         "renewal, reinstatement. Each requirement says whether your grant covers it, and its fee and questions.",
         {"abi": ABI}, ["abi"]),
    tool("prepare_filing", "Prepare a filing (sends nothing)",
         "Prepare one filing that clears requirements across authorities. Nothing is sent to any agency. "
         "Without items, prepares every requirement your grant covers and lists the rest as left out. "
         "Show the returned plan to the owner before calling submit_filing.",
         {"abi": ABI,
          "items": {"type": "array", "items": {"type": "string"}, "description": "Requirement ids from list_requirements"},
          "answers": {"type": "object", "description": "Per requirement id: {\"tax_cents\": {period: cents}} for returns "
                                                       "or {\"fields\": {...}} for license questions"},
          "updates": {"type": "object", "description": "Changes to the business's record: principal_address, "
                                                       "registered_agent, contact, employees"},
          "registered_agent_confirmed": {"type": "boolean", "default": False}},
         ["abi"], read_only=False, destructiveHint=False, idempotentHint=False),   # stores a draft; sends nothing
    tool("submit_filing", "Submit a prepared filing",
         "Send a filing that prepare_filing returned in this session to each agency. Only call this after the "
         "owner has seen that plan and told you to file it. Parts already approved or pending are never sent "
         "twice, so it is safe to call again to retry parts that failed.",
         {"filing_id": {"type": "string"}}, ["filing_id"], read_only=False, destructiveHint=False, idempotentHint=True),
    tool("get_filing", "Status of a filing",
         "The current status of a filing and each authority's receipt.",
         {"filing_id": {"type": "string"}}, ["filing_id"]),
    tool("trace", "Every exchange message behind a transaction",
         "Lists each message a transaction caused on the exchange, including every authority's check of your "
         "grant. Use the correlation id from a filing.",
         {"correlation": {"type": "string"}}, ["correlation"]),
]


class Agent:
    def __init__(self, api):
        self.api = api
        self.prepared = set()     # filing ids prepared in this session; only these can be submitted

    def grants(self):
        return [g for g in self.api.call("GET", "/me").get("grants", []) if g.get("active")]

    def allowed(self, abi):
        actions = set()
        for g in self.grants():
            if g["principal"] == f"business:{abi}":
                actions |= set(g["actions"])
        return actions

    # Each handler returns (summary text, structured result).
    def whoami(self):
        me = self.api.call("GET", "/me")
        grants = [{k: g.get(k) for k in ("grant_id", "principal", "actions", "issued_by", "expires_on", "note", "active")}
                  for g in me.get("grants", [])]
        lines = [f"You are {me['name']} ({me['actor']})."]
        active = [g for g in grants if g["active"]]
        lines += [f"- {g['principal']}: {', '.join(g['actions'])} (until {g['expires_on']}; issued by {g['issued_by']})"
                  for g in active] or ["No owner has granted you anything yet. An owner grants access in the portal."]
        return "\n".join(lines), {"actor": me["actor"], "name": me["name"], "software": me.get("software"), "grants": grants}

    def find_businesses(self, query="", place="", status="", limit=10):
        r = self.api.call("GET", "/businesses", query={"q": query, "place": place, "status": status, "limit": limit})
        lines = [f"{r['total']} match{'es' if r['total'] != 1 else ''}."]
        lines += [f"- {b['abi']} {b['name']} ({b.get('place') or b.get('place_id', '')}, {b['status']})" for b in r["results"]]
        return "\n".join(lines), r

    def get_business(self, abi):
        r = self.api.call("GET", f"/businesses/{abi}")
        e = r.get("entity", {})
        return f"{e.get('name')} ({abi}): state status {e.get('status')}.", r

    def resolve_address(self, zip, place_id=None):
        try:
            r = self.api.call("GET", "/addresses/resolve", query={"zip": zip, "place_id": place_id})
        except ApiError as err:
            if isinstance(err.detail, dict) and err.detail.get("type") == "AmbiguousAddress":
                names = ", ".join(p["name"] for p in err.detail.get("places", []))
                return f"{err.detail['message']} Candidates: {names}.", {"ambiguous": True, **err.detail}
            raise
        la = r.get("local_authority") or {}
        where = f"{r['place']['name']}, {r['county']['name']}"
        lic = (f"local license from {la['name']}" if la.get("on_exchange")
               else f"local licensing for {r['place']['name']} is not on the exchange")
        return f"{zip} is in {where}; {lic}.", r

    def list_requirements(self, abi):
        r = self.api.call("GET", f"/businesses/{abi}/requirements")
        allowed = self.allowed(abi)
        for q in r["requirements"]:
            q["covered_by_your_grant"] = bool(q.get("action")) and q["action"] in allowed
        lines = [f"{r['name']} ({abi}), state status {r['state_status']}:"]
        for q in r["requirements"]:
            mark = "you may file" if q["covered_by_your_grant"] else "not in your grant: the owner files it"
            lines.append(f"- [{q['id']}] {q['title']} ({q['authority']}, fee {q.get('fee', '$0.00')}): {mark}")
        if not r["requirements"]:
            lines.append("Nothing is due.")
        return "\n".join(lines), r

    def prepare_filing(self, abi, items=None, answers=None, updates=None, registered_agent_confirmed=False):
        req = self.api.call("GET", f"/businesses/{abi}/requirements")["requirements"]
        allowed = self.allowed(abi)
        by_id = {q["id"]: q for q in req}
        left_out = []
        if items is None:
            items = [q["id"] for q in req if q.get("action") in allowed]
            left_out = [q for q in req if q.get("action") and q["action"] not in allowed]
        unknown = [i for i in items if i not in by_id]
        if unknown:
            raise ApiError(422, {"type": "Invalid", "message": f"Not outstanding for {abi}: {', '.join(unknown)}. "
                                                               "Call list_requirements for current ids."})
        if not items:
            raise ApiError(422, {"type": "NothingToFile", "message": "Nothing outstanding that your grant covers.",
                                 "left_out": [q["id"] for q in left_out]})
        f = self.api.call("POST", f"/businesses/{abi}/filings",
                          {"items": items, "answers": answers or {}, "updates": updates or {},
                           "registered_agent_confirmed": registered_agent_confirmed, "submit": False})
        self.prepared.add(f["application_id"])
        expected = sum(by_id[i].get("fee_cents", 0) for i in items)
        plan = {"filing_id": f["application_id"], "status": f["status"], "abi": abi, "principal": f["principal"],
                "actor": f["actor"], "correlation": f["correlation"],
                "parts": [{"requirement": p["part"], "authority": p["authority"], "action": p["action"], "title": p["title"],
                           "fee": by_id[p["part"]].get("fee")} for p in f["parts"]],
                "expected_fees": f"${expected / 100:,.2f}", "fees_collected": False,
                "left_out": [{"requirement": q["id"], "title": q["title"], "authority": q["authority"],
                              "reason": f"Your grant does not include {q['action']}."} for q in left_out]}
        lines = [f"Prepared {plan['filing_id']} for {abi}. Nothing has been sent. Plan:"]
        lines += [f"- {p['authority']}: {p['title']} (fee {p['fee']})" for p in plan["parts"]]
        lines.append(f"Expected fees {plan['expected_fees']} (shown, not collected).")
        if left_out:
            lines.append("Left out, because your grant does not cover them; the owner files these:")
            lines += [f"- {q['title']} ({q['authority']})" for q in left_out]
        lines.append("Show this to the owner. Call submit_filing only when they say to file it.")
        return "\n".join(lines), plan

    def submit_filing(self, filing_id):
        if filing_id not in self.prepared:
            raise ApiError(409, {"type": "NotPrepared", "message": f"{filing_id} was not prepared in this session. "
                                                                   "Call prepare_filing and show the owner the plan first."})
        return self._filing_summary(self.api.call("POST", f"/filings/{filing_id}/submit"))

    def get_filing(self, filing_id):
        return self._filing_summary(self.api.call("GET", f"/filings/{filing_id}"))

    def _filing_summary(self, f):
        lines = [f"{f['application_id']}: {f['status']} (correlation {f['correlation']})."]
        for p in f["parts"]:
            rc = p.get("receipt") or {}
            msg = " ".join(rc.get("messages", []))
            lines.append(f"- {p['authority']}: {p['status']}" + (f" (receipt {rc['receipt_id']})" if rc.get("receipt_id") else "")
                         + (f". {msg}" if msg else ""))
        lines.append(f"Fees {f['fees']['total']} (not collected).")
        return "\n".join(lines), f

    def trace(self, correlation):
        r = self.api.call("GET", f"/transactions/{urllib.parse.quote(correlation)}")
        events = r.get("events", [])
        sent = [e for e in events if e.get("kind") == "sent"]
        checks = [e for e in events if e.get("kind") == "received" and e.get("path", "").endswith("/grants/verify")]
        lines = [f"{len(sent)} exchange messages for {correlation}. Grant checks with the authority register:"]
        lines += [f"- {e['client']} checked {e.get('actor') or 'the actor'} for {e.get('principal')}"
                  + (f" under {e['grant']}" if e.get("grant") else "") for e in checks] or ["- none"]
        return "\n".join(lines), {"correlation": correlation, "messages": len(sent),
                                  "grant_checks": [{k: e.get(k) for k in ("at", "client", "actor", "principal", "grant")}
                                                   for e in checks],
                                  "events": events}


# --- MCP over stdio (JSON-RPC 2.0, one message per line) ---------------------------------

class Server:
    def __init__(self, agent):
        self.agent = agent

    def handle(self, msg):
        method, mid, params = msg.get("method"), msg.get("id"), msg.get("params") or {}
        if mid is None:            # a notification (initialized, cancelled): nothing to answer
            return None
        try:
            if method == "initialize":
                asked = params.get("protocolVersion")
                result = {"protocolVersion": asked if asked in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0],
                          "capabilities": {"tools": {"listChanged": False}}, "serverInfo": SERVER,
                          "instructions": INSTRUCTIONS}
            elif method == "ping":
                result = {}
            elif method == "tools/list":
                result = {"tools": TOOLS}
            elif method == "tools/call":
                result = self.call_tool(params.get("name"), params.get("arguments") or {})
            else:
                return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"Method not found: {method}"}}
        except _InvalidParams as e:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": str(e)}}
        return {"jsonrpc": "2.0", "id": mid, "result": result}

    def call_tool(self, name, args):
        spec = next((t for t in TOOLS if t["name"] == name), None)
        if not spec:
            raise _InvalidParams(f"Unknown tool: {name}")
        props, required = spec["inputSchema"]["properties"], spec["inputSchema"]["required"]
        extra = set(args) - set(props)
        missing = [k for k in required if k not in args]
        if extra or missing:
            raise _InvalidParams(f"{name}: " + "; ".join(filter(None, [
                f"unexpected {', '.join(sorted(extra))}" if extra else "", f"missing {', '.join(missing)}" if missing else ""])))
        try:
            text, data = getattr(self.agent, name)(**args)
            return {"content": [{"type": "text", "text": text}], "structuredContent": data, "isError": False}
        except ApiError as e:
            # Refusals are results the agent should read and explain, not protocol failures.
            detail = e.detail if isinstance(e.detail, dict) else {"message": str(e.detail)}
            text = f"Refused (HTTP {e.status}, {detail.get('type', 'Error')}): {detail.get('message', '')}"
            return {"content": [{"type": "text", "text": text}], "structuredContent": {"error": detail, "status": e.status},
                    "isError": True}

    def serve(self, inp=sys.stdin, out=sys.stdout):
        for line in inp:
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except ValueError:
                reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
            else:
                reply = self.handle(msg) if isinstance(msg, dict) else {
                    "jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Batches are not supported"}}
            if reply is not None:
                out.write(json.dumps(reply, separators=(",", ":")) + "\n")
                out.flush()


class _InvalidParams(Exception):
    pass


def main():
    api = Api(os.environ.get("ABX_API", "http://127.0.0.1:8000/api/v1"),
              os.environ.get("ABX_CLIENT_ID", "kestrel-assistant"),
              os.environ.get("ABX_CLIENT_SECRET", "demo-kestrel-secret"))   # demonstration credentials
    print(f"absaroka-exchange MCP server for {api.client_id} at {api.base}", file=sys.stderr)
    Server(Agent(api)).serve()


if __name__ == "__main__":
    main()
