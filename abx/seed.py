"""Build the synthetic records each agency starts with.

    python3 -m abx.seed            # (re)build var/ from scratch

Every agency's records go into that agency's own database, as if each had kept its
own files for years. The registry is statewide; tax accounts follow from each
business's activity; local licenses exist only where a local government is on the
exchange (the City of Kettle Butte and unincorporated Kettle Butte County).

Five demonstration people get businesses in known states relative to the demo
clock, so each scenario works whatever the date. All names, people, businesses
and numbers are synthetic. Email addresses use example.com.
"""
import calendar
import json
import random
import shutil
from datetime import date, timedelta

from pathlib import Path

from .common import ABSAROKA, DATA, PLACES, abi_check_digit, example_zip4, today

TYPE_LABELS = {k: v["label"].lower() for k, v in json.loads(
    (Path(__file__).parent / "rules" / "sos.json").read_text())["entity_types"].items()}

SEED = "absaroka-business-exchange-0.1"
ENTITY_COUNT = 6000
TWO_FORKS_EXTRA = 35

FIRST = ["James", "Mary", "Robert", "Patricia", "John", "Jennifer", "Michael", "Linda", "David", "Elizabeth", "William",
         "Barbara", "Richard", "Susan", "Joseph", "Jessica", "Thomas", "Sarah", "Carlos", "Karen", "Daniel", "Lisa", "Matthew",
         "Nancy", "Anthony", "Sandra", "Mark", "Ashley", "Steven", "Emily", "Andrew", "Donna", "Joshua", "Michelle", "Kevin",
         "Carol", "Brian", "Amanda", "Maria", "Melissa", "Juan", "Deborah", "Ryan", "Stephanie", "Jacob", "Rebecca", "Gary",
         "Laura", "Nicholas", "Helen", "Eric", "Sharon", "Jonathan", "Cynthia", "Larry", "Kathleen", "Justin", "Amy", "Scott",
         "Angela", "Rosa", "Anna", "Benjamin", "Ruth", "Samuel", "Brenda", "Gregory", "Pamela", "Alexander", "Nicole", "Wyatt",
         "Hannah", "Tyler", "Megan", "Nathan", "Olivia", "Ethan", "Abigail", "Mei", "Wei", "Lakota", "Winona", "Ahmed", "Fatima",
         "Tran", "Hoa", "Ingrid", "Lars", "Olga", "Pavel", "Esperanza", "Guadalupe", "Kenji", "Aiyana", "Dakota", "Shawn"]
LAST = ["Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis", "Rodriguez", "Martinez", "Hernandez",
        "Lopez", "Wilson", "Anderson", "Thomas", "Taylor", "Moore", "Jackson", "Martin", "Lee", "Thompson", "White", "Harris",
        "Clark", "Lewis", "Robinson", "Walker", "Young", "Allen", "King", "Wright", "Scott", "Torres", "Nguyen", "Hill",
        "Flores", "Green", "Adams", "Nelson", "Baker", "Hall", "Rivera", "Campbell", "Mitchell", "Carter", "Roberts", "Olson",
        "Hanson", "Larson", "Peterson", "Swanson", "Lindgren", "Schmidt", "Schneider", "Becker", "Wagner", "Hoffman", "Novak",
        "Kowalski", "Dvorak", "Yellowhorse", "Two Bulls", "Redcloud", "Begay", "Tran", "Pham", "Chen", "Wang", "Kim", "Patel",
        "Okafor", "Haddad", "Mendoza", "Castillo", "Vega", "Reyes", "Morgan", "Reed", "Cook", "Bell", "Murphy", "Bailey",
        "Cooper", "Howard", "Ward", "Cox", "Brooks", "Gray", "James", "Bennett", "Wood", "Barnes", "Ross", "Henderson", "Jenkins"]
NATURE = ["Prairie", "Bluestem", "Coulee", "High Plains", "Cottonwood", "Juniper", "Sagebrush", "Meadowlark", "Antelope",
          "Buffalo Grass", "Chokecherry", "Red Butte", "Badger Creek", "Cedar Draw", "Sandhill", "Windbreak", "Granary",
          "Railroad", "Sod House", "Big Sky", "Northwind", "Lone Tree", "Kettle", "Willow Bend", "Ironwood", "Flint Hills"]
