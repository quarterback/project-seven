"""Reference router: a small stand-in for an X-Road instance.

It implements the part of X-Road's REST message protocol this demo uses, so every
participant can be written once and pointed at either this router or real Security
Servers:

- GET/POST/... /r1/{instance}/{class}/{member}/{subsystem}/{service}/{path}
  with the caller in the X-Road-Client header ("AB/GOV/SOS/PORTAL").
- GET /listClients: members and subsystems in the instance.
- GET /r1/{instance}/{class}/{member}/{subsystem}/listMethods and /allowedMethods.
- X-Road-Id, X-Road-Client and X-Road-Service headers on every response.
- X-Road style JSON errors: {"type", "message", "detail"}.

What it does not do, and X-Road does: mutual TLS between Security Servers, signed
and time-stamped messages, a signed message log, certificates and a central server
that distributes global configuration. See docs/xroad-investigation.md.
"""
import json
import os
import time
import uuid
from pathlib import Path

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response

from .common import INSTANCE, trace

CATALOG = json.loads((Path(__file__).parent / "catalog.json").read_text())
HOP_BY_HOP = {"host", "content-length", "connection", "keep-alive", "transfer-encoding", "upgrade"}

app = FastAPI(title="Absaroka exchange (reference router)", docs_url=None, redoc_url=None)
http = httpx.AsyncClient(timeout=30)


def services():
    out = {}
    for m in CATALOG["members"]:
        for s in m["subsystems"]:
            for svc in s["services"]:
                key = f"{m['class']}/{m['code']}/{s['code']}/{svc['code']}"
                out[key] = os.environ.get(svc["base_url_env"]) or svc["default"]
    return out


SERVICES = services()
SUBSYSTEMS = {f"{m['class']}/{m['code']}/{s['code']}" for m in CATALOG["members"] for s in m["subsystems"]}
ALLOWED = {(a["client"], a["service"]) for a in CATALOG["access_rights"]}


def fault(type_, message, status=500):
    """A fault as X-Road 7.8 returns it: HTTP 500 and a lowercase dotted type (checked against 7.8.3)."""
    detail = str(uuid.uuid4())
    return JSONResponse({"type": type_, "message": message, "detail": detail}, status_code=status,
                        headers={"X-Road-Id": detail})


@app.get("/listClients")
def list_clients():
    members = []
    for m in CATALOG["members"]:
        members.append({"id": {"object_type": "MEMBER", "xroad_instance": INSTANCE, "member_class": m["class"],
                               "member_code": m["code"]}, "name": m["name"]})
        for s in m["subsystems"]:
            members.append({"id": {"object_type": "SUBSYSTEM", "xroad_instance": INSTANCE, "member_class": m["class"],
                                   "member_code": m["code"], "subsystem_code": s["code"]}, "name": m["name"]})
    return {"member": members}


@app.api_route("/r1/{instance}/{mclass}/{member}/{subsystem}/{service}/{path:path}",
               methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
@app.api_route("/r1/{instance}/{mclass}/{member}/{subsystem}/{service}",
               methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def route(request: Request, instance: str, mclass: str, member: str, subsystem: str, service: str, path: str = ""):
    client = request.headers.get("X-Road-Client", "")
    subsystem_id = f"{mclass}/{member}/{subsystem}"
    if instance != INSTANCE:
        return fault("server.clientproxy.internal_error", f"Shared params for instance identifier {instance} not found")
    if not client:
        return fault("server.clientproxy.invalid_client_identifier", "The client identifier is missing")
    if not client.startswith(INSTANCE + "/") or client[len(INSTANCE) + 1:] not in SUBSYSTEMS:
        return fault("server.clientproxy.unknown_member", f"Client 'SUBSYSTEM:{client}' not found")
    caller = client[len(INSTANCE) + 1:]

    if service in ("listMethods", "allowedMethods"):
        listed = [k for k in SERVICES if k.startswith(subsystem_id + "/")
                  and (service == "listMethods" or (caller, k) in ALLOWED)]
        return {"service": [{"object_type": "SERVICE", "xroad_instance": INSTANCE, "member_class": mclass,
                             "member_code": member, "subsystem_code": subsystem, "service_code": k.split("/")[-1]}
                            for k in listed]}

    service_id = f"{subsystem_id}/{service}"
    if service_id not in SERVICES:
        return fault("server.serverproxy.unknown_service", f"Unknown service: SERVICE:{INSTANCE}/{service_id}")
    if (caller, service_id) not in ALLOWED:
        trace("exchange", {"kind": "denied", "correlation": request.headers.get("X-Absaroka-Correlation"),
                           "client": caller, "service": service_id, "method": request.method, "path": "/" + path})
        return fault("server.serverproxy.access_denied", f"Request is not allowed: SERVICE:{INSTANCE}/{service_id}")

    message_id = str(uuid.uuid4())
    headers = {k: v for k, v in request.headers.items() if k.lower() not in HOP_BY_HOP}
    headers["X-Road-Id"] = message_id
    headers["X-Road-Service"] = f"{INSTANCE}/{service_id}"
    body = await request.body()
    started = time.time()
    try:
        upstream = await http.request(request.method, SERVICES[service_id] + ("/" + path if path else ""),
                                      params=request.query_params, content=body, headers=headers)
    except httpx.HTTPError as e:
        return fault("server.serverproxy.network_error", f"Service {service_id} is unreachable: {e}")
    trace("exchange", {"kind": "routed", "correlation": request.headers.get("X-Absaroka-Correlation"),
                       "client": caller, "service": service_id, "method": request.method, "path": "/" + path,
                       "status": upstream.status_code, "xroad_id": message_id,
                       "ms": round((time.time() - started) * 1000)})
    out_headers = {k: v for k, v in upstream.headers.items() if k.lower() not in HOP_BY_HOP | {"content-encoding"}}
    out_headers.update({"X-Road-Id": message_id, "X-Road-Client": client, "X-Road-Service": f"{INSTANCE}/{service_id}"})
    return Response(upstream.content, status_code=upstream.status_code, headers=out_headers)
