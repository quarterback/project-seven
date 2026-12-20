"""End-to-end scenarios against a running environment.

Starts the exchange, the five services and the filing API in separate processes with
a fresh synthetic seed in a temporary directory, then drives them over HTTP only.

    python3 -m pytest tests/ -q

To run the same scenarios against a stack that is already running (for example the X-Road one),
freshly seeded, set ABX_TEST_BASE:

    ABX_TEST_BASE=http://127.0.0.1:8000 ABX_TEST_EXCHANGE=http://127.0.0.1:1080 \
        ABX_TEST_EXCHANGE_LOCAL=http://127.0.0.1:2080 python3 -m pytest tests/ -q
"""
import httpx
import pytest

from conftest import EXCHANGE, EXCHANGE_LOCAL


def personas(c):
    return {p["person_id"]: p for p in c.get("/demo/personas").json()["personas"]}


def sign_in(c, pid):
    return {"Authorization": "Bearer " + c.post("/demo/sign-in", json={"person_id": pid}).json()["access_token"]}


def client_token(c, cid, secret):
    return {"Authorization": "Bearer " + c.post("/token", json={"client_id": cid, "client_secret": secret}).json()["access_token"]}


def parts(app):
    return {p["part"]: p for p in app["parts"]}


def test_search_by_name_location_status_and_identifier(env):
    c = env
    r = c.get("/businesses", params={"q": "Ortega Saddle"}).json()
    assert r["total"] == 1 and r["results"][0]["status"] == "delinquent"
    abi = r["results"][0]["abi"]
    assert c.get("/businesses", params={"q": abi}).json()["results"][0]["abi"] == abi
    in_place = c.get("/businesses", params={"place": "two-forks", "limit": 100}).json()
    assert in_place["total"] >= 30 and all(b["place_id"] == "two-forks" for b in in_place["results"])
    dissolved = c.get("/businesses", params={"status": "administratively_dissolved", "limit": 5}).json()
    assert dissolved["total"] > 100


def test_business_view_assembles_every_authority(env):
    c = env
    abi = personas(c)["P-100002"]["abi"]
    public = c.get(f"/businesses/{abi}").json()
    assert public["entity"]["status"] == "delinquent"
    assert public["local_registrations"][0]["status"] == "expired"
    assert public["tax"]["registered"] and "missing_returns" not in str(public["tax"])     # tax detail is private
    assert {s["service"] for s in public["sources"]} >= {"GOV/SOS/REGISTRY/registry", "GOV/DOR/TAX/tax",
                                                       "LOC/KETTLE-BUTTE/LICENSING/licensing"}
    owner = c.get(f"/businesses/{abi}", headers=sign_in(c, "P-100002")).json()
    assert owner["tax"]["standing"] == "delinquent"


def test_common_application_city(env):
    """Dana forms a bakery in Kettle Butte: state, revenue and city in one application; the city holds it for inspection."""
    c = env
    h = sign_in(c, "P-100001")
    plan = c.get("/requirements/new", params={"place_id": "kettle-butte", "entity_type": "llc", "activity": "food_service"}).json()
    assert [a["authority"] for a in plan["authorities"]] == ["Absaroka Secretary of State", "Absaroka Department of Revenue",
                                                              "City of Kettle Butte"]
    biz = {"legal_name": "Prairie Lantern Bakery LLC", "entity_type": "llc",
           "principal_address": {"line1": "215 Granary Street", "place_id": "kettle-butte", "zip": "57801"},
           "registered_agent": {"name": "Dana Whitaker", "line1": "215 Granary Street", "place_id": "kettle-butte", "zip": "57801"},
           "governors": [{"name": "Dana Whitaker", "role": "member"}], "activity": {"code": "food_service"},
           "contact": {"email": "dana@example.com"}, "employees": 3, "sells_taxable": True}
    a = c.post("/applications", headers=h, json={"business": biz, "local_fields": {}}).json()
    p = parts(a)
    assert p["sos"]["status"] == "approved" and a["abi"]
    assert p["dor"]["status"] == "approved"
    assert p["local"]["status"] == "requires_action"           # the city's own questions were not answered
    a = c.post(f"/applications/{a['application_id']}/resubmit", headers=h,
               json={"local_fields": {"employees_in_city": 3, "customers_visit": True}}).json()
    p = parts(a)
    assert p["sos"]["receipt"]["record"]["abi"] == a["abi"]     # not formed twice
    assert p["local"]["status"] == "pending" and a["status"] == "pending"
    review = p["local"]["receipt"]["record"]["review_id"]
    assert c.post(f"/demo/agencies/city/reviews/{review}/approve").status_code == 200
    view = c.get(f"/businesses/{a['abi']}").json()
    assert view["local_registrations"][0]["status"] == "active"
    assert view["entity"]["governors"][0]["name"] == "Dana Whitaker"
    me = c.get("/me", headers=h).json()
    assert a["abi"] in [b["abi"] for b in me["businesses"]]


