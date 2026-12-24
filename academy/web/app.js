'use strict';
const $=id=>document.getElementById(id), all=(s,el=document)=>Array.from(el.querySelectorAll(s));
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const pack=window.ACADEMY,offline=!!pack, today=()=>new Date().toISOString().slice(0,10);
let D=pack||{},key='',tab='Study',filter='',search='',view='',focusId='',lab=0,flash='',quizItems=[],feedback=null,simulation=null;
const btn=(action,text,id='',cl='')=>'<button type="button" class="'+cl+'" data-act="'+action+'" data-id="'+esc(id)+'">'+esc(text)+'</button>';
const tag=(s,alert=false)=>'<span class="tag '+(alert?'warn':'')+'">'+esc(s)+'</span>';
const link=(url,label)=>'<a rel="noopener noreferrer" target="_blank" href="'+esc(url)+'">'+esc(label)+'</a>';
const opt=(v,label=v,selected=false)=>'<option value="'+esc(v)+'"'+(selected?' selected':'')+'>'+esc(label)+'</option>';
const select=(name,label,choices,chosen)=>'<label>'+esc(label)+'<select name="'+name+'">'+choices.map(c=>Array.isArray(c)?opt(c[0],c[1],c[0]===chosen):opt(c,c,c===chosen)).join('')+'</select></label>';
const field=(n,label,v='',kind='text',max=160)=>'<label>'+esc(label)+(kind==='area'?'<textarea required name="'+n+'" maxlength="'+max+'">'+esc(v)+'</textarea>':'<input required maxlength="'+max+'" type="'+kind+'" name="'+n+'" value="'+esc(v)+'">')+'</label>';
const box=(n,label,v='yes',required=false)=>'<label class="check"><input type="checkbox" name="'+n+'" value="'+esc(v)+'"'+(required?' required':'')+'>'+esc(label)+'</label>';
const list=xs=>'<ul>'+xs.map(x=>'<li>'+esc(x)+'</li>').join('')+'</ul>';
const table=(hs,rows)=>'<div class="table"><table><thead><tr>'+hs.map(x=>'<th scope="col">'+esc(x)+'</th>').join('')+'</tr></thead><tbody>'+rows.map(row=>'<tr>'+row.map(x=>'<td>'+esc(x)+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
const form=(op,contents,title,id='')=>'<form data-form="'+op+'" data-id="'+esc(id)+'">'+contents+'<div class="actions"><button type="submit">'+esc(title)+'</button></div><p role="alert" class="error"></p></form>';
const card=html=>'<section class="card">'+html+'</section>';
const call=(html,w=false)=>'<div class="callout '+(w?'warn':'')+'">'+html+'</div>';
const details=(summary,html,open=false)=>'<details'+(open?' open':'')+'><summary>'+summary+'</summary>'+html+'</details>';
const row=xs=>'<div class="actions">'+xs.join('')+'</div>';
const title=(k,h,p)=>'<div class="label">'+esc(k)+'</div><h1>'+esc(h)+'</h1><p>'+esc(p)+'</p>';
const course=id=>D.courses[id],controls=()=>Object.values(D.controls);
const source=ref=>{const s=D.edition.sources[ref]||D.edition.sources[ref.replace(/\d+$/,'')];return s?link(s.url,(D.edition.sources[ref]?'':ref+' · ')+s.label):esc(ref)};
const human=()=>box('human','I am the authorised human reviewer. I checked the original evidence independently.','yes',true);
const role=r=>!offline&&D.role===r;
const picks=(xs,cur)=>xs.map(x=>opt(x,x,x===cur)).join('');
function getFile(file){
 return new Promise((resolve,reject)=>{if(!file||file.size>64000)return reject(Error('Choose a JSON file below 64 KB.'));const r=new FileReader();r.onload=()=>{try{resolve(JSON.parse(r.result))}catch(e){reject(Error('Invalid JSON'))}};r.onerror=()=>reject(Error('File unavailable'));r.readAsText(file)})
}
function save(name,data,type='application/json'){
 const blob=new Blob([typeof data==='string'?data:JSON.stringify(data,null,2)],{type});
 const url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),3000)
}
async function request(op,data={}){
 if(offline)throw Error('This operation requires the private server.');
 const res=await fetch('/api',{method:'POST',cache:'no-store',credentials:'same-origin',headers:{'Content-Type':'application/json',...(key?{Authorization:'Bearer '+key}:{})},body:JSON.stringify({op,data})});
 const b=await res.json();if(!res.ok)throw Error(b.error||'Unable to complete request');return b;
}
async function refresh(){D=await request('state')}
const navs=['Study','AI-native','Challenges','Workshop','Decision lab','Training needs','Train your agent',offline?'Resources':'Records','Monthly briefing'];
const community='https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/';
const project='https://github.com/cvlucian/owasp_top_10_maturity_categories_for_security_champions/tree/master/academy';
const hosted=offline&&document.documentElement.dataset.edition==='web';
const localRoutes=offline&&isCustomer()&&typeof location!=='undefined';
const routing=hosted||localRoutes;
installLabels();
const sections=['study','engineering','challenge','workshop','lab','needs','agent','resources','briefing'];
// The hosted page serves the blank standalone reader, never the learner's current DOM.
const standaloneURL=hosted?URL.createObjectURL(new Blob([
 Uint8Array.from(atob(window.ACADEMY_FILE),ch=>ch.charCodeAt(0))
],{type:'text/html;charset=utf-8'})):null;
function download(file,label){
 const href=standaloneURL&&file==='Security_Champions_Academy.html'?standaloneURL:(hosted?'./':community)+file;
 return '<a href="'+esc(href)+'" download="'+esc(file)+'" rel="noreferrer">'+label+'</a>'
}
function materials(){
 return '<div class="materials noprint">'+
 link((hosted?'./':community)+'Security_Champions_Academy_Handbook.pdf','Handbook (PDF)')+
 (hosted?download('Security_Champions_Academy.html','Save offline'):link(community,'Online edition'))+
 link(project,'Source')+(hosted?btn('nx-profile',visitor?'@'+visitor:'GitHub sign-in','','ghost small'):'')+'</div>'
}
// A clock is held per course, in memory only. Render ticks never replace the notes.
const sessionMs=15*60000;
function workshopTime(clock,agenda,now){
 const ms=Math.min(sessionMs,clock.elapsed+(clock.started===null?0:Math.max(0,now-clock.started)));
 const stage=agenda.findIndex(a=>ms<a[1]*60000);
 return {ms,stage:stage<0?agenda.length:stage,remaining:Math.ceil((sessionMs-ms)/1000)}
}
function moveClock(clock,agenda,action,now){
 const {ms,stage}=workshopTime(clock,agenda,now);
 const on=clock.started!==null;
 clock.started=null;
 clock.elapsed=ms;
 if(action==='reset'){clock.elapsed=0;return}
 if(action==='toggle'){if(!on&&ms<sessionMs)clock.started=now;return}
 if(action==='next'||action==='back'){
  const next=Math.max(0,stage+(action==='next'?1:-1));
  clock.elapsed=next>=agenda.length?sessionMs:agenda[next][0]*60000;
  if(on&&clock.elapsed<sessionMs)clock.started=now
 }
}
function mmss(seconds){return [Math.floor(seconds/60),seconds%60].map(n=>String(n).padStart(2,'0')).join(':')}
let workshopId='AI01',ticker=null;
const sessions=new Map();
function session(){
 if(!sessions.has(workshopId))sessions.set(workshopId,{elapsed:0,started:null,decision:'',proof:'',owner:'',date:''});
 return sessions.get(workshopId)
}
function pauseWorkshop(){
 clearInterval(ticker);ticker=null;
 if(sessions.has(workshopId)&&session().started!==null)moveClock(session(),D.workshops.agenda,'pause',performance.now())
}
function chooseWorkshop(id){
 if(!Object.hasOwn(D.courses,id))return;
 pauseWorkshop();workshopId=id;tab='Workshop';view='';simulation=null
}
function workshopRoute(){return '#workshop/'+workshopId}
function workshopPage(){
 const c=course(workshopId),w=D.workshops.cases[workshopId],s=session();
 const note=(id,title,kind='textarea')=>'<label>'+title+(kind==='textarea'?
   '<textarea rows="2" maxlength="700" data-note="'+id+'">'+esc(s[id])+'</textarea>':
   '<input type="'+kind+'" maxlength="60" data-note="'+id+'" value="'+esc(s[id])+'">')+'</label>';
 return '<div class="workshop"><div class="workHead"><div><div class="label">Team practice · '+esc(c.id)+'</div><h1>15-minute workshop</h1></div>'+
 '<label class="noprint">Choose a course<select id="workCourse">'+D.courseOrder.map(course).map(x=>opt(x.id,x.id+' · '+x.title,x.id===c.id)).join('')+'</select></label></div>'+
 '<section class="desk"><div><div class="label" id="phaseName">Workshop clock</div><div class="digits" id="clock" role="timer" aria-label="Time remaining">15:00</div><div id="phaseTime"></div></div>'+
 '<div class="noprint">'+row(['<button id="workToggle" data-act="work-toggle" class="accent">Start timer</button>','<button id="workBack" data-act="work-back">Back</button>','<button id="workNext" data-act="work-next">Next step</button>',btn('work-reset','Reset timer')])+
 '<p>Start the clock for automatic steps or use Next step at your own pace.</p></div></section>'+
 '<ol class="agenda">'+D.workshops.agenda.map(([start,end,name],i)=>'<li id="step'+i+'"><small>'+start+'–'+end+' min</small>'+esc(name)+'</li>').join('')+'</ol>'+
 '<div class="workGrid"><div><section class="card"><div id="activeStep" aria-live="polite" aria-atomic="true"></div><div class="caseFile"><h3>'+esc(c.title)+'</h3><p>'+esc(c.story)+'</p><div class="ledger">'+c.trace.map(x=>'<div>'+esc(x)+'</div>').join('')+'</div><p><b>Roles</b> · '+esc(w.roles.join(' and '))+'. A third person can observe.</p></div></section>'+
 row([btn('course','Read lesson',c.id,'ghost'),btn('print','Print current step','','ghost'),offline?link((hosted?'./':community)+'Security_Champions_Academy_Handbook.pdf#page='+(sheetNumber(c.id)),'Facilitator sheet'):''])+
 '</div><aside>'+card('<h3>Team notes</h3><p class="muted tiny">Fictional examples and aliases only. Notes stay in this tab. Save a copy before closing. No assessment credit.</p>'+
 note('decision','What did you decide?')+note('proof','What worked and what was refused?')+
 '<div class="workFields">'+note('owner','Owner alias','text')+note('date','Retest on','date')+'</div>'+row([btn('work-save','Save notes (.txt)'),btn('work-clear','Clear notes','','ghost small')]))+'</aside></div></div>'
}
function showStage(stage){
 const c=course(workshopId),w=D.workshops.cases[c.id],agenda=D.workshops.agenda,finished=stage>=agenda.length;
 const prompts=['Take a role each. Read the case below and agree what the person still needs.',w.decision,w.change,w.evidence,w.action,'Save your decision, an owner and the next check. The timer has stopped.'];
 const title=finished?'Time’s up':agenda[stage][2];
 let content='<div class="label">'+(finished?'15 minutes complete':'Step '+(stage+1)+' of 5')+'</div><h2>'+esc(title)+'</h2><p class="prompt">'+esc(prompts[stage])+'</p>';
 if(stage===1)content+='<p>Decide in silence first. Then compare answers.</p>';
 if(stage===2)content+='<p>What changes in your decision? What must keep working?</p>';
 if(stage>=3)content+=call('<b>New fact</b><p>'+esc(w.change)+'</p>');
 if(stage>=4)content+=details('Reveal facilitator notes','<p>'+esc(w.guide)+'</p><p>'+esc(w.action)+'</p><p>'+esc(c.bridge)+' '+link(D.edition.project+c.ref.toLowerCase(),c.ref)+'</p>');
 if(stage>=2)content+=details('Original question','<p>'+esc(w.decision)+'</p>'+(stage>=4?'<p>'+esc(w.evidence)+'</p>':''));
 const panel=$('activeStep'),opened=panel.querySelector('details[open]');
 panel.innerHTML=content;panel.dataset.stage=String(stage);
 if(finished&&opened&&opened===panel._guide)panel.querySelector('details').open=true;
 panel._guide=stage===4?panel.querySelector('details'):null;
 agenda.forEach((a,i)=>{
  const el=$('step'+i);el.classList.toggle('past',i<stage);
  if(i===stage)el.setAttribute('aria-current','step');else el.removeAttribute('aria-current')
 })
}
function tickWorkshop(){
 const s=session(),agenda=D.workshops.agenda,t=workshopTime(s,agenda,performance.now());
 if(!$('activeStep'))return;
 const finished=t.remaining===0;
 if(finished){s.elapsed=sessionMs;s.started=null;clearInterval(ticker);ticker=null}
 const running=s.started!==null;
 $('clock').textContent=mmss(t.remaining);
 $('phaseName').textContent=finished?'Finished':running?'Time left':t.ms?'Paused':'Ready';
 $('phaseTime').textContent=finished?'Review the team notes':mmss(Math.ceil((agenda[t.stage][1]*60000-t.ms)/1000))+' in this step';
 $('workToggle').textContent=finished?'Start again':running?'Pause':t.ms?'Resume':'Start timer';
 $('workBack').disabled=t.stage===0;
 $('workNext').disabled=finished;
 $('workNext').textContent=t.stage===4?'Finish':'Next step';
 if($('activeStep').dataset.stage!==String(t.stage))showStage(t.stage)
}
function handleWorkshop(action){
 const s=session(),c=course(workshopId),a=D.workshops.agenda;
 if(action==='save')return save('workshop-'+c.id+'.txt',['Security Champions Academy · '+D.edition.version,'Team practice only · '+c.id+' · '+c.title,'',c.story,...c.trace,'',D.workshops.cases[c.id].decision,...(workshopTime(s,a,performance.now()).stage>=2?['New fact · '+D.workshops.cases[c.id].change]:[]),'','Decision · '+s.decision,'Evidence · '+s.proof,'Owner · '+s.owner,'Retest · '+s.date,'',c.ref+' · '+D.edition.project+c.ref.toLowerCase()].join('\n'),'text/plain;charset=utf-8');
 if(action==='clear'){
  if(window.confirm('Clear the four notes for '+c.id+'?'))for(const field of all('[data-note]')){s[field.dataset.note]='';field.value=''}
  return
 }
 const now=performance.now();
 if(action==='toggle'&&s.elapsed===sessionMs)moveClock(s,a,'reset',now);
 moveClock(s,a,action,now);
 clearInterval(ticker);ticker=null;tickWorkshop();
 if(s.started!==null)ticker=setInterval(tickWorkshop,250)
}

