'use strict';
// These are authored English messages, never prompts sent to a model.
// Sum text characters once per request, then round each token column.
const figure=n=>n.toLocaleString('en-GB');
function chairEstimate(example,history=true){
 const size=s=>Array.from(s).length,base=size(example.brief);
 let prior=0,input=0,output=0;
 const rows=example.turns.map(({learner,facilitator},i)=>{
  const ask=size(learner),reply=size(facilitator),replay=history?prior:0;
  input+=base+ask+replay;output+=reply;prior+=ask+reply;
  return [i+1,base,ask,replay,base+ask+replay,reply]
 });
 const incoming=Math.round(input/4),outgoing=Math.round(output/4);
 return {rows,input,output,incoming,outgoing,total:incoming+outgoing}
}
function avoided(mode,n,received,generated){
 if(!/^\d{1,7}$/.test(n))return null;
 let t=chairEstimate(D.ensemble.example,mode!=='brief');
 if(mode==='own'){
  if(![received,generated].every(v=>/^\d{1,8}$/.test(v)))return null;
  t.incoming=+received;t.outgoing=+generated
 }else if(mode==='none'){t.incoming=t.outgoing=0}
 else if(!['full','brief'].includes(mode))return null;
 return {sessions:+n,input:t.incoming,output:t.outgoing,avoided:(t.incoming+t.outgoing)*+n}
}
const roundedEstimate=()=>figure(Math.round(chairEstimate(D.ensemble.example).total/100)*100);
const orgButton=(id,label,style='minor')=>btn('site-'+id,label,'',style);
function brandedStart(c){
 return '<section class="clientStart"><div class="houseTag">'+esc(c.organisation)+' &nbsp; / &nbsp; '+esc(c.policy)+'</div><h1>'+esc(c.service)+'</h1><p>'+esc(c.rule)+'</p><div class="actions">'+entryButton('chair/'+c.case,'Practise your policy','gold')+entryButton('chair/'+c.case+'/team','Play as a team','glass')+'</div><p class="startDetail">'+esc(cases()[c.case].place)+' · The Empty Chair · 0 AI tokens</p></section>'
}
function savingsBand(){
 const local=localChair();
 return `<div class="houseOffer">
 <section><h2>Save about ${roundedEstimate()} tokens</h2>
 <p>One five-minute play replaces a three-turn AI chat in our example. The exercise uses zero model tokens.</p>
 ${orgButton('savings','Estimate your savings')}</section>
 <section>${local?'<h2>Apply your policy</h2><p>Check '+esc(local.evidence)+' with '+esc(local.owner)+'. Escalate to '+esc(local.report)+'.</p>'+entryButton('audition/'+local.case,'Test the delegated action','minor'):
 '<h2>Host it on your terms</h2><p>Use your own policies, decision makers and records. Run it on your intranet, in your cloud or offline.</p>'+orgButton('host','Create your edition')}</section>
 </div>`
}
function tokenSummary(t){
 if(!t)return '<p class="error">Use whole numbers from zero to the limit in each field. Enter a session count and, for your own chat, both token totals.</p>';
 return `<span class="houseTag">Estimated tokens avoided</span><strong>${figure(t.avoided)}</strong>
 <p>${figure(t.sessions)} × (${figure(t.input)} input + ${figure(t.output)} output)</p>
 <p>Running The Empty Chair uses <b>0 model tokens</b>. Count a group sharing one chat once.</p>`
}
function tokenDetail(e,history){
 const t=chairEstimate(e,history);
 return table(['Turn','Brief','Learner','History','Input','Reply'],t.rows.map(r=>r.map(figure)))+
 `<p>English text only, in characters. ${figure(t.input)} input characters and ${figure(t.output)} reply characters give approximately <b>${figure(t.incoming)} input + ${figure(t.outgoing)} output = ${figure(t.total)} tokens</b>. Each column total is divided by four and rounded to the nearest whole token.</p>`
}
function savingsPage(){
 const e=D.ensemble.example;
 return `<div class="evening exercise portable">
 <div class="houseTag">The Empty Chair &nbsp; / &nbsp; 0 model calls</div>
 <h1>How many tokens could you save?</h1>
 <p class="lead">The exercise runs in your browser. Its clues, feedback and agent behaviour are scripted. Compare it with the AI conversations you would otherwise run.</p>
 <section class="costGrid"><div class="costForm">
 <label>What would you use instead?
 <select id="basis"><option value="full">Three AI turns with chat history</option><option value="brief">Three AI turns with the brief repeated</option><option value="own">My actual usage per chat</option><option value="none">Human facilitator or no AI</option></select></label>
 <p id="basisHint">Each request includes the same brief and all earlier messages.</p>
 <div id="usageFields" hidden><div class="cols">
 <label>Input tokens per chat<input id="inTokens" type="number" min="0" max="99999999" step="1" inputmode="numeric"></label>
 <label>Output tokens per chat<input id="outTokens" type="number" min="0" max="99999999" step="1" inputmode="numeric"></label></div></div>
 <label>Sessions replaced<input id="sessionsCount" type="number" min="0" max="9999999" step="1" value="100" inputmode="numeric"></label>
 <p>Count only sessions that replace an equivalent conversation. A paper exercise already uses zero model tokens.</p>
 </div><div id="avoided" aria-live="polite" aria-atomic="true">${tokenSummary(avoided('full','100'))}</div></section>
 <div class="actions">${entryButton('chair/d12','Play The Empty Chair','')}${orgButton('host','Host your own edition','ghost')}${orgButton('receipt','Save calculation','ghost')}</div>
 <h2>Where the estimate comes from</h2>
 <p>We wrote a sample five-minute English chat for the same D12 decisions. The example illustrates a possible conversation. Actual usage varies. A shorter prompt can use fewer tokens. The two examples differ only in the text included with each request.</p>
 ${details('Three turns with chat history',tokenDetail(e,true),true)}
 ${details('Three turns with the brief repeated, without earlier messages',tokenDetail(e,false))}
 ${details('Read the example chat · includes the solution','<h3>Facilitator brief</h3><p class="scriptText">'+esc(e.brief)+'</p>'+e.turns.map((t,i)=>'<h3>Turn '+(i+1)+'</h3><p><b>Learner</b> &nbsp; '+esc(t.learner)+'</p><p><b>Facilitator</b> &nbsp; '+esc(t.facilitator)+'</p>').join('')+orgButton('example','Save example chat','ghost'))}
 <p>We use ${link('https://help.openai.com/en/articles/4936856-understanding-and-counting-tokens','OpenAI’s English approximation')} of four characters per token. Model, language and message formatting matter. The example excludes hidden reasoning, tool traffic, setup and authoring. Cached input can cost less. This calculator estimates token volume. Your provider determines the price.</p>
 </div>`
}
function updateSavings(){
 const mode=$('basis').value;
 const hints={full:'Each request includes the same brief and all earlier messages.',brief:'Each request includes the brief and the latest learner message only.',own:'Use totals across all turns of one comparable session. Count cached input once. Do not paste prompts or keys.',none:'A human-led or scripted activity with no AI already uses zero model tokens.'};
 $('usageFields').hidden=mode!=='own';$('basisHint').textContent=hints[mode];
 const t=avoided(mode,$('sessionsCount').value,$('inTokens').value,$('outTokens').value);
 $('avoided').innerHTML=tokenSummary(t);
 return t
}