def test_common_application_county_and_uncovered_place(env):
    c = env
    h = sign_in(c, "P-100001")
    base = {"entity_type": "llc", "governors": [{"name": "Dana Whitaker"}], "activity": {"code": "agriculture"},
            "employees": 0, "sells_taxable": False}
    county = dict(base, legal_name="Two Forks Hay LLC",
                  principal_address={"line1": "RR 2 Box 40", "place_id": "two-forks", "zip": "57805"},
                  registered_agent={"name": "Dana Whitaker", "line1": "RR 2 Box 40", "place_id": "two-forks", "zip": "57805"})
    a = c.post("/applications", headers=h, json={"business": county,
                                                 "local_fields": {"operated_from_residence": True, "daily_road_traffic": False}}).json()
    p = parts(a)
    assert a["status"] == "complete"
    assert p["local"]["authority"] == "Kettle Butte County" and p["local"]["receipt"]["record"]["license_no"].startswith("KBC")
    assert p["dor"]["receipt"]["messages"][0].startswith("No tax account is needed")
    # Same ZIP code, different city, not on the exchange.
    other = dict(base, legal_name="Haywell Hay LLC",
                 principal_address={"line1": "10 Sage Road", "place_id": "haywell", "zip": "57805"},
                 registered_agent={"name": "Dana Whitaker", "line1": "10 Sage Road", "place_id": "haywell", "zip": "57805"})
    a = c.post("/applications", headers=h, json={"business": other}).json()
    assert parts(a)["local"]["status"] == "not_available" and a["status"] == "complete"
    assert "City of Haywell" in parts(a)["local"]["authority"]


def test_zip4_routes_an_address_to_its_local_authority(env):
    """57805 serves Two Forks (unincorporated, county license) and Haywell (a city not on the exchange).
    The five-digit ZIP cannot say which; the ZIP+4 can."""
    c = env
    places = c.get("/places", params={"q": "57805", "limit": 50}).json()["results"]
    by_id = {p["place_id"]: p for p in places}
    assert {"two-forks", "haywell"} <= set(by_id)
    tf_low = by_id["two-forks"]["zip4"]["57805"][0]
    hw_low = by_id["haywell"]["zip4"]["57805"][0]
    r = c.get("/addresses/resolve", params={"zip": f"57805-{tf_low}"}).json()
    assert r["place"]["place_id"] == "two-forks" and r["local_authority"]["name"] == "Kettle Butte County"
    r = c.get("/addresses/resolve", params={"zip": f"57805-{hw_low}"}).json()
    assert r["place"]["place_id"] == "haywell" and r["local_authority"]["on_exchange"] is False
    amb = c.get("/addresses/resolve", params={"zip": "57805"})
    assert amb.status_code == 422 and amb.json()["detail"]["type"] == "AmbiguousAddress"
    assert c.get("/places", params={"q": f"57805-{tf_low}"}).json()["results"][0]["place_id"] == "two-forks"

    # An application with only a ZIP+4 goes to the county; no place id needed.
    h = sign_in(c, "P-100001")
    addr = {"line1": "3 Grain Elevator Road", "zip": f"57805-{tf_low}"}
    biz = {"legal_name": "Elevator Road Welding LLC", "entity_type": "llc", "governors": [{"name": "Dana Whitaker"}],
           "activity": {"code": "construction"}, "employees": 0, "sells_taxable": False,
           "principal_address": addr, "registered_agent": {"name": "Dana Whitaker", **addr}}
    a = c.post("/applications", headers=h, json={"business": biz,
                                                 "local_fields": {"operated_from_residence": False, "daily_road_traffic": False}}).json()
    assert parts(a)["local"]["authority"] == "Kettle Butte County", a
    assert a["business"]["principal_address"]["place_id"] == "two-forks"
    entity = c.get(f"/businesses/{a['abi']}").json()["entity"]
    assert entity["zip"] == f"57805-{tf_low}" and entity["place_id"] == "two-forks"

    # A ZIP+4 that belongs to another place is refused before anything is sent.
    bad = dict(biz, legal_name="Mismatch LLC", principal_address={**addr, "place_id": "haywell"})
    r = c.post("/applications", headers=h, json={"business": bad})
    assert r.status_code == 422 and "Two Forks" in r.json()["detail"]["message"]


