'use strict';
const el = id => document.getElementById(id);
let step = 0;
function render(focus) {
  const place = el('place').selectedIndex;
  const county = place === 1, gap = place === 2;
  const agency = ['City of Kettle Butte','Kettle Butte County','Halvorsen'][place];
  const review = county ? 'road access review' : 'health inspection';
  const local = county ? 'County registration' : 'City license';
  const final = gap ? 3 : 4;
  const status = step < 2 ? 'Awaiting state registration' : step === 2 ? 'Ready to send' : step === 3 ? 'Pending review' : 'Approved';
  const rows = [
    ['Business name','Prairie Lantern Bakery LLC'],['Owner','Dana Whitaker'],
    ['Employees','4'],['Taxable sales','Yes'],
    ...(county ? [['Daily traffic at a commercial site','Yes']] : [])
  ];
  const text = [
    'Dana enters the business details once. The portal checks which local office serves this address.',
    gap ? 'Halvorsen handles licensing separately. Dana can still apply for state registration and a tax account here.' :
    county ? 'The county asks whether customers will drive to the site each day. Its road department reviews commercial sites with daily traffic.' :
    'The city asks about food service because a bakery needs a health inspection.',
    'The secretary of state has registered the company. Revenue can now use its business identifier to open a tax account.',
    gap ? 'Dana must contact Halvorsen directly. The state filing is complete, but this receipt says nothing about local approval.' :
    'The owner sees two approvals. A local employee must record the result of the '+review+'. Assume the site passed and review the case as that employee.',
    'Dana can now see the local approval. The state registration and tax account stayed in effect throughout the review.'
  ];
  el('step').textContent = 'Step '+(step+1)+' of '+(final+1);
  el('heading').textContent = ['Review the application','Check the requirements','Use the state identifier',gap?'Contact the city separately':'Review the local request','Read the updated receipt'][step];
  el('place').disabled = step > 0;
  el('back').hidden = !step;
  el('next').textContent = step === final ? 'Compare another location' :
    ['Check requirements','Register the business',gap?'Open the tax account':'Send the remaining requests',county?'Approve road access':'Approve the inspection'][step];
  if(step > 0) rows.splice(1,rows.length-1,
    ['State registration',step >= 2?'Approved':'Ready to file'],
    ['Tax account',step >= 3?'Open':'Waiting'],
    [local,gap?'File separately':status]);
  el('form').innerHTML = '<dl>'+rows.map(([key,val])=>'<div><dt>'+key+'</dt><dd>'+val+'</dd></div>').join('')+'</dl><p>'+text[step]+'</p>';
  el('caption').textContent = [
    'The portal asks the exchange which offices cover the address. Each office publishes its own requirements.',
    'The filing service saves a draft. The registry must issue a business identifier before the other offices can act.',
    'The filing service now identifies the company as the party Dana represents. Each office checks her authority.',
    gap?'The exchange found no local connection. The portal leaves the city decision open.':'Each office returns a separate receipt. The portal can display a pending decision alongside completed work.',
    'The portal checks the local record again and updates the receipt. Only the local office can approve its part.'
  ][step];
  const nodes = [
    ['Secretary of state',step>=2?'The registry issued an identifier.':'The registry handles formation.',
    'The registry receives the business details, including the owners and registered agent. It maintains the entity record and filing history.',step<=2],
    ['Department of Revenue',step>=3?'Revenue opened the account.':'Revenue handles tax registration.',
    'Revenue receives the identifier, activity and two answers about taxable sales and employees. The gateway converts four employees to a yes answer. Revenue maintains accounts and returns.',step===2||step===3],
    [agency,gap?'The city has no connection.':county?'An adapter translates county records.':'The city uses its licensing service.',
    gap?'The portal sends no local application. Dana must confirm local requirements with the city.':
    'The local service receives the identifier, full business details and local answers. '+(county?'The adapter translates county codes and dates. County staff keep using their older registration system.':'The city maintains the license and inspection decision.'),step>=3||step===1],
    ['Authority register','Each agency checks who may act.',
    'The register evaluates who is acting, whom they represent and what they want to do. It records the decision. A filing service needs permission for the specific action.',false]
  ];
  el('map').innerHTML = '<div class="root"><b>Portal and filing API</b><br><small>The gateway retains the application and receipts. The exchange routes requests.</small></div>'+
    nodes.map(([name,summary,detail,on])=>'<div class="node"><details class="'+(on?'active':'')+'"><summary>'+name+'<small>'+summary+'</small></summary><p>'+detail+'</p></details></div>').join('');
  if(focus) el('heading').focus();
}
el('place').onchange = () => render(false);
el('next').onclick = () => {step = step === (el('place').selectedIndex===2?3:4) ? 0 : step+1; render(true);};
el('back').onclick = () => {step=Math.max(0,step-1);render(true);};
el('reset').onclick = () => {step=0;el('place').selectedIndex=0;render(true);};
render(false);
function showDecision(){
  el('decision').textContent = el('revoked').checked ?
    'The register denies the request because the owner revoked the grant.' :
    el('action').selectedIndex === 0 ?
    'The register denies the request because the grant excludes tax returns.' :
    'The grant covers this action. The receiving office still applies its own filing rules.';
}
el('action').onchange = el('revoked').onchange = showDecision;
showDecision();