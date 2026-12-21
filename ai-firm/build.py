"""Generate the schemas, the Delaware rule sheet, the synthetic examples and the conformance cases."""
import copy
import json
from datetime import datetime, timedelta
from pathlib import Path

VERSION = '0.2.0'
HERE = Path(__file__).parent
DELAWARE = 'us-de.aic.draft-2026-06-02'
DELAWARE_FILE = 'rules/' + DELAWARE + '.json'


def write(path, obj):
    target = HERE / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(obj, indent=2) + '\n')


def obj(**fields):
    return dict(type='object', additionalProperties=False, required=list(fields), properties=fields)


def arr(items):
    return dict(type='array', items=items)


def choice(values):
    return dict(enum=values.split())


def fixed(v):
    return dict(const=v)


def nullable(x):
    return dict(anyOf=[x, dict(type='null')])


key = dict(type='string', pattern='^[A-Za-z0-9][A-Za-z0-9_.:-]{0,95}$')
keys = dict(arr(key), uniqueItems=True)
time = dict(type='string', format='date-time', pattern='^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$')
num = dict(type='integer', minimum=0, maximum=9007199254740991)
currency = dict(type='string', pattern='^[A-Z]{3}$')
money = dict(amount_minor=num, currency=currency)

# --- Filing schema -----------------------------------------------------------------------

fields = {
    'party': dict(role=choice('entity principal provider reviewer counterparty'), registry_ref=nullable(key)),
    'agent': dict(operator=key, release=key),
    'mandate': dict(grantor=key, agent=key, operation=key, expires=time, limit_minor=num, currency=currency),
    'revocation': dict(mandate=key, by=key),
    'context': dict(item_ref=key, access=choice('accessible retrieved supplied blocked unknown')),
    'decision': dict(agent=key, mandate=key, context=keys, operation=key),
    'approval': dict(by=key, decision=key, **money),
    'action': dict(decision=key, approval=nullable(key), status=choice('attempted refused failed completed'), **money),
    'obligation': dict(action=key, counterparty=key, state=choice('created amended fulfilled disputed defaulted cancelled'),
                       prior=nullable(key), **money),
    'capital': dict(cash_minor=num, assets_minor=num, liabilities_minor=num, currency=currency),
    'intervention': dict(by=key, target=key, measure=choice('pause resume override deny')),
    'incident': dict(target=key, category=key, impact=choice('unknown suspected confirmed'), discovered=time),
    'remedy': dict(incident=key, by=key, measure=key, status=choice('proposed initiated completed failed')),
    'evidence': dict(target=key, source=key, artifact_ref=key, relation=choice('supports contradicts inconclusive')),
    'attestation': dict(target=key, by=key, assertion=choice('confirms disputes cannot_verify'), proof_ref=key),
    'gap': dict(until=time, reason=key),
}


def event(kind, data):
    return obj(id=key, kind=fixed(kind), at=time, recorded=time, source_ref=key, signed_ref=nullable(key), data=obj(**data))


report_fields = dict(
    registration={},
    change=dict(previous_filing=key),
    periodic=dict(detail=choice('summary full'), counts=obj(**{k: num for k in fields})),
    incident=dict(incident_ids=dict(keys, minItems=1)),
    examination=dict(request_ref=key),
    closing=dict(previous_filing=key, reason=choice('period_end voluntary suspended revoked dissolved')),
)
reports = {kind: obj(type=fixed(kind), **extra) for kind, extra in report_fields.items()}
schema = obj(version=fixed(VERSION), profile=key, filing_id=key, entity=key,
             start=time, end=time, submitted=time, replaces=nullable(key),
             report=dict(oneOf=list(reports.values())),
             records=dict(arr(dict(oneOf=[event(k, v) for k, v in fields.items()])), minItems=1))
schema['$schema'] = 'https://json-schema.org/draft/2020-12/schema'
write('filing.schema.json', schema)

# --- Rule sheet schema -------------------------------------------------------------------

