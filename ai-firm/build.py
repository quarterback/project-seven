"""Generate the exchange schema and synthetic fixtures."""
import json
from pathlib import Path
def write(path,obj):
    Path(path).write_text(json.dumps(obj,indent=2)+'\n')
def obj(**fields):
    return dict(type='object',additionalProperties=False,required=list(fields),properties=fields)
def arr(items):
    return dict(type='array',items=items)
def choice(values):
    return dict(enum=values.split())
def fixed(v):
    return dict(const=v)
key=dict(type='string',pattern='^[A-Za-z0-9][A-Za-z0-9_.:-]{0,95}$')
keys=dict(arr(key),uniqueItems=True)
time=dict(type='string',format='date-time',pattern='^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$')
num=dict(type='integer',minimum=0,maximum=9007199254740991)
currency=dict(type='string',pattern='^[A-Z]{3}$')
def nullable(x):
    return dict(anyOf=[x,dict(type='null')])
money=dict(amount_minor=num,currency=currency)
fields={
'party':dict(role=choice('entity principal provider reviewer counterparty'),registry_ref=nullable(key)),
'agent':dict(operator=key,release=key),
'mandate':dict(grantor=key,agent=key,operation=key,expires=time,limit_minor=num,currency=currency),
'revocation':dict(mandate=key,by=key),
'context':dict(item_ref=key,access=choice('accessible retrieved supplied blocked unknown')),
'decision':dict(agent=key,mandate=key,context=keys,operation=key),
'approval':dict(by=key,decision=key,**money),
'action':dict(decision=key,approval=nullable(key),status=choice('attempted refused failed completed'),**money),
'obligation':dict(action=key,counterparty=key,state=choice('created amended fulfilled disputed defaulted cancelled'),prior=nullable(key),**money),
'intervention':dict(by=key,target=key,measure=choice('pause resume override deny')),
'incident':dict(target=key,category=key,impact=choice('unknown suspected confirmed')),
'remedy':dict(incident=key,by=key,measure=key,status=choice('proposed initiated completed failed')),
'evidence':dict(target=key,source=key,artifact_ref=key,relation=choice('supports contradicts inconclusive')),
'attestation':dict(target=key,by=key,assertion=choice('confirms disputes cannot_verify'),proof_ref=key),
'gap':dict(until=time,reason=key)}
def event(kind,data):
    return obj(id=key,kind=fixed(kind),at=time,recorded=time,source_ref=key,data=obj(**data))
reports={}
for kind,extra in dict(registration={},change=dict(previous_filing=key),periodic=dict(detail=choice('summary full'),counts=obj(**{k:num for k in fields})),incident=dict(incident_ids=dict(keys,minItems=1)),examination=dict(request_ref=key)).items():
    reports[kind]=obj(type=fixed(kind),**extra)
schema=obj(version=fixed('0.1.0'),profile=fixed('core'),filing_id=key,entity=key,
           start=time,end=time,submitted=time,replaces=nullable(key),
           report=dict(oneOf=list(reports.values())),
           records=dict(arr(dict(oneOf=[event(k,v) for k,v in fields.items()])),minItems=1))
schema['$schema']='https://json-schema.org/draft/2020-12/schema'
write('filing.schema.json',schema)
def t(i):
    return '2026-06-01T10:%02d:00Z'%i
rows=[]
def add(i,k,**data):
    when=t(len(rows))
    rows.append(dict(id=i,kind=k,at=when,recorded=when,source_ref='demo.'+k,data=data))
for i,role in [('firm','entity'),('owner','principal'),('officer','reviewer'),('vendor','counterparty')]:
    add(i,'party',role=role,registry_ref='demo.001' if i=='firm' else None)
add('bot','agent',operator='firm',release='v2')
add('grant','mandate',grantor='owner',agent='bot',operation='purchase',expires=t(55),limit_minor=10000000,currency='USD')
add('terms','context',item_ref='terms.v3',access='supplied')
add('d','decision',agent='bot',mandate='grant',context=['terms'],operation='purchase')
base=dict(version='0.1.0',profile='core',entity='firm',start=t(0),end=t(50),submitted=t(51),replaces=None,records=rows)
def save(kind,**extra):
    write('examples/'+kind+'.json',dict(base,filing_id='f.'+kind,report=dict(type=kind,**extra)))
save('registration')
add('stop','revocation',mandate='grant',by='owner')
save('change',previous_filing='f.registration')
amount=dict(amount_minor=12500000,currency='USD')
add('x','action',decision='d',approval=None,status='completed',**amount)
add('debt','obligation',action='x',counterparty='vendor',state='created',prior=None,**amount)
add('e','evidence',target='x',source='vendor',artifact_ref='contract.82',relation='supports')
add('case','incident',target='x',category='authority',impact='suspected')
add('fix','remedy',incident='case',by='officer',measure='seek_release',status='initiated')
save('incident',incident_ids=['case'])
save('examination',request_ref='req.42')
save('periodic',detail='full',counts={k:sum(r['kind']==k for r in rows) for k in fields})
summary=json.loads(Path('examples/periodic.json').read_text())
summary['report']['detail']='summary'
summary['records']=rows[:1]
summary['filing_id']='f.summary'
write('examples/summary.json',summary)
