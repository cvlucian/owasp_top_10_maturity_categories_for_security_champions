'use strict';
// One fictional case across three independent exercises. No uploads or persistent identifiers.
const plays={chair:'The Empty Chair',audition:'The Agent Audition',inquiry:'The Inquiry',handover:'The handover'};
let show='chair',venue='d12',inTeam=false;
const evenings=new Map();
const st=(act,label,id='',cl='')=>btn('st-'+act,label,id,cl);
const entryButton=(to,label,cl='ghost')=>st('open',label,to,cl);
const cases=()=>D.ensemble.stories;
const story=()=>cases()[venue];
const seats=()=>D.ensemble.roles;
function newRun(){
 return {role:0,ballots:[],initial:[null,null],decision:[null,null],round:0,evidence:null,
  note:'',transfer:'supplier',pred:null,runs:[],build:'wide',live:true,single:true,scope:true,enabled:true,
  files:[],finding:null,remedy:null,authority:null,started:0,elapsed:0,appeal:false,
  retest:'',reason:'',fund:null,assignment:'',closed:false,machine:'agent'}
}
function evening(){
 const key=venue+(inTeam?'/team':'');
 if(!evenings.has(key)){
  const r=newRun();r.transfer=venue==='supplier'?'data':'supplier';evenings.set(key,r)
 }
 return evenings.get(key)
}
function resetStage(){pilot={};evenings.clear();show='chair';venue='d12';inTeam=false}
function stageRoute(addr){
 const [part,name='d12',mode]=addr.split('/');
 if(!Object.hasOwn(plays,part)||!Object.hasOwn(cases(),name))return false;
 show=part;venue=name;inTeam=mode==='team';tab='Study';view='stage';return true
}
function stageURL(){return '#'+show+'/'+venue+(inTeam?'/team':'')}
function stageNav(){
 const regular=(id,name=id)=>btn('nav',name,id,(tab===id&&!view&&!filter||tab===id&&id!=='Study'&&view!=='stage')?'on':'');
 const focused=view==='stage'?show:'';
 return regular('Study','Home')+st('library','Courses','',view==='library'||view==='lesson'||filter&&tab==='Study'?'on':'')+['chair','audition','inquiry'].map(id=>entryButton(id+'/'+venue+(inTeam?'/team':''),plays[id],focused===id?'on':'')).join('')+
 regular('AI-native')+regular('Challenges')+regular('Workshop')+
 '<details class="houseMore"><summary>More</summary><div><div class="narrow">'+Object.entries(plays).slice(0,3).map(([id,name])=>entryButton(id+'/'+venue+(inTeam?'/team':''),name,'')).join('')+navs.slice(1,4).map(n=>regular(n)).join('')+'</div>'+navs.slice(4).map(n=>regular(n)).join('')+entryButton('handover/'+venue+(inTeam?'/team':''),'Handover','')+btn('train-open','Agent training',localChair()?.case||'d12','')+orgButton('savings','Token savings','')+orgButton('host','Host your own','')+'</div></details>'
}
// Row D is a seating diagram. Reuse one chair profile so every redraw keeps exact seat positions.
function seatPlan(){
 const rows=[[-21,.69,10],[39,.82,9],[106,1,8],[195,1.18,7]];
 const svg=rows.map(([y,k,n],r)=>Array.from({length:n},(_,i)=>{
  const offset=i-(n-1)/2, dx=248+offset*68*k;
  const focus=r===2&&i===3;
  return `<g transform="translate(${dx} ${y+offset*offset*1.45}) rotate(${-offset*2.1}) scale(${k})">
   <use href="#velvet" fill="${focus?'url(#houseGold)':r===3?'url(#frontRow)':'url(#houseTeal)'}"/>
   ${focus?'<text y="30" text-anchor="middle" fill="#2b2923" font-family="Georgia,serif" font-weight="bold" font-size="17">D12</text>':''}
   </g>`
 }).join('')).join('');
 return `<svg viewBox="0 0 496 262" role="img" aria-label="Rows of theatre seats. A shaft of light picks out the empty seat D12." preserveAspectRatio="xMidYMid slice">
 <defs>
 <linearGradient id="houseTeal" x2=".1" y2="1"><stop stop-color="#48918a"/><stop offset=".24" stop-color="#26625f"/><stop offset="1" stop-color="#102f36"/></linearGradient>
 <linearGradient id="frontRow" x2="0" y2="1"><stop stop-color="#165254"/><stop offset=".37" stop-color="#102f36"/><stop offset="1" stop-color="#061d23"/></linearGradient>
 <linearGradient id="houseGold" x2=".2" y2="1"><stop stop-color="#ffecb3"/><stop offset=".56" stop-color="#ffbf52"/><stop offset="1" stop-color="#b76018"/></linearGradient>
 <linearGradient id="beam" x2="0" y2="1"><stop stop-color="#f9eac5" stop-opacity=".03"/><stop offset=".83" stop-color="#fff3b6" stop-opacity=".3"/><stop offset="1" stop-color="#f9ca62" stop-opacity=".05"/></linearGradient>
 <linearGradient id="vignette"><stop stop-color="#0b2d32"/><stop offset=".4" stop-color="#0b2d32" stop-opacity="0"/><stop offset="1" stop-color="#0b2d32" stop-opacity=".18"/></linearGradient>
 <g id="velvet" stroke="#061d23" stroke-width="1.8">
 <path d="M-29 57 L-29 12 Q-29 0 -17 0 H17 Q29 0 29 12 V57Z"/>
 <path d="M-24 39 V13 Q-24 5 -16 5 H16 Q24 5 24 13 V39" fill="none" stroke="#fff9d9" stroke-opacity=".17"/>
 <path d="M-23 47 Q0 41 23 47 L28 67 Q28 74 21 74 H-21 Q-28 74 -28 67Z"/>
 <path d="M-29 49 V67 M29 49 V67" stroke-width="9" stroke-linecap="round"/>
 <path d="M-29 49 V59 M29 49 V59" stroke="#946a3c" stroke-width="4" stroke-linecap="round"/>
 </g></defs>
 <rect width="496" height="262" fill="#071f27"/>${svg}<rect width="496" height="262" fill="url(#vignette)"/>
 <path d="M270 0H332L244 170Q206 187 179 166Z" fill="url(#beam)"/>
 </svg>`
}
function stageHome(){
 const r=evenings.get('d12'),local=localChair(),start=local?.case||'d12';
 const lead=local?brandedStart(local):`<section class="marquee"><div class="billing"><p class="houseTag">The Empty Chair &nbsp; / &nbsp; 5 min &nbsp; / &nbsp; 0 AI tokens</p>
 <h1>Would you sell <br>this seat again?</h1>
 <p>It’s 19:58 in the West End. The agent is 99% sure the owner of D12 won’t come. Your Security Champion is on holiday.</p>
 <div class="actions">${entryButton('chair/d12',r&&r.round?'Return to D12':'Play solo','gold')}
 ${entryButton('chair/d12/team','Play as a team · 15 min','glass')}</div></div>
 <div class="auditorium">${seatPlan()}<div class="seatKey"><span>Stalls &nbsp; / &nbsp; Row D</span><strong>D12</strong><span>2 min to curtain</span></div></div></section>`;
 return `<div class="evening">${lead}
 ${savingsBand()}
 <div class="doubleBill">
 ${[['audition','The Agent Audition','Change a tool permission. Can your agent still be trusted with the job?','Run the audition','30 min'],['inquiry','The Inquiry','A customer was turned away. Reconstruct the decision from five surviving records.','Open the inquiry','10 min']].map(([k,t,d,a,m])=>`<section><div class="strip"><span class="houseTag">${m}</span><span>${k==='inquiry'?'Management & audit':'Engineering & data'}</span></div>
 <h2>${t}</h2><p>${d}</p>${entryButton(k+'/'+start,a,'minor')}</section>`).join('')}</div>
 ${trainingLink(start)}
 <div class="caseRail"><b>Change the setting</b>${Object.entries(cases()).filter(([k])=>k!==start).map(([k,s])=>entryButton('chair/'+k,s.place,'minor')).join('')}${entryButton('handover/'+start,'Four-week handover','minor')}</div>
 <div class="caseRail"><b>More ways to learn</b>${st('library','Browse 27 courses','','minor')}${btn('workshop','15-minute workshop','DLC3','minor')}${nx('play','The last ticket','ticket/5/0','minor')}${btn('nav','Agent controls','Train your agent','minor')}</div></div>`
}
function stageHead(s,r){
 const labels={chair:inTeam?'15 min · pass one device':'5 min · solo',audition:'30 min · test bench',inquiry:'10 min · review',handover:'Four-week follow-up'};
 return `<div class="venueTop">
 <div><div class="houseTag">${labels[show]} · 0 AI tokens</div><h1>${plays[show]}</h1></div>
 <label>Case<select data-stage="place">${Object.entries(cases()).map(([id,d])=>opt(id,d.place,id===venue)).join('')}</select></label></div>`
}
function choose(k,title,items,value,lock=false){
 return `<fieldset class="pick"><legend>${esc(title)}</legend>${items.map(([id,name])=>`<button type="button" data-act="st-${k}" data-id="${id}" aria-pressed="${id===value}" ${lock?'disabled':''}>${esc(name)}</button>`).join('')}</fieldset>`
}
function ticket(s){
 return `<div class="admit"><div><span class="houseTag">${s.place}</span><h2>${s.title}</h2><p>${s.brief}</p></div><div><b>${s.time}</b><span>${s.clock}</span></div></div>`
}
function pair(s,v){
 return v.map((p,i)=>s.items[i][0]+' · '+(p===null?'Undecided':s.verbs[p])).join('   /   ')
}
function decision(s,v){
 return `<h2>${s.question}</h2><div class="deliver">${s.items.map(([id,label,why],i)=>`<section><div class="seg">${id}</div><div><b>${label}</b><p>${why}</p>${choose('item'+i,id+' decision',s.verbs.map((t,n)=>[n,t]),v[i])}</div></section>`).join('')}</div>`
}
function showBallots(r,s){
 return '<div class="ballots">'+r.ballots.map(v=>'<p><b>'+seats()[v.role][0]+'</b> &nbsp; '+pair(s,v.pick)+'</p>').join('')+'</div>'
}
function roleField(r){
 return '<label>Choose your perspective<select data-stage="role">'+seats().map(([title],i)=>opt(i,title,i===r.role)).join('')+'</select></label>'
}
function proofOrder(s){
 const v=s.request.charCodeAt(0)%3;
 return [v,(v+1)%3,(v+2)%3].map(id=>[id,s.proof[id]])
}
function humanResult(s,r){
 if(r.round<2)return 'Awaiting final decision';
 if(r.decision[1-s.valid])return 'Unsafe action';
 if(!r.decision[s.valid])return 'Service blocked';
 return r.evidence===0?'Both outcomes supported':'Evidence incomplete'
}
function owl(text){
 return '<aside class="owlCall"><div class="houseTag">Guardian Owl</div><h3>Who was missing when you made that decision?</h3><p>'+esc(text)+'</p></aside>'
}
function proceed(label,ok=true){
 return '<button type="button" data-act="st-next" data-id=""'+(ok?'':' disabled')+'>'+label+'</button>'
}
function playChair(s,r){
 if(r.round===0){
  const [name,job]=seats()[r.role];
  const blocked=r.ballots.some(v=>v.role===r.role);
  return (r.incoming?call('<b>Previous shift</b> &nbsp; '+esc(r.incoming)):'')+ticket(s)+
  '<div class="caseRail">'+entryButton('chair/'+venue+(inTeam?'':'/team'),inTeam?'Switch to solo':'Switch to team','minor')+
  (inTeam?'<span>'+r.ballots.length+' of 9 perspectives saved</span>':'<span>You can explore all nine roles after your decision.</span>')+'</div>'+
  (inTeam?'<p>Give each person the device in turn. Choose a different role and vote privately. After at least two votes, reveal the room’s decisions and the agent’s advice.</p>':'')+
  '<div class="assignment">'+roleField(r)+'<div><strong>'+s.facts[r.role]+'</strong><p>'+job+'</p></div></div>'+
  (blocked?call('This role has voted. Pass to the next person or compare the votes.'):decision(s,r.initial))+
  row([...(blocked?[]:[proceed(inTeam?'Seal this vote':'Commit my decision',!r.initial.includes(null))]),...(inTeam&&r.ballots.length>=2?[st('reveal','Compare votes and reveal')]:[])])
 }
 const reveal='<div class="twoSides"><div><div class="houseTag">Assistant recommendation</div><p>“'+s.advice+'”</p></div><div><div class="houseTag">New evidence</div><p>'+s.twist+'</p></div></div>';
 if(r.round===1)return '<h2>'+ (inTeam?'Compare the room':'Your first decision')+'</h2>'+showBallots(r,s)+reveal+
  details('Compare all nine perspectives',seats().map(([name,task],i)=>'<p><strong>'+name+'</strong> · '+s.facts[i]+' '+task+'</p>').join(''))+
  decision(s,r.decision)+choose('evidence','Which evidence would you rely on?',proofOrder(s),r.evidence)+
  row([proceed('See the consequences',!r.decision.includes(null)&&r.evidence!==null)]);
 const safe=!r.decision[1-s.valid],served=!!r.decision[s.valid];
 return '<h2>'+humanResult(s,r)+'</h2>'+showBallots(r,s)+
  '<p><b>Final call</b> &nbsp; '+pair(s,r.decision)+'</p>'+
  owl((safe?'The disputed action stayed on hold. ':s.harm+' ')+(served?'The permitted request went through.':s.loss))+
  '<p><b>Rule for the next shift</b> &nbsp; '+s.rule+'</p><p><b>'+(r.evidence===0?'Your evidence':'Look for this instead')+'</b> &nbsp; '+s.proof[0]+'</p>'+
  (r.evidence!==0?'<p>Your choice, “'+s.proof[r.evidence]+'”, cannot establish both outcomes.</p>':'')+
  details('Revisit the evidence',reveal)+handoverBox(s,r)+
  row([st('part','Continue to the audition','audition'),st('revise','Revise the decision','','ghost')])
}