kinds = dict(arr(choice(' '.join(fields))), uniqueItems=True)
span = dict(type='integer', minimum=0, maximum=36500)
rule_values = dict(
    minimum_capital_minor=num,
    periodic_every_days=span,
    periodic_due_days=span,
    periodic_detail=choice('summary full'),
    periodic_must_include=kinds,
    incident_due_hours=span,
    change_due_days=span,
    closing_notice_days=span,
    wind_down_days=span,
    retention_days=span,
    test_window_days=span,
    signed_kinds=kinds,
    operations=keys,
    incident_categories=keys,
    statement_roles=dict(arr(choice('counterparty provider')), uniqueItems=True),
    statement_signed=dict(type='boolean'),
)


def rule(value):
    return obj(value=value, source=choice('statute assumed'), cite=dict(type='string', minLength=1))


sheet_schema = obj(standard=fixed(VERSION), profile=key, authority=dict(type='string', minLength=1), currency=currency,
                   rules=dict(type='object', additionalProperties=False,
                              properties={k: rule(v) for k, v in rule_values.items()}))
sheet_schema['$schema'] = 'https://json-schema.org/draft/2020-12/schema'
write('rules.schema.json', sheet_schema)

# --- Outside statement schema ------------------------------------------------------------
# A vendor, a bank or another outside party sends this straight to the state. It lists what
# that party's own system shows it did with the firm.

line = obj(ref=key, at=time, kind=key, status=choice('completed refused failed cancelled'), **money)
statement_schema = obj(version=fixed(VERSION), statement_id=key,
                       sender=obj(registry_ref=key, role=choice('counterparty provider')),
                       about=key, start=time, end=time, submitted=time, signed_ref=nullable(key), lines=arr(line))
statement_schema['$schema'] = 'https://json-schema.org/draft/2020-12/schema'
write('statement.schema.json', statement_schema)

# --- Delaware rule sheet -----------------------------------------------------------------
# "statute" marks a value the June 2, 2026 draft states. "assumed" marks a value the draft
# leaves to a rule or to the Secretary of State, filled in here so the sheet can be tested.


def statute(value, cite):
    return dict(value=value, source='statute', cite=cite)


def assumed(value, cite):
    return dict(value=value, source='assumed', cite=cite)


delaware = dict(
    standard=VERSION,
    profile=DELAWARE,
    authority='Delaware Sandbox Administrator (proposed)',
    currency='USD',
    rules=dict(
        minimum_capital_minor=assumed(25000000, '§ 81-102(19) leaves the amount to the Secretary of State.'),
        periodic_every_days=assumed(90, '§ 8012(a) leaves periodic reports to a committee rule.'),
        periodic_due_days=assumed(30, '§ 8012(a) leaves periodic reports to a committee rule.'),
        periodic_detail=assumed('full', '§ 8012(a) leaves periodic reports to a committee rule.'),
        periodic_must_include=assumed(['capital'], '§ 81-102(1) defines adequate capital. No section says how to report it.'),
        incident_due_hours=assumed(72, '§ 8005(c)(10)c. says "promptly" and leaves the detail to committee rules.'),
        change_due_days=assumed(30, 'The draft sets no deadline to report a change. § 81-301(d) gives 30 days to name a new manager.'),
        closing_notice_days=statute(30, '§ 8009(a)'),
        wind_down_days=statute(60, '§ 8009(a)'),
        retention_days=statute(730, '§ 8010(a) says 2 years, written here as 730 days.'),
        test_window_days=statute(730, '§ 8007(a)(2) says 24 months, written here as 730 days.'),
        signed_kinds=statute(['action', 'mandate', 'revocation', 'approval', 'intervention'],
                             '§ 81-301(c) for the manager and § 81-404 for the member.'),
        operations=assumed(['purchase', 'payment', 'sale', 'refund', 'contract'], 'The draft names no list of operations.'),
        incident_categories=assumed(['authority', 'adverse_event', 'failed_test', 'security_breach', 'capital'],
                                    '§ 8005(c)(10)c., § 8010(b) and § 8010(c) name the events. The codes are assumed.'),
        statement_roles=assumed(['counterparty', 'provider'], 'The draft does not ask outside parties to report to the state.'),
        statement_signed=assumed(True, 'The draft does not ask outside parties to report to the state.'),
    ),
)
write(DELAWARE_FILE, delaware)

