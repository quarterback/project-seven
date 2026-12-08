"""The MCP lane: an AI agent reaches the exchange through agents/absaroka_mcp.py.

The server runs as a subprocess speaking MCP over stdio, as an MCP host would start it, and is
one more client of the filing API. Teresa Holm has granted the Kestrel Assistant her annual
report and city license renewal, but not tax returns.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


class McpClient:
    def __init__(self, api, **extra_env):
        self.proc = subprocess.Popen([sys.executable, str(ROOT / "agents" / "absaroka_mcp.py")], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                                     env={**os.environ, "ABX_API": api, **extra_env})
        self.n = 0

    def send(self, method, params=None, notify=False):
        msg = {"jsonrpc": "2.0", "method": method, **({"params": params} if params is not None else {})}
        if not notify:
            self.n += 1
            msg["id"] = self.n
        self.proc.stdin.write(json.dumps(msg) + "\n")
        self.proc.stdin.flush()
        if not notify:
            reply = json.loads(self.proc.stdout.readline())
            assert reply["id"] == self.n
            return reply

    def call(self, name, **args):
        r = self.send("tools/call", {"name": name, "arguments": args})["result"]
        return r["isError"], r["content"][0]["text"], r["structuredContent"]

    def close(self):
        self.proc.stdin.close()
        self.proc.wait(timeout=10)


@pytest.fixture()
def mcp(env):
    c = McpClient(str(env.base_url).rstrip("/"))
    init = c.send("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                 "clientInfo": {"name": "test-host", "version": "0"}})["result"]
    assert init["protocolVersion"] == "2025-06-18" and "tools" in init["capabilities"]
    assert "submit_filing only after the owner" in init["instructions"]
    c.send("notifications/initialized", notify=True)
    yield c
    c.close()


def holm(env):
    return next(p for p in env.get("/demo/personas").json()["personas"] if p["person_id"] == "P-100006")["abi"]


def test_tools_are_listed_with_honest_hints(mcp):
    tools = {t["name"]: t for t in mcp.send("tools/list")["result"]["tools"]}
    assert {"whoami", "list_requirements", "prepare_filing", "submit_filing", "resolve_address", "trace"} <= set(tools)
    writers = {n for n, t in tools.items() if not t["annotations"]["readOnlyHint"]}
    assert writers == {"prepare_filing", "submit_filing"}       # preparing stores a draft; only submitting sends
    assert not any(t["annotations"].get("destructiveHint") for t in tools.values())
    assert mcp.send("ping")["result"] == {}
    assert mcp.send("no/such/method")["error"]["code"] == -32601
    assert mcp.send("tools/call", {"name": "whoami", "arguments": {"extra": 1}})["error"]["code"] == -32602


def test_agent_files_what_its_grant_covers_and_leaves_the_rest(mcp, env):
    abi = holm(env)
    err, text, me = mcp.call("whoami")
    assert not err and me["actor"] == "client:kestrel-assistant" and me["software"] == "agent"
    assert [g["principal"] for g in me["grants"] if g["active"]] == [f"business:{abi}"]

    err, text, req = mcp.call("list_requirements", abi=abi)
    covered = {q["action"]: q["covered_by_your_grant"] for q in req["requirements"]}
    assert covered == {"annual_report.file": True, "tax.returns.file": False, "license.renew": True}

    # Nothing can be submitted before it is prepared in this session.
    err, text, _ = mcp.call("submit_filing", filing_id="fil-000000000000")
    assert err and "NotPrepared" in text

    err, text, plan = mcp.call("prepare_filing", abi=abi)
    assert not err and plan["status"] == "prepared" and "Nothing has been sent" in text
    assert {p["authority"] for p in plan["parts"]} == {"Absaroka Secretary of State", "City of Kettle Butte"}
    assert plan["expected_fees"] == "$50.00"
    assert {q["authority"] for q in plan["left_out"]} == {"Absaroka Department of Revenue"}
    # Preparing sent nothing to the agencies.
    assert env.get(f"/filings/{plan['filing_id']}").status_code == 401   # and it is not public
    events = env.get(f"/transactions/{plan['correlation']}").json()["events"]
    assert not any(e.get("path", "").endswith(("/annual-reports", "/renewals")) for e in events)

    err, text, filing = mcp.call("submit_filing", filing_id=plan["filing_id"])
    assert not err and filing["status"] == "complete", text
    assert all(p["receipt"]["grant"] == "grant-seed-holm" for p in filing["parts"])
    assert filing["actor"] == "client:kestrel-assistant" and filing["principal"] == f"business:{abi}"

    # Each agency checked the agent's grant itself before acting.
    err, text, trace = mcp.call("trace", correlation=filing["correlation"])
    checkers = {c["client"] for c in trace["grant_checks"] if c["grant"] == "grant-seed-holm"}
    assert {"AB/GOV/SOS/REGISTRY", "AB/LOC/KETTLE-BUTTE/LICENSING"} <= checkers

    # What is left is what the owner kept.
    err, text, req = mcp.call("list_requirements", abi=abi)
    assert {q["action"] for q in req["requirements"]} == {"tax.returns.file"}


def test_agent_cannot_reach_beyond_its_grants(mcp, env):
    abi = holm(env)
    lindqvist = next(p for p in env.get("/demo/personas").json()["personas"] if p["person_id"] == "P-100005")["abi"]
    err, text, out = mcp.call("list_requirements", abi=lindqvist)
    assert err and out["status"] == 403 and out["error"]["authority_check"]["basis"] == "no_authority"
    err, text, out = mcp.call("prepare_filing", abi=lindqvist, items=["sos.annual_report_due"])
    assert err and out["status"] == 403
    # Holm's tax returns, named directly, are refused by the authority register, not just left out.
    tax = [q["id"] for q in mcp.call("list_requirements", abi=abi)[2]["requirements"]
           if q["action"] == "tax.returns.file"]
    err, text, out = mcp.call("prepare_filing", abi=abi, items=tax[:1],
                              answers={tax[0]: {"tax_cents": {"2026-Q3": 0}}})
    assert err and out["status"] == 403 and "tax.returns.file" in text


def test_agent_resolves_addresses(mcp):
    err, text, out = mcp.call("resolve_address", zip="57805")
    assert not err and out["ambiguous"] and len(out["places"]) > 1
    assert "two-forks" in {p["place_id"] for p in out["places"]}
    err, text, out = mcp.call("find_businesses", query="Holm Prairie")
    assert out["results"][0]["name"] == "Holm Prairie Books LLC"


def test_wrong_credentials_are_reported_not_crashed(env):
    c = McpClient(str(env.base_url).rstrip("/"), ABX_CLIENT_SECRET="wrong")
    c.send("initialize", {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}})
    err, text, out = c.call("whoami")
    assert err and out["status"] == 401
    c.close()