KINDS = {
    "retail": ["Mercantile", "General Store", "Hardware", "Outfitters", "Supply", "Boutique", "Market", "Feed and Seed"],
    "food_service": ["Cafe", "Diner", "Bakery", "Grill", "Kitchen", "Coffee House", "Pizza", "Taqueria"],
    "alcohol": ["Brewing", "Taproom", "Saloon", "Spirits", "Wine and Spirits"],
    "tobacco_vape": ["Smoke Shop", "Vapor"],
    "fuel": ["Fuel Stop", "Petroleum", "Travel Center"],
    "construction": ["Construction", "Builders", "Roofing", "Concrete", "Excavation", "Electric", "Plumbing"],
    "professional": ["Accounting", "Consulting", "Law Office", "Engineering", "Design", "Insurance", "Surveying"],
    "personal_care": ["Salon", "Barber Shop", "Day Spa", "Nail Studio"],
    "auto_repair": ["Auto Repair", "Body Shop", "Tire and Lube", "Diesel"],
    "agriculture": ["Ranch", "Farms", "Cattle Co.", "Grain", "Custom Harvesting", "Seed"],
    "lodging": ["Motel", "Inn", "Lodge", "Cabins"],
    "manufacturing": ["Welding", "Fabrication", "Woodworks", "Machine", "Printing"],
    "transport": ["Trucking", "Freight", "Hauling", "Courier"],
    "health": ["Family Clinic", "Dental", "Physical Therapy", "Chiropractic", "Vision"],
    "child_care": ["Child Care", "Learning Center", "Preschool"],
    "home_services": ["Cleaning", "Landscaping", "Handyman", "Lawn Care", "Pest Control"],
    "online": ["Online", "Digital", "Web Studio"],
    "other": ["Enterprises", "Holdings", "Services", "Ventures"],
}
ACTIVITY_WEIGHTS = {"retail": 13, "food_service": 9, "alcohol": 2, "tobacco_vape": 1, "fuel": 2, "construction": 12,
                    "professional": 14, "personal_care": 5, "auto_repair": 4, "agriculture": 9, "lodging": 2,
                    "manufacturing": 3, "transport": 5, "health": 4, "child_care": 2, "home_services": 7, "online": 3, "other": 3}
TYPE_WEIGHTS = {"llc": 62, "corporation": 14, "nonprofit": 7, "lp": 2, "trade_name": 15}
SUFFIX = {"llc": "LLC", "corporation": "Inc.", "lp": "LP", "nonprofit": "", "trade_name": ""}
SELLS = {"retail": .95, "food_service": .98, "alcohol": .98, "tobacco_vape": 1, "fuel": 1, "lodging": .95, "auto_repair": .85,
         "manufacturing": .6, "online": .7, "personal_care": .7, "construction": .4, "agriculture": .3, "home_services": .5}
STREETS, SUFFIXES = ABSAROKA["streets"]["names"], ABSAROKA["streets"]["suffixes"]

CLIENTS = [
    {"client_id": "mercer-bookkeeping", "client_secret": "demo-mercer-secret", "name": "Mercer Bookkeeping",
     "description": "Bookkeeping and filing for small businesses. Files annual reports, tax returns and license renewals for clients."},
    {"client_id": "prairie-filing", "client_secret": "demo-prairie-secret", "name": "Prairie Filing Service",
     "description": "Registered agent and business formation service."},
    {"client_id": "plainsware-payroll", "client_secret": "demo-plainsware-secret", "name": "Plainsware Payroll",
     "description": "Payroll software that files employer withholding returns."},
    {"client_id": "kestrel-assistant", "client_secret": "demo-kestrel-secret", "name": "Kestrel Assistant", "kind": "agent",
     "description": "An AI agent an owner connects to their assistant. It reaches the exchange through the Absaroka MCP server "
                    "and files only what the owner's grant covers."},
]


def last_day(y, m):
    return date(y, m, calendar.monthrange(y, m)[1])


def quarter_of(d):
    return d.year, (d.month - 1) // 3 + 1