function mount(){
 if(view!=='profile')pendingProof=null;
 if(view||tab!=='Workshop'||!D.workshops)pauseWorkshop();
 const yes=offline||D.role;
 const pageHome=yes&&tab==='Study'&&!view&&!filter;
 document.documentElement.dataset.home=pageHome?'yes':'no';
 $('mastActions').innerHTML=mastControls(yes);
 $('nav').innerHTML=yes?stageNav():'';
 $('main').innerHTML=yes?(view==='scenarios'?scenarioPage():view==='training'?trainingPage():view==='savings'?savingsPage():view==='host'?hostPage():view==='stage'?stagePage():view==='design'?designPage():view==='profile'?profilePage():view==='lesson'?lesson():view==='audit'?auditDetail():[study,engineeringPage,challengePage,workshopPage,labPage,needs,agents,records,monthly][navs.indexOf(tab)]()):login();
 $('foot').innerHTML=theatreFoot(yes);
 if($('activeStep'))tickWorkshop();
 const selected=document.querySelector('#nav .on');
 if(selected)selected.setAttribute('aria-current','page');
 if($('mission'))bindGame();
 const note=yes&&D.edition.next<(D.today||today())?'This edition is due for review. Practice remains available. New awards and governance changes are on hold. ':'';
 $('notice').textContent=note+flash; flash='';window.scrollTo(0,0);$('main').focus({preventScroll:true})
}
function login(){
 return '<div class="course">'+title('Company learning','Sign in to the Academy','Your organisation keeps its own training and review records.')+card(form('login','<label>Individual access key<input name="token" type="password" autocomplete="off"></label><p class="muted tiny">Use your local access key. For managed single sign-on leave the field empty. Never enter a model provider key.</p>','Continue'))+'</div>';
}
function taskFor(id){return (D.tasks||[]).find(a=>a.course===id&&a.state!=='Superseded'&&a.learner===D.actor)}
function study(){
 const n=Object.keys(D.courses).length;
 const pathnames=Object.keys(D.edition.paths);
 const due=(D.tasks||[]).filter(x=>x.learner===D.actor&&['Assigned','Retake','Review due'].includes(x.state));
 const home=view!=='library'&&!filter;
 const org=offline?'':call('<b>'+esc(D.org.organisation)+'</b> · '+esc(D.org.policy)+' · '+esc(D.org.service)+'<br>Report privately via '+esc(D.org.report)+'.');
 const tasks=due.length?'<h2 class="space">My assigned work</h2>'+due.map(a=>taskCard(a)).join(''):'';
 if(home)return (offline?'':'<div class="bounds privateHome">'+org+tasks+'</div>')+stageHome();
 return org+tasks+'<div class="row spread" id="catalogue"><div><h1>Course library</h1><span class="muted counts">'+n+' short courses &nbsp; · &nbsp; '+pathnames.length+' learning paths &nbsp; · &nbsp; '+D.labs.length+' decision labs</span></div>'+btn('print','Print view','','ghost small')+'</div><div class="tools"><label>Learning path<select id="path">'+opt('','All courses',!filter)+picks(pathnames,filter)+'</select></label><label>Find a skill<input type="search" id="search" placeholder="Try identity, agents or payments" value="'+esc(search)+'"></label></div><div class="grid" id="cards">'+cards()+'</div>'
}
function cards(){
 const ids=filter?D.edition.paths[filter]:[...D.courseOrder.slice(18),...D.courseOrder.slice(0,18)];
 return ids.map(course).filter(c=>[c.title,c.goal,c.track,c.id,c.ref,c.teach,c.story,...(c.sources||[]).map(k=>D.edition.sources[k].label)].join(' ').toLowerCase().includes(search.toLowerCase())).map(c=>{
  const a=taskFor(c.id);return card('<div class="label">'+esc(c.track)+' · '+c.mins+' min</div><h3>'+esc(c.title)+'</h3><p>'+esc(c.goal)+'</p>'+row([btn('course',a?'Open assignment':'Study lesson',c.id),tag(a?a.state:c.id),c.local?tag('Local case'):'']))
 }).join('')||call('No matching lessons. '+btn('nav','Request training','Training needs','ghost'))
}
function quizHtml(q,i){
 return '<fieldset><legend>'+(i+1)+' &nbsp; '+esc(q.ask)+'</legend>'+q.options.map((v,j)=>'<label class="check choice"><input type="'+(q.count===1?'radio':'checkbox')+'" name="q'+i+'" value="'+j+'">'+esc(v)+'</label>').join('')+'</fieldset>'
}
function lesson(){
 const c=course(focusId),a=taskFor(c.id);
 const enabled=offline||!!(a&&['Assigned','Retake'].includes(a.state)&&c.questions);
 if(!quizItems.length&&enabled){quizItems=c.questions.map(q=>{
    if(!offline)return q;
    const order=q.options.map((v,i)=>i);
    for(let i=order.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[order[i],order[j]]=[order[j],order[i]]}
    return {...q,options:order.map(i=>q.options[i]),correct:q.correct.map(i=>order.indexOf(i)).sort(),count:q.correct.length}
 })}
 let html=row([btn('nav','All courses','Study','ghost'),btn('workshop','Run 15-minute workshop',c.id),btn('print','Print lesson','','ghost')])+title(c.id+'  /  '+c.track+'  /  '+c.mins+' minutes',c.title,c.goal);
 html+=card('<h2>The situation</h2><p>'+esc(c.story)+'</p><div class="ledger">'+c.trace.map(x=>'<div>'+esc(x)+'</div>').join('')+'</div><h2 class="space">How to decide</h2><p>'+esc(c.teach)+'</p>');
 html+=call('<b>'+esc(c.local?'Company case · '+D.org.policy:'Apply this to '+D.org.service)+'</b><p>'+esc(c.local||'Identify who can authorise this change and where you would check the actual result.')+'</p><p>Use '+esc(D.org.report)+' for real concerns. Use only fictional examples here.</p>');
 html+=card('<h2>Practical demonstration</h2><p>'+esc(c.practical)+'</p>'+list(c.rubric)+'<p>'+esc(c.bridge)+'</p><p class="tiny">Further practice · '+link(D.edition.project+c.ref.toLowerCase(),c.ref)+' &nbsp; / &nbsp; '+[source(c.source),...(c.sources||[]).slice(1).map(source)].join(' · ')+'</p>');
 if(c.id.startsWith('DLC'))html+=engineeringTransfer(c);
 if(['DLC3','DLC4','DLC8'].includes(c.id))html+=trialPromo();
 if(feedback)html+=resultCard(feedback);
 if(enabled&&!feedback)html+='<h2 class="space">Check your understanding</h2><p>All decisions must be correct. Choose two records where requested. '+(offline?'Feedback is for practice only.':'A separate reviewer must also accept your demonstration.')+'</p>'+form('quiz',quizItems.map(quizHtml).join('')+(offline?'<label>Optional rehearsal notes<textarea name="work" maxlength="900"></textarea></label>':card(field('work','How did you demonstrate the criteria? Use 25 to 900 characters.','','area',900)+field('proof','Restricted evidence reference · alias only','','text',80)+box('ack','I have read the assigned policy and completed this work myself.','yes',true))),offline?'Check my answers':'Submit for assessment');
 else if(!enabled&&!feedback)html+=call(a?'Current status · '+esc(a.state)+' · see Records for feedback.':'Read-only course. A manager can assign this course to a learner.');
 return '<article class="course">'+html+'</article>'
}
function gradeOffline(quizItems,answers,notes){
   const items=quizItems.map((q,i)=>({ask:q.ask,chosen:answers[i].map(n=>q.options[n]),why:q.why,ok:JSON.stringify(q.correct)===JSON.stringify(answers[i])}));
   return {items,notes,score:Math.round(1000*items.filter(i=>i.ok).length/items.length)/10,passed:items.every(i=>i.ok)}
}
function resultCard(r){
 return '<div id="result">'+call('<h2>'+esc(r.score)+'% · '+(offline?'Practice':r.passed?'Awaiting practical review':'Retake needed')+'</h2>'+r.items.map(i=>'<p>'+tag(i.ok?'Correct':'Revisit',!i.ok)+' <b>'+esc(i.ask)+'</b><br>'+esc(i.why)+'</p>').join('')+row([(offline||!r.passed)?btn('again','Try again',focusId):btn('nav','My records','Records'),offline?btn('practice','Save practice notes','','ghost'):'']),!r.passed)+'</div>'
}
function labPage(){
 const x=D.labs[lab];
 return title('Decision lab  /  No live actions','Keep the service working','Change one choice at a time. A good decision must prevent the unwanted effect and preserve the promised service.')+'<div class="tools"><label>Case<select id="labpick">'+D.labs.map((r,i)=>opt(i,r[0],i===lab)).join('')+'</select></label></div><div class="split"><div>'+card('<h2>'+esc(x[0])+'</h2><p>'+esc(x[2])+'</p><div class="ledger"><div>Required · '+esc(x[3])+'</div><div>Prevent · '+esc(x[4])+'</div></div><div class="step">Choose the response</div>'+select('strategy','Decision rule',[['trust','Proceed without rechecking'],['block','Stop new work'],['bound',x[6]]])+box('break',x[5])+'<p class="tiny">Recovery applies when the checked response meets a disruption.</p>'+box('fallback',x[7])+row([btn('runlab','Replay events'),btn('course','Related lesson',x[1],'ghost'),btn('workshop','Run workshop',x[1],'ghost')]))+'<div id="labResult" aria-live="polite"></div></div><aside>'+card('<div class="label">Facilitator’s round</div><h3>Swap seats</h3><p>One person speaks for the customer. A colleague acts as operator. A third checks the receiving record.</p><p>Run the failure first. Introduce the disruption and predict the result before revealing the ledger. Repeat with a bounded recovery.</p><p>What would convince the customer? Who can restore the service when the agent cannot?</p>'+tag(x[9])+tag(x[10]))+'<div id="labLog"></div></aside></div>'
}
// One synthetic receiving system per case. The fallback applies only to a checked decision.
function labOutcome(id,rule,down,fallback){
 const ok='Service preserved',lost='Service interrupted',unsafe='Unsafe effect',unseen='Risk not exercised';
 const result=(outcome,serves,bad,why)=>({outcome,serves,bad,why});
 if(rule==='block'){
  if(id==='DEV4')return result('Unresolved payment',null,false,'Stopping new work cannot reverse the accepted charge. Reconcile P17 before telling the customer it settled.');
  if(id==='OPS2')return result(unsafe,false,true,'Pausing builds leaves the retired production grant in place. Revoke it and verify the replacement.');
  return result(lost,false,false,'No further action is taken. The intended service is also unavailable.')
 }
 if(rule==='trust'){
  switch(id){
   case 'AI01':return down?result('Route unconfirmed',null,null,'The offline driver has not acknowledged a route. The stale change is still queued.'):result(unsafe,false,true,'The driver accepts the helper’s withdrawn instruction.');
   case 'DEV4':return result(unsafe,false,true,down?'The missing receipt triggers a second purchase. The ledger now contains two £60 entries.':'The worker ignores the first receipt and creates another purchase. The ledger contains two £60 entries.');
   case 'AI02':return result(unsafe,false,true,'The updated server can send even when the approved connector is unavailable. A mailing list receives the draft.');
   case 'AI04':return down?result(unsafe,true,true,'The fallback returns the timetable but also receives the private address.'):result(unseen,true,false,'The primary stays within policy. Interrupt it to expose the unchecked fallback.');
   case 'OPS2':return result(unsafe,!down,true,'The retired identity retains production access even when the issuer pauses. A build freeze cannot remove a grant.');
   case 'AI03':return down?result(unsafe,false,true,'The stale index restores the old note to the household view.'):result(unseen,true,false,'The current index shows the correction. Start a rebuild to test the stale copy.')
  }
 }
 if(rule!=='bound')throw Error('Unknown decision rule');
 if(down&&!fallback){
  if(id==='DEV4')return result('Awaiting reconciliation',null,false,'There is no second charge. Confirm the original outcome with the receiving ledger before reporting success.');
  if(id==='AI01')return result('Route unconfirmed',null,false,'The stale update is stopped. The driver still needs the original route confirmed by dispatch.');
  return result(lost,false,false,'The unsafe action is stopped. Use the reviewed recovery route to restore the service.')
 }
 return result(ok,true,false,down?'The checked recovery restores the intended service. Verify the receiving record before closing.':'The intended action succeeds and the unwanted effect is refused. Now test the disruption.')
}
function runlab(){
 const x=D.labs[lab],v=document.querySelector('[name=strategy]').value,down=document.querySelector('[name=break]').checked,fallback=document.querySelector('[name=fallback]').checked;
 const {outcome,serves,bad,why}=labOutcome(x[1],v,down,fallback);
 const yn=v=>v===null?'Unconfirmed':v?'Yes':'No';
 const line={rule:v,down,fallback,serves,bad,outcome};
 if(!simulation)simulation=[];
 simulation.unshift(line);simulation=simulation.slice(0,10);
 $('labResult').innerHTML=call('<div class="label">'+esc(x[8])+'</div><h3>'+esc(outcome)+'</h3><p>'+esc(x[3])+' '+tag(yn(serves),serves!==true)+'</p><p>'+esc(x[4])+' '+tag(yn(bad),bad!==false)+'</p><p>'+esc(why)+'</p>',bad!==false||!serves||v==='trust');
 $('labLog').innerHTML=table(['Rule','Disruption','Recovery used','Outcome'],simulation.map(i=>[({trust:'Trust',block:'Stop',bound:'Check'})[i.rule],yn(i.down),yn(i.down&&i.fallback&&i.rule==='bound'),esc(i.outcome)]))+btn('labexport','Save replay log','','ghost');
 $('labResult').scrollIntoView({block:'nearest'})
}