def test_name_conflict_is_the_registry_decision(env):
    c = env
    h = sign_in(c, "P-100001")
    biz = {"legal_name": "Ortega Saddle & Tack, L.L.C.", "entity_type": "llc",
           "principal_address": {"line1": "1 Main Street", "place_id": "kettle-butte", "zip": "57801"},
           "registered_agent": {"name": "Dana Whitaker", "line1": "1 Main Street", "place_id": "kettle-butte", "zip": "57801"},
           "governors": [{"name": "Dana Whitaker"}], "activity": {"code": "retail"}}
    a = c.post("/applications", headers=h, json={"business": biz}).json()
    assert parts(a)["sos"]["status"] == "requires_action" and parts(a)["dor"]["status"] == "skipped"


def test_renewal_across_three_authorities(env):
    """Luis: delinquent annual report, two missing sales tax returns and an expired city license, in one filing."""
    c = env
    abi = personas(c)["P-100002"]["abi"]
    h = sign_in(c, "P-100002")
    req = c.get(f"/businesses/{abi}/requirements", headers=h).json()
    assert {i["authority"] for i in req["requirements"]} == {"Absaroka Secretary of State", "Absaroka Department of Revenue",
                                                               "City of Kettle Butte"}
    f = c.post(f"/businesses/{abi}/filings", headers=h,
               json={"updates": {"contact": {"email": "luis@example.com"}, "employees": 4}}).json()
    assert f["status"] == "complete", f
    view = c.get(f"/businesses/{abi}", headers=h).json()
    assert view["entity"]["status"] == "active"
    assert view["tax"]["standing"] == "current"
    assert view["local_registrations"][0]["status"] == "active" and view["local_registrations"][0]["expires_on"] == "2027-12-31"   # renewed inside the window: next year too
    assert c.get(f"/businesses/{abi}/requirements", headers=h).json()["requirements"] == []


def test_reinstatement_state_and_county(env):
    """June: dissolved by the state; county registration lapsed. State status and county status stay separate."""
    c = env
    abi = personas(c)["P-100003"]["abi"]
    h = sign_in(c, "P-100003")
    view = c.get(f"/businesses/{abi}", headers=h).json()
    assert view["entity"]["status"] == "administratively_dissolved"
    assert view["local_registrations"][0]["status"] == "expired"
    # Without confirming the registered agent the Secretary of State asks for it, and nothing local is sent.
    f = c.post(f"/businesses/{abi}/filings", headers=h, json={}).json()
    p = parts(f)
    assert p["sos.reinstatement"]["status"] == "requires_action"
    assert f["status"] == "action_required"
    f = c.post(f"/businesses/{abi}/filings", headers=h, json={"registered_agent_confirmed": True}).json()
    assert f["kind"] == "reinstatement" and f["status"] == "complete", f
    view = c.get(f"/businesses/{abi}", headers=h).json()
    assert view["entity"]["status"] == "active"
    assert view["local_registrations"][0]["status"] == "active"
    assert any(h["kind"] == "administrative_dissolution" for h in view["entity"]["history"])


