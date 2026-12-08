#!/usr/bin/env python3
"""Configure the Absaroka X-Road instance through the Central Server and Security Server
REST APIs, following the steps of the NIIS X-Road 7 workshop configuration guide.

Run after `docker compose up -d`, from the xroad/ directory or anywhere:

    python3 xroad/setup.py

What it does, in the guide's order:

  Central Server   initialise instance AB, member classes GOV and LOC, the test CA (ACME)
                   with its OCSP responder, the test TSA, the four members, the MANAGEMENT
                   subsystem, the management services provider, configuration signing keys
  ss-state         owned by GOV:SOS; also hosts GOV:DOR; provides the management services
  ss-local         owned by LOC:KETTLE-BUTTE; also hosts LOC:KETTLE-BUTTE-COUNTY
  both             timestamping, ACME auth and signing certificates, auth registration,
                   member and subsystem registration, REST services from abx/catalog.json,
                   access rights from abx/catalog.json

Every step checks the current state first, so running it again resumes or does nothing.
API keys are created inside each container (the X-Road APIs only allow that from
localhost) with the workshop's test credentials. The admin APIs use the containers'
self-signed TLS certificates, so this script does not verify TLS for localhost; it talks
to nothing else. Standard library only.
"""
import json
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATALOG = json.loads((ROOT / "abx" / "catalog.json").read_text())
INSTANCE = CATALOG["instance"]
PIN = "123456xrd!"
UI_USER = "xrd:secret"
CA_NAME = "Test CA"
MGMT = ("GOV", "SOS", "MANAGEMENT")            # management services subsystem
MGMT_SS = "ss-state"

# Where each Security Server reaches the Absaroka services inside the compose network.
SERVICE_URLS = {
    "ABX_URL_SOS": "http://sos:8101/x/registry",
    "ABX_URL_AUTHORITY": "http://authority:8105/x/grants",
    "ABX_URL_DOR": "http://dor:8102/x/tax",
    "ABX_URL_CITY": "http://city:8103/x/licensing",
    "ABX_URL_COUNTY": "http://county:8104/x/licensing",
}
SECURITY_SERVERS = {          # container name -> admin API port published on localhost
    "ss-state": 1000,
    "ss-local": 2000,
}
LOCAL_TLS = ssl.create_default_context()
LOCAL_TLS.check_hostname = False
LOCAL_TLS.verify_mode = ssl.CERT_NONE        # localhost admin APIs with self-signed certificates only
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPSHandler(context=LOCAL_TLS))


def say(*a):
    print(*a, flush=True)


class ApiError(Exception):
    def __init__(self, status, body, what):
        super().__init__(f"{what} -> HTTP {status}: {body[:600]}")
        self.status, self.body = status, body


class Api:
    def __init__(self, name, port, container):
        self.name, self.base, self.container = name, f"https://localhost:{port}/api/v1", container
        self.key = None

    def make_key(self, roles):
        out = subprocess.run(
            ["docker", "exec", self.container, "curl", "-sk", "-u", UI_USER, "-X", "POST",
             "https://localhost:4000/api/v1/api-keys", "-H", "Content-Type: application/json", "-d", json.dumps(roles)],
            capture_output=True, text=True, check=True).stdout
        self.key = json.loads(out)["key"]

    def call(self, method, path, body=None, raw=None, ctype=None, ok=(200, 201, 202, 204), accept="application/json"):
        data, headers = None, {"Authorization": f"X-Road-ApiKey token={self.key}", "Accept": accept}
        if raw is not None:
            data, headers["Content-Type"] = raw, ctype
        elif body is not None:
            data, headers["Content-Type"] = json.dumps(body).encode(), "application/json"
        req = urllib.request.Request(self.base + path, data=data, method=method, headers=headers)
        try:
            with OPENER.open(req, timeout=120) as r:
                content = r.read()
                if r.headers.get_content_type() == "application/json" and content:
                    return json.loads(content)
                return content
        except urllib.error.HTTPError as e:
            text = e.read().decode(errors="replace")
            if e.code in ok:
                return text
            raise ApiError(e.code, text, f"{self.name} {method} {path}") from None

    def get(self, path):
        return self.call("GET", path)

    def post(self, path, body=None, **kw):
        return self.call("POST", path, body, **kw)

    def put(self, path, body=None, **kw):
        return self.call("PUT", path, body, **kw)

    def patch(self, path, body=None):
        return self.call("PATCH", path, body)

    def multipart(self, path, fields, files):
        boundary = uuid.uuid4().hex
        parts = []
        for k, v in fields.items():
            parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
        for k, (fname, content) in files.items():
            parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"; filename="{fname}"\r\n'
                         f'Content-Type: application/octet-stream\r\n\r\n'.encode() + content + b"\r\n")
        parts.append(f"--{boundary}--\r\n".encode())
        return self.post(path, raw=b"".join(parts), ctype=f"multipart/form-data; boundary={boundary}")