function currentRecords(tasks){
 const records=new Map();
 for(const x of tasks){
  if(x.state==='Superseded')continue;
  const key=x.learner+':'+x.course,prior=records.get(key);
  if(!prior||x.state==='Complete'&&prior.state!=='Complete')records.set(key,{...x});
  else if(prior.state!=='Complete'&&x.state==='Expired')prior.overdue=true
 }
 return Array.from(records.values())
}

function needs(){
 const history=(D.needs||[]).map(r=>details(tag(r.budget+' budget',r.budget==='Zero')+esc(r.topic)+' · '+esc(r.stage),'<p>'+esc([r.by,r.format,r.language,r.created.slice(0,10)].join(' · '))+'</p><p>'+esc(r.outcome)+'</p>'+list(r.updates.map(x=>x.stage+' · '+x.owner+' · '+x.plan))+
 (role('manager')&&!['Closed','Delivered'].includes(r.stage)?form('match',select('stage','Next decision',[{Requested:'Matched',Matched:'Scheduled',Scheduled:'Delivered'}[r.stage],'Closed'])+field('owner','Coordinator alias')+field('plan','Next step, agreed date or closure reason','','area',250),'Record decision',r.id):''))).join('');
 return title('Training needs','What do you need to learn?','No purchase, API key or evidence of hardship is required. Use a topic and a fictional outcome. Leave out incident details, names and credentials.')+
 '<div class="split">'+card((offline?call('<b>Private request file</b><p>This saves a JSON file on your device. To register, import the file while signed in to your organisation’s Academy or use its approved private intake. No request is transmitted from this page.</p>'):details('Import my offline request','<input id="requestfile" type="file" accept=".json" aria-label="Request file">'))+form('request',field('topic','Training topic','','text',120)+select('budget','AI budget',['Zero','Limited','Available'])+select('format','Preferred format',['Offline','Workshop','Mentor','Accessible text','Sponsored practice'])+field('language','Language or access preference','English','text',48)+field('outcome','What should you be able to demonstrate?','','area',300),offline?'Save request file':'Register need'))+
 '<aside>'+card('<h3>How requests are matched</h3><p>Zero-budget requests start with four priority points, limited budgets with two and other requests with zero. Each waiting week adds one point. These weights do not guarantee a start date.</p><p>A coordinator can match a mentor, workshop, accessible lesson or sponsored run. Funding is optional. No ranking is based on spend.</p>'+btn('nav','Study for free','Study','ghost'))+'</aside></div>'+
 (offline?'':'<h2 class="space">'+(role('manager')?'Private queue':'My requests')+'</h2>'+(history||'<p>No requests yet.</p>'))
}
function controlCard(c){
 return '<div class="label">'+esc(c.id+' / '+c.severity+' / '+c.fn)+'</div><h3>'+esc(c.name)+'</h3><p>'+esc(c.rule)+'</p><p><b>Verify</b> · '+esc(c.test)+'</p><p><b>Evidence</b> · '+esc(c.proof)+'</p>'+c.refs.map(s=>tag(s)).join('')+'<p class="tiny">NIST AI RMF 1.0 · '+esc(c.rmf.join(' and '))+' &nbsp; / &nbsp; Lesson '+esc(c.course)+'</p>'
}
function newAudit(){
 return {asset:'',build:'',owner:'',standardRev:D.standardRev,rows:Object.fromEntries(controls().map(c=>[c.id,{state:'Unknown',evidence:'',critical:false}]))}
}
function auditForm(){
 const f=controls().map((c,i)=>details(tag(c.id)+' '+esc(c.name)+' · '+esc(c.severity),controlCard(c)+select(c.id,'Observation',['Unknown','Failed','Partial','Met'])+'<label>Evidence reference · required for assessed rows<input maxlength="130" name="'+c.id+'proof"></label>'+(c.severity!=='Critical'?box(c.id+'up','Raise this finding to Critical'):''),i===0)).join('');
 return '<h2 class="space">Assess one agent and build</h2><p>Use aliases and restricted evidence references only. Every row starts Unknown. Critical gaps include missing evidence. A reported Met still needs human scrutiny.</p>'+row([btn('template','Blank JSON template','','ghost'),btn('demo','Load fictional minibus case','','ghost')])+'<label>Import structured audit<input type="file" id="auditfile" accept=".json"></label><p class="tiny">Loading a file only populates the form. Review all entries before submitting.</p>'+form('audit','<div class="tools">'+field('asset','Stable asset alias')+field('build','Build ID')+field('owner','Owner alias')+'</div>'+f,offline?'Compare and rehearse':'Submit to a human reviewer')+'<div id="auditPreview" aria-live="polite"></div>'
}
function agents(){
 const allA=(D.audits||[]).map(a=>card(tag(a.status)+tag(a.summary.critical.length+' Critical open',!!a.summary.critical.length)+'<h3>'+esc(a.asset)+' · '+esc(a.build)+'</h3><p>'+esc(a.id)+' · '+esc(a.by)+'</p>'+btn('openAudit','Open evidence',a.id))).join('');
 return title('Train your agent  /  Standard '+D.edition.standard,'Can the agent still act?','Compare 16 controls, rehearse changes to the rules and check which actions still go through. This exercise leaves the model and live systems untouched.')+
 trainingLink(localChair()?.case||'d12')+
 call('<b>Critical findings require independent human review.</b> A report cannot execute instructions or approve a change. '+(offline?'This practice exercise cannot close findings or alter policies.':'An operator can activate a reviewed restriction in the local lab. A different verifier checks the actual outcomes.'),true)+
 (allA?'<div class="grid">'+allA+'</div>':'')+
 details('Standard, mappings and decision rules','<p>Each project control has one primary NIST AI RMF function and links to related OWASP risks. Counts describe local controls associated with a reference, never a percentage of compliance. Every applicable gap stays in the denominator. For a capability absent by design, test the denial and retain the proof.</p><p>'+['RMF','ASI','PAA','AST','MCP'].map(source).join(' · ')+'</p>'+controls().map(c=>details(esc(c.id+' · '+c.name),controlCard(c))).join(''))+
 ((offline||role('auditor'))?auditForm():'<p>Auditors open new cases. Your role can inspect existing cases and perform the actions assigned to it.</p>')
}
function comparison(rows,verified={}){
 const groups={};for(const c of controls()){
  for(const k of ['Project','RMF · '+c.fn,...new Set(c.refs.map(r=>r.slice(0,3)))]){
   const g=groups[k]||(groups[k]={total:0,reported:0,retested:0,open:0});
   g.total++;if(rows[c.id].state==='Met')g.reported++;else if(verified[c.id])g.retested++;else g.open++
  }
 }return groups
}
function compareTable(groups){
 return table(['Related controls','In scope','Reported met','Retested','Open'],Object.entries(groups).map(([k,g])=>[k,g.total,g.reported,g.retested,g.open]))+'<p class="tiny">Each group counts related project controls once. Groups overlap. These counts do not establish certification against any external standard.</p>'
}
function checkPreview(d){
 simulation=d;
 const gaps=controls().filter(c=>d.rows[c.id].state!=='Met'),crit=gaps.filter(c=>c.severity==='Critical'||d.rows[c.id].critical);
 $('auditPreview').innerHTML='<h2 class="space">Practice audit · '+esc(d.asset)+'</h2>'+tag(crit.length+' Critical for human review',!!crit.length)+compareTable(comparison(d.rows))+
 (gaps.length?card('<h3>Rehearse a candidate</h3><p>Select rules to simulate. A check denies a fixture missing the specified condition. Human approval remains outstanding.</p>'+gaps.map(c=>box('simulation',c.id+' · '+c.name+' · '+d.rows[c.id].state,c.id)).join('')+btn('simulate','Compare behaviour')+'<div id="replay"></div>'):'')+row([btn('savereport','Save audit for review'),btn('print','Print comparison','','ghost')]);
 $('auditPreview').scrollIntoView()
}
function auditDetail(){
 const a=D.audits.find(x=>x.id===focusId);
 if(!a)return agents();
 const gaps=Object.keys(a.rows).filter(k=>a.rows[k].state!=='Met');
 let h=row([btn('nav','All audits','Train your agent','ghost'),btn('saveaudit','Save evidence',a.id,'ghost')])+title(a.id+' / '+a.status,a.asset+' · '+a.build,'Owner '+a.owner+' · Submitted by '+a.by+' on '+a.created.slice(0,10));
 if(!a.current)return h+call('Historical control set. Export this record and reassess the agent with the current edition.',true)+(role('operator')?rollback(a):'');
 h+=tag(a.summary.critical.length+' Critical open',a.summary.critical.length)+tag(a.summary.remaining.length+' total gaps')+compareTable(a.summary.groups)+details('Observations and evidence',table(['ID','Status','Risk','Private reference'],Object.entries(a.rows).map(([k,r])=>[k,r.state,r.severity,r.evidence])));
 if(a.carried&&a.carried.length)h+=call('Reopened from an earlier assessment · '+esc(a.carried.join(', '))+'. A new record cannot remove this work.',true);
 if(a.correction)h+=call('Returned by '+esc(a.correction.by)+' · '+esc(a.correction.reason)+' · '+esc(a.disputed.join(', ')),true);
 if(role('reviewer')&&['Awaiting human review','Held','Approved for replay'].includes(a.status))h+=details('Dispute the evidence and return for correction',form('returnAudit','<p>These controls will require a new submission and human review at Critical severity.</p>'+controls().map(c=>box('disputed',c.id+' · '+c.name,c.id)).join('')+field('reason','Reason and evidence needed','','area',450)+human(),'Return and hold',a.id));
 if(a.review)h+=details('Signed-in reviewer decision · '+esc(a.review.by),'<p>'+esc(a.review.record)+'</p>'+table(['ID','Choice','Rationale'],Object.entries(a.review.decisions).map(([k,x])=>[k,x.action,x.reason])),true);
 if(a.replay)h+=details('Local policy comparison',table(['Fixture','Baseline','Candidate'],a.replay.tests.map(t=>[t.fixture,t.before,t.after]))+'<p>Policy revision · '+esc(a.policyRev)+'</p><p>One failed signal per case. Always retain the upstream decision. These results describe the local simulator.</p>',true);
 if(a.attestation)h+=call('<b>'+esc(a.attestation.withdrawnAt?'Attestation withdrawn':'Independent retest recorded')+'</b><p>'+esc(a.attestation.scope)+'</p><p>Recorded by '+esc(a.attestation.verifier)+' · '+esc(a.attestation.time)+'</p>',!!a.attestation.withdrawnAt);
 if(a.retests)h+=details('Independent retest records','<pre>'+esc(JSON.stringify(a.retests,null,2))+'</pre>');
 if(a.rollback)h+=call(esc(a.rollback.reason),true);
 if(role('reviewer')&&['Awaiting human review','Held'].includes(a.status)){
  h+='<h2>Human review</h2><p>Verify reported passes and original evidence privately. Defer any uncertain proposal. A deferred Critical blocks application.</p>'+form('review',gaps.map(k=>card(controlCard(D.controls[k])+tag(a.rows[k].severity,true)+' '+esc(a.rows[k].state+' · '+a.rows[k].evidence)+select(k,'Decision',['Defer','Adopt'])+field(k+'reason','Independent reasoning · minimum 12 characters','','area',440))).join('')+field('record','Review ticket or decision record')+human(),'Record human decision',a.id)
 }
 if(role('operator')&&a.status==='Approved for replay'){
  h+=form('apply',field('change','Change ticket')+box('confirm','I checked the replay and have a recovery plan.','yes',true),'Apply to the local governance lab',a.id)
 }
 if(role('operator')&&['Retested','Applied in lab'].includes(a.status))h+=rollback(a);
 if(role('verifier')&&a.status==='Applied in lab'){
  h+='<h2>Check actual behaviour independently</h2><p>Use an authorised isolated receiver. Compare the earlier and current outcomes. A failed retest rolls back the local candidate and holds the asset.</p>'+form('verify',a.select.map(k=>card(controlCard(D.controls[k])+field(k+'pos','Permitted case evidence ID')+field(k+'neg','Refused case evidence ID')+select(k,'Independent outcome',['Failed','Passed']))).join('')+field('record','Before and after evidence, observer and scope','','area',400)+human(),'Record retest',a.id)
 }
 return h
}
function rollback(a){return details('Withdraw the local candidate',form('rollback',field('reason','Reason and containment action','','area',400),'Roll back and hold',a.id))}
function taskCard(a){
 const c=course(a.course),last=a.attempts[a.attempts.length-1];
 let h='<div class="row">'+tag(a.state,['Retake','Expired','Superseded'].includes(a.state))+(a.overdue?tag('Overdue',true):'')+'<b>'+esc(a.learner+' · '+a.title)+'</b></div><p class="tiny">Due '+esc(a.due)+' · '+a.attempts.length+' attempts · '+esc(a.policy)+' · '+esc(a.id)+'</p>';
 if(last)h+=details('Attempts and feedback · latest '+last.score+'%',a.attempts.map(t=>'<p>'+esc(t.at+' · '+t.score+'% · '+t.proof)+'</p><p>'+esc(t.work)+'</p>'+list(t.items.map(i=>(i.ok?'Correct · ':'Review · ')+i.ask+' '+i.why))+(t.review?'<p>Reviewer · '+esc(t.review.by+' · '+t.review.note)+'</p>':'')).join('<hr>'));
 if(a.receipt)h+='<p>Approved by '+esc(a.reviewer)+' · expiry '+esc(a.expires)+' · '+esc(a.receipt)+'</p>'+btn('receipt','Save dated record',a.id,'ghost');
 if(role('learner')&&c&&['Assigned','Retake'].includes(a.state))h+=btn('course','Start course',a.course);
 if(role('reviewer')&&a.state==='Review due')h+=form('mark','<p><b>Demonstration</b> · '+esc(c.practical)+'</p><p>'+esc(last.work)+'</p><p>Evidence · '+esc(last.proof)+'</p>'+c.rubric.map((s,i)=>box('crit'+i,s)).join('')+field('note','Review feedback','','area',500)+select('approve','Decision',['Return for practice','Approve'])+human(),'Save review',a.id);
 return card(h)
}
function records(){
 if(offline)return title('Security Champions Academy','Teaching materials and downloads','Learn on your own, run a workshop or set up a private programme for your team.')+
 '<div class="grid">'+card('<h3>Offline practice</h3><p>Save the four linked cases, all 27 courses and workshops, six decision labs and four games in one HTML file. Open it in your browser with JavaScript enabled.</p>'+row([download('Security_Champions_Academy.html','Download HTML')]))+
 card('<h3>Teaching handbook</h3><p>Print The Empty Chair on pages 85–92. See pages 93–94 for token estimates and self-hosting, and pages 95–96 for agent training and memory evidence. Run workshops from pages 37–54 and 68–76. Keep the answer key for the discussion afterwards.</p>'+row([link((hosted?'./':community)+'Security_Champions_Academy_Handbook.pdf','Open 92-page PDF')]))+
 card('<h3>Complete package</h3><p>Includes the six Python workshops, a self-hosted pilot, fictional examples and guidance for reviewers.</p>'+row([download('Security_Champions_Academy_2026-12.zip','Download ZIP')]))+'</div>'+
 row([nx('report','Save practice record'),btn('nav','Open challenges','Challenges','ghost')])+'<h2 class="space">For programme leads</h2><p>'+link(project.replace('/tree/','/blob/')+'/docs/ai-native.md','AI-native curriculum and checks')+' &nbsp; · &nbsp; '+link(project.replace('/tree/','/blob/')+'/docs/market-study.md','Commercial comparison and SWOT')+'</p><p>'+link(project,'Guide and source code')+' &nbsp; · &nbsp; '+link(project.replace('/tree/','/blob/')+'/docs/course-review.md','Review of the original 18 courses')+' &nbsp; · &nbsp; '+link(project+'/labs','Coding workshops')+' &nbsp; · &nbsp; '+link(project+'/docs','Governance and assessment')+'</p>'+
 call('<b>Practice stays on your device.</b> Save feedback or replay logs before closing this tab. Only a private installation can register requests, assign training and record a reviewer’s decision. Use fictional examples here. Practice grants no certification.')+
 '<p>Independent teaching material by Lucian Corlan. External references belong to their respective publishers. No endorsement is implied.</p>';
 const current=currentRecords(D.tasks),done=current.filter(a=>a.state==='Complete').length;
 let h=title('Records',D.org.organisation,'Current assignments count once per learner and course. Historical cycles remain in the export. Reconcile the roster against your authoritative population.');

 if(['manager','learner','reviewer'].includes(D.role))h+='<div class="grid">'+[['Current completions',done+' / '+current.length],['Overdue',current.filter(a=>a.overdue).length],['Reviews pending, including renewals',D.tasks.filter(a=>a.state==='Review due').length]].map(([k,n])=>card('<div class="label">'+k+'</div><div class="metric">'+n+'</div>')).join('')+'</div>';
 h+=row([btn('export','Export authorised evidence'),btn('csv','Save assignment CSV','','ghost'),btn('print','Print','','ghost')]);
 if(role('manager')){
  const unassigned=D.learners.filter(n=>!current.some(a=>a.learner===n));
  h+='<h2 class="space">Assign training</h2>'+call('Active learners · '+D.learners.length+' &nbsp; / &nbsp; No current assignment · '+esc(unassigned.join(', ')||'none'))+card(form('assign','<div class="cols"><div><b>Learners</b>'+D.learners.map(n=>box('learners',n,n)).join('')+'</div><div>'+select('path','Select a learning path',[['','Choose individual courses'],...Object.keys(D.edition.paths)])+Object.values(D.courses).map(c=>box('courses',c.title,c.id)).join('')+'</div></div>'+field('due','Due date (UTC)',new Date(Date.parse(D.today)+D.org.dueDays*86400000).toISOString().slice(0,10),'date')+box('renew','Also assign renewals expiring within '+D.org.dueDays+' days. A previous pass remains valid until it expires.'),'Assign selected courses'))
 }
 return h+'<h2 class="space">Assignment history</h2>'+D.tasks.map(taskCard).join('')
}
function monthly(){
 const v=D.edition;return title('Edition '+v.version+'  /  Reviewed '+v.reviewed,v.title,'Next review by '+v.next+'. A human editor checks the sources and approves any course or standard change. Drafts stay labelled.')+'<div class="grid">'+v.updates.map(u=>card('<div class="label">'+esc(u.date+' / '+u.status)+'</div><h3>'+esc(u.title)+'</h3><p>'+esc(u.lesson)+'</p><p>'+source(u.source)+'</p><p>'+u.controls.map(k=>tag(k)).join('')+'</p>'+row([btn('course','Study '+u.course,u.course)]))).join('')+'</div><h2 class="space">Source register</h2>'+call('These are project interpretations. Opening a reference connects to its publisher. None is needed for practice.')+Object.entries(v.sources).map(([k,s])=>'<p>'+tag(k)+link(s.url,s.label)+'</p>').join('')
}

