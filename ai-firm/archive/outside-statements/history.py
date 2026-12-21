"""Check one firm's filings against each other, and a simulated report desk that issues receipts.

validate.py reads one filing at a time. This module reads the whole series a state holds
for a firm. The desk is a stand in for a state's intake system: it keeps every filing it
accepts and answers each submission with a receipt.
"""
from datetime import datetime, timezone

from reconcile import check_statement, missing_statements, reconcile
from validate import STAMP, check


def links(f):
    return [x for x in (f['replaces'], f['report'].get('previous_filing')) if x]


def check_history(filings):
    """Return (errors, review findings) for a list of filings from one firm."""
    errors, flags = [], []
    by = {}
    for f in filings:
        if f['filing_id'] in by:
            errors.append('duplicate_filing ' + f['filing_id'])
        by[f['filing_id']] = f
    if len({f['entity'] for f in filings}) > 1:
        errors.append('entity')
    for f in filings:
        for target in links(f):
            if target not in by:
                errors.append('unknown_filing ' + f['filing_id'] + ' ' + target)
            elif by[target]['submitted'] > f['submitted']:
                errors.append('link_order ' + f['filing_id'])

    def loops(i, path):
        return i in path or any(loops(n, path | {i}) for n in links(by[i]) if n in by)

    errors.extend('cycle ' + i for i in by if any(loops(n, {i}) for n in links(by[i]) if n in by))

    # A correction replaces an earlier claim, so a replaced filing is left out of the comparisons.
    replaced = {f['replaces'] for f in filings if f['replaces']}
    live = sorted((f for f in by.values() if f['filing_id'] not in replaced), key=lambda f: f['submitted'])
    first = {}
    for f in live:
        for r in f['records']:
            if first.setdefault(r['id'], r) != r:
                errors.append('changed_record ' + r['id'] + ' ' + f['filing_id'])
    # A filing that shows a permission must also show every withdrawal of it known by then.
    withdrawals = [r for r in first.values() if r['kind'] == 'revocation']
    for f in live:
        have = {r['id'] for r in f['records']}
        for r in withdrawals:
            if r['data']['mandate'] in have and r['id'] not in have and r['at'] < f['end'] and r['recorded'] <= f['submitted']:
                flags.append('omitted_revocation ' + f['filing_id'] + ' ' + r['id'])
    closings = [f for f in live if f['report']['type'] == 'closing']
    if closings:
        flags.extend('after_closing ' + f['filing_id'] for f in live if f['submitted'] > closings[0]['submitted'])
    periodic = [f for f in live if f['report']['type'] == 'periodic']
    full = sorted((f for f in periodic if f['report']['detail'] == 'full'), key=lambda f: f['start'])
    for a, b in zip(full, full[1:]):
        if b['start'] < a['end']:
            flags.append('period_overlap ' + b['filing_id'])
        elif b['start'] > a['end']:
            flags.append('period_gap ' + b['filing_id'])
    for s in periodic:
        if s['report']['detail'] == 'summary':
            for f in full:
                if (f['start'], f['end']) == (s['start'], s['end']) and f['report']['counts'] != s['report']['counts']:
                    flags.append('summary_mismatch ' + s['filing_id'])
    return errors, flags


class Desk:
    """A simulated state report desk. It accepts well formed filings and keeps every one."""

    def __init__(self, rules=None, clock=None, known_senders=None):
        self.rules = rules
        self.known_senders = known_senders
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.filings = []
        self.statements = []
        self.receipts = []

    def receive(self, filing):
        errors, review = check(filing, self.rules)
        history = []
        if not errors:
            before = check_history(self.filings)
            after = check_history(self.filings + [filing])
            errors = [e for e in after[0] if e not in before[0]]
            history = [x for x in after[1] if x not in before[1]]
        accepted = not errors
        if accepted:
            self.filings.append(filing)
        receipt = dict(receipt_id='receipt.%04d' % (len(self.receipts) + 1),
                       filing_id=filing.get('filing_id') if isinstance(filing, dict) else None,
                       received=self.clock().strftime(STAMP), accepted=accepted,
                       errors=errors, review=review, history=history)
        self.receipts.append(receipt)
        return receipt

    def receive_statement(self, statement):
        """Take a statement from an outside party and compare it with the firm's filings."""
        errors = check_statement(statement, self.known_senders)
        accepted = not errors
        review = []
        if accepted:
            self.statements.append(statement)
            review = reconcile(self.filings, [statement], self.rules)
        receipt = dict(receipt_id='receipt.%04d' % (len(self.receipts) + 1),
                       statement_id=statement.get('statement_id') if isinstance(statement, dict) else None,
                       received=self.clock().strftime(STAMP), accepted=accepted, errors=errors, review=review)
        self.receipts.append(receipt)
        return receipt

    def reconcile(self):
        """Compare every filing on hand with every outside statement on hand, and name
        the outside parties that owe a statement."""
        return reconcile(self.filings, self.statements, self.rules) + missing_statements(self.filings, self.statements, self.rules)
