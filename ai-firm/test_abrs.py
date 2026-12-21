import json
import tempfile
import unittest
from pathlib import Path

import demo
from history import Desk, check_history
from reconcile import check_statement, missing_statements, reconcile
from recorder import Recorder
from validate import check, read

HERE = Path(__file__).parent
FOUND = ['revoked x', 'over_limit_no_approval x']


def fresh(x):
    """A copy in which no two filings share a record object."""
    return json.loads(json.dumps(x))


def example(name):
    return json.loads((HERE / 'examples' / (name + '.json')).read_text())


class Core(unittest.TestCase):
    def setUp(self):
        self.f = example('examination')
        self.r = {r['id']: r for r in self.f['records']}

    def test_all(self):
        for p in (HERE / 'examples').glob('*.json'):
            self.assertEqual(check(json.loads(p.read_text()))[0], [], p.name)

    def test_flags(self):
        self.assertEqual(check(self.f), ([], FOUND))

    def test_clean(self):
        self.f['records'].remove(self.r['stop'])
        self.r['grant']['data']['limit_minor'] = 12500000
        self.assertEqual(check(self.f), ([], []))

    def test_broken(self):
        for key, value in [('decision', 'firm'), ('approval', 'absent'), ('status', 'invented'), ('amount_minor', -1)]:
            self.setUp()
            self.r['x']['data'][key] = value
            self.assertTrue(check(self.f)[0])

    def test_clock(self):
        self.r['x']['at'] = '2026-02-31T00:00:00Z'
        self.assertTrue(check(self.f)[0])

    def test_duplicate(self):
        self.f['records'].append(self.r['stop'])
        self.assertTrue(check(self.f)[0])

    def test_signature_field_is_required(self):
        del self.r['x']['signed_ref']
        self.assertTrue(check(self.f)[0])

    def test_bad_rule_sheet(self):
        self.assertTrue(check(self.f, dict(profile='core'))[0])


class Conformance(unittest.TestCase):
    def test_cases(self):
        cases = json.loads((HERE / 'conformance' / 'cases.json').read_text())['cases']
        self.assertGreater(len(cases), 20)
        for c in cases:
            rules = read(HERE / c['rules']) if c['rules'] else None
            errors, review = check(c['filing'], rules)
            want = c['expect']
            self.assertEqual(not errors, want['valid'], c['name'])
            for code in want['errors'] or []:
                self.assertIn(code, errors, c['name'])
            if want['review'] is not None:
                self.assertEqual(review, want['review'], c['name'])


class OutsideStatements(unittest.TestCase):
    def test_cases(self):
        cases = json.loads((HERE / 'conformance' / 'statements.json').read_text())['cases']
        self.assertGreaterEqual(len(cases), 18)
        for c in cases:
            rules = read(HERE / c['rules']) if c['rules'] else None
            filings = [example(n) for n in c['filings']]
            sent = [c['statement']] if c['statement'] else []
            want = c['expect']
            if sent:
                self.assertEqual(not check_statement(sent[0], c['known_senders']), want['valid'], c['name'])
            if want['review'] is not None:
                self.assertEqual(reconcile(filings, sent, rules), want['review'], c['name'])
            if want['missing'] is not None:
                self.assertEqual(missing_statements(filings, sent, rules), want['missing'], c['name'])