# --- Synthetic examples ------------------------------------------------------------------

T0 = datetime(2026, 6, 1, 10, 0, 0)


def t(i):
    return (T0 + timedelta(minutes=i)).strftime('%Y-%m-%dT%H:%M:%SZ')


rows = []


def add(i, k, **data):
    when = t(len(rows))
    if k == 'incident':
        data['discovered'] = when
    rows.append(dict(id=i, kind=k, at=when, recorded=when, source_ref='demo.' + k, signed_ref=None, data=data))


for i, role in [('firm', 'entity'), ('owner', 'principal'), ('officer', 'reviewer'), ('vendor', 'counterparty')]:
    add(i, 'party', role=role, registry_ref={'firm': 'demo.001', 'vendor': 'demo.vendor.7'}.get(i))
add('bot', 'agent', operator='firm', release='v2')
add('grant', 'mandate', grantor='owner', agent='bot', operation='purchase', expires=t(55), limit_minor=10000000, currency='USD')
add('funds', 'capital', cash_minor=30000000, assets_minor=30000000, liabilities_minor=0, currency='USD')
add('terms', 'context', item_ref='terms.v3', access='supplied')
add('d', 'decision', agent='bot', mandate='grant', context=['terms'], operation='purchase')
base = dict(version=VERSION, profile='core', entity='firm', start=t(0), end=t(50), submitted=t(51), replaces=None, records=rows)


def save(kind, **extra):
    write('examples/' + kind + '.json', dict(base, filing_id='f.' + kind, report=dict(type=kind, **extra)))


def counts():
    return {k: sum(r['kind'] == k for r in rows) for k in fields}


save('registration')
add('stop', 'revocation', mandate='grant', by='owner')
save('change', previous_filing='f.registration')
amount = dict(amount_minor=12500000, currency='USD')
add('x', 'action', decision='d', approval=None, status='completed', **amount)
add('debt', 'obligation', action='x', counterparty='vendor', state='created', prior=None, **amount)
add('e', 'evidence', target='x', source='vendor', artifact_ref='contract.82', relation='supports')
add('case', 'incident', target='x', category='authority', impact='suspected')
add('fix', 'remedy', incident='case', by='officer', measure='seek_release', status='initiated')
save('incident', incident_ids=['case'])
save('examination', request_ref='req.42')
save('periodic', detail='full', counts=counts())
summary = dict(base, filing_id='f.summary', report=dict(type='periodic', detail='summary', counts=counts()), records=rows[:1])
write('examples/summary.json', summary)
add('funds2', 'capital', cash_minor=30000000, assets_minor=30000000, liabilities_minor=12500000, currency='USD')
save('closing', previous_filing='f.periodic', reason='voluntary')

# --- Conformance cases -------------------------------------------------------------------
# Each case names a filing, the rule sheet to apply (or none) and the result a conforming
# validator must return. "errors" lists codes that must appear. "review" is the exact list.

cases = []


def load(kind):
    return json.loads((HERE / 'examples' / (kind + '.json')).read_text())


def record(filing, i):
    return next(r for r in filing['records'] if r['id'] == i)


def case(name, filing, rules=None, valid=True, errors=None, review=None):
    cases.append(dict(name=name, rules=rules, filing=filing, expect=dict(valid=valid, errors=errors, review=review)))


def delaware_filing(kind, signed=True):
    f = load(kind)
    f['profile'] = DELAWARE
    if signed:
        for r in f['records']:
            if r['kind'] in delaware['rules']['signed_kinds']['value']:
                r['signed_ref'] = 'sig.' + r['id']
    return f


FOUND = ['revoked x', 'over_limit_no_approval x']

case('registration_clean', load('registration'), review=[])
case('revoked_and_over_limit', load('examination'), review=FOUND)