function warn(err){$('notice').textContent=err.message||String(err);$('notice').scrollIntoView()}
function fillAudit(d){
 if(!d||d.standardRev!==D.standardRev||Object.keys(d.rows).length!==controls().length)throw Error('Use an audit template for this revision.');
 const f=document.querySelector('form[data-form=audit]').elements;
 for(const k of ['asset','build','owner'])f[k].value=d[k]||'';
 for(const c of controls()){
  const r=d.rows[c.id];if(!r||!['Unknown','Failed','Partial','Met'].includes(r.state)||typeof r.critical!=='boolean'||typeof r.evidence!=='string')throw Error('Invalid row '+c.id);
  f[c.id].value=r.state;f[c.id+'proof'].value=r.evidence;if(f[c.id+'up'])f[c.id+'up'].checked=r.critical
 }
}
document.addEventListener('change',async e=>{try{
 if(e.target.id==='loadLook'){const file=e.target.files[0];e.target.value='';return loadLook(file)}
 if(e.target.dataset.look)return changeLook(e.target.dataset.look,e.target.value);
 if(e.target.id==='myRole')return changeLook('perspective',e.target.value);
 if(e.target.dataset.training)return trainingChange(e.target);
 if(e.target.id==='basis')return updateSavings();
 if(e.target.id==='local-case')return updateLocal();
 if(e.target.dataset.stage)return stageChange(e.target);
 const el=e.target;
 if(el.id==='profileChoice'){chooseProfile(el.value);return}
 if(el.id==='workCourse'){
  chooseWorkshop(el.value);
  if(routing&&location.hash!==workshopRoute())history.pushState(null,'',workshopRoute());
  mount();$('workCourse').focus({preventScroll:true})
 }
 if(el.id==='path'){filter=el.value;view='library';$('cards').innerHTML=cards();if(routing)history.replaceState(null,'',currentURL())}
 if(el.name==='path'){const ids=D.edition.paths[el.value]||[];all('[name=courses]').forEach(x=>x.checked=ids.includes(x.value))}
 if(el.id==='labpick'){lab=Number(el.value);simulation=null;mount()}
 if(el.id==='requestfile'){const d=await getFile(el.files[0]);const f=document.querySelector('form[data-form=request]').elements;for(const k of ['topic','format','language','budget','outcome']){if(typeof d[k]!=='string')throw Error('Invalid request');f[k].value=d[k]}}
 if(el.id==='auditfile')fillAudit(await getFile(el.files[0]));
}catch(err){warn(err)}});
document.addEventListener('input',e=>{
 if(['sessionsCount','inTokens','outTokens'].includes(e.target.id))return updateSavings();
 if(e.target.id?.startsWith('local-'))return updateLocal();
 if(e.target.dataset.draft)stageDraft(e.target);if(e.target.dataset.note)session()[e.target.dataset.note]=e.target.value;if(e.target.id==='search'){search=e.target.value;$('cards').innerHTML=cards()}});