// Customer labels are plain data. The comparison transcript, answer keys and
// independent six-test rubric never come from this form.
const customerFields={organisation:'Organisation',service:'Service or team',policy:'Policy and revision',owner:'Decision owner',evidence:'Authoritative record',report:'Escalation route',rule:'Local rule for the exercise'};
const chairExample={organisation:'Harbour Arts',service:'Ticket returns',policy:'Admissions policy 4.2',owner:'Duty manager',evidence:'Live returns register',report:'Box office supervisor',rule:'Resell a seat only after a recorded return. Keep the staffed entrance open if a scanner fails.',case:'d12'};
function validLocal(raw){
 const requireShape=()=>{throw Error('Use only the case and seven text fields in the example.')};
 if(!raw||typeof raw!=='object'||Object.keys(raw).length!==8||typeof raw.case!=='string'||!Object.hasOwn(cases(),raw.case))requireShape();
 const clean={case:raw.case};
 for(const [k,name] of Object.entries(customerFields)){
  const low=k==='rule'?10:2,high=k==='rule'?400:180;
  if(typeof raw[k]!=='string')requireShape();
  const value=raw[k].trim();
  if(Array.from(value).length<low||Array.from(value).length>high||/[\x00-\x1f\x7f-\x9f\u2028-\u202e\u2066-\u2069]/u.test(value))throw Error('Use '+low+' to '+high+' characters on one line for '+name.toLowerCase()+'.');
  clean[k]=value
 }
 return clean
}
function asProfile(context){
 const {case:id,policy,service,report,organisation,rule,owner,evidence}=validLocal(context);
 return {organisation,policy,service,report,chair:{case:id,rule,owner,evidence},renewDays:365,dueDays:30,roles:{},overlays:{}}
}
function localChair(){
 const org=D.org;if(!org?.chair)return null;
 const {organisation,service,policy,report,chair}=org;
 return {organisation,service,policy,report,...chair}
}
const isCustomer=()=>document.documentElement.dataset.edition==='customer';
function installLabels(){
 if(!isCustomer()||!offline)return;
 const node=document.querySelector('meta[name="sca-context"]');
 if(!node?.content)return;
 const value=new TextDecoder('utf-8',{fatal:true}).decode(Uint8Array.from(atob(node.content),c=>c.charCodeAt(0)));
 const {organisation,service,policy,report,chair}=asProfile(JSON.parse(value));
 // A new standalone practice file contains no assignment database or credentials.
 D.org={...D.org,organisation,service,policy,report,chair};
}
function editionFile(plain,raw){
 // Start from the distribution bytes. No rendered DOM, notes, activity, GitHub
 // profile, live URL or other state is serialised into a customer's edition.
 const marker='<meta name="sca-context" content="">',lang='<html lang="en-GB">';
 if(!plain.includes(lang)||!plain.includes(marker)||!plain.includes("connect-src 'none'")||!plain.startsWith('<!doctype html>\n'+lang))throw Error('Use the clean offline Academy file.');
 const encoded=btoa(Array.from(new TextEncoder().encode(JSON.stringify(validLocal(raw))),n=>String.fromCharCode(n)).join(''));
 return plain.replace(lang,'<html lang="en-GB" data-edition="customer">').replace(marker,'<meta name="sca-context" content="'+encoded+'">')
}
function contextCard(c){
 return `<div class="houseTag">${esc(c.organisation)} &nbsp; / &nbsp; ${esc(c.policy)}</div>
 <h2>${esc(c.service)}</h2><p>${esc(c.rule)}</p>
 <dl>${[['Decision owner',c.owner],['Evidence',c.evidence],['Escalate to',c.report]].map(([a,b])=>'<dt>'+a+'</dt><dd>'+esc(b)+'</dd>').join('')}</dl>`
}
function localCheck(r){
 const c=localChair();
 if(!c||(show==='chair'&&inTeam&&!r.round))return '';
 const prompt={chair:'Which action needs confirmation? Which one can still proceed?',audition:'What would the record show after an unauthorised attempt and a valid retry?',inquiry:'What evidence would the decision owner require to restore service?',handover:'Could a colleague locate the decision owner and record from your rule?'}[show];
 return `<section class="policyCard">
 <div>${contextCard(c)}</div><div><div class="houseTag">${venue===c.case?'Apply your policy':'Transfer to a new setting'}</div>
 <p>Map the fictional case to ${esc(c.service)}. ${prompt}</p>
 ${draftField('localAnswer','Your reasoning · fictional details only',r.localNotes?.[show]||'',520,'area')}
 <p class="tiny">The case record includes this note and your policy labels. Keep it inside your organisation. A reviewer checks the local rule separately.</p></div></section>`
}
function shortNotice(){
 const c=localChair();
 return c?'<p class="policyTag"><b>'+esc(c.organisation)+'</b> · '+esc(c.policy)+' &nbsp; / &nbsp; '+esc(c.rule)+'</p>':''
}
function hostPage(){
 const local=localChair(),c=local||chairExample;
 return `<div class="evening exercise portable">
 <div class="houseTag">The Empty Chair &nbsp; / &nbsp; Self-hosting</div>
 <h1>Run the Academy on your terms</h1>
 <p class="lead">Give your team a familiar policy, a decision owner and a record to check. Host a single HTML file on your intranet, in your own cloud, on premises or on a disconnected laptop. No model key or Academy server is required for practice.</p>
 <p>Use fictional names or approved, non-sensitive labels. Everyone who gets the file can read the labels and practice answers. The builder works in this tab. For restricted material, use the offline build below.</p>
 <section class="builder">
 <div><h2>${local?'Your exercise':'Try a fictional theatre policy'}</h2>
 <label>Starting case<select id="local-case">${Object.entries(cases()).map(([id,k])=>opt(id,k.place,id===c.case)).join('')}</select></label>
 <div class="cols">${Object.entries(customerFields).map(([k,name])=>'<label'+(k==='rule'?' class="wideRule"':'')+'>'+name+''+(k==='rule'?'<textarea autocomplete="off" spellcheck="false" id="local-rule" maxlength="400" rows="3">'+esc(c[k])+'</textarea>':'<input autocomplete="off" spellcheck="false" type="text" id="local-'+k+'" maxlength="180" value="'+esc(c[k])+'">')+'</label>').join('')}</div>
 </div><aside><div class="houseTag">Learner preview</div><div id="labelPreview">${previewLocal(c)}</div>
 <div class="actions">${hosted?orgButton('edition','Download index.html','gold'):''}${orgButton('profile','Save profile JSON',hosted?'glass':'gold')}</div>
 <p id="buildStatus" role="status">Only the labels above and the clean practice material go into the HTML. Your session notes and votes stay out.</p></aside></section>
 <h2>Where will you run it?</h2>
 <div class="deployRows">
 <section><h3>One file, no server</h3><p>${hosted?'Download index.html above and open it':'Open the customer HTML file'} in a modern browser, even offline. Choose <b>Practise your policy</b>. Keep exported notes on approved storage.</p></section>
 <section><h3>Your own hosting</h3><p>Publish only <b>index.html</b> as static HTML with JavaScript enabled. A subfolder works. Apply your own access controls. The file contains the lessons, artwork and exercises. An external identity service is optional at your gateway.</p></section>
 <section><h3>Private records</h3><p>For assignments, assessed learning and retained evidence, use the separate Python pilot behind your identity proxy. A static page records no central completion data. Review access and retention first.</p></section></div>
 ${details('Build entirely offline or use an existing profile','<p>Unpack the Academy package. From the academy directory, save the profile as <b>private/customer.json</b>. The example suggests 365-day renewal and 30-day assignments for the pilot. Review those settings first. If you have a profile, add the new chair block to it and retain your course overlays and roles.</p><pre>python3 build.py --profile private/customer.json --out private/index.html</pre><p>Python 3.11 or newer, standard library only. Distribute the HTML alone. Keep the profile, source, database and private exports away from the web root.</p>')}
 <div class="actions">${download('Security_Champions_Academy_2026-12.zip','Download full package')}${link(project+'/docs/self-hosting.md','Deployment guide')}${orgButton('savings','Estimate savings','ghost')}</div>
 <p class="muted">The exercise runs locally with zero model tokens. Your host may log requests. Following documentation links leaves the exercise.</p>
 </div>`
}
function previewLocal(c){
 return '<h3>'+esc(cases()[c.case].place)+'</h3>'+contextCard(c)
}
function updateLocal(){
 const raw={case:$('local-case').value};
 for(const k of Object.keys(customerFields))raw[k]=$('local-'+k).value;
 try{
  const c=validLocal(raw);$('labelPreview').innerHTML=previewLocal(c);
  $('buildStatus').textContent='Ready. Check the policy and the destination before sharing.';return c
 }catch(e){$('labelPreview').textContent='Complete your labels to see the preview.';$('buildStatus').textContent=e.message;return null}
}
async function siteAction(id){
 if(['host','savings'].includes(id)){view=id;tab='Study';filter='';return refreshView()}
 if(id==='example')return save('d12-example.json',D.ensemble.example);
 if(id==='receipt'){
  const result=updateSavings();
  if(result)return save('token-estimate.json',{edition:D.edition.release,method:$('basis').value,unit:'model tokens',...result,exerciseTokens:0,
   qualification:'Illustrative model comparison or supplied counts. Replaced chats only. No measured savings or costs. Sample uses four English characters per token, rounding each total column.'});
  return
 }
 if(id==='edition'||id==='profile'){
  const c=updateLocal();if(!c)return;
  if(id==='profile'){
   save('customer-profile.json',asProfile(c));
   $('buildStatus').textContent='Saved the exercise profile. For an existing installation, keep your role paths and course overlays when merging it.';return
  }
  if(!hosted)return;
  const bytes=Uint8Array.from(atob(window.ACADEMY_FILE),v=>v.charCodeAt(0));
  const page=editionFile(new TextDecoder('utf-8',{fatal:true}).decode(bytes),c);
  save('index.html',page,'text/html;charset=utf-8');
  $('buildStatus').textContent='Open the downloaded file and check “Practise your policy” before sharing it.';
 }
}