def test_delegated_filing_by_third_party_software(env):
    """Mercer Bookkeeping, holding Grace's grant, finds and files what is due, over the same API."""
    c = env
    abi = personas(c)["P-100005"]["abi"]
    h = client_token(c, "mercer-bookkeeping", "demo-mercer-secret")
    grants = c.get("/grants", headers=h).json()["grants"]
    assert [g["principal"] for g in grants] == [f"business:{abi}"]
    req = c.get(f"/businesses/{abi}/requirements", headers=h).json()
    assert req["authority_basis"] == "grant"
    ids = [i["id"] for i in req["requirements"]]
    assert any(i.startswith("city.renew") for i in ids) and "sos.annual_report_due" in ids
    prepared = c.post(f"/businesses/{abi}/filings", headers=h, json={"submit": False}).json()
    assert prepared["status"] == "prepared"
    done = c.post(f"/filings/{prepared['application_id']}/submit", headers=h).json()
    assert done["status"] == "complete", done
    assert all(p["receipt"]["actor"] == "client:mercer-bookkeeping" and p["receipt"]["grant"] for p in done["parts"])
    # The authorities themselves checked the grant, not just the gateway.
    events = c.get(f"/transactions/{done['correlation']}").json()["events"]
    asked = {e["participant"] for e in events if e["kind"] == "sent" and e["service"] == "GOV/SOS/AUTHORITY/grants"}
    assert {"sos", "dor", "city"} <= asked


def test_software_registers_a_business_for_a_founder(env):
    """A founder authorizes filing software to form a business. The grant names the founder, because the business
    does not exist yet; it carries to that one new business for the actions it lists, and to nothing else."""
    c = env
    dana = sign_in(c, "P-100001")
    g = c.post("/grants", headers=dana, json={"principal": "person:P-100001", "client_id": "prairie-filing",
                                               "actions": ["business.form", "tax.register", "license.apply"], "days": 30}).json()
    prairie = client_token(c, "prairie-filing", "demo-prairie-secret")
    body = {"on_behalf_of": "person:P-100001", "local_fields": {"operated_from_residence": False, "daily_road_traffic": True},
            "business": {"legal_name": "Two Forks Feed and Seed LLC", "entity_type": "llc",
                         "principal_address": {"line1": "14 Rail Spur Road", "place_id": "two-forks", "zip": "57805"},
                         "registered_agent": {"name": "Dana Whitaker", "line1": "14 Rail Spur Road", "place_id": "two-forks", "zip": "57805"},
                         "governors": [{"name": "Dana Whitaker", "role": "member", "person_id": "P-100001"}],
                         "activity": {"code": "agriculture"}, "employees": 2, "sells_taxable": True}}
    app = c.post("/applications", headers=prairie, json=body).json()
    assert app["actor"] == "client:prairie-filing" and app["principal"] == "person:P-100001"
    assert app["status"] in ("complete", "pending"), app["parts"]       # the county reviews daily road traffic
    assert all(p["status"] in ("approved", "pending") for p in app["parts"])
    assert {p["receipt"]["grant"] for p in app["parts"]} == {g["grant_id"]}
    abi = app["abi"]
    # The grant did not list annual reports, so the authority register will not let the software file one.
    def verify(principal, action):
        return httpx.get(f"{EXCHANGE}/r1/AB/GOV/SOS/AUTHORITY/grants/verify", headers={"X-Road-Client": "AB/GOV/DOR/TAX"},
                         params={"principal": principal, "actor": "client:prairie-filing", "action": action}).json()
    assert verify(f"business:{abi}", "tax.register")["basis"] == "formation_grant"
    assert verify(f"business:{abi}", "annual_report.file")["allowed"] is False
    # Nor does it reach Dana's other businesses: only the one formed under it.
    other = c.post("/applications", headers=dana, json={**body, "on_behalf_of": None,
                                                        "business": {**body["business"], "legal_name": "Dana Second Venture LLC"}}).json()
    assert c.get(f"/businesses/{other['abi']}/requirements", headers=prairie).status_code == 403