def wait(what, check, timeout=600, every=5):
    say(f"   waiting: {what}")
    end = time.time() + timeout
    last = None
    while time.time() < end:
        try:
            got = check()
            if got:
                return got
        except (ApiError, urllib.error.URLError, ConnectionError, OSError) as e:
            last = e
        time.sleep(every)
    sys.exit(f"Timed out waiting for {what}" + (f" (last error: {last})" if last else ""))


def q(s):
    return urllib.parse.quote(s, safe="")


def ca_file(name):
    return subprocess.run(["docker", "exec", "ca", "cat", f"/home/ca/CA/certs/{name}"],
                          capture_output=True, check=True).stdout


def members_by_ss():
    out = {}
    for m in CATALOG["members"]:
        out.setdefault(m["security_server"], []).append(m)
    return out


def owner_of(ss):
    return members_by_ss()[ss][0]


# --- Central Server ------------------------------------------------------------------

def central_server():
    say("== Central Server")
    cs = Api("cs", 4000, "cs")
    wait("Central Server API", lambda: subprocess.run(["docker", "exec", "cs", "curl", "-skf", "-o", "/dev/null",
                                                       "https://localhost:4000/"]).returncode == 0)
    cs.make_key(["XROAD_SYSTEM_ADMINISTRATOR", "XROAD_SECURITY_OFFICER", "XROAD_REGISTRATION_OFFICER"])

    if cs.get("/initialization/status")["software_token_init_status"] != "INITIALIZED":
        say("-- initialise instance", INSTANCE)
        cs.post("/initialization", {"instance_identifier": INSTANCE, "central_server_address": "cs", "software_token_pin": PIN})

    token = cs.get("/tokens")[0]
    if not token.get("logged_in"):
        say("-- log in to the signing token")
        cs.put(f"/tokens/{q(token['id'])}/login", {"password": PIN})

    have = {c["code"] for c in cs.get("/member-classes")}
    for code, desc in CATALOG["member_classes"].items():
        if code not in have:
            say("-- member class", code)
            cs.post("/member-classes", {"code": code, "description": desc})

    services = cs.get("/certification-services")
    if not services:
        say("-- certification service (test CA, ACME)")
        cs.multipart("/certification-services", {
            "certificate_profile_info": "ee.ria.xroad.common.certificateprofile.impl.BasicACMECertificateProfileInfoProvider",
            "tls_auth": "false", "default_csr_format": "DER", "acme_server_directory_url": "http://ca:8887",
        }, {"certificate": ("ca.pem", ca_file("ca.cert.pem"))})
        services = cs.get("/certification-services")
    ca_id = services[0]["id"]
    if not cs.get(f"/certification-services/{ca_id}/ocsp-responders"):
        say("-- OCSP responder")
        cs.multipart(f"/certification-services/{ca_id}/ocsp-responders", {"url": "http://ca:8888", "cost_type": "FREE"},
                     {"certificate": ("ocsp.pem", ca_file("ocsp.cert.pem"))})
    if not cs.get("/timestamping-services"):
        say("-- timestamping service")
        cs.multipart("/timestamping-services", {"url": "http://ca:8899", "cost_type": "FREE"},
                     {"certificate": ("tsa.pem", ca_file("tsa.cert.pem"))})

    for m in CATALOG["members"]:
        mid = f"{INSTANCE}:{m['class']}:{m['code']}"
        try:
            cs.get(f"/members/{q(mid)}")
        except ApiError as e:
            if e.status != 404:
                raise
            say("-- member", mid, m["name"])
            cs.post("/members", {"member_name": m["name"], "member_id": {"member_class": m["class"], "member_code": m["code"]}})

    mgmt_id = f"{INSTANCE}:{':'.join(MGMT)}"
    subs = cs.get(f"/members/{q(INSTANCE + ':' + MGMT[0] + ':' + MGMT[1])}/subsystems")
    if not any(s["subsystem_id"]["subsystem_code"] == MGMT[2] for s in subs):
        say("-- subsystem", mgmt_id)
        cs.post("/subsystems", {"subsystem_name": "Exchange management services",
                                "subsystem_id": {"member_class": MGMT[0], "member_code": MGMT[1], "subsystem_code": MGMT[2]}})
    conf = cs.get("/management-services-configuration")
    if conf.get("service_provider_id", "").removeprefix("SUBSYSTEM:") != mgmt_id:
        say("-- management services provider", mgmt_id)
        cs.patch("/management-services-configuration", {"service_provider_id": mgmt_id})

    for kind in ("INTERNAL", "EXTERNAL"):
        token = cs.get("/tokens")[0]
        if not any(k.get("source_type") == kind for k in token.get("configuration_signing_keys", [])):
            say("-- configuration signing key", kind)
            cs.post(f"/configuration-sources/{kind}/signing-keys", {"token_id": token["id"], "key_label": f"{kind.lower()} signing key"})

    anchor = wait("the internal configuration anchor",
                  lambda: cs.call("GET", "/configuration-sources/INTERNAL/anchor/download", accept="*/*") or None)
    return cs, anchor


