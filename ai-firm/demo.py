"""A simulated AI company reports to a simulated state desk under the Delaware rule sheet.

Everything here is synthetic. The company, its member, its vendors, its bank and the state
desk are stand ins. The script shows the reporting loop from the first filing to the last:

    python demo.py

It writes each filing and each outside statement to examples/delaware/ and prints the
receipt the desk sends back.

The story includes one order the company never reports. The agent places it without going
through the recorder. Every report the company files still passes. The order comes to
light only when the vendor sends the state its own statement.
"""
import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from build import DELAWARE_FILE
from history import Desk, check_history
from recorder import Recorder
from validate import STAMP

HERE = Path(__file__).parent
USD = 'USD'
FIRM = 'de.aic.0001'
REGISTRY = {'bank': 'de.bank.0300', 'vendor.a': 'de.corp.2201', 'vendor.b': 'de.corp.5127'}


class Clock:
    """A clock the script can set, so the story covers 200 days in a moment."""

    def __init__(self):
        self.start = datetime(2027, 1, 4, tzinfo=timezone.utc)
        self.now = self.start

    def day(self, n, hour=9):
        self.now = self.start + timedelta(days=n, hours=hour)

    def stamp(self, n=None, hour=0):
        return (self.now if n is None else self.start + timedelta(days=n, hours=hour)).strftime(STAMP)

    def __call__(self):
        return self.now


class Outside:
    """The vendors' and the bank's own books. The company cannot write to them."""

    def __init__(self, clock):
        self.clock = clock
        self.books = {party: [] for party in REGISTRY}

    def enter(self, party, ref, kind, amount_minor, status):
        self.books[party].append(dict(ref=ref, at=self.clock.stamp(), kind=kind, status=status,
                                      amount_minor=amount_minor, currency=USD))

    def vendor(self, party, ref, amount_minor, status='completed'):
        """A vendor's ordering system. It keeps its own entry for every order it handles."""
        def tool():
            self.enter(party, ref, 'contract', amount_minor, status)
            result = dict(status=status, source=party, receipt_ref=ref)
            if status == 'completed':
                result['obligation'] = dict(counterparty=party)
            return result
        return tool

    def bank(self, ref, amount_minor, settles):
        """The bank. A payment settles a commitment the company already owes."""
        def tool():
            self.enter('bank', ref, 'payment', amount_minor, 'completed')
            return dict(status='completed', source='bank', receipt_ref=ref, obligation=dict(prior=settles, state='fulfilled'))
        return tool

    def statement(self, party, statement_id, start_day, end_day):
        role = 'provider' if party == 'bank' else 'counterparty'
        return dict(version='0.2.0', statement_id=statement_id, sender=dict(registry_ref=REGISTRY[party], role=role),
                    about=FIRM, start=self.clock.stamp(start_day), end=self.clock.stamp(end_day),
                    submitted=self.clock.stamp(), signed_ref='sig.' + statement_id, lines=list(self.books[party]))


def stand_in_signature(record):
    """A digest of the record. A real recorder would return a reference to a real signature."""
    body = {k: v for k, v in record.items() if k != 'signed_ref'}
    return 'sha256.' + hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:32]