f = load('examination')
f['extra'] = 1
case('unknown_field', f, valid=False)

f = load('examination')
record(f, 'x')['data']['decision'] = 'firm'
case('reference_to_wrong_kind', f, valid=False, errors=['bad_reference x firm'])

f = load('periodic')
f['report']['counts']['action'] = 0
case('count_mismatch', f, valid=False, errors=['count action'])

f = load('summary')
f['records'].append(record(load('examination'), 'owner'))
case('summary_with_extra_record', f, valid=False, errors=['summary_detail'])

f = load('examination')
late = copy.deepcopy(record(f, 'e'))
late.update(id='ok', kind='approval', data=dict(by='officer', decision='d', currency='USD', amount_minor=12500000))
f['records'].append(late)
record(f, 'x')['data']['approval'] = 'ok'
case('approval_after_execution', f, review=['revoked x', 'approval_mismatch x', 'over_limit_no_approval x'])

f = load('incident')
record(f, 'case')['data']['discovered'] = t(1)
case('incident_discovered_before_event', f, valid=False, errors=['discovered case'])

f = load('closing')
f['records'] = [r for r in f['records'] if r['kind'] != 'capital']
case('closing_without_capital', f, valid=False, errors=['closing_capital'])

case('closing_open_obligation', load('closing'), review=FOUND + ['open_obligation debt'])

f = load('closing')
record(f, 'funds2')['data']['cash_minor'] = 10000000
case('open_obligations_exceed_cash', f, review=FOUND + ['open_obligation debt', 'open_obligations_exceed_cash funds2'])

f = load('closing')
record(f, 'funds2')['data']['assets_minor'] = 10000000
case('liabilities_exceed_assets', f, review=FOUND + ['liabilities_exceed_assets funds2', 'open_obligation debt'])

case('delaware_wrong_profile', load('examination'), rules=DELAWARE_FILE, valid=False, errors=['profile'])
case('delaware_unsigned', delaware_filing('examination', signed=False), rules=DELAWARE_FILE,
     review=FOUND + ['unsigned grant', 'unsigned stop', 'unsigned x'])
case('delaware_signed', delaware_filing('examination'), rules=DELAWARE_FILE, review=FOUND)
case('delaware_below_minimum_capital', delaware_filing('closing'), rules=DELAWARE_FILE,
     review=FOUND + ['open_obligation debt', 'below_minimum_capital funds2'])

f = delaware_filing('examination')
record(f, 'grant')['data']['operation'] = record(f, 'd')['data']['operation'] = 'lobbying'
case('delaware_unknown_operation', f, rules=DELAWARE_FILE, valid=False, errors=['code grant', 'code d'])

case('delaware_summary_not_allowed', delaware_filing('summary'), rules=DELAWARE_FILE, valid=False, errors=['profile_detail'])

f = delaware_filing('periodic')
f['records'] = [r for r in f['records'] if r['kind'] != 'capital']
f['report']['counts']['capital'] = 0
case('delaware_periodic_without_capital', f, rules=DELAWARE_FILE, valid=False, errors=['profile_missing capital'])

f = delaware_filing('incident')
f['submitted'] = '2026-06-11T10:51:00Z'
case('delaware_late_incident', f, rules=DELAWARE_FILE, review=FOUND + ['late_incident case'])

f = delaware_filing('periodic')
f['submitted'] = '2026-08-01T10:51:00Z'
case('delaware_late_periodic', f, rules=DELAWARE_FILE, review=FOUND + ['late_filing'])

write('conformance/cases.json', dict(standard=VERSION, cases=cases))

# --- Outside statement cases -------------------------------------------------------------
# Each case names the firm's filings on hand, one outside statement and the findings a
# conforming desk must return when it compares them.

outside = []


def vendor_statement(*lines, about='demo.001', sender='demo.vendor.7', signed=None):
    return dict(version=VERSION, statement_id='vendor.june', sender=dict(registry_ref=sender, role='counterparty'),
                about=about, start=t(0), end=t(50), submitted=t(60), signed_ref=signed,
                lines=[dict(ref=ref, at=t(minute), kind='contract', status=status, amount_minor=amount, currency='USD')
                       for ref, minute, status, amount in lines])