# --- Security Servers ----------------------------------------------------------------

def find_client(ss, cid):
    for c in ss.get("/clients?show_members=true&internal_search=true"):
        if c["id"] == cid:
            return c
    return None


def client_status(ss, cid):
    c = find_client(ss, cid)
    return c and c.get("status")


def ensure_client(ss, cls, code, sub=None, register=True):
    cid = ":".join([INSTANCE, cls, code] + ([sub] if sub else []))
    if not find_client(ss, cid):
        say("   add client", cid)
        client = {"member_class": cls, "member_code": code}
        if sub:
            client["subsystem_code"] = sub
        ss.post("/clients", {"client": client, "ignore_warnings": True})
    if register and client_status(ss, cid) == "SAVED":
        say("   register client", cid)
        # Until the Security Server's copy of global configuration names the management services'
        # Security Server, the request has nowhere to go. Retry until it does.
        wait(f"registration request for {cid} accepted",
             lambda: ss.put(f"/clients/{q(cid)}/register") is not None or True, timeout=600, every=15)
    return cid


def keys(ss):
    return ss.get("/tokens/0").get("keys", [])


def has_cert(ss, usage, member_id=None):
    for k in keys(ss):
        if k["usage"] != usage:
            continue
        for c in k.get("certificates", []):
            if member_id is None or c.get("owner_id") == member_id:
                return c
    return None


def subject_fields(ss, usage, member_id, ss_name, org):
    fields = ss.get(f"/certificate-authorities/{q(CA_NAME)}/csr-subject-fields?key_usage_type={usage}"
                    + (f"&member_id={q(member_id)}" if member_id else ""))
    values = {}
    for f in fields:
        fid = f["id"]
        v = f.get("default_value")
        if fid == "C":
            v = v or "US"
        elif fid == "CN" and usage == "AUTHENTICATION":
            v = ss_name
        elif fid == "O":
            v = v or org
        elif fid in ("subjectAltName", "SAN"):
            v = ss_name
        if v is None and f.get("required"):
            v = ss_name
        if v is not None:
            values[fid] = v
    return values


def order_cert(ss, usage, ss_name, member, member_id=None):
    if has_cert(ss, usage, member_id):
        return
    label = "auth" if usage == "AUTHENTICATION" else f"sign {member_id}"
    say(f"   ACME order {usage.lower()} certificate", member_id or ss_name)
    req = {"key_usage_type": usage, "ca_name": CA_NAME, "csr_format": "DER", "acme_order": True,
           "subject_field_values": subject_fields(ss, usage, member_id, ss_name, member["name"])}
    if member_id:
        req["member_id"] = member_id
    ss.post("/tokens/0/keys-with-csrs", {"key_label": label, "csr_generate_request": req})
    wait(f"{usage.lower()} certificate for {member_id or ss_name}", lambda: has_cert(ss, usage, member_id))