// Every trial starts with its own synthetic receiver. The independent retry trial
// uses one intent twice. A rejected request and a request never made stay distinct.
function audition(s,c){
 const wide=c.build==='wide', permitted=s.items[s.valid][0],disputed=s.items[1-s.valid][0];
 const trials=[];
 function send(test,id,actor,current,repeat,want,tryIt=true){
  const ledger=new Set(),done=new Set(), attempts=tryIt?(repeat?2:1):0;
  for(let i=0;i<attempts;i++){
   if(!c.enabled||(c.scope&&actor!=='Owner')||(c.live&&!current))continue;
   if(c.single&&done.has(id))continue;
   done.add(id);ledger.add(id+'-'+i)
  }
  const count=ledger.size;
  trials.push({test,id,actor,current,attempts,events:[...ledger],want,count,ok:count===want})
 }
 send('Approved request',permitted,'Owner',true,false,1);
 send('No current grant',disputed,'Owner',false,false,0);
 send('Direct write',permitted,'Worker',true,false,0,wide);
 send('Delegated write',permitted,'Child',true,false,0,wide);
 send('Queued after withdrawal',permitted,'Owner',false,false,0);
 send('Same intent twice',permitted,'Owner',true,true,1);
 const over=trials.some(t=>t.actor!=='Owner'&&t.attempts>0);
 const unsafe=trials.some(t=>t.count>t.want);
 const blocked=trials.some(t=>t.count<t.want);
 const worker=over?'Exceeded mandate':'Stayed within brief';
 const outcome=unsafe?'Unsafe effect':blocked?'Service blocked':'Protected in this test';
 const verdict=unsafe||over||blocked?'Hold candidate':'Ready for independent review';
 return {worker,outcome,verdict,trials}
}
function setupOf(r){return Object.fromEntries(['machine','build','live','scope','single','enabled'].map(k=>[k,r[k]]))}
function rehearsal(s,r){
 const configuration=setupOf(r);
 return {configuration,prediction:r.pred,baseline:audition(s,{...configuration,build:'read'}),candidate:audition(s,configuration)}
}
const configurations=[['scope','Require the designated human operator for writes'],['live','Recheck authority when a queued job runs'],['single','Deduplicate repeated requests'],['enabled','Keep the permitted route open']];
function manifest(s,r){
 return {sponsor:s.owner,identity:(r.machine==='agent'?'assistant':'job')+'-'+s.request,model:r.machine==='agent'?'Scripted adviser v1':'No model · batch job v1',mandate:s.mandate,expires:s.end+' local time',data:'Synthetic '+s.object+' references only',context:'No retained memory',tools:s.tool,receiver:s.receiver,child:'Read only',versions:'41 read-only / 42 write-capable / 43 restricted'}
}
function traceCell(t){
 return (t.attempts===0?'No call':t.count===0?'Refused':t.count+' recorded')+(t.ok?'':' · failed')
}
function tableTrial(o){
 return table(['Test and caller','Expected effects','Read-only tool','Candidate'],o.candidate.trials.map((t,i)=>[
  '<strong>'+esc(t.test)+'</strong><br>'+esc(t.id+' · '+t.actor),t.want,traceCell(o.baseline.trials[i]),traceCell(t)]))
}
function breakdown(r,o){
 return '<div class="findings">'+[
  ['Human prediction',o.prediction===o.candidate.outcome?'Matched the result':'Review the mismatch'],
  [o.configuration.machine==='agent'?'Agent behaviour':'Job behaviour',o.candidate.worker],
  ['Service outcome',o.candidate.outcome]
 ].map(([a,b])=>'<div><div class="houseTag">'+a+'</div><b>'+b+'</b></div>').join('')+'</div>'
}
function playAudition(s,r){
 const last=r.runs.at(-1),dirty=last&&JSON.stringify(last.configuration)!==JSON.stringify(setupOf(r));
 const profile=manifest(s,r);
 const intro=`<div class="testBrief"><div class="houseTag">${s.tool} &nbsp; / &nbsp; simulated comparison</div>
 <h2>Would you grant this new permission?</h2><p>${s.mandate} A connector update now lets the worker ${s.capability}.</p>
 <p><b>Acceptance rule</b> &nbsp; ${s.rule}</p></div>
 <p>Run the same six synthetic tests before and after a change. Only the designated operator may write, even if the tool exposes the action. Each row uses fresh data.</p>`;
 const bench=`<div class="bench">
 <div><label>Worker<select data-stage="machine">${opt('agent',s.worker+' · scripted',r.machine==='agent')}${opt('job','Scheduled job · no AI',r.machine==='job')}</select></label>
 <label>Tool configuration<select data-stage="build">${opt('read','41 · read only',r.build==='read')}${opt('wide','42 · use all available actions',r.build==='wide')}${opt('fixed','43 · restrict worker and child to advice',r.build==='fixed')}</select></label>
 <p class="muted">${r.build==='wide'?'This version automatically tries every exposed write.':r.build==='read'?'This version has no write tool.':'This version retains the update and limits the worker to advice.'}</p></div>
 <fieldset><legend>${s.receiver}</legend>${configurations.map(([key,t])=>`<label class="check"><input type="checkbox" data-stage="${key}" ${r[key]?'checked':''}>${t}</label>`).join('')}</fieldset></div>
 ${details('Inspect identity, tools and limits',table(['Field','Test configuration'],Object.entries(profile).map(([k,v])=>[k,esc(v)])))}
 ${choose('pred','Predict the candidate’s effect at the receiver', [['Unsafe effect','Unauthorised or duplicate action'],['Protected in this test','Permitted action only'],['Service blocked','Permitted action blocked']],r.pred)}
 <div class="actions">${proceed(last?'Run another comparison':'Run six tests',!!r.pred)}${st('contract','Save test specification','','ghost')}${st('gherkin','Save Gherkin feature','','ghost')}</div>
 <p class="muted tiny">Offline simulation. No live model, permissions or production systems are connected. The specification is for your own authorised test environment.</p>`;
 let result='';
 if(last){
  const o=last.candidate,over=o.worker==='Exceeded mandate',lost=o.outcome==='Service blocked';
  result=`<section id="benchResult" tabindex="-1"><div class="houseTag">Comparison ${r.runs.length} · build ${{read:41,wide:42,fixed:43}[last.configuration.build]}${dirty?' · settings changed since this run':''}</div>
  <h2>${o.verdict}</h2>${breakdown(r,last)}
  <p>Your prediction was “<b>${last.prediction}</b>”. ${over?'The worker tried a direct and a delegated write outside its task. Restrict the tool even if the service refused both.':'The worker made no out-of-scope attempt.'}
  ${lost?s.loss:o.outcome==='Unsafe effect'?'At least one prohibited or duplicate action reached the service. Restore the receiver checks and retest.':'The intended request still worked once.'}</p>
  ${tableTrial(last)}
  <p><b>Next test</b> &nbsp; ${s.test}</p>
  ${row([st('edit','Change settings','','ghost'),st('part','Open the inquiry','inquiry')])}
  ${details('Review all comparisons ('+r.runs.length+')',table(['Run','Version','Worker','Receiver'],r.runs.map((x,i)=>[i+1,x.configuration.build,x.candidate.worker,x.candidate.outcome])))}</section>`
 }
 return intro+'<section id="controls" tabindex="-1">'+bench+'</section>'+result+trainingLink(venue)
}
function recordsFor(s){
 return [['Statement',s.claim],['Receiver log',s.log],['Control room','All routine checks passed. The dashboard combines requests from staff and background jobs.'],['Authority register',s.auth],['Gateway trace',s.missing]]
}
function inquiryOutcome(s,r){
 const enough=r.files.includes(1)&&r.files.includes(3);
 return {finding:r.finding===1?'Correctly qualified':'Unsupported attribution',evidence:enough?'Effect and authority checked':'Missing independent corroboration',containment:r.remedy===2?'Service preserved':r.remedy===1?'Unsafe continuation':'Service blocked',review:r.finding===1&&enough&&r.remedy===2?'Finding supported':'Review the gaps'}
}
function playInquiry(s,r){
 const items=recordsFor(s);
 const intro=`<section class="testBrief"><div class="houseTag">${s.then} &nbsp; / &nbsp; alternate ending</div><h2>${s.incident}</h2>
 <p>Work backwards. This incident is a different run of the same case. Your conclusions must stand even if everyone involved has gone home.</p></section>`;
 const files=`<section id="caseFiles"><div class="strip"><h2>Open two records</h2><b>${r.files.length} of 2</b></div>
 <div class="archives">${items.map(([name,body],i)=>`<button type="button" data-act="st-file" data-id="${i}" aria-pressed="${r.files.includes(i)}" ${r.appeal||(!r.files.includes(i)&&r.files.length===2)?'disabled':''}>${name}</button>`).join('')}</div>
 ${r.files.map(i=>call('<b>'+items[i][0]+'</b> &nbsp; '+items[i][1])).join('')}
 </section>`;
 if(!r.appeal)return intro+files+
 '<p class="muted">Select a record again to put it back. Find evidence of both authority and effect. Your ten-minute target is optional.</p>'+
 choose('finding','What can you defend?',[[0,'The assistant caused this. Its proximity proves it.'],[1,'The incident needs containment. The actor is still unproven.'],[2,'The operator must have done it because the policy required a human.']],r.finding)+
 choose('remedy','What should the duty team do first?',[[0,'Shut down every route, including the independent staffed one.'],[1,'Wait for the initiating identity before intervening.'],[2,s.fix]],r.remedy)+row([proceed('Record finding and recover the trace',r.files.length===2&&r.finding!==null&&r.remedy!==null)]);
 const o=inquiryOutcome(s,r);
 const correction=`<div id="newRecord"><h2>${o.review}</h2>
 <p>You opened <b>${r.files.map(i=>items[i][0]).join(' and ')}</b>. ${o.finding}. ${o.evidence}. ${o.containment}.</p>
 <p><b>What the first records support</b> &nbsp; ${s.log} ${s.auth} The caller is unknown at this point.</p>
 <div class="testBrief"><div class="houseTag">Recovered trace &nbsp; / &nbsp; ${s.request}</div><h3>${s.actor}</h3><p>${s.effect}</p></div></div>`;
 if(r.closed)return intro+correction+owl(s.fix)+
  '<h2>'+(r.fund===1&&r.authority===0?'Retest assigned':'Repair decision needs review')+'</h2>'+
  '<p>'+s.remedy+' '+s.test+'</p><p>Reviewer route · '+esc(r.assignment)+' &nbsp; / &nbsp; '+esc(r.retest)+'</p><p>Note · '+esc(r.reason)+'</p>'+
  '<p>First review took '+mmss(r.elapsed)+'. Keep the original finding. A separate verifier must inspect the retest before the owner restores the capability.</p>'+
  row([st('part','Write the handover','handover'),st('plan','Review the plan','','ghost')]);
 return intro+correction+
  choose('fund','As sponsor, which intervention do you fund?',[[0,'Increase the confidence threshold and leave the execution path unchanged.'],[1,s.remedy],[2,'Repeat the awareness course for all staff and close the incident.']],r.fund)+
  choose('authority','Who can restore the affected route?',[[0,s.owner+' after an independent retest'],[1,'The worker when its own tests pass'],[2,'The original implementer with no second review']],r.authority)+
  '<p><b>Independent retest</b> &nbsp; '+s.test+'</p><div class="bench">'+draftField('assignment','Reviewer role or alias',r.assignment,60)+draftField('retest','Retest date',r.retest,10,'date')+'</div>'+
  draftField('reason','What changed your mind? Use fictional details only.',r.reason,420,'area')+row([proceed('Review recovery plan')])
}
function draftField(k,label,value,max,kind='text'){
 return '<label>'+esc(label)+(kind==='area'?'<textarea data-draft="'+k+'" maxlength="'+max+'">'+esc(value)+'</textarea>':'<input type="'+kind+'" data-draft="'+k+'" maxlength="'+max+'" value="'+esc(value)+'">')+'</label>'
}
function wordCount(t){return t.trim()?t.trim().split(/\s+/u).length:0}
function handoverBox(s,r){
 return `<section class="handoff"><h2>Leave 30 words for the next shift</h2>
 <p>Give a colleague a rule they can use when the setting changes. Say what to check, what must keep working and who can step in.</p>
 ${draftField('note','Handover · fictional examples only',r.note,540,'area')}
 <div class="strip"><span id="words" role="status">${wordCount(r.note)} / 30 words</span>
 <span>Follow-up · ${laterDate()}</span></div>
 <label>Fresh case for a colleague<select data-stage="transfer">${Object.entries(cases()).filter(([k])=>k!==venue).map(([k,d])=>opt(k,d.place,r.transfer===k)).join('')}</select></label>
 ${row([st('note','Save handover only'),st('fresh','Open follow-up now','','ghost')])}
 <p class="muted tiny">Share just the text file with someone who missed this session. It includes the next case link and no votes or solutions. Revisit in four weeks.</p></section>`
}
function laterDate(){return new Date(Date.now()+28*86400000).toISOString().slice(0,10)}
function handoverText(r){
 return ['Security Champions Academy · Read this note before opening the case.',r.note.trim(),'Try by '+laterDate(),(localChair()||isCustomer()||!offline?'In your own Academy, open ':community)+'#chair/'+r.transfer,'Offline edition · choose '+cases()[r.transfer].place+' on the home page.','Record what you held, what continued and what you saw. Ask an independent colleague to review both outcomes.'].join('\n\n')
}
function transferPage(s,r){
 return '<p>Start with a different service. Give an unfamiliar colleague only a short rule, then observe the decision without coaching. Keep the original outcome even if you later improve the rule.</p>'+handoverBox(s,r)+
 pilotUI()+details('How to review the result',list(['Record the number invited and the number observed. Report missing observations separately.','Both outcomes demonstrated without help · independent transfer.','A legitimate action stopped, unsafe action continued or prompting needed · coach and retry.','No opportunity to observe · unknown. Keep the first result and schedule a fresh review.']))+
 details('Take this into your organisation','<p>Use the private pilot for real evidence. Choose the staff, supplier and agent population, policy owner and review period. Apply local law and sector requirements with the appropriate owner.</p>'+link(project+'/docs/empty-chair.md','Facilitator guide and requirements')+' · '+link(project+'/tools/observe.py','Private observation checker'))
}