def prev_q(y, q, n=1):
    for _ in range(n):
        y, q = (y - 1, 4) if q == 1 else (y, q - 1)
    return y, q


def last_due_quarter(on):
    """The latest quarter whose return is already due (due the last day of the following month)."""
    y, q = prev_q(*quarter_of(on))
    end_month = q * 3 + 1
    due = last_day(y + (end_month > 12), end_month - 12 if end_month > 12 else end_month)
    return (y, q) if due < on else prev_q(y, q)


class Seeder:
    def __init__(self):
        self.rng = random.Random(SEED)
        self.on = today()
        self.abis, self.names, self.people = set(), set(), {}
        self.entities, self.governors, self.reports, self.filings = [], [], [], []
        self.accounts, self.licenses, self.city_events, self.county, self.county_hist = [], [], [], [], []
        self.reviews_city, self.pendq = [], []
        self.next_person = 200000
        self.city_no, self.county_no = 1000, 100

    # identities ------------------------------------------------------------------
    def abi(self):
        while True:
            digits = f"{self.rng.randrange(1000000, 9999999)}"
            c = abi_check_digit(digits)
            if c is not None and f"{digits}-{c}" not in self.abis:
                self.abis.add(f"{digits}-{c}")
                return f"{digits}-{c}"

    def person(self, name=None, pid=None):
        pid = pid or f"P-{self.next_person}"
        self.next_person += 1
        name = name or f"{self.rng.choice(FIRST)} {self.rng.choice(LAST)}"
        self.people[pid] = name
        return pid, name

    def business_name(self, activity, etype):
        r = self.rng
        for _ in range(50):
            pick = r.random()
            base = r.choice(NATURE) if pick < 0.5 else (r.choice(LAST) if pick < 0.85 else f"{r.choice(LAST)} and {r.choice(LAST)}")
            name = f"{base} {r.choice(KINDS[activity])}"
            if etype == "nonprofit":
                name = f"{base} {r.choice(['Community Foundation', 'Historical Society', 'Food Pantry', 'Arts Council', 'Rodeo Association', 'Youth League'])}"
            full = (name + " " + SUFFIX[etype]).strip() if SUFFIX[etype] and not name.endswith("Co.") else name
            if etype == "corporation" and name.endswith("Co."):
                full = name
            if full.lower() not in self.names:
                self.names.add(full.lower())
                return full
        raise RuntimeError("ran out of names")

    def street(self, place_id):
        return f"{self.rng.randrange(100, 4999)} {self.rng.choice(STREETS)} {self.rng.choice(SUFFIXES)}"

    # one business -------------------------------------------------------------------
    def add(self, place_id, activity=None, etype=None, name=None, formed=None, filed=None, owner=None, employees=None,
            sells=None, missing_returns=0, close_tax=False):
        r = self.rng
        activity = activity or r.choices(list(ACTIVITY_WEIGHTS), weights=ACTIVITY_WEIGHTS.values())[0]
        etype = etype or r.choices(list(TYPE_WEIGHTS), weights=TYPE_WEIGHTS.values())[0]
        name = name or self.business_name(activity, etype)
        self.names.add(name.lower())
        abi = self.abi()
        p = PLACES[place_id]
        if formed is None:
            days = int((r.random() ** 1.7) * (self.on - date(1988, 1, 1)).days)
            formed = self.on - timedelta(days=max(20, days))
        if owner:
            govs = [owner]
        else:
            govs = [self.person() for _ in range(r.choices([1, 2, 3], weights=[60, 30, 10])[0])]
        roles = {"llc": "member", "corporation": "director", "nonprofit": "director", "lp": "partner", "trade_name": "owner"}
        for pid, pname in govs:
            self.governors.append((abi, pid, pname, roles[etype], None))
        agent = govs[0][1] if r.random() < 0.7 else r.choice(["Absaroka Registered Agents LLC", "Capitol Agent Services Inc.",
                                                              "High Plains Corporate Agents LLC"])
        agent_place = place_id if agent == govs[0][1] else "kettle-butte"
        line1 = self.street(place_id)
        zip_code = example_zip4(r.choice(p["zips"]), place_id, abi)
        email = govs[0][1].lower().replace(" ", ".") + "@example.com"
        self.entities.append((abi, name, etype, formed.isoformat(), place_id, p["county"], line1, zip_code, agent,
                              line1 if agent_place == place_id else f"{r.randrange(100, 999)} Capitol Avenue",
                              agent_place, zip_code if agent_place == place_id else example_zip4("57801", "kettle-butte", "agent-" + abi), activity, KINDS[activity][0],
                              email, f"(238) {p['phone_exchange']}-{r.randrange(1000, 9999)}"))
        # Annual reports: every due year up to `filed` (inclusive) is on file.
        if filed is None:
            filed = self.on.year
            roll = r.random()
            if roll < 0.10:
                filed = self.on.year - r.choice([1, 1, 2, 2, 3, 4, 6, 8])        # administratively dissolved, mostly reinstatable
            elif roll < 0.22:
                filed = self.on.year - 1                                          # delinquent if this year's is already due
        for y in range(formed.year + 1, filed + 1):
            due = last_day(y, formed.month)
            if due < self.on or y == filed:
                if due < self.on or r.random() < 0.3:     # a few file early inside the window
                    self.reports.append((abi, y, (due - timedelta(days=r.randrange(0, 60))).isoformat()))
        self.filings.append((f"sos-seed-{len(self.filings)}", abi, "formation", formed.isoformat(), 0,
                             f"Formed as a {TYPE_LABELS[etype]}", None, None, None, None))
        # Tax accounts.
        sells = sells if sells is not None else (r.random() < SELLS.get(activity, .2) and etype != "nonprofit")
        employees = employees if employees is not None else (r.choice([0, 0, 0, 1, 2, 3, 4, 6, 9, 14, 25, 60]) if etype != "trade_name" else r.choice([0, 0, 1]))
        lq = last_due_quarter(self.on)
        dissolved = filed < self.on.year - 1 or (filed == self.on.year - 1 and last_day(self.on.year, formed.month) + timedelta(days=180) < self.on)
        for kind, wanted in (("sales", sells), ("withholding", employees > 0)):
            if not wanted:
                continue
            miss = missing_returns
            status, closed = "open", None
            if not miss:
                if dissolved and r.random() < 0.5:
                    status, closed = "closed", (self.on - timedelta(days=r.randrange(30, 900))).isoformat()
                elif dissolved or r.random() < 0.05:
                    miss = r.randrange(1, 4)
            if close_tax:
                status, closed = "closed", formed.isoformat()
            through = prev_q(*lq, miss)
            opened = formed + timedelta(days=r.randrange(3, 40))
            if quarter_of(opened) > through:
                through = None
            self.accounts.append((f"dor-{abi[:7]}{kind[0]}", abi, kind, opened.isoformat(), status,
                                  f"{through[0]}-Q{through[1]}" if through else None, closed))
        return abi, govs, employees, activity, dissolved, formed

    # local records ---------------------------------------------------------------------
    def city_license(self, abi, name, place_line, zip_code, activity, employees, expires, status="active"):
        self.city_no += 1
        no = f"KB-BL-{self.city_no:06d}"
        fee = 4000 if employees <= 5 else (9000 if employees <= 20 else 20000)
        first = (date.fromisoformat(expires) - timedelta(days=365 * self.rng.randrange(1, 8))).isoformat()
        self.licenses.append((no, abi, name, place_line, zip_code, activity, employees, int(self.rng.random() < 0.6), None,
                              first if status == "active" else None, expires if status == "active" else None, status, fee))
        self.city_events.append((no, first, "License issued", fee, None, None))
        return no

    def county_reg(self, abi, name, line1, zip_code, activity, expires, home, traffic, status="A"):
        from .services.county_legacy import SIC
        self.county_no += 1
        no = f"KBC{self.county_no:06d}"
        fee = "0010.00" if home else "0025.00"
        orig = (expires - timedelta(days=365 * self.rng.randrange(1, 12))).strftime("%Y%m%d")
        self.county.append((no, abi, name.upper()[:30], line1.upper()[:30], "TWO FORKS", zip_code[:5], SIC.get(activity, "ZZ"),
                            "Y" if home else "N", "Y" if traffic else "N", None, status,
                            orig if status == "A" else None, expires.strftime("%Y%m%d") if status == "A" else None, fee))
        self.county_hist.append((no, orig, "NEW", fee, "CONVERTED FROM CARD FILE" if orig < "20000101" else ""))
        return no

    # the whole state ---------------------------------------------------------------------
    def build(self):
        r = self.rng
        places = [p for p in ABSAROKA["places"]]
        weights = [p["population"] ** 0.9 for p in places]
        for _ in range(ENTITY_COUNT):
            p = r.choices(places, weights=weights)[0]
            self.add(p["id"])
        for _ in range(TWO_FORKS_EXTRA):
            self.add("two-forks", activity=r.choice(["agriculture", "agriculture", "construction", "auto_repair",
                                                      "home_services", "transport", "manufacturing", "retail", "lodging"]))
        self.personas()
        self.local_records()

    def personas(self):
        on, r = self.on, self.rng
        lq = last_due_quarter(on)
        self.featured = []

        def persona(pid, name, story, abi=None):
            self.person(name, pid)
            self.featured.append({"person_id": pid, "name": name, "story": story, "abi": abi})

        # 1. A founder with no business yet.
        persona("P-100001", "Dana Whitaker",
                "Starting Prairie Lantern Bakery in Kettle Butte. Registers with the state, the Department of Revenue and the city in one application.")

        # 2. Delinquent at the state, behind on tax returns, city license expired.
        back = on - timedelta(days=75)
        formed = date(back.year - 6, back.month, 10)
        self.person("Luis Ortega", "P-100002")
        abi, *_ = self.add("kettle-butte", activity="retail", etype="llc", name="Ortega Saddle and Tack LLC", formed=formed,
                           filed=back.year - 1, owner=("P-100002", "Luis Ortega"), employees=0, sells=True, missing_returns=2)
        self.special = {"ortega": abi}
        self.featured.append({"person_id": "P-100002", "name": "Luis Ortega", "abi": abi,
                              "story": "Ortega Saddle and Tack in Kettle Butte is delinquent with the state, two sales tax returns behind and its city license expired. One renewal clears all three."})

        # 3. Administratively dissolved, rural, county registration lapsed.
        back = on - timedelta(days=240)
        formed = date(back.year - 4, back.month, 3)
        self.person("June Albrecht", "P-100003")
        abi, *_ = self.add("two-forks", activity="manufacturing", etype="corporation", name="High Plains Welding Inc.",
                           formed=formed, filed=back.year - 1, owner=("P-100003", "June Albrecht"), employees=4, sells=False,
                           missing_returns=2)
        self.special["albrecht"] = abi
        self.featured.append({"person_id": "P-100003", "name": "June Albrecht", "abi": abi,
                              "story": "High Plains Welding in Two Forks was administratively dissolved by the state. Reinstating it also takes two withholding returns and a lapsed county registration."})

        # 4. Active, in a city that is not on the exchange.
        ahead = on + timedelta(days=40)
        formed = date(ahead.year - 4, ahead.month, 5)
        self.person("Marcus Bell", "P-100004")
        abi, *_ = self.add("halvorsen", activity="agriculture", etype="corporation", name="Bell Prairie Seed Co.",
                           formed=formed, filed=ahead.year - 1, owner=("P-100004", "Marcus Bell"), employees=0, sells=False)
        self.special["bell"] = abi
        self.featured.append({"person_id": "P-100004", "name": "Marcus Bell", "abi": abi,
                              "story": "Bell Prairie Seed in Halvorsen is in good standing. Its annual report is due soon. Halvorsen is not on the exchange, so its local license stays outside."})

        # 5. Active, everything coming due at once; her bookkeeper already holds a grant.
        self.person("Grace Lindqvist", "P-100005")
        abi, *_ = self.add("kettle-butte", activity="professional", etype="llc", name="Lindqvist Bookbinding LLC",
                           formed=date(ahead.year - 3, ahead.month, 12), filed=ahead.year - 1,
                           owner=("P-100005", "Grace Lindqvist"), employees=0, sells=True, missing_returns=1)
        self.special["lindqvist"] = abi
        self.featured.append({"person_id": "P-100005", "name": "Grace Lindqvist", "abi": abi,
                              "story": "Lindqvist Bookbinding in Kettle Butte has an annual report and a city license renewal coming due and one sales tax return overdue. Grace has authorized Mercer Bookkeeping to handle them."})

        # 6. The same situation, handled by an AI agent whose grant leaves tax returns with the owner.
        self.person("Teresa Holm", "P-100006")
        abi, *_ = self.add("kettle-butte", activity="retail", etype="llc", name="Holm Prairie Books LLC",
                           formed=date(ahead.year - 5, ahead.month, 20), filed=ahead.year - 1,
                           owner=("P-100006", "Teresa Holm"), employees=1, sells=True, missing_returns=1)
        self.special["holm"] = abi
        self.featured.append({"person_id": "P-100006", "name": "Teresa Holm", "abi": abi,
                              "story": "Holm Prairie Books in Kettle Butte has the same mix coming due. Teresa has authorized Kestrel Assistant, an AI agent, to file the annual report and renew the city license, but kept tax returns for herself."})

    def local_records(self):
        on, r = self.on, self.rng
        ent = {e[0]: e for e in self.entities}
        dissolved = {}
        filed = {}
        for abi, y, _ in self.reports:
            filed.setdefault(abi, set()).add(y)
        for e in self.entities:
            abi, formed, month = e[0], date.fromisoformat(e[3]), date.fromisoformat(e[3]).month
            y, overdue = formed.year + 1, None
            while last_day(y, month) < on:
                if y not in filed.get(abi, set()):
                    overdue = last_day(y, month)
                    break
                y += 1
            dissolved[abi] = bool(overdue and overdue + timedelta(days=180) <= on)
        current_term = f"{on.year}-12-31"
        last_term = f"{on.year - 1}-12-31"
        county_term = date(on.year if on < date(on.year, 7, 1) else on.year + 1, 6, 30)
        county_last = date(county_term.year - 1, 6, 30)
        for e in self.entities:
            abi, name, place, line1, zip_code, activity = e[0], e[1], e[4], e[6], e[7], e[12]
            if abi in self.special.values():
                continue
            if place == "kettle-butte" and r.random() < 0.85:
                emp = r.choice([0, 1, 2, 3, 5, 8, 12, 30])
                if dissolved[abi]:
                    self.city_license(abi, name, line1, zip_code, activity, emp, last_term)
                else:
                    self.city_license(abi, name, line1, zip_code, activity, emp, current_term if r.random() < 0.9 else last_term)
            if place == "two-forks" and r.random() < 0.9:
                home = r.random() < 0.5
                term = county_last if dissolved[abi] or r.random() < 0.12 else county_term
                self.county_reg(abi, name, line1, zip_code, activity, term, home, r.random() < 0.4)
        s = self.special
        self.city_license(s["ortega"], "Ortega Saddle and Tack LLC", ent[s["ortega"]][6], ent[s["ortega"]][7], "retail", 3, last_term)
        self.city_license(s["lindqvist"], "Lindqvist Bookbinding LLC", ent[s["lindqvist"]][6], ent[s["lindqvist"]][7],
                          "professional", 2, current_term)
        self.city_license(s["holm"], "Holm Prairie Books LLC", ent[s["holm"]][6], ent[s["holm"]][7], "retail", 1, current_term)
        self.county_reg(s["albrecht"], "High Plains Welding Inc.", ent[s["albrecht"]][6], ent[s["albrecht"]][7], "manufacturing",
                        county_last, home=False, traffic=True)
        # A few applications already waiting for local review.
        food = [e for e in self.entities if e[4] == "kettle-butte" and e[12] == "food_service" and not dissolved[e[0]]
                and e[0] not in {l[1] for l in self.licenses}][:2]
        for e in food:
            self.city_no += 1
            no = f"KB-BL-{self.city_no:06d}"
            self.licenses.append((no, e[0], e[1], e[6], e[7], "food_service", 4, 1, None, None, None, "pending_review", 4000))
            self.reviews_city.append((f"rev-seed-{len(self.reviews_city)}", e[0], e[1], no, "inspection",
                                      "Food service needs a health inspection by the Kettle Butte Health Division before the license is issued.",
                                      "pending", (on - timedelta(days=r.randrange(2, 20))).isoformat() + "T15:00:00+00:00", None, None, None))

    # write -----------------------------------------------------------------------------
    def write(self):
        DATA.mkdir(parents=True, exist_ok=True)
        for p in DATA.iterdir():          # DATA may be a mount point, so empty it rather than remove it
            shutil.rmtree(p) if p.is_dir() else p.unlink()
        from .services import sos, dor, city, authority, county_legacy
        for st in (sos.store, dor.store, city.store, authority.store, county_legacy.db):
            with st.connect() as db:
                db.executescript(st.schema)
        with sos.store.connect() as db:
            db.executemany("INSERT INTO entities (abi, name, name_key, type, formed_on, place_id, county_id, line1, zip, agent_name, "
                           "agent_line1, agent_place_id, agent_zip, activity_code, activity_description, email, phone) "
                           "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                           [(e[0], e[1], sos.name_key(e[1]), *e[2:]) for e in self.entities])
            db.executemany("INSERT INTO governors VALUES (?,?,?,?,?)", self.governors)
            db.executemany("INSERT OR IGNORE INTO annual_reports VALUES (?,?,?)", self.reports)
            db.executemany("INSERT INTO filings VALUES (?,?,?,?,?,?,?,?,?,?)", self.filings)
        with dor.store.connect() as db:
            db.executemany("INSERT INTO accounts VALUES (?,?,?,?,?,?,?)", self.accounts)
        with city.store.connect() as db:
            db.executemany("INSERT INTO licenses VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", self.licenses)
            db.executemany("INSERT INTO license_events VALUES (?,?,?,?,?,?)", self.city_events)
            db.executemany("INSERT INTO reviews VALUES (?,?,?,?,?,?,?,?,?,?,?)", self.reviews_city)
            db.execute("INSERT OR REPLACE INTO counters VALUES ('license', ?)", (self.city_no,))
        with county_legacy.db.connect() as db:
            db.executemany("INSERT INTO BUSREG VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", self.county)
            db.executemany("INSERT INTO BUSHIST VALUES (?,?,?,?,?)", self.county_hist)
            db.execute("INSERT OR REPLACE INTO NEXTNO VALUES ('REG', ?)", (self.county_no,))
        with authority.store.connect() as db:
            db.execute("INSERT INTO grants VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                       ("grant-seed-lindqvist", f"business:{self.special['lindqvist']}", "client:mercer-bookkeeping",
                        "Mercer Bookkeeping", json.dumps(["requirements.read", "annual_report.file", "tax.returns.file", "license.renew"]),
                        "person:P-100005", (self.on - timedelta(days=200)).isoformat() + "T16:00:00+00:00",
                        (self.on + timedelta(days=165)).isoformat(), None, None, "Annual filings", None))
            db.execute("INSERT INTO grants VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                       ("grant-seed-holm", f"business:{self.special['holm']}", "client:kestrel-assistant",
                        "Kestrel Assistant", json.dumps(["requirements.read", "annual_report.file", "license.renew"]),
                        "person:P-100006", (self.on - timedelta(days=30)).isoformat() + "T18:00:00+00:00",
                        (self.on + timedelta(days=335)).isoformat(), None, None, "State and city paperwork, not taxes", None))
        (DATA / "personas.json").write_text(json.dumps(self.featured, indent=2))
        (DATA / "clients.json").write_text(json.dumps(CLIENTS, indent=2))
        (DATA / "seed.json").write_text(json.dumps({"seed": SEED, "as_of": self.on.isoformat(), "entities": len(self.entities),
                                                    "tax_accounts": len(self.accounts), "city_licenses": len(self.licenses),
                                                    "county_registrations": len(self.county)}, indent=2))


def main():
    s = Seeder()
    s.build()
    s.write()
    print(f"seeded {len(s.entities)} businesses, {len(s.accounts)} tax accounts, {len(s.licenses)} city licenses, "
          f"{len(s.county)} county registrations as of {s.on.isoformat()} into {DATA}")


if __name__ == "__main__":
    main()
