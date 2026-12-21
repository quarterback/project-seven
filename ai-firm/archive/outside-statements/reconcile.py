"""Compare a firm's filings with statements sent by outside parties.

Every other check in this folder reads what the firm chose to report. An action the firm
left out of every filing passes all of them. An outside statement is the one record the
firm does not write: a vendor or a bank lists what its own system shows it did with the
firm and sends that list straight to the state.
"""
from datetime import timedelta

from validate import load_schema, when

statement_validator = load_schema('statement.schema.json')
DRIFT_WINDOW = timedelta(hours=24)


def check_statement(s, known_senders=None):
    """Return the errors in one outside statement. known_senders is the state's list of
    registry references allowed to send one. None means the state keeps no such list."""
    errors = [e.json_path + ' ' + e.message for e in statement_validator.iter_errors(s)]
    if errors:
        return errors
    if known_senders is not None and s['sender']['registry_ref'] not in known_senders:
        errors.append('unknown_sender')
    if not s['start'] < s['end'] <= s['submitted']:
        errors.append('period')
    refs = [line['ref'] for line in s['lines']]
    if len(set(refs)) != len(refs):
        errors.append('duplicate_ref')
    errors.extend('time ' + line['ref'] for line in s['lines'] if not s['start'] <= line['at'] < s['end'])
    return errors


class Book:
    """The firm's live filings, read as one set of records."""

    def __init__(self, filings):
        replaced = {f['replaces'] for f in filings if f['replaces']}
        self.live = [f for f in filings if f['filing_id'] not in replaced]
        self.records = {}
        for f in self.live:
            for r in f['records']:
                self.records.setdefault(r['id'], r)
        self.firm = {self.records[f['entity']]['data']['registry_ref'] for f in self.live if f['entity'] in self.records}

    def covered(self, t):
        """True when a full return or a closing report says it holds everything at time t."""
        return any(f['start'] <= t < f['end'] for f in self.live if f['report']['type'] == 'closing'
                   or (f['report']['type'] == 'periodic' and f['report']['detail'] == 'full'))

    def kind(self, kind):
        return [r for r in self.records.values() if r['kind'] == kind]


def reconcile(filings, statements, rules=None):
    """Return review findings from comparing one firm's filings with outside statements."""
    flags = []
    book = Book(filings)
    values = {k: v['value'] for k, v in rules['rules'].items()} if rules else {}
    for s in statements:
        sid = s['statement_id']
        if values.get('statement_signed') and s['signed_ref'] is None:
            flags.append('unsigned_statement ' + sid)
        if book.firm != {s['about']}:
            flags.append('other_firm ' + sid)
            continue
        senders = {r['id'] for r in book.kind('party') if r['data']['registry_ref'] == s['sender']['registry_ref']}
        cited = [r for r in book.kind('evidence') if r['data']['source'] in senders]
        by_ref = {r['data']['artifact_ref']: r for r in cited}
        listed = {line['ref'] for line in s['lines']}
        renamed = set()
        for line in s['lines']:
            e = by_ref.get(line['ref'])
            if not e:
                if line['status'] != 'completed' or not book.covered(line['at']):
                    continue
                # Same sender, same money, about the same time, under a different number.
                twin = next((c for c in cited if c['id'] not in renamed and c['data']['artifact_ref'] not in listed
                             and same_deal(book.records.get(c['data']['target']), line)), None)
                if twin:
                    renamed.add(twin['id'])
                    flags.append('reference_mismatch %s %s %s' % (sid, line['ref'], twin['id']))
                else:
                    flags.append('unreported_activity %s %s' % (sid, line['ref']))
                continue
            target = book.records.get(e['data']['target'])
            if not target or target['kind'] != 'action':
                continue
            d = target['data']
            if (d['amount_minor'], d['currency']) != (line['amount_minor'], line['currency']):
                flags.append('amount_mismatch %s %s' % (sid, line['ref']))
            if (d['status'] == 'completed') != (line['status'] == 'completed'):
                flags.append('status_mismatch %s %s' % (sid, line['ref']))
        for e in cited:
            target = book.records.get(e['data']['target'])
            if (e['data']['relation'] == 'supports' and e['data']['artifact_ref'] not in listed and e['id'] not in renamed
                    and target and s['start'] <= target['at'] < s['end']):
                flags.append('unconfirmed_reference %s %s' % (sid, e['id']))
    return flags


def same_deal(action, line):
    return bool(action) and action['kind'] == 'action' and action['data']['status'] == 'completed' and (
        action['data']['amount_minor'], action['data']['currency']) == (line['amount_minor'], line['currency']) and abs(
        when(action['at']) - when(line['at'])) <= DRIFT_WINDOW


def missing_statements(filings, statements, rules=None):
    """Name each outside party the firm dealt with, in time it has reported in full, that
    the rule sheet expects a statement from and that has not sent one for that time."""
    values = {k: v['value'] for k, v in rules['rules'].items()} if rules else {}
    roles = values.get('statement_roles', [])
    book = Book(filings)
    flags = []
    for party in book.kind('party'):
        if party['data']['role'] not in roles:
            continue
        times = [book.records[e['data']['target']]['at'] for e in book.kind('evidence')
                 if e['data']['source'] == party['id'] and e['data']['target'] in book.records]
        times += [o['at'] for o in book.kind('obligation') if o['data']['counterparty'] == party['id']]
        times = [t for t in times if book.covered(t)]
        if not times:
            continue
        ref = party['data']['registry_ref']
        if ref is None:
            flags.append('unidentified_party ' + party['id'])
        elif any(not any(s['sender']['registry_ref'] == ref and s['about'] in book.firm and s['start'] <= t < s['end']
                         for s in statements) for t in times):
            flags.append('no_statement ' + party['id'])
    return flags