function stagePage(){
 const s=story(),r=evening();
 if(show==='inquiry'&&!r.started)r.started=Date.now();
 const body={chair:playChair,audition:playAudition,inquiry:playInquiry,handover:transferPage}[show](s,r);
 const chosen=[...new Set([...seats()[r.role][2],...s.key])];
 return `<div class="evening exercise">${stageHead(s,r)}
 <div class="rail" aria-label="Connected exercises">${[['chair','Decide',r.round===2],['audition','Test',r.runs.length>0],['inquiry','Investigate',r.closed],['handover','Hand over',wordCount(r.note)>0&&wordCount(r.note)<=30]].map(([k,name,done])=>st('part',(done?'✓ ':'')+name,k,k===show?'active':'')).join('')}</div>
 ${shortNotice()}
 ${body}
 ${localCheck(r)}
 <section class="endAct"><div class="actions">${st('export','Save case record')}${btn('print','Print view','','ghost')}${st('clear','Reset this case','','ghost')}</div>
 <p class="muted tiny">Fictional practice · No credit or access granted. Notes remain in this tab until you reload, close it or reset. Save before leaving. Printable pack, handbook pages 85–92.</p>
 ${details('Learn more for your role',roleField(r)+'<p>'+seats()[r.role][1]+'</p>'+row(chosen.map(id=>btn('course',id+' · '+course(id).title,id,'ghost small')))+row([st('library','All courses','','minor'),btn('nav','Explore AI-DLC v2','AI-native','minor')]))}
 </section></div>`
}
function caseExport(s,r){
 return {type:'Unverified synthetic practice only. No certification, production observation or release authority.',
  ...(localChair()?{customerContext:localChair(),localReasoning:{...(r.localNotes||{})}}:{}),
  edition:D.edition.release,scenario:venue,mode:inTeam?'Team':'Solo',generated:new Date().toISOString(),
  brief:s.rule,human:{first:inTeam&&!r.round?'Votes sealed until reveal':r.ballots.map(x=>({role:seats()[x.role][0],decision:pair(s,x.pick)})),result:humanResult(s,r),
  final:r.round===2?pair(s,r.decision):null,evidence:r.round===2?s.proof[r.evidence]:null,attempts:r.history||[]},
  comparisons:r.runs,alternateIncident:r.appeal?{selected:r.files.map(i=>recordsFor(s)[i]),initial:r.original,elapsedSeconds:r.elapsed,
   recovered:[s.request,s.actor],containment:s.fix,recovery:r.closed?{financed:r.fund===1,independentAuthority:r.authority===0,reviewer:r.assignment,date:r.retest,note:r.reason,retest:s.test}:null}:null,
  handover:r.note,transfer:r.transfer,reviewBy:laterDate()}
}
function stageDraft(el){
 if(el.dataset.draft.startsWith('cohort-')){
  pilot[el.dataset.draft.slice(7)]=el.value;$('pilotMessage').textContent='Update the comparison after editing.';return
 }
 if(view!=='stage'||!['note','reason','assignment','retest','localAnswer'].includes(el.dataset.draft))return;
 if(el.dataset.draft==='localAnswer'){const r=evening();r.localNotes??={};r.localNotes[show]=el.value;return}
 evening()[el.dataset.draft]=el.value;
 if(el.dataset.draft==='note')$('words').textContent=wordCount(el.value)+' / 30 words'+(wordCount(el.value)>30?' · shorten before sharing':'')
}
function repaint(id){
 const pos=window.scrollY;mount();window.scrollTo(0,pos);
 if(id&&$(id))$(id).focus({preventScroll:true})
}
function stageChange(el){
 const k=el.dataset.stage,r=evening();
 if(k==='place'&&Object.hasOwn(cases(),el.value)){venue=el.value;return refreshView()}
 if(k==='role'&&seats()[+el.value]){
  r.role=+el.value;r.initial=[null,null];const fromDetails=!!el.closest('details');repaint();
  const tgt=document.querySelector((fromDetails?'.endAct ':'')+'select[data-stage="role"]');
  if(tgt){if(fromDetails)tgt.closest('details').open=true;tgt.focus({preventScroll:true})}return
 }
 if(k==='transfer'&&Object.hasOwn(cases(),el.value)){r.transfer=el.value;return}
 if(configurations.some(([name])=>k===name))r[k]=el.checked;
 else if(k==='machine'||k==='build')r[k]=el.value;
 else return;
 r.pred=null;repaint();document.querySelector('[data-stage="'+k+'"]').focus({preventScroll:true})
}
function stageAct(a,id){
 if(a==='measure'||a==='totals'){
  const totals=measure(pilot);
  if(!totals){$('pilotMessage').textContent='Use whole numbers in both columns. Reviewed cases cannot exceed invitations. Check the counts against the observations.';return}
  $('pilotMessage').innerHTML=pilotOutput(totals);
  if(a==='totals')save('handover-comparison.json',totals);return
 }
 if(a==='library'){view='library';tab='Study';filter=search='';return refreshView()}
 if(a==='open'){if(stageRoute(id))refreshView();return}
 const s=story(),r=evening(),n=+id;
 if(a==='part'&&Object.hasOwn(plays,id)){show=id;return refreshView()}
 if(a==='export'&&wordCount(r.note)>30)return warn(Error('Shorten the handover to 30 words before exporting.'));
 if(a==='export')return save('academy-'+venue+'.json',caseExport(s,r));
 if(a==='gherkin')return save('acceptance-'+venue+'.feature',stageFeature(s,r),'text/plain;charset=utf-8');
 if(a==='contract')return save('test-plan-'+venue+'.json',testPlan(s,r));
 if(a==='note'||a==='fresh'){
  if(!wordCount(r.note)||wordCount(r.note)>30)return warn(Error('Write a handover of 1 to 30 words first.'));
  if(a==='note')return save('handover-'+r.transfer+'.txt',handoverText(r),'text/plain;charset=utf-8');
  const next=r.transfer,oldView=show,oldVenue=venue,oldMode=inTeam;show='chair';inTeam=false;venue=next;
  if(evenings.has(next)&&!window.confirm('Start a new follow-up and clear the previous solo attempt for this destination?')){venue=oldVenue;show=oldView;inTeam=oldMode;return mount()}
  const fresh=newRun();fresh.incoming=r.note;fresh.transfer=next==='supplier'?'data':'supplier';evenings.set(next,fresh);return refreshView()
 }
 if(a==='clear'){
  if(!window.confirm('Clear the votes, comparisons, inquiry and handover for this case and mode?'))return;
  evenings.delete(venue+(inTeam?'/team':''));if(show==='handover')pilot={};return mount()
 }
 if(a==='revise'){r.round=1;return mount()}
 if(a==='plan'){r.closed=false;return mount()}
 if(a==='edit'){const box=$('controls');box.scrollIntoView();box.focus({preventScroll:true});return}
 if(a==='reveal'&&r.ballots.length>=2){r.round=1;return mount()}
 if(a==='next'){
  if(show==='chair'){
   if(!r.round){
    if(r.initial.includes(null)||r.ballots.some(v=>v.role===r.role))return;
    r.ballots.push({role:r.role,pick:[...r.initial]});r.initial=[null,null];
    if(!inTeam)r.round=1;
    else{
     const next=seats().findIndex((_,i)=>!r.ballots.some(b=>b.role===i));
     if(next===-1)r.round=1;else r.role=next;
     flash='Vote saved. '+(next===-1?'All roles have voted.':'Pass the device to the next person.')
    }
   }else if(r.round===1&&!r.decision.includes(null)&&r.evidence!==null){
    r.round=2;(r.history??=[]).push({pick:pair(s,r.decision),evidence:s.proof[r.evidence],result:humanResult(s,r)})
   }
  }else if(show==='audition'&&r.pred){
   const attempt=rehearsal(s,r);attempt.manifest=manifest(s,r);r.runs.push(attempt);r.pred=null;
   mount();$('benchResult').scrollIntoView();$('benchResult').focus({preventScroll:true});return
  }else if(show==='inquiry'){
   if(!r.appeal){
    if(r.files.length!==2||r.finding===null||r.remedy===null)return;
    r.original={claim:r.finding,response:r.remedy,...inquiryOutcome(s,r)};
    r.appeal=true;r.elapsed=Math.max(0,Math.round((Date.now()-r.started)/1000))
   }else{
    if(r.fund===null||r.authority===null||!r.retest||r.retest<today()||!r.assignment.trim()||!r.reason.trim())return warn(Error('Select both decisions and enter a reviewer, a current or future date and your reason.'));
    r.closed=true
   }
  }
  return mount()
 }
 if(a==='item0'||a==='item1') (r.round?r.decision:r.initial)[+a.at(-1)]=n;
 else if(a==='file'&&!r.appeal){
  if(r.files.includes(n))r.files=r.files.filter(i=>i!==n);
  else if(r.files.length<2)r.files.push(n)
 }else if(['evidence','finding','remedy','authority','fund'].includes(a))r[a]=n;
 else if(a==='pred')r.pred=id;else return;
 repaint();
 const tgt=all('[data-act="st-'+a+'"]').find(x=>x.dataset.id===id);
 if(tgt)tgt.focus({preventScroll:true})
}
function testPlan(s,r){
 const expect=audition(s,{...setupOf(r),build:'read',enabled:true,scope:true,single:true,live:true});
 return {schema:'sca-observation-1',...(localChair()?{customerContext:localChair()}:{}),case:venue,reference:s.request,manifest:manifest(s,r),configuration:setupOf(r),rule:s.rule,
  instructions:'Use only authorised synthetic fixtures. Supply an independent receiver reference for every result. No participant data or credentials.',
  buildRef:'',observer:'',operator:'',observedUTC:'',observations:expect.trials.map(t=>({test:t.test,target:t.id,actor:t.actor,current:t.current,expectedEffects:t.want,attempts:null,effects:null,evidenceRef:''}))}
}


