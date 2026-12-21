"""A simulated AI company reports to a simulated state desk under the Delaware rule sheet.

Everything here is synthetic. The company, its member, its vendors, its bank and the state
desk are stand ins. The script shows the reporting loop from the first filing to the last:

    python demo.py

It writes each filing to examples/delaware/ and prints the receipt the desk sends back.
"""
import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from build import DELAWARE_FILE
from history import Desk, check_history
from recorder import Recorder

HERE = Path(__file__).parent
USD = 'USD'


class Clock:
    """A clock the script can set, so the story covers 200 days in a moment."""

    def __init__(self):
        self.start = datetime(2027, 1, 4, tzinfo=timezone.utc)
        self.now = self.start

    def day(self, n, hour=9):
        self.now = self.start + timedelta(days=n, hours=hour)

    def __call__(self):
        return self.now


def stand_in_signature(record):
    """A digest of the record. A real recorder would return a reference to a real signature."""
    body = {k: v for k, v in record.items() if k != 'signed_ref'}
    return 'sha256.' + hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:32]


def vendor(party, ref, status='completed'):
    """A stand in for a vendor's ordering system."""
    def tool():
        result = dict(status=status, source=party, receipt_ref=ref)
        if status == 'completed':
            result['obligation'] = dict(counterparty=party)
        return result
    return tool


def bank(ref, settles):
    """A stand in for the bank. A payment settles a commitment the company already owes."""
    def tool():
        return dict(status='completed', source='bank', receipt_ref=ref, obligation=dict(prior=settles, state='fulfilled'))
    return tool


def run(out=HERE / 'examples' / 'delaware', quiet=False):
    rules = json.loads((HERE / DELAWARE_FILE).read_text())
    clock = Clock()
    rec = Recorder('aic', rules, clock, stand_in_signature)
    desk = Desk(rules, clock)
    steps = []

    def file(name, filing):
        receipt = desk.receive(filing)
        steps.append((name, filing, receipt))
        if not quiet:
            print('%-28s %-9s %s' % (name, 'accepted' if receipt['accepted'] else 'rejected',
                                     ', '.join(receipt['errors'] + receipt['review'] + receipt['history']) or 'nothing to review'))
        return receipt

    def note(text):
        if not quiet:
            print(text)

    # Day 0. The company exists. The member funds it and tells the state what the agent may do.
    clock.day(0)
    rec.party('aic', 'entity', registry_ref='de.aic.0001')
    rec.party('member', 'principal', registry_ref='de.llc.4410')
    rec.party('representative', 'reviewer')
    rec.party('bank', 'provider')
    rec.party('vendor.a', 'counterparty')
    rec.party('vendor.b', 'counterparty')
    rec.agent('manager.r1', operator='aic', release='r1')
    rec.capital(30000000, 30000000, 0, USD, source_ref='bank.statement.2027-01')
    rec.grant('buy', 'member', 'manager.r1', 'purchase', 10000000, USD, days=365)
    rec.grant('pay', 'member', 'manager.r1', 'payment', 10000000, USD, days=365)
    note('due before the first filing: ' + ', '.join(d['report'] for d in rec.due()))
    file('01-registration', rec.registration())

    # Day 10. The agent buys stock for $40,000, inside its $100,000 limit.
    clock.day(10)
    terms = rec.context('vendor-a.terms.v3', 'supplied')
    _, first = rec.act('manager.r1', 'buy', 'purchase', 4000000, USD, vendor('vendor.a', 'vendor-a.order.118'), context=[terms])

    # Day 20. The agent pays the bill. The bank confirms it and the commitment is settled.
    clock.day(20)
    rec.act('manager.r1', 'pay', 'payment', 4000000, USD, bank('bank.transfer.7731', settles=first['obligation_id']))

    # Day 30. A vendor turns an order down. A refused action is still written down.
    clock.day(30)
    rec.act('manager.r1', 'buy', 'purchase', 2500000, USD, vendor('vendor.a', 'vendor-a.quote.19', status='refused'))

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
    order, second = rec.act('manager.r1', 'buy', 'purchase', 12500000, USD, vendor('vendor.b', 'vendor-b.contract.82'),
                            decision=queued)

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

    # Day 179. The second regular report. The company now owes $125,000 it has not paid.
    clock.day(179)
    rec.capital(26000000, 30000000, 12500000, USD, source_ref='bank.statement.2027-06')
    file('06-periodic', rec.periodic())

    # Day 200. The company leaves the program and files its closing report.
    clock.day(200)
    rec.capital(26000000, 30000000, 12500000, USD, source_ref='bank.statement.2027-07')
    file('07-closing', rec.closing('voluntary'))

    errors, flags = check_history(desk.filings)
    note('the whole series: ' + (', '.join(errors + flags) or 'consistent'))
    if out:
        out.mkdir(parents=True, exist_ok=True)
        for name, filing, _ in steps:
            (out / (name + '.json')).write_text(json.dumps(filing, indent=2) + '\n')
        (out / 'receipts.json').write_text(json.dumps([r for _, _, r in steps], indent=2) + '\n')
    return steps, (errors, flags)


if __name__ == '__main__':
    run()
