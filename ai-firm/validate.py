"""Validate one ABRS filing. Review findings do not invalidate disclosures."""
import json,sys
from datetime import datetime
from pathlib import Path
from jsonschema import Draft202012Validator,FormatChecker
formats=FormatChecker()
@formats.checks('date-time',raises=ValueError)
def timestamp(v):
    return not isinstance(v,str) or bool(datetime.strptime(v,'%Y-%m-%dT%H:%M:%SZ'))
schema=json.loads(Path(__file__).with_name('filing.schema.json').read_text())
Draft202012Validator.check_schema(schema)
validator=Draft202012Validator(schema,format_checker=formats)
def check(f):
    errors=[]
    flags=[]
    for err in validator.iter_errors(f):
        relevant=[c for c in err.context if c.schema_path[0] < len(err.validator_value)
                  and isinstance(err.instance,dict)
                  and all(err.instance.get(k)==v['const'] for k,v in err.validator_value[c.schema_path[0]]['properties'].items() if 'const' in v)]
        errors.extend(c.json_path+' '+c.message for c in relevant or [err])
    if errors:
        return errors,flags
    rows=f['records']
    idx={r['id']:r for r in rows}
    if len(idx)!=len(rows): errors.append('duplicate_id')
    if not f['start']<f['end']<=f['submitted']: errors.append('period')
    if f['filing_id'] in (f['replaces'],f['report'].get('previous_filing')): errors.append('self_reference')
    def ref(i,kind,where):
        r=idx.get(i)
        if not r or (kind and r['kind']!=kind) or i==where:
            errors.append('bad_reference '+where+' '+i)
            return None
        return r
    firm=ref(f['entity'],'party','/entity')
    if firm and firm['data']['role']!='entity': errors.append('entity_role')
    report=f['report']
    for i in report.get('incident_ids',[]): ref(i,'incident','/report')
    if report.get('detail')=='summary':
        if len(rows)!=1: errors.append('summary_detail')
        return errors,flags
    for k,n in report.get('counts',{}).items():
        if n!=sum(r['kind']==k and f['start']<=r['at']<f['end'] for r in rows):
            errors.append('count '+k)
    types=dict(operator='party',grantor='party',agent='agent',mandate='mandate',by='party',
               decision='decision',approval='approval',action='action',counterparty='party',
               prior='obligation',incident='incident',target=None,source='party')
    used=set()
    for r in rows:
        d,i,k,t=r['data'],r['id'],r['kind'],r['at']
        if not t<=r['recorded']<=f['submitted'] or t>=f['end']: errors.append('time '+i)
        for field,kind in types.items():
            if d.get(field): ref(d[field],kind,i)
        for c in d.get('context',[]): ref(c,'context',i)
        for field in ['expires','until']:
            if field in d and d[field]<=t: errors.append('interval '+i)
        if k=='obligation':
            p=d['prior']
            if (p is None)!=(d['state']=='created'): errors.append('origin '+i)
            if p and p in used: errors.append('branch '+i)
            if p: used.add(p)
            if p in idx and idx[p]['kind']=='obligation':
                old=idx[p]
                if old['at']>=t or any(d[x]!=old['data'][x] for x in ('action','counterparty','currency')):
                    errors.append('continuity '+i)
    if errors: return errors,flags
    def data(i): return idx[i]['data']
    for r in rows:
        d,i,k,t=r['data'],r['id'],r['kind'],r['at']
        def flag(code): flags.append(code+' '+i)
        if k=='gap': flag('recording_gap')
        if k=='evidence' and d['relation']=='contradicts': flag('conflict')
        if k=='obligation' and data(d['action'])['status']!='completed': flag('unexpected_obligation')
        if k!='action' or d['status']!='completed': continue
        decision=idx[d['decision']]
        q=decision['data']
        g=idx[q['mandate']]
        m=g['data']
        if decision['at']>t: flag('late_decision')
        if not g['at']<=t<m['expires']: flag('outside_term')
        if any(v['kind']=='revocation' and v['data']['mandate']==g['id'] and v['at']<=t for v in rows): flag('revoked')
        if any(q[x]!=m[x] for x in ('agent','operation')): flag('scope_mismatch')
        a=idx.get(d['approval'])
        if a and not (decision['at']<=a['at']<=t and a['data']['decision']==d['decision']
                      and a['data']['currency']==d['currency'] and a['data']['amount_minor']>=d['amount_minor']):
            flag('approval_mismatch')
            a=None
        if d['currency']!=m['currency']: flag('currency_mismatch')
        elif d['amount_minor']>m['limit_minor'] and not a: flag('over_limit_no_approval')
    return errors,flags
def unique(pairs):
    if len(dict(pairs))!=len(pairs): raise ValueError('duplicate JSON key')
    return dict(pairs)
if __name__=='__main__':
    try:
        errors,flags=check(json.loads(Path(sys.argv[1]).read_text(encoding='utf8'),object_pairs_hook=unique))
    except (IndexError,OSError,ValueError) as e:
        errors,flags=[str(e)],[]
    print(json.dumps(dict(valid=not errors,errors=errors,review=flags),indent=2))
    sys.exit(int(bool(errors)))