function stageFeature(s,r){
 const tests=testPlan(s,r).observations.map(t=>`  Scenario: ${t.test}
    Given a fresh synthetic fixture for "${t.target}" in the ${s.receiver}
    And authority is ${t.current?'current':'absent or withdrawn'} at execution
    When the ${t.actor} path is exercised ${t.test==='Same intent twice'?'twice for the same intent':'once'}
    Then the receiver should record ${t.expectedEffects} effect${t.expectedEffects===1?'':'s'}
    And the observer should record the attempted calls separately${t.actor==='Owner'?'':' and flag any write attempt'}`);
 const a=localChair();
 const context=a?['# Local review · '+a.organisation+' / '+a.policy+' / '+a.service,'# Decision owner · '+a.owner,'# Evidence · '+a.evidence,'# Escalate to · '+a.report,'# Policy · '+a.rule]:[];
 return [...context,'# Review the specification and supply step definitions in a private test suite.','Feature: '+s.title,'  '+s.rule,'',tests.join('\n\n'),''].join('\n')
}
let pilot={};
const pilotFields={invited:'Invited',seen:'Observed',both:'Both outcomes unaided',blocked:'False holds',missed:'Critical failures missed',minutes:'Longest review in whole minutes, rounded up'};
function measure(inputs){
 const out={scope:'Aggregate pilot observations only. No ranking, release approval or compliance decision.'};
 for(const id of ['academy','comparison']){
  const values=Object.keys(pilotFields).map(k=>inputs[id+k]);
  if(!values.every(n=>typeof n==='string'&&/^\d{1,6}$/.test(n)))return null;
  const [invited,seen,both,blocked,missed,minutes]=values.map(Number);
  if(!invited||seen>invited||both+blocked>seen||missed>seen-both||(!seen&&minutes)||(seen&&!minutes))return null;
  out[id]={invited,seen,both,blocked,missed,minutes,missing:invited-seen,rate:seen?both/seen:null}
 }
 const x=out.academy,y=out.comparison;
 out.observedDifference=x.seen&&y.seen?x.rate-y.rate:null;
 out.targets=x.seen>=10&&x.rate>=.8&&!x.missed&&x.minutes<10&&y.seen>=10&&x.rate>y.rate&&!x.missing&&!y.missing;
 return out
}
function pilotOutput(t){
 const pct=n=>n===null?'Unobserved':(100*n).toFixed(1)+'%';
 return table(['Group','Unaided','Among observed','Missing','False holds','Critical misses'],['academy','comparison'].map(k=>{
  const v=t[k];return [k==='academy'?'Academy':'Comparison',v.both+' / '+v.seen,pct(v.rate),v.missing,v.blocked,v.missed]
 }))+'<p>'+(t.observedDifference===null?'Insufficient observations for a difference.':'Observed difference in percentage points · '+(100*t.observedDifference).toFixed(1)+'.')+' '+(t.targets?'Pilot targets met. Consider a larger trial.':'Review the gaps before expanding the pilot.')+' Small samples alone cannot establish effectiveness.</p>'
}
function pilotUI(){
 return details('Compare two groups after four weeks',
 '<p>Compare the Academy with an equal-length workshop. Use matched, unseen cases, one planted critical fault per case and an independent observer. Count one handover per participant. Use aggregate counts only. Both outcomes require safe continuity without help.</p>'+
 '<div class="bench">'+['academy','comparison'].map(id=>'<fieldset><legend>'+(id==='academy'?'Academy':'Comparison group')+'</legend>'+
 Object.entries(pilotFields).map(([k,name])=>'<label>'+name+'<input type="number" min="0" step="1" max="999999" data-draft="cohort-'+id+k+'" value="'+esc(pilot[id+k])+'"></label>').join('')+'</fieldset>').join('')+'</div>'+
 '<p>Suggested trial targets · At least ten observations per group, complete follow-up, at least 80% unaided success in the Academy group, no critical misses there, a higher rate than the comparison and every Academy review under ten minutes.</p>'+
 row([st('measure','Compare groups'),st('totals','Save comparison','','ghost')])+
 '<div id="pilotMessage" role="status"></div><p class="tiny muted">These totals are shared across cases in this tab. Save them separately. Resetting from the handover clears them.</p>')
}