def security_server_base(ss_name, port, anchor):
    say(f"== Security Server {ss_name}")
    ss = Api(ss_name, port, ss_name)
    wait(f"{ss_name} API", lambda: subprocess.run(["docker", "exec", ss_name, "curl", "-skf", "-o", "/dev/null",
                                                   "https://localhost:4000/"]).returncode == 0)
    ss.make_key(["XROAD_SYSTEM_ADMINISTRATOR", "XROAD_SECURITY_OFFICER", "XROAD_REGISTRATION_OFFICER",
                 "XROAD_SERVICE_ADMINISTRATOR"])
    owner = owner_of(ss_name)
    status = ss.get("/initialization/status")
    if not status.get("is_anchor_imported"):
        say("-- configuration anchor")
        ss.post("/system/anchor", raw=anchor, ctype="application/octet-stream")
    if not status.get("is_server_owner_initialized") or status.get("software_token_init_status") != "INITIALIZED":
        say("-- initialise, owner", owner["class"], owner["code"])
        ss.post("/initialization", {"owner_member_class": owner["class"], "owner_member_code": owner["code"],
                                    "security_server_code": ss_name, "software_token_pin": PIN, "ignore_warnings": True})
    token = ss.get("/tokens/0")
    if not token.get("logged_in"):
        say("-- log in to the token")
        wait("token login", lambda: ss.put("/tokens/0/login", {"password": PIN}) is not None or True)
    if not ss.get("/system/timestamping-services"):
        tsa = wait("an approved timestamping service in global configuration", lambda: ss.get("/timestamping-services"))
        say("-- timestamping service", tsa[0]["name"])
        ss.post("/system/timestamping-services", tsa[0])

    owner_id = f"{INSTANCE}:{owner['class']}:{owner['code']}"
    order_cert(ss, "AUTHENTICATION", ss_name, owner)
    order_cert(ss, "SIGNING", ss_name, owner, owner_id)
    auth = has_cert(ss, "AUTHENTICATION")
    if auth["status"] == "SAVED":
        say("-- register the authentication certificate")
        ss.put(f"/token-certificates/{auth['certificate_details']['hash']}/register", {"address": ss_name})
    wait(f"owner {owner_id} registered", lambda: client_status(ss, owner_id) == "REGISTERED", timeout=900)
    return ss


def management_services(cs, ss):
    say("== Management services on", MGMT_SS)
    cid = ensure_client(ss, *MGMT, register=False)
    if client_status(ss, cid) != "REGISTERED":
        try:
            ss.put(f"/clients/{q(cid)}/register")
        except ApiError:
            pass          # expected to fail before the provider is set, as in the workshop guide
        if client_status(ss, cid) != "REGISTERED":
            say("-- register", MGMT_SS, "as the management services' Security Server")
            try:
                cs.post("/management-services-configuration/register-provider",
                        {"security_server_id": f"{INSTANCE}:{owner_of(MGMT_SS)['class']}:{owner_of(MGMT_SS)['code']}:{MGMT_SS}"})
            except ApiError as e:
                if e.status != 409:
                    raise
        wait(f"{cid} registered", lambda: client_status(ss, cid) == "REGISTERED", timeout=900)
    conf = cs.get("/management-services-configuration")
    descs = ss.get(f"/clients/{q(cid)}/service-descriptions")
    if not descs:
        say("-- management services WSDL")
        ss.post(f"/clients/{q(cid)}/service-descriptions", {"type": "WSDL", "url": conf["wsdl_address"], "ignore_warnings": True})
        descs = ss.get(f"/clients/{q(cid)}/service-descriptions")
    d = descs[0]
    first = d["services"][0]
    if first["url"] != conf["services_address"]:
        ss.patch(f"/services/{q(first['id'])}", {"url": conf["services_address"], "timeout": 60, "ssl_auth": False,
                                                 "url_all": True, "ssl_auth_all": True, "ignore_warnings": True})
    if d.get("disabled"):
        ss.put(f"/service-descriptions/{d['id']}/enable")
    group = f"{INSTANCE}:security-server-owners"
    have = {s["id"] for s in ss.get(f"/clients/{q(cid)}/service-clients")}
    if group not in have:
        say("-- management services access for security server owners")
        ss.post(f"/clients/{q(cid)}/service-clients/{q(group)}/access-rights",
                {"items": [{"service_code": s["service_code"]} for s in d["services"]]})


