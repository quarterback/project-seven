// Interactive, browser-local service prototype. No writes to the live exchange.
(function extendedDemoModule(){
"use strict";
const KEY="abx.extended-demo.v1";
const CASES=[
{id:"recent",name:"High Plains Welding Inc.",abi:"DEMO-R01",dissolved:"2026-10-27",years:[2026],route:"standard",owner:"June Albrecht",nameConflict:false},
{id:"old",name:"Solstice Machine LLC",abi:"DEMO-R02",dissolved:"2023-10-27",years:[2023,2024,2025,2026],route:"extended",owner:"Eleanor Vega",nameConflict:true},
{id:"expired",name:"Cedar Basin Supply LLC",abi:"DEMO-R03",dissolved:"2020-10-27",years:[],route:"expired",owner:"Sam Ortiz",nameConflict:false}
];
const steps=["recent","old","examiner","expired","county","local"];
const labels=["Recent dissolution","Older dissolution","State examiner","Past deadline","County joins","Business applies"];
const fresh=()=>({cases:{},county:0,local:"not_filed",events:[]});
function read(){try{return JSON.parse(sessionStorage.getItem(KEY))||fresh()}catch{return fresh()}}
function save(d){sessionStorage.setItem(KEY,JSON.stringify(d))}
function record(d,actor,event){d.events.push({actor,event});save(d)}
function status(d,c){return d.cases[c.id]||{status:"draft",agent:false,signed:false,authority:"listed",evidence:false,name:"",note:""}}
function cost(c){return 100+c.years.length*35+(c.route==="extended"?75:0)}
function badge(v){return h`<span class="badge ${v==="approved"?"good":v==="returned"||v==="denied"?"bad":""}">${({draft:"Not filed",pending:"Awaiting examination",returned:"Action required",approved:"Reinstated",denied:"Denied"})[v]||v}</span>`}
function link(view,label){return h`<a href="#/demonstrations?view=${view}">${label}</a>`}
function shell(view,content,d){
const idx=steps.indexOf(view);
app.innerHTML=h`<div class="small"><a href="#/">Home</a> / <a href="#/tour">Guided tour</a> / Service demonstrations</div>
<h1>Reinstatement and county services</h1><p class="lead">Follow a business filing, examine the same case as a state worker, then connect a new local service.</p>
<div class="notice small"><strong>Interactive policy prototype.</strong> All records are synthetic, stored in this browser session. These actions do not change the live exchange, grant legal standing or collect money. Demonstration date: December 8, 2026.</div>
<nav aria-label="Demonstration steps" style="display:flex;flex-wrap:wrap;gap:.6rem;margin:1rem 0">${steps.map((s,i)=>h`<a class="${s===view?"button":"button secondary"}" ${raw(s===view?'aria-current="step"':"")} href="#/demonstrations?view=${s}">${i+1}. ${labels[i]}</a>`)}</nav>
<section id="demo-content">${content}</section>
<div style="display:flex;flex-wrap:wrap;gap:1rem;margin:1.5rem 0;align-items:center">${idx>0?link(steps[idx-1],"Previous demonstration"):""}${idx<steps.length-1?link(steps[idx+1],"Next: "+labels[idx+1]):link("recent","Return to first demonstration")}<button id="demo-reset" class="secondary">Reset demonstration</button></div>
<details class="card"><summary>Transaction history (${d.events.length})</summary>${d.events.length?h`<table><thead><tr><th>Actor</th><th>Event</th></tr></thead><tbody>${d.events.map(e=>h`<tr><td>${e.actor}</td><td>${e.event}</td></tr>`)}</tbody></table>`:h`<p>No transactions yet.</p>`}</details>`;
document.getElementById("demo-reset").onclick=()=>{save(fresh());render({view:"recent"});location.hash="#/demonstrations?view=recent"};
}
function applicant(view,d){
const c=CASES.find(x=>x.id===view),s=status(d,c);
if(c.route==="expired"){
shell(view,h`<h2>${c.name}</h2><div class="card"><dl><dt>Administrative dissolution</dt><dd>October 27, 2020</dd><dt>Last date to apply</dt><dd>October 27, 2025</dd></dl><div class="notice bad"><strong>Reinstatement is no longer available.</strong> Absaroka allows five years from dissolution.</div><p>You may form a new entity. It receives a new identifier. The old company's debts, tax accounts, contracts and permits do not transfer automatically. Contact Revenue about outstanding obligations.</p><p><a class="button" href="#/start">Start a new business application</a></p></div>`,d);return;
}
const extended=c.route==="extended";
const editable=["draft","returned"].includes(s.status);
shell(view,h`<h2>${extended?"Extended reinstatement":"Standard reinstatement"}</h2><div class="grid two">
<div class="card"><h3>${c.name}</h3><p>${c.abi} · ${c.owner}</p><dl><dt>Dissolved on</dt><dd>${c.dissolved}</dd><dt>Reason</dt><dd>Annual reports not filed</dd><dt>Application status</dt><dd>${badge(s.status)}</dd></dl>
${s.note?h`<div class="notice ${s.status==="denied"?"bad":""}"><strong>Notice from Secretary of State</strong><p>${s.note}</p></div>`:""}
${s.status==="approved"?h`<div class="notice"><strong>Certificate of reinstatement issued (simulated)</strong><p>Original identifier: ${c.abi}. State standing restored. Revenue and local licensing status remain separate.</p></div>`:""}
${editable?h`<form id="demo-application"><h3>Confirm business information</h3>
<p>Principal office: ${extended?"18 Foundry Road, Bison Draw":"41 Mill Road, Two Forks"}. Registered agent on record: ${c.owner}.</p>
<p><label><input type="checkbox" name="agent" ${s.agent?"checked":""} required> The registered agent and address are current, or have been updated in the demonstration record.</label></p>
${extended?h`<h3>Business name</h3><div class="notice">The original name is no longer available. It was released after two years. Enter a distinguishable replacement name.</div><label for="new-name">Replacement legal name</label><input id="new-name" name="name" value="${s.name}" required placeholder="Solstice Fabrication LLC">
<h3>Authority to file</h3><label for="authority">Your relationship to the company</label><select id="authority" name="authority"><option value="listed" ${s.authority==="listed"?"selected":""}>Officer or member listed in registry</option><option value="unlisted" ${s.authority==="unlisted"?"selected":""}>Authorized officer or member not listed</option></select>
<p><label><input type="checkbox" name="evidence" ${s.evidence?"checked":""}> Include simulated signed resolution or equivalent evidence of authority</label></p><p class="small">An examiner checks evidence if the registry cannot establish authority. No personal documents are uploaded in this demo.</p>`:""}
<h3>Annual reports</h3><p>Submit the prefilled reports for ${c.years.join(", ")}. Review the company record before certifying.</p>
<p><label><input type="checkbox" name="signed" required ${s.signed?"checked":""}> I certify that the reports are correct and that I am authorized to request reinstatement.</label></p>
<button>${s.status==="returned"?"Resubmit for examination":"Submit reinstatement"}</button><p class="small">No payment is taken.</p></form>`:h`<p>${s.status==="pending"?"The examiner will decide whether to restore the company.":s.status==="denied"?"The denial notice explains the decision. The prototype does not implement a formal appeal.":"No more state filing steps are due in this example."}</p>${link("examiner","View the state examiner’s work queue")}`}</div>
<div class="card"><h3>Secretary of State fees</h3><table><tbody><tr><td>Reinstatement</td><td>$100</td></tr>${c.years.map(y=>h`<tr><td>${y} annual report and late fee</td><td>$35</td></tr>`)}${extended?h`<tr><td>Extended examination</td><td>$75</td></tr>`:""}<tr><th>Total</th><th>$${cost(c)}</th></tr></tbody></table><h3>What happens next</h3><p>${extended?"A filing examiner checks your application, name and authority. You can respond online if evidence is missing.":"The registry validates your authority, reports and registered agent, then restores standing."}</p><p>Department of Revenue and county obligations are handled independently.</p></div></div>`,d);
const f=document.getElementById("demo-application");if(f)f.onsubmit=e=>{
e.preventDefault();const v=new FormData(f),name=String(v.get("name")||"").trim();
if(extended&&(!name.toLowerCase().endsWith("llc")||name.toLowerCase().replace(/[^a-z0-9]/g,"")==="solsticemachinellc")){document.getElementById("new-name").setCustomValidity("Enter a different name ending in LLC.");f.reportValidity();return}
d.cases[c.id]={status:extended?"pending":"approved",agent:v.has("agent"),signed:v.has("signed"),authority:v.get("authority")||"listed",evidence:v.has("evidence"),name,note:""};
record(d,c.owner,(s.status==="returned"?"Resubmitted":"Submitted")+" "+c.abi+" · $"+cost(c)+" (simulated)");
if(!extended)record(d,"Secretary of State","Validated reports and signatory; restored "+c.abi);
else record(d,"Secretary of State","Received "+c.abi+"; routed to filing examiner");
render({view});
};
const nameInput=document.getElementById("new-name");if(nameInput)nameInput.oninput=()=>nameInput.setCustomValidity("");
}
function examiner(d){
const c=CASES[1],s=status(d,c),r=status(d,CASES[0]);
const canApprove=s.status==="pending"&&s.agent&&s.signed&&!!s.name&&(s.authority==="listed"||s.evidence);
shell("examiner",h`<h2>Secretary of State — filing examination</h2><p>Internal work queue · Business registry</p><div class="card"><h3>Reinstatement work queue</h3><table><thead><tr><th>Business</th><th>Filing type</th><th>Status</th></tr></thead><tbody><tr><td>${CASES[0].name}</td><td>Standard</td><td>${badge(r.status)}</td></tr><tr><td>${c.name}</td><td>Extended</td><td>${badge(s.status)}</td></tr></tbody></table></div>
<div class="grid two"><div class="card"><h3>Case ${c.abi}</h3><p>${c.name} · Dissolved ${c.dissolved}</p><dl><dt>Requested name</dt><dd>${s.name||"Not submitted"}</dd><dt>Annual reports</dt><dd>${s.signed?c.years.join(", "):"Not certified"}</dd><dt>Registered agent</dt><dd>${s.agent?"Confirmed":"Not confirmed"}</dd><dt>Signatory authority</dt><dd>${s.authority==="listed"?"Listed in registry":"Not listed; evidence required"}</dd><dt>Evidence</dt><dd>${s.evidence?"Simulated signed resolution attached":"None attached"}</dd><dt>Fee assessment</dt><dd>$${cost(c)} · payment simulated</dd></dl><h4>Policy checks</h4><ul><li>Two to five years since dissolution: examiner required</li><li>Original name unavailable: replacement required</li><li>Missing reports must be certified</li><li>Authority must be verified from registry or evidence</li></ul></div>
<div class="card"><h3>Decision</h3>${s.status==="pending"?h`<p>${canApprove?"All modeled prerequisites are present. Examine the case before deciding.":"One or more prerequisites are missing. Approval is unavailable."}</p><form id="demo-decision"><label for="reason">Reason or message to applicant (required for return or denial)</label><textarea id="reason" name="reason" rows="4" placeholder="For example, provide a signed resolution establishing authority."></textarea><div style="display:flex;gap:.5rem;flex-wrap:wrap;margin-top:1rem"><button name="decision" value="approved" ${canApprove?"":"disabled"}>Approve</button><button class="secondary" name="decision" value="returned">Request information</button><button class="secondary" name="decision" value="denied">Deny</button></div></form>`:h`<p>${s.status==="draft"?"No application has been submitted.":s.status==="returned"?"Waiting for the applicant to respond.":"Decision recorded."}</p>`}<p>${link("old","Open applicant view")}</p></div></div>`,d);
const f=document.getElementById("demo-decision");if(f)f.onsubmit=e=>{e.preventDefault();const decision=e.submitter.value,reason=f.elements.reason.value.trim();if(decision!=="approved"&&!reason){f.elements.reason.setCustomValidity("Enter the reason.");f.reportValidity();return}if(decision==="approved"&&!canApprove)return;d.cases.old={...s,status:decision,note:reason||(decision==="approved"?"Application approved. Certificate issued under the original business identifier.":"")};record(d,"State filing examiner",decision+" "+c.abi+" — "+d.cases.old.note);render({view:"examiner"})};if(f)f.elements.reason.oninput=()=>f.elements.reason.setCustomValidity("");
}
function county(d){
const labels=["Authorize participation","Publish service requirements","Test routing and receipts","Activate service"];
const explanations=["Halvorsen County designates the County Clerk as service owner and agrees to accept filings from the state portal.","County business registration covers Bison Draw, David and Solomon Station, not the five incorporated cities. The county chooses its own fields and $45 fee.","The exchange validates access rights, sends a synthetic registration to the county adapter, and checks the returned receipt. No actual network test is run in this prototype.","The service becomes discoverable for its three unincorporated places. The county retains its own record and decision authority."];
shell("county",h`<h2>Halvorsen County — join the exchange</h2><p>County population: 5,509. Existing business records remain with the county clerk.</p><div class="grid two"><div class="card"><h3>Onboarding checklist</h3>${labels.map((label,i)=>h`<div style="padding:.8rem 0;border-bottom:1px solid #ddd"><strong>${i+1}. ${label}</strong><p>${explanations[i]}</p><p class="small">${d.county>i?"Complete":d.county===i?"Ready":"Waiting for previous step"}</p>${d.county===i?h`<button data-stage="${i}">${["Authorize participation","Publish requirements","Run simulated test","Activate county service"][i]}</button>`:""}</div>`)}</div><div class="card"><h3>Service profile</h3><dl><dt>Authority</dt><dd>Halvorsen County Clerk</dd><dt>Service</dt><dd>Unincorporated business registration</dd><dt>Jurisdiction</dt><dd>Bison Draw, David, Solomon Station</dd><dt>Fee</dt><dd>$45 per year (proposed)</dd><dt>Additional questions</dt><dd>Employees on premises; customer visits; road access</dd><dt>Review</dt><dd>Clerk reviews customer-facing premises</dd><dt>Exchange status</dt><dd>${d.county===4?"Active — discoverable in simulated catalog":"Not available to applicants"}</dd></dl><p>Existing system → County adapter → Exchange → Business portal</p><p>Only the county receives its additional questions.</p>${link("local","See what changes in the business portal")}</div></div>`,d);
app.querySelectorAll("[data-stage]").forEach(b=>b.onclick=()=>{if(Number(b.dataset.stage)!==d.county)return;d.county++;record(d,"Halvorsen County",labels[d.county-1]+" completed (simulated)");render({view:"county"})});
}
function local(d){
shell("local",h`<h2>Business registration in Bison Draw</h2><div class="card"><h3>Prairie Instrument Repair LLC</h3><p>Existing state business · Bison Draw, Halvorsen County · Unincorporated</p><dl><dt>Secretary of State</dt><dd>Active</dd><dt>Department of Revenue</dt><dd>Registered</dd><dt>County registration</dt><dd>${d.county<4?"County service not available through the exchange":d.local==="pending"?"Received by county — awaiting review":d.local==="approved"?"Active":"Application available · $45"}</dd></dl>
${d.county<4?h`<div class="notice">Halvorsen County has not activated its service. The portal cannot accept a county application yet.</div><p>${link("county","Open county onboarding")}</p>`:d.local==="not_filed"?h`<form id="local-form"><h3>County's additional questions</h3><p>The portal already has the company name and address. Only the county needs these answers.</p><label for="employees">Employees at this location</label><input id="employees" name="employees" type="number" min="0" required value="2"><p><label><input name="visits" type="checkbox" checked> Customers visit the premises</label></p><label for="road">Road access</label><select id="road" name="road"><option>County road</option><option>State highway</option><option>Private road</option></select><p><button>Submit county registration</button></p></form>`:h`<h3>County receipt</h3><p>Service: Halvorsen County business registration · Fee: $45 (not collected)</p><p>${d.local==="pending"?"Pending clerk review":"Registration issued"}</p>${d.local==="pending"?h`<button id="local-approve">Switch to county clerk and approve</button>`:""}`}</div>`,d);
const f=document.getElementById("local-form");if(f)f.onsubmit=e=>{e.preventDefault();const form=new FormData(f);d.local=form.has("visits")?"pending":"approved";record(d,"Business portal","Submitted shared business record and county-only answers to simulated Halvorsen service");record(d,"Halvorsen County","Receipt: "+d.local);render({view:"local"})};
const b=document.getElementById("local-approve");if(b)b.onclick=()=>{d.local="approved";record(d,"County clerk","Approved county registration; state standing unchanged");render({view:"local"})};
}
function render(params={}){
const view=steps.includes(params.view)?params.view:"recent",d=read();
if(view==="examiner")examiner(d);else if(view==="county")county(d);else if(view==="local")local(d);else applicant(view,d);
}
// Offer the separate walkthrough from both ends of the existing guided tour.
for (const step of [TOUR[0], TOUR[TOUR.length - 1]]) {
  const original = step.body;
  step.body = t => h`${original(t)}<p><a href="#/demonstrations">Open the reinstatement and county onboarding walkthrough.</a></p>`;
}
ROUTES.unshift([/^\/demonstrations$/, params => {
  if (tourState()) {
    tourSave(null);
    document.querySelectorAll(".tour-target").forEach(e => e.classList.remove("tour-target"));
    tourRender();
  }
  render(params);
}]);
})();