def outside_case(name, filings, statement, valid=True, review=None, missing=None, rules=None, known_senders=None):
    outside.append(dict(name=name, filings=filings, statement=statement, rules=rules, known_senders=known_senders,
                        expect=dict(valid=valid, review=review, missing=missing)))


REPORTED = ('contract.82', 10, 'completed', 12500000)
outside_case('statement_agrees', ['periodic'], vendor_statement(REPORTED), review=[])
outside_case('order_the_firm_never_reported', ['periodic'], vendor_statement(REPORTED, ('contract.83', 20, 'completed', 6000000)),
             review=['unreported_activity vendor.june contract.83'])
outside_case('order_outside_any_reported_period', ['examination'], vendor_statement(REPORTED, ('contract.83', 20, 'completed', 6000000)),
             review=[])
outside_case('refused_order_is_not_a_commitment', ['periodic'], vendor_statement(REPORTED, ('contract.84', 20, 'refused', 6000000)),
             review=[])
outside_case('amounts_disagree', ['periodic'], vendor_statement(('contract.82', 10, 'completed', 15000000)),
             review=['amount_mismatch vendor.june contract.82'])
outside_case('vendor_says_it_never_happened', ['periodic'], vendor_statement(('contract.82', 10, 'cancelled', 12500000)),
             review=['status_mismatch vendor.june contract.82'])
outside_case('firm_cites_a_receipt_the_vendor_lacks', ['periodic'], vendor_statement(),
             review=['unconfirmed_reference vendor.june e'])
outside_case('statement_about_another_firm', ['periodic'], vendor_statement(REPORTED, about='demo.999'),
             review=['other_firm vendor.june'])
outside_case('statement_from_an_unknown_party', ['periodic'], vendor_statement(('x.1', 20, 'completed', 100), sender='demo.unknown'),
             review=['unreported_activity vendor.june x.1'])
bad = vendor_statement(REPORTED)
bad['lines'][0]['at'] = t(55)
outside_case('line_outside_the_statement_period', ['periodic'], bad, valid=False)

# The firm cites one order number and the vendor uses another for the same deal.
outside_case('order_number_drift', ['periodic'], vendor_statement(('contract.82-B', 10, 'completed', 12500000)),
             review=['reference_mismatch vendor.june contract.82-B e'])
# Gates and notes that come from a rule sheet or from the state's list of registered senders.
outside_case('sender_is_registered', ['periodic'], vendor_statement(REPORTED), known_senders=['demo.vendor.7'], review=[])
outside_case('sender_is_not_registered', ['periodic'], vendor_statement(REPORTED, sender='demo.unknown'),
             known_senders=['demo.vendor.7'], valid=False)
outside_case('statement_without_a_signature', ['periodic'], vendor_statement(REPORTED), rules=DELAWARE_FILE,
             review=['unsigned_statement vendor.june'], missing=[])
outside_case('signed_statement_on_file', ['periodic'], vendor_statement(REPORTED, signed='sig.vendor.june'), rules=DELAWARE_FILE,
             review=[], missing=[])
outside_case('vendor_sent_nothing', ['periodic'], None, rules=DELAWARE_FILE, missing=['no_statement vendor'])
outside_case('statement_stops_before_the_deal', ['periodic'],
             dict(vendor_statement(signed='sig.vendor.june'), end=t(5), submitted=t(60)), rules=DELAWARE_FILE,
             review=[], missing=['no_statement vendor'])
unnamed = load('periodic')
record(unnamed, 'vendor')['data']['registry_ref'] = None
write('examples/unnamed-vendor.json', dict(unnamed, filing_id='f.unnamed-vendor'))
outside_case('vendor_the_state_cannot_identify', ['unnamed-vendor'], None, rules=DELAWARE_FILE, missing=['unidentified_party vendor'])

write('conformance/statements.json', dict(standard=VERSION, cases=outside))