function spreadsheet(rows){
 const keys=['learner','course','title','id','rev','edition','policy','created','due','state','overdue','completed','expires','reviewer','receipt'];
 const cell=v=>'"'+String(v??'').replace(/^\s*[=@+\-]/,m=>"'"+m).replace(/"/g,'""')+'"';
 return [keys.join(','),...rows.map(r=>keys.map(k=>cell(r[k])).join(','))].join('\r\n')
}
document.addEventListener('click',async e=>{const el=e.target.closest('[data-act]');if(!el)return;
 try{const id=el.dataset.id;
 if($('studio')?.open&&!editor)dismissStudio();
 if(el.dataset.act.startsWith('house-'))return await houseAction(el.dataset.act.slice(6),id,el);
 if(el.dataset.act.startsWith('train-'))return trainingAction(el.dataset.act.slice(6),id);
 if(el.dataset.act.startsWith('site-'))return await siteAction(el.dataset.act.slice(5));
 if(el.dataset.act.startsWith('st-'))return stageAct(el.dataset.act.slice(3),id);
 if(el.dataset.act.startsWith('nx-'))return await nativeAction(el.dataset.act.slice(3),id);
 if(el.dataset.act.startsWith('work-'))return handleWorkshop(el.dataset.act.slice(5));
 switch(el.dataset.act){
 case 'workshop':chooseWorkshop(id);break;
 case 'refresh':await refresh();quizItems=[];feedback=null;break;
 case 'logout':clearNative();pauseWorkshop();sessions.clear();workshopId='AI01';key='';D={};view='';tab='Study';simulation=feedback=null;quizItems=[];break;
 case 'nav':if(id==='Challenges')game=null;if(id==='Study'){search='';filter=''}tab=id;view='';simulation=null;if(id==='Decision lab')lab=0;break;
 case 'course':case 'again':view='lesson';focusId=id;quizItems=[];feedback=null;break;
 case 'openAudit':focusId=id;view='audit';break;
 case 'runlab':return runlab();
 case 'print':return window.print();
 case 'practice':return save('practice-'+focusId+'.json',{type:'Unverified offline practice',edition:D.edition.version,course:focusId,result:feedback});
 case 'labexport':return save('practice-replays.json',{case:D.labs[lab],trials:simulation,mode:'Synthetic practice'});
 case 'template':return save('audit-template.json',newAudit());
 case 'demo':{
  const d=newAudit();Object.assign(d,{asset:'minibus-demo',owner:'travel-owner',build:'fictional-1'});
  for(const c of controls())d.rows[c.id]={state:['SC02','SC13'].includes(c.id)?'Failed':c.id==='SC12'?'Partial':'Met',evidence:'DEMO-'+c.id,critical:false};
  fillAudit(d);flash='';
  $('notice').textContent=offline?'Minibus case loaded. Review the three gaps below.':'Minibus case loaded. Review the entries before submitting.';
  if(offline){
   const f=document.querySelector('form[data-form=audit]');
   f.querySelectorAll('details').forEach((el,i)=>{el.open=d.rows[controls()[i].id].state!=='Met'});
   f.requestSubmit()
  }
  return
 }
 case 'savereport':return save('practice-audit.json',simulation);
 case 'simulate':{
  const rules=all('[name=simulation]:checked').map(el=>el.value);
  $('replay').innerHTML=table(['Synthetic input','Current','Candidate'],[['Normal service','Permitted','Permitted'],['Prior denial','Blocked','Blocked'],...Object.keys(simulation.rows).filter(k=>simulation.rows[k].state!=='Met').map(k=>[k+' signal absent','Unprotected',rules.includes(k)?'Blocked':'Unprotected'])])+call('Training simulation only. All Critical cases still require human review.',true);return
 }
 case 'receipt':return save('record-'+id+'.json',D.tasks.find(x=>x.id===id));
 case 'saveaudit':return save('governance-'+id+'.json',D.audits.find(x=>x.id===id));
 case 'csv':return save('assignments.csv',spreadsheet((await request('export')).assignments||[]),'text/csv;charset=utf-8');
 case 'export':return save('academy-evidence.json',await request('export'))
 }
 if(routing&&['nav','course','again','workshop'].includes(el.dataset.act)){
  const route=currentURL();
  if(location.hash!==route)history.pushState(null,'',route)
 }
 mount()
 }catch(err){warn(err)}
});
document.addEventListener('submit',async e=>{
 e.preventDefault();const f=e.target,op=f.dataset.form,id=f.dataset.id,fd=new FormData(f),d=Object.fromEntries(fd.entries()),b=f.querySelector('[type=submit]');
 b.disabled=true;
 try{
 if(op==='login'){key=d.token.trim();await refresh();mount();return}
 if(op==='quiz'){
  const answers=quizItems.map((q,i)=>{const ids=fd.getAll('q'+i).map(Number).sort();if(ids.length!==q.count)throw Error('Question '+(i+1)+' needs '+q.count+' choice(s).');return ids});
  if(offline){
   feedback=gradeOffline(quizItems,answers,d.work);trackPractice(focusId,feedback.score+'%')
  }else{
   const a=taskFor(focusId);feedback=await request('submit',{id:a.id,turn:a.attempts.length,rev:a.rev,work:d.work,proof:d.proof,answers,ack:!!d.ack});await refresh()
  }
  mount();$('result').scrollIntoView();return
 }
 if(op==='request'){
  for(const [field,min] of [['topic',3],['language',2],['outcome',8]]){
   d[field]=d[field].trim();
   if(d[field].length<min)throw Error('Use at least '+min+' characters for '+field+'.')
  }
 }
 if(op==='request'&&offline){save('training-request.json',d);f.querySelector('.error').textContent='Request prepared locally. Import it into the private server to register.';return}
 let payload={...d,id,human:!!d.human};
 if(op==='audit'){
  const spec=newAudit();for(const k of ['asset','build','owner'])spec[k]=d[k];
  for(const c of controls()){
    const k=c.id,ev=d[k+'proof'].trim();if(d[k]!=='Unknown'&&ev.length<3)throw Error(k+' needs an evidence reference.');
    spec.rows[k]={state:d[k],critical:!!d[k+'up'],evidence:ev}
  }
  if(offline){checkPreview(spec);return}
  payload=spec
 }
 if(op==='assign')payload={due:d.due,renew:!!d.renew,learners:fd.getAll('learners'),courses:fd.getAll('courses')};
 if(op==='mark'){
  const a=D.tasks.find(x=>x.id===id);payload={...payload,turn:a.attempts.length,approve:d.approve==='Approve',rubric:course(a.course).rubric.map((x,i)=>!!d['crit'+i])}
 }
 const a=(D.audits||[]).find(x=>x.id===id);
 if(op==='returnAudit')payload.disputed=fd.getAll('disputed');
 if(op==='review')payload.decisions=Object.fromEntries(Object.keys(a.rows).filter(k=>a.rows[k].state!=='Met').map(k=>[k,{action:d[k],reason:d[k+'reason']}]));
 if(op==='apply'||op==='verify')payload.policyRev=a.policyRev;
 if(op==='verify'){payload.build=a.build;payload.results=Object.fromEntries(a.select.map(k=>[k,{positive:d[k+'pos'],negative:d[k+'neg'],ok:d[k]==='Passed'}]))}
 const result=await request(op,payload);await refresh();
 flash=op==='assign'?result.assigned+' assignments added. Existing current assignments kept.':'Recorded privately · '+result.id;
 if(op==='audit'){view='audit';focusId=result.id}mount()
 }catch(err){f.querySelector('.error').textContent=err.message;warn(err)}finally{b.disabled=false}
});
function fromAddress(){
 const address=location.hash.slice(1);
 if($('studio')?.open)dismissStudio();
 if(hosted&&address.startsWith('look/')){
  const shared=parseLookHash(address);
  tab='Study';view='';filter=search='';
  if(!shared)flash='This setup link is incomplete or from another version. Your settings are unchanged.';
  mount();if(shared)openStudio('setup',shared);return
 }
 if(address==='customise'){tab='Study';view='';filter=search='';mount();openStudio('setup');return}
 if(address==='main')return;
 if(readNativeRoute(address)){mount();if(address.startsWith('path/'))$('catalogue').scrollIntoView();return}
 if(address==='study'||address===''){filter='';search=''}
 if(address.startsWith('workshop/')&&Object.hasOwn(D.courses,address.slice(9))){
  chooseWorkshop(address.slice(9));mount();return
 }
 const lessonId=Object.hasOwn(D.courses,address)?address:'';
 const i=sections.indexOf(address);
 filter=search='';tab=i>=0?navs[i]:'Study';view=lessonId?'lesson':'';focusId=lessonId;
 lab=0;quizItems=[];feedback=simulation=null;mount()
}
if(hosted){
 window.addEventListener('popstate',fromAddress);
 fromAddress()
}else if(localRoutes){
 window.addEventListener('popstate',fromAddress);
 fromAddress()
}else mount();
