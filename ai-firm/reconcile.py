"""Compare a firm's filings with statements sent by outside parties.

Every other check in this folder reads what the firm chose to report. An action the firm
left out of every filing passes all of them. An outside statement is the one record the
firm does not write: a vendor or a bank lists what its own system shows it did with the
firm and sends that list straight to the state.
"""
from validate import load_schema

statement_validator = load_schema('statement.schema.json')


def check_statement(s):
    """Return the errors in one outside statement."""
    errors = [e.json_path + ' ' + e.message for e in statement_validator.iter_errors(s)]
    if errors:
        return errors
    if not s['start'] < s['end'] <= s['submitted']:
        errors.append('period')
    refs = [line['ref'] for line in s['lines']]
    if len(set(refs)) != len(refs):
        errors.append('duplicate_ref')
    errors.extend('time ' + line['ref'] for line in s['lines'] if not s['start'] <= line['at'] < s['end'])
    return errors


def reconcile(filings, statements):
    """Return review findings from comparing one firm's filings with outside statements."""
    flags = []
    replaced = {f['replaces'] for f in filings if f['replaces']}
    live = [f for f in filings if f['filing_id'] not in replaced]
    records = {}
    for f in live:
        for r in f['records']:
            records.setdefault(r['id'], r)
    firm = {records[f['entity']]['data']['registry_ref'] for f in live if f['entity'] in records}

    def covered(t):
        """True when a full return or a closing report says it holds everything at time t."""
        return any(f['start'] <= t < f['end'] for f in live if f['report']['type'] == 'closing'
                   or (f['report']['type'] == 'periodic' and f['report']['detail'] == 'full'))

    for s in statements:
        sid = s['statement_id']
        if firm != {s['about']}:
            flags.append('other_firm ' + sid)
            continue
        senders = {r['id'] for r in records.values()
                   if r['kind'] == 'party' and r['data']['registry_ref'] == s['sender']['registry_ref']}
        cited = [r for r in records.values() if r['kind'] == 'evidence' and r['data']['source'] in senders]
        by_ref = {r['data']['artifact_ref']: r for r in cited}
        for line in s['lines']:
            e = by_ref.get(line['ref'])
            if not e:
                if line['status'] == 'completed' and covered(line['at']):
                    flags.append('unreported_activity %s %s' % (sid, line['ref']))
                continue
            target = records.get(e['data']['target'])
            if not target or target['kind'] != 'action':
                continue
            d = target['data']
            if (d['amount_minor'], d['currency']) != (line['amount_minor'], line['currency']):
                flags.append('amount_mismatch %s %s' % (sid, line['ref']))
            if (d['status'] == 'completed') != (line['status'] == 'completed'):
                flags.append('status_mismatch %s %s' % (sid, line['ref']))
        listed = {line['ref'] for line in s['lines']}
        for e in cited:
            target = records.get(e['data']['target'])
            if (e['data']['relation'] == 'supports' and e['data']['artifact_ref'] not in listed
                    and target and s['start'] <= target['at'] < s['end']):
                flags.append('unconfirmed_reference %s %s' % (sid, e['id']))
    return flags
