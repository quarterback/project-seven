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
const labels=["Reinstate a recently dissolved business","Reinstate an older business","Examine the filing as the state","Try to reinstate after the deadline","Add a county to the exchange","Register with the new county service"];
const fresh=()=>({cases:{},county:0,local:"not_filed",events:[]});
function read(){try{return JSON.parse(sessionStorage.getItem(KEY))||fresh()}catch{return fresh()}}
function save(d){sessionStorage.setItem(KEY,JSON.stringify(d))}
function record(d,actor,event){d.events.push({actor,event});save(d)}
function status(d,c){return d.cases[c.id]||{status:"draft",agent:false,signed:false,authority:"listed",evidence:false,name:"",note:""}}
function cost(c){return 100+c.years.length*35+(c.route==="extended"?75:0)}
function day(iso){return new Date(iso+"T12:00:00").toLocaleDateString("en-US",{month:"long",day:"numeric",year:"numeric"})}
function and(a){a=a.map(String);return a.length<2?a.join(""):a.slice(0,-1).join(", ")+" and "+a[a.length-1]}
function badge(v){return h`<span class="badge ${v==="approved"?"ok":v==="pending"?"info":v==="returned"?"warn":v==="denied"?"bad":""}">${({draft:"Not sent",pending:"Waiting for review",returned:"Needs more information",approved:"Reinstated",denied:"Denied"})[v]||v}</span>`}
function link(view,label){return h`<a href="#/demonstrations?view=${view}">${label}</a>`}
function shell(view,content,d){
const idx=steps.indexOf(view);
app.innerHTML=h`<p class="small"><a href="#/">Home</a></p>
<h1>Reinstate a business or add a county</h1>
<p class="lead measure">Play each part in turn: a business owner reinstating a dissolved company, the state worker who
examines the filing, and a county joining the exchange. Your changes stay in this browser and don't touch the exchange.
No payment is taken.</p>
<nav aria-label="Demonstration steps"><ol>${steps.map((s,i)=>s===view?h`<li><strong aria-current="step">${labels[i]}</strong></li>`:h`<li>${link(s,labels[i])}</li>`)}</ol></nav>
<section id="demo-content" class="measure">${content}</section>
<p class="row" style="margin-top:var(--spacing-xl)">${idx>0?h`<span>Previous: ${link(steps[idx-1],labels[idx-1])}</span>`:""}${idx<steps.length-1?h`<span>Next: ${link(steps[idx+1],labels[idx+1])}</span>`:link("recent","Go back to the first step")}</p>
<p><button id="demo-reset" class="link">Start the demonstration over</button></p>
<details class="measure"><summary>History (${d.events.length})</summary>${d.events.length?h`<table class="fit stack"><tbody>${d.events.map(e=>h`<tr><td><strong>${e.actor}</strong></td><td>${e.event}</td></tr>`)}</tbody></table>`:h`<p>Nothing has happened yet.</p>`}</details>`;
document.getElementById("demo-reset").onclick=()=>{save(fresh());location.hash="#/demonstrations?view=recent";render({view:"recent"})};
}
function applicant(view,d){
const c=CASES.find(x=>x.id===view),s=status(d,c);
if(c.route==="expired"){
shell(view,h`<h2>${c.name}</h2>
<dl class="facts"><dt>Dissolved by the state</dt><dd>${day(c.dissolved)}</dd><dt>Last day to apply</dt><dd>${day("2025-10-27")}</dd></dl>
<div class="notice bad"><strong>You can't reinstate this business.</strong> Absaroka allows five years from the day the state dissolves a business.</div>
<p>You can form a new business instead. It gets a new Absaroka Business Identifier (ABI). The old company's debts, tax
accounts, contracts and permits don't move to the new one. Contact the Department of Revenue about anything the old company owes.</p>
<p><a class="button" href="#/start">Start a new business</a></p>`,d);return;
}
const extended=c.route==="extended";
const editable=["draft","returned"].includes(s.status);
shell(view,h`<h2>${c.name}</h2>
<p>${extended?"The state dissolved this business more than two years ago, so a filing examiner reviews the application. You'll also need a new name.":"The state dissolved this business less than two years ago, so you can reinstate it online right away."}</p>
<dl class="facts"><dt>ABI</dt><dd class="mono">${c.abi}</dd><dt>Owner</dt><dd>${c.owner}</dd><dt>Dissolved by the state</dt><dd>${day(c.dissolved)}</dd><dt>Why</dt><dd>The business didn't file its annual reports</dd><dt>Your application</dt><dd>${badge(s.status)}</dd></dl>
${s.note?h`<div class="notice ${s.status==="denied"?"bad":s.status==="returned"?"warn":"ok"}"><strong>Message from the Secretary of State</strong><p>${s.note}</p></div>`:""}
${s.status==="approved"?h`<p>The Secretary of State reinstated this business. It keeps its identifier, <span class="mono">${c.abi}</span>. Your tax accounts and local licenses don't change, because each agency keeps its own records.</p>`:""}
${editable?h`<form id="demo-application">
<h3>Check the business information</h3>
<p>Principal office: ${extended?"18 Foundry Road, Bison Draw":"41 Mill Road, Two Forks"}. Registered agent: ${c.owner}.</p>
<p><label><input type="checkbox" name="agent" ${s.agent?"checked":""} required> The registered agent and address are correct.</label></p>
${extended?h`<h3>Choose a new business name</h3>
<p>The state releases a dissolved company's name after two years, so the original name is no longer yours. Enter a different name.</p>
<label for="new-name">New legal name</label><p class="small muted" id="new-name-hint">For example, Solstice Fabrication LLC</p>
<input id="new-name" name="name" value="${s.name}" required aria-describedby="new-name-hint">
<h3>Show that you can file for the company</h3>
<label for="authority">Your role in the company</label><select id="authority" name="authority"><option value="listed" ${s.authority==="listed"?"selected":""}>Officer or member listed in the state's records</option><option value="unlisted" ${s.authority==="unlisted"?"selected":""}>Officer or member not listed in the state's records</option></select>
<p><label><input type="checkbox" name="evidence" ${s.evidence?"checked":""}> Attach a signed resolution or other proof that you can act for the company</label></p>
<p class="small">An examiner checks this proof when the state's records don't list you. This demo doesn't upload files, so the box stands in for one.</p>`:""}
<h3>File the overdue annual reports</h3>
<p>We filled in the ${c.years.length>1?"reports":"report"} for ${and(c.years)} from the company's record. Check ${c.years.length>1?"them":"it"} before you certify.</p>
<p><label><input type="checkbox" name="signed" required ${s.signed?"checked":""}> I certify that the reports are correct and that I can request reinstatement for this company.</label></p>
<p><button>${s.status==="returned"?"Send your answer":extended?"Send for review":"Reinstate the business"}</button></p></form>`
:h`<p>${s.status==="pending"?"A filing examiner will decide whether to reinstate the company.":s.status==="denied"?"The message explains why the state denied the application. This demo doesn't include appeals.":"You have nothing else to file with the state."}</p><p>${link("examiner","See the examiner's work queue")}</p>`}
<h3>What it costs</h3>
<table class="fit stack costs"><tbody><tr><td>Reinstatement</td><td>$100</td></tr>${c.years.map(y=>h`<tr><td>${y} annual report and late fee</td><td>$35</td></tr>`)}${extended?h`<tr><td>Review by a filing examiner</td><td>$75</td></tr>`:""}<tr><td><strong>Total</strong></td><td><strong>$${cost(c)}</strong></td></tr></tbody></table>
<h3>What happens next</h3>
<p>${extended?"A filing examiner checks your application, new name and authority. If something is missing, you can answer online.":"The state checks your reports, your authority and the registered agent, then reinstates the business right away."}</p>
<p>The Department of Revenue and your city or county handle their own records separately.</p>`,d);
const f=document.getElementById("demo-application");if(f)f.onsubmit=e=>{
e.preventDefault();const v=new FormData(f),name=String(v.get("name")||"").trim();
if(extended&&(!name.toLowerCase().endsWith("llc")||name.toLowerCase().replace(/[^a-z0-9]/g,"")==="solsticemachinellc")){document.getElementById("new-name").setCustomValidity("Enter a different name that ends in LLC.");f.reportValidity();return}
d.cases[c.id]={status:extended?"pending":"approved",agent:v.has("agent"),signed:v.has("signed"),authority:v.get("authority")||"listed",evidence:v.has("evidence"),name,note:""};
record(d,c.owner,(s.status==="returned"?"Answered the examiner for ":"Applied to reinstate ")+c.abi+" ($"+cost(c)+", not collected)");
if(!extended)record(d,"Secretary of State","Checked the reports and signer, then reinstated "+c.abi);
else record(d,"Secretary of State","Received "+c.abi+" and sent it to a filing examiner");
render({view});
};
const nameInput=document.getElementById("new-name");if(nameInput)nameInput.oninput=()=>nameInput.setCustomValidity("");
}
function examiner(d){
const c=CASES[1],s=status(d,c),r=status(d,CASES[0]);
const canApprove=s.status==="pending"&&s.agent&&s.signed&&!!s.name&&(s.authority==="listed"||s.evidence);
shell("examiner",h`<h2>Examine a reinstatement</h2>
<p>You're a filing examiner at the Secretary of State. These applications are in your queue.</p>
<table class="fit stack"><tbody><tr><td><strong>${CASES[0].name}</strong></td><td>Reinstated online, no examiner needed</td><td>${badge(r.status)}</td></tr><tr><td><strong>${c.name}</strong></td><td>Needs an examiner</td><td>${badge(s.status)}</td></tr></tbody></table>
<h3>${c.name}</h3>
<dl class="facts"><dt>ABI</dt><dd class="mono">${c.abi}</dd><dt>Dissolved by the state</dt><dd>${day(c.dissolved)}</dd><dt>New name requested</dt><dd>${s.name||"None yet"}</dd><dt>Annual reports</dt><dd>${s.signed?and(c.years)+", certified":"Not certified"}</dd><dt>Registered agent</dt><dd>${s.agent?"Confirmed":"Not confirmed"}</dd><dt>Filer's authority</dt><dd>${s.authority==="listed"?"Listed in the state's records":"Not listed, so proof is needed"}</dd><dt>Proof of authority</dt><dd>${s.evidence?"Signed resolution attached":"None attached"}</dd><dt>Fees</dt><dd>$${cost(c)}, not collected in this demo</dd></dl>
<h4>What the rules require</h4>
<ul><li>The state dissolved the company two to five years ago, so an examiner must review it.</li><li>The original name is no longer available, so the company needs a new one.</li><li>The filer must certify every missing annual report.</li><li>The state's records or the attached proof must show that the filer can act for the company.</li></ul>
<h3>Decide</h3>
${s.status==="pending"?h`<p>${canApprove?"The application has everything the rules require. Check it before you decide.":"Something the rules require is missing, so you can't approve this application yet."}</p>
<form id="demo-decision"><label for="reason">Message to the applicant</label><p class="small muted" id="reason-hint">Required if you ask for more information or deny the application.</p><textarea id="reason" name="reason" rows="4" aria-describedby="reason-hint"></textarea>
<p class="row"><button name="decision" value="approved" ${canApprove?"":"disabled"}>Approve</button><button class="secondary" name="decision" value="returned">Ask for more information</button><button class="secondary" name="decision" value="denied">Deny</button></p></form>`
:h`<p>${s.status==="draft"?"The applicant hasn't sent an application yet.":s.status==="returned"?"You're waiting for the applicant to answer.":"You've made a decision on this application."}</p>`}
<p>${link("old","See the applicant's view")}</p>`,d);
const f=document.getElementById("demo-decision");if(f)f.onsubmit=e=>{e.preventDefault();const decision=e.submitter.value,reason=f.elements.reason.value.trim();if(decision!=="approved"&&!reason){f.elements.reason.setCustomValidity("Enter a message to the applicant.");f.reportValidity();return}if(decision==="approved"&&!canApprove)return;d.cases.old={...s,status:decision,note:reason||(decision==="approved"?"We approved your application and reinstated the company under its original ABI.":"")};record(d,"Filing examiner",({approved:"Approved ",returned:"Asked for more information on ",denied:"Denied "})[decision]+c.abi+(d.cases.old.note?": "+d.cases.old.note:""));render({view:"examiner"})};if(f)f.elements.reason.oninput=()=>f.elements.reason.setCustomValidity("");
}
function county(d){
const labels=["Agree to join","Publish the county's requirements","Test the connection","Turn on the service"];
const explanations=["Halvorsen County names the county clerk as the owner of the service. The county agrees to accept applications from the state portal.","County registration covers the places outside city limits: Bison Draw, David and Solomon Station. The five cities in the county license their own businesses. The county chooses its own questions and its $45 fee.","The exchange checks access rights, sends a test registration to the county's system and checks the receipt that comes back. This demo doesn't run a real network test.","Applicants in Bison Draw, David and Solomon Station can now find the service in the portal. The county keeps its own records and makes its own decisions."];
shell("county",h`<h2>Add Halvorsen County to the exchange</h2>
<p>You're the Halvorsen County clerk. The county has 5,509 residents and keeps its business records in its own system.</p>
<ol>${labels.map((label,i)=>h`<li style="margin-bottom:var(--spacing-m)"><strong>${label}</strong><p>${explanations[i]}</p><p class="small muted">${d.county>i?"Done":d.county===i?"Ready to start":"Waiting for the step before"}</p>${d.county===i?h`<button data-stage="${i}">${label}</button>`:""}</li>`)}</ol>
<h3>The county's service</h3>
<dl class="facts"><dt>Run by</dt><dd>Halvorsen County Clerk</dd><dt>Service</dt><dd>Business registration outside city limits</dd><dt>Covers</dt><dd>Bison Draw, David and Solomon Station</dd><dt>Fee</dt><dd>$45 a year (proposed)</dd><dt>County questions</dt><dd>Employees on site, whether customers visit, road access</dd><dt>Review</dt><dd>The clerk reviews businesses that customers visit</dd><dt>On the exchange</dt><dd>${d.county===4?"Yes. Applicants can find it.":"Not yet"}</dd></dl>
<p>Applications go from the business portal over the exchange to the county's own system. Only the county gets the answers to its questions.</p>
<p>${link("local","See what changes for a business in Bison Draw")}</p>`,d);
app.querySelectorAll("[data-stage]").forEach(b=>b.onclick=()=>{if(Number(b.dataset.stage)!==d.county)return;d.county++;record(d,"Halvorsen County",labels[d.county-1]+": done (no real network change)");render({view:"county"})});
}
function local(d){
shell("local",h`<h2>Register with Halvorsen County</h2>
<p>You run Prairie Instrument Repair LLC in Bison Draw, outside any city's limits. You're already registered with the state and the Department of Revenue.</p>
<dl class="facts"><dt>Secretary of State</dt><dd>Active</dd><dt>Department of Revenue</dt><dd>Registered</dd><dt>Halvorsen County</dt><dd>${d.county<4?"Not on the exchange yet":d.local==="pending"?"Waiting for the clerk's review":d.local==="approved"?"Registered":"Not registered. You can apply here for $45 a year."}</dd></dl>
${d.county<4?h`<p>Halvorsen County hasn't turned on its service yet, so you can't apply through the portal.</p><p>${link("county","Add the county to the exchange")}</p>`
:d.local==="not_filed"?h`<form id="local-form"><h3>Answer the county's questions</h3><p>The portal already has your business name and address. Only the county gets these answers.</p>
<label for="employees">Employees at this location</label><input id="employees" name="employees" type="number" min="0" required value="2">
<p><label><input name="visits" type="checkbox" checked> Customers visit the business</label></p>
<label for="road">Road access</label><select id="road" name="road"><option>County road</option><option>State highway</option><option>Private road</option></select>
<p><button>Send to the county</button></p></form>`
:h`<h3>Receipt from Halvorsen County</h3><p>Business registration, $45 a year. This demo doesn't collect it.</p><p>${d.local==="pending"?"The clerk reviews businesses that customers visit before registering them.":"The county registered your business."}</p>${d.local==="pending"?h`<p><button id="local-approve">Approve as the county clerk</button></p>`:""}`}`,d);
const f=document.getElementById("local-form");if(f)f.onsubmit=e=>{e.preventDefault();const form=new FormData(f);d.local=form.has("visits")?"pending":"approved";record(d,"Business portal","Sent the business record and the county's questions to Halvorsen County");record(d,"Halvorsen County",d.local==="pending"?"Received the application for review":"Registered the business");render({view:"local"})};
const b=document.getElementById("local-approve");if(b)b.onclick=()=>{d.local="approved";record(d,"County clerk","Approved the county registration. State status didn't change.");render({view:"local"})};
}
function render(params={}){
const view=steps.includes(params.view)?params.view:"recent",d=read();
if(view==="examiner")examiner(d);else if(view==="county")county(d);else if(view==="local")local(d);else applicant(view,d);
}
// Offer the separate walkthrough from both ends of the existing guided tour.
for (const step of [TOUR[0], TOUR[TOUR.length - 1]]) {
  const original = step.body;
  step.body = t => h`${original(t)}<p><a href="#/demonstrations">Try reinstating a business or adding a county</a>.</p>`;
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