def test_software_without_a_grant_is_refused(env):
    c = env
    abi = personas(c)["P-100004"]["abi"]
    h = client_token(c, "prairie-filing", "demo-prairie-secret")
    r = c.get(f"/businesses/{abi}/requirements", headers=h)
    assert r.status_code == 403


def test_owner_grants_and_revokes(env):
    c = env
    abi = personas(c)["P-100004"]["abi"]
    owner = sign_in(c, "P-100004")
    g = c.post("/grants", headers=owner, json={"principal": f"business:{abi}", "client_id": "prairie-filing",
                                               "actions": ["annual_report.file"], "days": 30}).json()
    assert g["active"]
    h = client_token(c, "prairie-filing", "demo-prairie-secret")
    f = c.post(f"/businesses/{abi}/filings", headers=h, json={}).json()
    assert f["status"] == "complete"
    c.post(f"/grants/{g['grant_id']}/revoke", headers=owner)
    assert c.get(f"/businesses/{abi}/requirements", headers=h).status_code == 403
    # Someone who is not a governor cannot grant authority over the business.
    other = sign_in(c, "P-100001")
    r = c.post("/grants", headers=other, json={"principal": f"business:{abi}", "client_id": "prairie-filing",
                                               "actions": ["annual_report.file"]})
    assert r.status_code == 403


def test_exchange_enforces_access_rights():
    """The county may read the registry but may not call Revenue."""
    from abx.common import Exchange, ExchangeError
    county = Exchange("test", "LOC/KETTLE-BUTTE-COUNTY/LICENSING")
    county.base = EXCHANGE_LOCAL          # the county's own Security Server, or the router
    with pytest.raises(ExchangeError) as e:
        county.get("GOV/DOR/TAX/tax", "/capabilities")
    # The router returns the fault exactly as X-Road 7.8 does.
    assert e.value.status == 500 and e.value.body["type"] == "server.serverproxy.access_denied"


# --- The portal's front door -----------------------------------------------------------------

def site(c, path):
    return httpx.get(str(c.base_url).replace("/api/v1", "").rstrip("/") + path, follow_redirects=False, timeout=30)


def test_site_address_serves_the_real_portal_with_the_guide(env):
    """The bare address is the portal itself. It must not send visitors to a separate demonstration page."""
    r = site(env, "/")
    assert r.status_code == 200
    assert 'id="app"' in r.text and "/static/guide.js" in r.text
    assert "location.replace" not in r.text
    guide = site(env, "/static/guide.js")
    assert guide.status_code == 200 and "const GUIDE = [" in guide.text and "const DECISIONS = {" in guide.text


def test_browsers_fetch_current_files_after_a_deploy(env):
    """A browser that kept an old stylesheet showed the new page unstyled. Each file's address carries a version
    that changes with the files, and nothing is reused without checking."""
    import re
    r = site(env, "/")
    assert r.headers["cache-control"] == "no-cache"
    for name in ("tokens.css", "app.css", "app.js", "guide.js", "service-demos.js"):
        assert re.search(rf'"/static/{re.escape(name)}\?v=[0-9a-f]{{10}}"', r.text), name
    assert site(env, "/static/app.css").headers["cache-control"] == "no-cache"


@pytest.mark.parametrize("old", ["/demo", "/demo/", "/demo/index.html"])
def test_old_demo_address_opens_the_guided_demo(env, old):
    r = site(env, old)
    assert r.status_code in (302, 307) and r.headers["location"] == "/#/guide"


@pytest.mark.parametrize("path", ["/demo/briefing.html", "/demo/briefing.md", "/demo/architecture.json", "/llms.txt", "/architecture.json"])
def test_briefing_resources_still_served(env, path):
    r = site(env, path)
    assert r.status_code == 200 and "index.html" not in r.text and "#/tour" not in r.text