class Reporting(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.steps, cls.series, cls.desk = demo.run(out=None, quiet=True)
        cls.by = {name[3:]: receipt for name, _, receipt in cls.steps}
        cls.filings = [f for _, f, _ in cls.steps if 'filing_id' in f]
        cls.statements = [f for _, f, _ in cls.steps if 'statement_id' in f]

    def test_every_filing_is_accepted(self):
        self.assertTrue(all(r['accepted'] for _, _, r in self.steps))
        self.assertEqual(self.series, ([], []))

    def test_clean_filings(self):
        self.assertEqual(self.by['registration']['review'], [])
        self.assertEqual(self.by['change']['review'], [])

    def test_order_after_revocation_is_reported_and_flagged(self):
        for name in ('incident', 'examination'):
            codes = [x.split()[0] for x in self.by[name]['review']]
            self.assertEqual(codes, ['revoked', 'over_limit_no_approval'])

    def test_capital_and_closing(self):
        self.assertIn('below_minimum_capital', ' '.join(self.steps[5][2]['review']))
        closing = [x.split()[0] for x in self.by['closing']['review']]
        self.assertIn('open_obligation', closing)
        self.assertIn('recording_gap', closing)

    def test_signed_and_committed_examples_match(self):
        self.assertFalse(any('unsigned' in x for _, _, r in self.steps for x in r['review']))
        for name, filing, _ in self.steps:
            self.assertEqual(json.loads((HERE / 'examples' / 'delaware' / (name + '.json')).read_text()), filing, name)

    def test_changed_record(self):
        later = fresh(self.filings)
        later[5]['records'][0]['data']['registry_ref'] = 'other'
        self.assertTrue(any(e.startswith('changed_record') for e in check_history(later)[0]))

    def test_omitted_revocation(self):
        later = fresh(self.filings)
        later[3]['records'] = [r for r in later[3]['records'] if r['kind'] != 'revocation']
        self.assertTrue(any(x.startswith('omitted_revocation') for x in check_history(later)[1]))

    def test_missing_period(self):
        without = [f for f in self.filings if not f['filing_id'].endswith('0002.periodic')]
        self.assertEqual(check_history(without)[0], [])
        shifted = fresh(self.filings)
        shifted[5]['start'] = '2027-04-10T00:00:00Z'
        self.assertTrue(any(x.startswith('period_gap') for x in check_history(shifted)[1]))

    def test_links(self):
        loop = fresh(self.filings[:2])
        loop[0]['replaces'], loop[1]['replaces'] = loop[1]['filing_id'], loop[0]['filing_id']
        self.assertTrue(any(e.startswith('cycle') for e in check_history(loop)[0]))
        self.assertTrue(any(e.startswith('unknown_filing') for e in check_history(self.filings[4:5])[0]))

    def test_order_left_out_of_every_filing(self):
        hidden = 'vendor-b.contract.97'
        self.assertNotIn(hidden, json.dumps(self.filings))
        self.assertTrue(all(r['accepted'] for _, _, r in self.steps))
        self.assertEqual(self.series, ([], []))
        self.assertEqual(self.by['statement-bank']['review'], [])
        self.assertEqual(self.by['statement-vendor-a']['review'], [])
        self.assertEqual(self.by['statement-vendor-b']['review'], ['unreported_activity vendor-b.2027-h1 ' + hidden])
        self.assertEqual(self.desk.reconcile(), ['unreported_activity vendor-b.2027-h1 ' + hidden])

    def test_desk_rejects_a_bad_statement(self):
        desk = Desk()
        bad = fresh(self.statements[0])
        bad['end'] = bad['start']
        self.assertFalse(desk.receive_statement(bad)['accepted'])
        self.assertEqual(desk.statements, [])
        self.assertFalse(desk.receive_statement('not a statement')['accepted'])
        stranger = fresh(self.statements[0])
        stranger['sender']['registry_ref'] = 'de.corp.9999'
        self.assertEqual(self.desk.receive_statement(stranger)['errors'], ['unknown_sender'])
        self.desk.receipts.pop()

    def test_desk_rejects_and_keeps_nothing(self):
        desk = Desk()
        bad = fresh(self.filings[0])
        bad['profile'] = 'core'
        del bad['records'][0]['signed_ref']
        receipt = desk.receive(bad)
        self.assertFalse(receipt['accepted'])
        self.assertEqual(desk.filings, [])
        self.assertFalse(desk.receive('not a filing')['accepted'])


class Recording(unittest.TestCase):
    def test_broken_tool_is_recorded_and_journal_is_written(self):
        with tempfile.TemporaryDirectory() as folder:
            journal = Path(folder) / 'journal.jsonl'
            rec = Recorder('firm', journal=journal)
            rec.party('firm', 'entity')
            rec.party('owner', 'principal')
            rec.agent('bot', 'firm', 'v1')
            rec.grant('grant', 'owner', 'bot', 'purchase', 100, 'USD', days=1)

            def tool():
                raise RuntimeError('vendor offline')

            action, result = rec.act('bot', 'grant', 'purchase', 50, 'USD', tool)
            self.assertEqual(rec.get(action)['data']['status'], 'failed')
            self.assertEqual(len(journal.read_text().splitlines()), len(rec.rows))
            filing = rec.registration()
            self.assertEqual(check(filing), ([], []))
            self.assertEqual(filing['profile'], 'core')
            times = [r['recorded'] for r in rec.rows]
            self.assertEqual(len(set(times)), len(times))


if __name__ == '__main__':
    unittest.main()
