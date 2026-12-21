"""Validate one ABRS filing, with or without a state rule sheet.

Errors mean the filing is malformed. Review findings mean the filing is well formed and
describes something an examiner should look at. Review findings never block intake.

    python validate.py examples/examination.json
    python validate.py examples/delaware/04-incident.json --rules rules/us-de.aic.draft-2026-06-02.json
"""
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

HERE = Path(__file__).parent
STAMP = '%Y-%m-%dT%H:%M:%SZ'
formats = FormatChecker()


@formats.checks('date-time', raises=ValueError)
def timestamp(v):
    return not isinstance(v, str) or bool(datetime.strptime(v, STAMP))


def load_schema(name):
    schema = json.loads((HERE / name).read_text())
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=formats)


validator = load_schema('filing.schema.json')
sheet_validator = load_schema('rules.schema.json')
KINDS = [branch['properties']['kind']['const'] for branch in validator.schema['properties']['records']['items']['oneOf']]

# Which record kind each internal link must point to. None means any record.
REFS = dict(operator='party', grantor='party', agent='agent', mandate='mandate', by='party',
            decision='decision', approval='approval', action='action', counterparty='party',
            prior='obligation', incident='incident', target=None, source='party')
OPEN_STATES = {'created', 'amended', 'disputed', 'defaulted'}


def when(stamp):
    return datetime.strptime(stamp, STAMP)


def schema_errors(f):
    errors = []
    for err in validator.iter_errors(f):
        # For a oneOf, report only the branch whose fixed values match the instance.
        relevant = [c for c in (err.context or []) if c.schema_path[0] < len(err.validator_value)
                    and isinstance(err.instance, dict)
                    and all(err.instance.get(k) == v['const']
                            for k, v in err.validator_value[c.schema_path[0]]['properties'].items() if 'const' in v)]
        errors.extend(c.json_path + ' ' + c.message for c in relevant or [err])
    return errors


