"""Reference recorder: writes records as an agent works and builds the filings a state asks for.

The recorder sits between an agent and the tools it uses to spend money or sign a deal.
The agent calls act(). The recorder writes the decision before the tool runs and the result
after it. The agent never writes its own history. The recorder records. It does not decide
whether an action is allowed.

A tool is any function that returns a dict:

    status       'completed', 'refused', 'failed' or 'attempted'
    source       id of the party whose system produced the result (optional)
    receipt_ref  that party's reference for the result (optional)
    obligation   dict(counterparty=...) for a new commitment, or dict(prior=..., state=...)
                 to move an existing commitment to a new state (optional)
"""
import json
from datetime import datetime, timedelta, timezone

from validate import KINDS, REFS, STAMP, when

VERSION = '0.2.0'


class Recorder:
    def __init__(self, entity, rules=None, clock=None, sign=None, journal=None):
        self.entity = entity
        self.rules = rules
        self.values = {k: v['value'] for k, v in rules['rules'].items()} if rules else {}
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.sign = sign
        self.journal = journal
        self.rows = []
        self.filings = []
        self.reported = set()
        self.last = None
        self.paused = None
        self.period_start = None

    # --- Time ---------------------------------------------------------------------------

    def now(self):
        """The current second. The format cannot order two events inside one second, so
        the recorder never hands out the same second twice."""
        t = self.clock().replace(microsecond=0, tzinfo=None)
        if self.last and t <= self.last:
            t = self.last + timedelta(seconds=1)
        self.last = t
        return t.strftime(STAMP)

    # --- Records ------------------------------------------------------------------------

    def write(self, kind, id=None, at=None, source_ref='recorder', **data):
        stamp = self.now()
        rec = dict(id=id or '%s.%04d' % (kind, len(self.rows) + 1), kind=kind, at=at or stamp, recorded=stamp,
                   source_ref=source_ref, signed_ref=None, data=data)
        if self.sign and kind in self.values.get('signed_kinds', [kind]):
            rec['signed_ref'] = self.sign(rec)
        self.rows.append(rec)
        if self.journal:
            with open(self.journal, 'a', encoding='utf8') as out:
                out.write(json.dumps(rec, sort_keys=True) + '\n')
        if self.period_start is None:
            self.period_start = rec['at']
        return rec['id']

    def get(self, id):
        return next(r for r in self.rows if r['id'] == id)

    def party(self, id, role, registry_ref=None):
        return self.write('party', id, role=role, registry_ref=registry_ref)

    def agent(self, id, operator, release):
        return self.write('agent', id, operator=operator, release=release)

    def grant(self, id, grantor, agent, operation, limit_minor, currency, days):
        expires = (when(self.now()) + timedelta(days=days)).strftime(STAMP)
        return self.write('mandate', id, grantor=grantor, agent=agent, operation=operation, expires=expires,
                          limit_minor=limit_minor, currency=currency)

    def revoke(self, mandate, by, id=None):
        return self.write('revocation', id, mandate=mandate, by=by)

    def context(self, item_ref, access, id=None):
        return self.write('context', id, item_ref=item_ref, access=access)

    def approve(self, by, decision, amount_minor, currency, id=None):
        return self.write('approval', id, by=by, decision=decision, amount_minor=amount_minor, currency=currency)

    def intervene(self, by, target, measure, id=None):
        return self.write('intervention', id, by=by, target=target, measure=measure)

    def capital(self, cash_minor, assets_minor, liabilities_minor, currency, source_ref='recorder', id=None):
        return self.write('capital', id, source_ref=source_ref, cash_minor=cash_minor, assets_minor=assets_minor,
                          liabilities_minor=liabilities_minor, currency=currency)

    def incident(self, target, category, impact, happened=None, id=None):
        """happened is when the event took place. The record's discovery time is now."""
        stamp = self.now()
        return self.write('incident', id, at=happened or stamp, target=target, category=category, impact=impact,
                          discovered=stamp)

    def remedy(self, incident, by, measure, status, id=None):
        return self.write('remedy', id, incident=incident, by=by, measure=measure, status=status)

    def evidence(self, target, source, artifact_ref, relation='supports', id=None):
        return self.write('evidence', id, target=target, source=source, artifact_ref=artifact_ref, relation=relation)

    def attest(self, target, by, assertion, proof_ref, id=None):
        return self.write('attestation', id, target=target, by=by, assertion=assertion, proof_ref=proof_ref)

    def pause(self):
        """The recorder stops seeing the agent's work, for example during an outage."""
        self.paused = self.now()

    def resume(self, reason):
        """Recording is back. The time it was away is disclosed as a gap."""
        started, self.paused = self.paused, None
        return self.write('gap', at=started, until=self.now(), reason=reason)

    # --- The agent's side ---------------------------------------------------------------

    def decide(self, agent, mandate, operation, context=()):
        return self.write('decision', agent=agent, mandate=mandate, operation=operation, context=list(context))

    def act(self, agent, mandate, operation, amount_minor, currency, tool, context=(), approval=None, decision=None):
        """Run one tool call for the agent and record it. Returns (action id, tool result).
        Pass decision to carry out a choice that was recorded earlier, such as a queued order."""
        decision = decision or self.decide(agent, mandate, operation, context)
        try:
            result = tool() or {}
            status = result.get('status', 'completed')
        except Exception as error:  # a tool that breaks is a failed action, and is still recorded
            result, status = dict(error=str(error)), 'failed'
        action = self.write('action', decision=decision, approval=approval, status=status,
                            amount_minor=amount_minor, currency=currency)
        if result.get('receipt_ref') and result.get('source'):
            self.evidence(action, result['source'], result['receipt_ref'])
        owed = result.get('obligation')
        if owed and owed.get('prior'):
            old = self.get(owed['prior'])['data']
            result['obligation_id'] = self.write(
                'obligation', action=old['action'], counterparty=old['counterparty'], state=owed['state'],
                prior=owed['prior'], amount_minor=owed.get('amount_minor', old['amount_minor']), currency=old['currency'])
        elif owed and status == 'completed':
            result['obligation_id'] = self.write(
                'obligation', action=action, counterparty=owed['counterparty'], state='created', prior=None,
                amount_minor=owed.get('amount_minor', amount_minor), currency=currency)
        return action, result

    # --- Filings ------------------------------------------------------------------------

    def closure(self, ids):
        """The named records and every record they depend on."""
        idx = {r['id']: r for r in self.rows}
        keep, todo = set(), list(ids)
        while todo:
            i = todo.pop()
            if i in keep or i not in idx:
                continue
            keep.add(i)
            d = idx[i]['data']
            todo.extend(d[f] for f in REFS if d.get(f))
            todo.extend(d.get('context', []))
            if idx[i]['kind'] == 'mandate':  # a permission never travels without its withdrawals
                todo.extend(r['id'] for r in self.rows if r['kind'] == 'revocation' and r['data']['mandate'] == i)
        keep.add(self.entity)
        return [r for r in self.rows if r['id'] in keep]

    def about(self, ids):
        """Records that point at any of the named records, such as remedies and evidence."""
        ids = set(ids)
        return [r['id'] for r in self.rows if any(r['data'].get(f) in ids for f in REFS)]

    def filing(self, type, records, start=None, end=None, **report):
        end = end or self.now()
        records = [r for r in records if r['at'] < end]
        f = dict(version=VERSION, profile=self.rules['profile'] if self.rules else 'core',
                 filing_id='%s.%04d.%s' % (self.entity, len(self.filings) + 1, type), entity=self.entity,
                 start=start or min(r['at'] for r in records), end=end, submitted=self.now(), replaces=None,
                 report=dict(type=type, **report), records=records)
        self.filings.append(f)
        return f

    def previous(self):
        return self.filings[-1]['filing_id']

    def registration(self):
        return self.filing('registration', list(self.rows))

    def change(self, ids):
        return self.filing('change', self.closure(ids), previous_filing=self.previous())

    def periodic(self, detail=None, end=None):
        """A return for the time since the last periodic return, or since the first record."""
        start, end = self.period_start, end or self.now()
        detail = detail or self.values.get('periodic_detail', 'full')
        inside = [r for r in self.rows if start <= r['at'] < end]
        counts = {k: sum(r['kind'] == k for r in inside) for k in KINDS}
        records = self.closure([r['id'] for r in inside]) if detail == 'full' else [self.get(self.entity)]
        self.period_start = end
        return self.filing('periodic', records, start=start, end=end, detail=detail, counts=counts)

    def incident_report(self, ids):
        self.reported.update(ids)
        related = list(ids) + self.about(ids)
        targets = [self.get(i)['data']['target'] for i in ids]
        return self.filing('incident', self.closure(related + targets + self.about(targets)), incident_ids=list(ids))

    def examination(self, request_ref, ids):
        return self.filing('examination', self.closure(list(ids) + self.about(ids)), request_ref=request_ref)

    def closing(self, reason):
        return self.filing('closing', list(self.rows), previous_filing=self.previous(), reason=reason)

    def due(self):
        """What the rule sheet says is owed right now. The recorder reads the state's rules
        so that nobody has to explain them to the agent."""
        owed = []
        now = self.clock().replace(microsecond=0, tzinfo=None)
        if not any(f['report']['type'] == 'registration' for f in self.filings):
            owed.append(dict(report='registration', reason='no registration on file'))
        every = self.values.get('periodic_every_days')
        if every and self.period_start and now >= when(self.period_start) + timedelta(days=every):
            owed.append(dict(report='periodic', reason='%d days since the last period began' % every))
        hours = self.values.get('incident_due_hours')
        for r in self.rows:
            if r['kind'] == 'incident' and r['id'] not in self.reported:
                by = when(r['data']['discovered']) + timedelta(hours=hours) if hours is not None else None
                owed.append(dict(report='incident', incident=r['id'], due=by.strftime(STAMP) if by else None,
                                 reason='incident not yet reported'))
        return owed