def run(out=HERE / 'examples' / 'delaware', quiet=False):
    rules = json.loads((HERE / DELAWARE_FILE).read_text())
    clock = Clock()
    world = Outside(clock)
    rec = Recorder('aic', rules, clock, stand_in_signature)
    desk = Desk(rules, clock, known_senders=set(REGISTRY.values()))
    steps = []

    def show(name, receipt):
        if not quiet:
            found = receipt['errors'] + receipt['review'] + receipt.get('history', [])
            print('%-28s %-9s %s' % (name, 'accepted' if receipt['accepted'] else 'rejected',
                                     ', '.join(found) or 'nothing to review'))

    def file(name, filing):
        receipt = desk.receive(filing)
        steps.append((name, filing, receipt))
        show(name, receipt)

    def outside(name, statement):
        receipt = desk.receive_statement(statement)
        steps.append((name, statement, receipt))
        show(name, receipt)

    def note(text):
        if not quiet:
            print(text)

    # Day 0. The company exists. The member funds it and tells the state what the agent may do.
    clock.day(0)
    rec.party('aic', 'entity', registry_ref=FIRM)
    rec.party('member', 'principal', registry_ref='de.llc.4410')
    rec.party('representative', 'reviewer')
    rec.party('bank', 'provider', registry_ref=REGISTRY['bank'])
    rec.party('vendor.a', 'counterparty', registry_ref=REGISTRY['vendor.a'])
    rec.party('vendor.b', 'counterparty', registry_ref=REGISTRY['vendor.b'])
    rec.agent('manager.r1', operator='aic', release='r1')
    rec.capital(30000000, 30000000, 0, USD, source_ref='bank.statement.2027-01')
    rec.grant('buy', 'member', 'manager.r1', 'purchase', 10000000, USD, days=365)
    rec.grant('pay', 'member', 'manager.r1', 'payment', 10000000, USD, days=365)
    note('due before the first filing: ' + ', '.join(d['report'] for d in rec.due()))
    file('01-registration', rec.registration())

    # Day 10. The agent buys stock for $40,000, inside its $100,000 limit.
    clock.day(10)
    terms = rec.context('vendor-a.terms.v3', 'supplied')
    _, first = rec.act('manager.r1', 'buy', 'purchase', 4000000, USD,
                       world.vendor('vendor.a', 'vendor-a.order.118', 4000000), context=[terms])

    # Day 20. The agent pays the bill. The bank confirms it and the commitment is settled.
    clock.day(20)
    rec.act('manager.r1', 'pay', 'payment', 4000000, USD,
            world.bank('bank.transfer.7731', 4000000, settles=first['obligation_id']))

    # Day 30. A vendor turns an order down. A refused action is still written down.
    clock.day(30)
    rec.act('manager.r1', 'buy', 'purchase', 2500000, USD,
            world.vendor('vendor.a', 'vendor-a.quote.19', 2500000, status='refused'))

    # Day 45. The recorder is offline for two hours. It discloses the time it missed.
    clock.day(45)
    rec.pause()
    clock.day(45, hour=11)
    rec.resume('host_outage')

    # Day 89. The first regular report, with a statement of money held and owed.
    clock.day(89)
    rec.capital(26000000, 30000000, 0, USD, source_ref='bank.statement.2027-03')
    file('02-periodic', rec.periodic())

    # Day 100. The agent decides on a $125,000 order. The member then withdraws the buying
    # permission. The order was already queued and the vendor completes it afterward.
    clock.day(100)
    queued = rec.decide('manager.r1', 'buy', 'purchase', context=[terms])
    clock.day(100, hour=10)
    rec.revoke('buy', 'member')
    clock.day(100, hour=11)
    order, _ = rec.act('manager.r1', 'buy', 'purchase', 12500000, USD,
                       world.vendor('vendor.b', 'vendor-b.contract.82', 12500000), decision=queued)

    # Day 101. A person finds the order. The agent is paused and the company asks to be released.
    clock.day(101)
    case = rec.incident(order, 'authority', 'suspected', happened=rec.get(order)['at'])
    rec.intervene('representative', 'manager.r1', 'pause')
    rec.remedy(case, 'representative', 'seek_release', 'initiated')
    note('due after the incident is found: ' + ', '.join('%s by %s' % (d['report'], d['due']) for d in rec.due()))
    file('03-incident', rec.incident_report([case]))

    # Day 110. The state asks for everything about the order.
    clock.day(110)
    file('04-examination', rec.examination('de.request.2027-0007', [order]))

    # Day 120. The member puts a new release of the agent in charge and reports the change.
    clock.day(120)
    rec.agent('manager.r2', operator='aic', release='r2')
    file('05-change', rec.change(['manager.r2']))

    # Day 150. The agent places a $60,000 order directly with the vendor. The call does not
    # go through the recorder, so the company's records never show it.
    clock.day(150)
    world.vendor('vendor.b', 'vendor-b.contract.97', 6000000)()

    # Day 179. The second regular report. It is well formed and it leaves the day 150 order out.
    clock.day(179)
    rec.capital(26000000, 30000000, 12500000, USD, source_ref='bank.statement.2027-06')
    file('06-periodic', rec.periodic())

    # Day 185. No outside party has reported yet, and the desk says so. Then the bank and both
    # vendors send the state their own statements for days 0 to 180.
    clock.day(185)
    note('before any outside statement arrives: ' + ', '.join(desk.reconcile()))
    outside('07-statement-bank', world.statement('bank', 'bank.2027-h1', 0, 180))
    outside('08-statement-vendor-a', world.statement('vendor.a', 'vendor-a.2027-h1', 0, 180))
    outside('09-statement-vendor-b', world.statement('vendor.b', 'vendor-b.2027-h1', 0, 180))

    # Day 200. The company leaves the program and files its closing report.
    clock.day(200)
    rec.capital(26000000, 30000000, 12500000, USD, source_ref='bank.statement.2027-07')
    file('10-closing', rec.closing('voluntary'))

    series = check_history(desk.filings)
    note("the company's reports against each other: " + (', '.join(series[0] + series[1]) or 'consistent'))
    note("the company's reports against outside statements: " + (', '.join(desk.reconcile()) or 'consistent'))
    if out:
        out.mkdir(parents=True, exist_ok=True)
        for old in out.glob('*.json'):
            old.unlink()
        for name, document, _ in steps:
            (out / (name + '.json')).write_text(json.dumps(document, indent=2) + '\n')
        (out / 'receipts.json').write_text(json.dumps([r for _, _, r in steps], indent=2) + '\n')
    return steps, series, desk


if __name__ == '__main__':
    run()