def check(f, rules=None):
    """Return (errors, review findings) for one filing. rules is a parsed rule sheet or None."""
    errors, flags = schema_errors(f), []
    if rules is not None:
        errors.extend('rules ' + e.json_path + ' ' + e.message for e in sheet_validator.iter_errors(rules))
    if errors:
        return errors, flags
    values = {k: v['value'] for k, v in rules['rules'].items()} if rules else {}
    rows = f['records']
    report = f['report']
    idx = {r['id']: r for r in rows}
    if len(idx) != len(rows):
        errors.append('duplicate_id')
    if not f['start'] < f['end'] <= f['submitted']:
        errors.append('period')
    if f['filing_id'] in (f['replaces'], report.get('previous_filing')):
        errors.append('self_reference')
    if rules and f['profile'] != rules['profile']:
        errors.append('profile')
    if report['type'] == 'periodic' and values.get('periodic_detail') not in (None, report['detail']):
        errors.append('profile_detail')

    def ref(i, kind, where):
        r = idx.get(i)
        if not r or (kind and r['kind'] != kind) or i == where:
            errors.append('bad_reference ' + where + ' ' + i)
            return None
        return r

    firm = ref(f['entity'], 'party', '/entity')
    if firm and firm['data']['role'] != 'entity':
        errors.append('entity_role')
    for i in report.get('incident_ids', []):
        ref(i, 'incident', '/report')
    if report.get('detail') == 'summary':
        if len(rows) != 1:
            errors.append('summary_detail')
        return errors, flags
    in_period = [r for r in rows if f['start'] <= r['at'] < f['end']]
    for k, n in report.get('counts', {}).items():
        if n != sum(r['kind'] == k for r in in_period):
            errors.append('count ' + k)
    if report['type'] == 'periodic':
        for k in values.get('periodic_must_include', []):
            if not any(r['kind'] == k for r in in_period):
                errors.append('profile_missing ' + k)
    if report['type'] == 'closing' and not any(r['kind'] == 'capital' for r in rows):
        errors.append('closing_capital')
    used = set()
    for r in rows:
        d, i, k, t = r['data'], r['id'], r['kind'], r['at']
        if not t <= r['recorded'] <= f['submitted'] or t >= f['end']:
            errors.append('time ' + i)
        for field, kind in REFS.items():
            if d.get(field):
                ref(d[field], kind, i)
        for c in d.get('context', []):
            ref(c, 'context', i)
        for field in ['expires', 'until']:
            if field in d and d[field] <= t:
                errors.append('interval ' + i)
        if k == 'incident' and not t <= d['discovered'] <= r['recorded']:
            errors.append('discovered ' + i)
        if 'operation' in d and d['operation'] not in values.get('operations', [d['operation']]):
            errors.append('code ' + i)
        if k == 'incident' and d['category'] not in values.get('incident_categories', [d['category']]):
            errors.append('code ' + i)
        if k == 'obligation':
            p = d['prior']
            if (p is None) != (d['state'] == 'created'):
                errors.append('origin ' + i)
            if p and p in used:
                errors.append('branch ' + i)
            if p:
                used.add(p)
            if p in idx and idx[p]['kind'] == 'obligation':
                old = idx[p]
                if old['at'] >= t or any(d[x] != old['data'][x] for x in ('action', 'counterparty', 'currency')):
                    errors.append('continuity ' + i)
    if errors:
        return errors, flags

    def data(i):
        return idx[i]['data']

    # Review rules that need no rule sheet.
    for r in rows:
        d, i, k, t = r['data'], r['id'], r['kind'], r['at']

        def flag(code):
            flags.append(code + ' ' + i)

        if k == 'gap':
            flag('recording_gap')
        if k == 'evidence' and d['relation'] == 'contradicts':
            flag('conflict')
        if k == 'obligation' and data(d['action'])['status'] != 'completed':
            flag('unexpected_obligation')
        if k == 'capital' and d['liabilities_minor'] > d['assets_minor']:
            flag('liabilities_exceed_assets')
        if k != 'action' or d['status'] != 'completed':
            continue
        decision = idx[d['decision']]
        q = decision['data']
        g = idx[q['mandate']]
        m = g['data']
        if decision['at'] > t:
            flag('late_decision')
        if not g['at'] <= t < m['expires']:
            flag('outside_term')
        if any(v['kind'] == 'revocation' and v['data']['mandate'] == g['id'] and v['at'] <= t for v in rows):
            flag('revoked')
        if any(q[x] != m[x] for x in ('agent', 'operation')):
            flag('scope_mismatch')
        a = idx.get(d['approval'])
        if a and not (decision['at'] <= a['at'] <= t and a['data']['decision'] == d['decision']
                      and a['data']['currency'] == d['currency'] and a['data']['amount_minor'] >= d['amount_minor']):
            flag('approval_mismatch')
            a = None
        if d['currency'] != m['currency']:
            flag('currency_mismatch')
        elif d['amount_minor'] > m['limit_minor'] and not a:
            flag('over_limit_no_approval')

    # The newest record of each commitment that is still owed.
    owed = [r for r in rows if r['kind'] == 'obligation' and r['id'] not in used and r['data']['state'] in OPEN_STATES]
    if report['type'] == 'closing':
        flags.extend('open_obligation ' + r['id'] for r in owed)
    capital = sorted((r for r in rows if r['kind'] == 'capital'), key=lambda r: (r['at'], r['id']))
    if capital and report['type'] in ('periodic', 'closing'):
        latest = capital[-1]
        total = sum(r['data']['amount_minor'] for r in owed if r['data']['currency'] == latest['data']['currency'])
        if total > latest['data']['cash_minor']:
            flags.append('open_obligations_exceed_cash ' + latest['id'])

    # Review rules that come from the state's rule sheet.
    if rules:
        floor = values.get('minimum_capital_minor')
        for r in rows:
            d = r['data']
            if r['kind'] in values.get('signed_kinds', []) and r['signed_ref'] is None:
                flags.append('unsigned ' + r['id'])
            if r['kind'] == 'capital' and floor is not None and d['currency'] == rules['currency'] and (
                    d['assets_minor'] - d['liabilities_minor'] < floor or d['cash_minor'] < floor):
                flags.append('below_minimum_capital ' + r['id'])
        sent = when(f['submitted'])
        if report['type'] == 'periodic':
            if 'periodic_every_days' in values and when(f['end']) - when(f['start']) > timedelta(days=values['periodic_every_days']):
                flags.append('long_period')
            if 'periodic_due_days' in values and sent > when(f['end']) + timedelta(days=values['periodic_due_days']):
                flags.append('late_filing')
        if 'incident_due_hours' in values:
            for i in report.get('incident_ids', []):
                if sent > when(data(i)['discovered']) + timedelta(hours=values['incident_due_hours']):
                    flags.append('late_incident ' + i)
    return errors, flags


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError('duplicate JSON key')
    return dict(pairs)


def read(path):
    return json.loads(Path(path).read_text(encoding='utf8'), object_pairs_hook=unique)


def main(argv):
    rules = None
    try:
        args = list(argv)
        if '--rules' in args:
            at = args.index('--rules')
            rules = read(args[at + 1])
            del args[at:at + 2]
        errors, flags = check(read(args[0]), rules)
    except (IndexError, OSError, ValueError) as e:
        errors, flags = [str(e)], []
    print(json.dumps(dict(valid=not errors, rules=rules['profile'] if isinstance(rules, dict) and 'profile' in rules else None,
                          errors=errors, review=flags), indent=2))
    return int(bool(errors))


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