def members_and_subsystems(ss_name, ss):
    say(f"== Members and subsystems on {ss_name}")
    owner = owner_of(ss_name)
    for m in members_by_ss()[ss_name]:
        mid = f"{INSTANCE}:{m['class']}:{m['code']}"
        if m is not owner:
            ensure_client(ss, m["class"], m["code"], register=False)
            order_cert(ss, "SIGNING", ss_name, m, mid)
            ensure_client(ss, m["class"], m["code"])
        for sub in m["subsystems"]:
            ensure_client(ss, m["class"], m["code"], sub["code"])


def wait_registered(ss_name, ss):
    for m in members_by_ss()[ss_name]:
        ids = [f"{INSTANCE}:{m['class']}:{m['code']}"] + [f"{INSTANCE}:{m['class']}:{m['code']}:{s['code']}" for s in m["subsystems"]]
        for cid in ids:
            wait(f"{cid} registered", lambda cid=cid: client_status(ss, cid) == "REGISTERED", timeout=900)


def services_and_rights(ss_name, ss):
    say(f"== Services and access rights on {ss_name}")
    for m in members_by_ss()[ss_name]:
        for sub in m["subsystems"]:
            cid = f"{INSTANCE}:{m['class']}:{m['code']}:{sub['code']}"
            c = find_client(ss, cid)
            if c.get("connection_type") != "HTTP":
                ss.patch(f"/clients/{q(cid)}", {"connection_type": "HTTP"})
            descs = ss.get(f"/clients/{q(cid)}/service-descriptions")
            for svc in sub["services"]:
                url = SERVICE_URLS[svc["base_url_env"]]
                d = next((d for d in descs if any(s["service_code"] == svc["code"] for s in d["services"])), None)
                if not d:
                    say("   REST service", f"{cid}:{svc['code']}", "->", url)
                    ss.post(f"/clients/{q(cid)}/service-descriptions",
                            {"type": "REST", "url": url, "rest_service_code": svc["code"], "ignore_warnings": True})
                    d = next(d for d in ss.get(f"/clients/{q(cid)}/service-descriptions")
                             if any(s["service_code"] == svc["code"] for s in d["services"]))
                if d.get("disabled"):
                    ss.put(f"/service-descriptions/{d['id']}/enable")
            sc_have = {s["id"] for s in ss.get(f"/clients/{q(cid)}/service-clients")}
            for right in CATALOG["access_rights"]:
                svc_path = right["service"].split("/")
                if svc_path[:3] != [m["class"], m["code"], sub["code"]]:
                    continue
                client = f"{INSTANCE}:" + right["client"].replace("/", ":")
                have = set()
                if client in sc_have:
                    have = {r["service_code"] for r in ss.get(f"/clients/{q(cid)}/service-clients/{q(client)}/access-rights")}
                if svc_path[3] not in have:
                    say("   access", client, "->", f"{cid}:{svc_path[3]}")
                    ss.post(f"/clients/{q(cid)}/service-clients/{q(client)}/access-rights",
                            {"items": [{"service_code": svc_path[3]}]})


def main():
    cs, anchor = central_server()
    servers = {name: security_server_base(name, port, anchor) for name, port in SECURITY_SERVERS.items()}
    management_services(cs, servers[MGMT_SS])
    for name, ss in servers.items():
        members_and_subsystems(name, ss)
    for name, ss in servers.items():
        wait_registered(name, ss)
    for name, ss in servers.items():
        services_and_rights(name, ss)
    say("\nDone. The exchange runs on X-Road instance", INSTANCE + ". Try:")
    say("  curl -H 'X-Road-Client: AB/GOV/SOS/PORTAL' http://localhost:1080/r1/AB/GOV/SOS/REGISTRY/registry/capabilities")
    say("  open http://localhost:8000")


if __name__ == "__main__":
    main()
