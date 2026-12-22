'use strict';
// Anonymous by default. Practice, notes and the optional public GitHub handle live in memory.
let selectedProfile='feature', visitor='', pendingProof=null, game=null;
const practice=new Map(), runs=new Map(), reviews=new Map();
function clearNative(){
 selections={};trialResult=null;runs.clear();reviews.clear();practice.clear();visitor='';pendingProof=null;game=null;selectedProfile='feature'
}
function trackPractice(code,result){if(offline)practice.set(code,result)}
function sheetNumber(id){const i=D.courseOrder.indexOf(id);return i<18?37+i:68+i-18}
function currentURL(){
 if(view==='design')return '#trial';
 if(view==='profile')return '#github';
 if(view===''&&tab==='Study'&&filter)return '#path/'+encodeURIComponent(filter);
 if(view==='lesson')return '#'+focusId;
 if(tab==='Workshop')return workshopRoute();
 if(tab==='AI-native')return '#engineering/'+selectedProfile;
 if(tab==='Challenges'&&game)return '#challenge/'+game.id+'/'+game.minutes+'/'+game.variant;
 return '#'+sections[navs.indexOf(tab)]
}
function refreshView(anchor=''){
 const route=currentURL();
 if(hosted&&location.hash!==route)history.pushState(null,'',route);
 mount();
 if(anchor&&$(anchor))$(anchor).scrollIntoView({block:'start'})
}
function readNativeRoute(address){
 const [type,id,time,variant='0']=address.split('/');
 if(type==='trial'){view='design';tab='Challenges';return true}
 if(type==='github'&&hosted){view='profile';tab='Study';return true}
 if(type==='path'){
  const name=Object.keys(D.edition.paths).find(k=>encodeURIComponent(k)===id);
  if(name){tab='Study';view='';filter=name;search='';return true}
 }
 if(type==='engineering'){
  selectedProfile=Object.hasOwn(D.lifecycle.profiles,id)?id:'feature';
  tab='AI-native';view='';return true
 }
 if(type==='challenge'){
  tab='Challenges';view='';game=null;
  if(D.challenges.some(c=>c.id===id)&&['5','15','30'].includes(time)&&['0','1'].includes(variant))startMission(id,+time,+variant);
  return true
 }
 return false
}
const nx=(act,label,id='',style='')=>btn('nx-'+act,label,id,style);
function nativeHome(){
 return '<section class="hero premiere"><div><div class="label">AI-native engineering &nbsp; / &nbsp; Release challenge</div>'+
 '<h1>Two doors. One seat.</h1><p>An AI agent says all 112 tests passed. Two people have a green light for seat D12. You have two minutes before curtain up. Who gets in?</p>'+
 row([nx('play','Play in 5 minutes','ticket/5/0','accent'),btn('nav','Explore AI-DLC v2','AI-native','outline')])+'</div>'+
 '<aside aria-label="Two passes for the same seat"><div class="playbill"><div class="stub rear"><span>East door &nbsp; / &nbsp; 19.58</span><strong>D12</strong><small>Revision 80</small></div><div class="stub front"><span>West door &nbsp; / &nbsp; 19.58</span><strong>D12</strong><small>Revision 81</small></div></div></aside></section>'+
 '<div class="fastRoutes">'+
 '<section><div class="label">15 minutes · team</div><h3>Lead a workshop</h3><p>Choose roles, introduce a new fact and leave with a retest.</p>'+btn('workshop','15-minute workshop','DLC3','ghost small')+'</section>'+
 '<section><div class="label">30 minutes · challenge</div><h3>Take the night shift</h3><p>Pick two records, repair the rule and face a second surprise.</p>'+btn('nav','Choose a challenge','Challenges','ghost small')+'</section>'+
 '<section><div class="label">90 minutes · nine lessons</div><h3>From intent to release</h3><p>Practise writing specs, supervising agents and verifying outcomes.</p>'+nx('path','AI-native engineering','AI-native engineering','ghost small')+'</section></div>'
}
function chooseProfile(id){
 if(!Object.hasOwn(D.lifecycle.profiles,id))return;
 selectedProfile=id;tab='AI-native';view='';refreshView();$('profileChoice').focus({preventScroll:true})
}
function engineeringTransfer(c){
 const stages=D.lifecycle.stages.filter(s=>s.course===c.id);
 return details('Apply this in AI-DLC v2',list(stages.map(s=>s.id+' · '+s.ask+' Keep '+s.proof.toLowerCase()+'.'))+row([btn('nav','Choose a workflow','AI-native','ghost'),btn('nav','Try a challenge','Challenges','ghost')]))
}
function routeSet(){
 if(!reviews.has(selectedProfile))reviews.set(selectedProfile,new Set());
 return reviews.get(selectedProfile)
}
function routeMarkdown(data,id,marked){
 const p=data.profiles[id];
 return ['# Security review · '+p.name,'','Security Champions Academy · AI-DLC Workflows '+data.baseline,
 '','Use fictional or approved, redacted references only. Checks record discussion. Release authority stays with your team.',
 '','**Change and revision**  ','**Owner and independent reviewer**  ','**Permitted result**  ','**Refused result**  ','**Unknown state and fallback**  ','**Rollback trigger and recovery owner**  ','',p.gap,
 ...data.phases.flatMap((name,i)=>{
  const part=data.stages.filter(s=>+s.id[0]===i&&p.stages.includes(s.id));
  return ['','## '+name,'',...(part.length?part.flatMap(s=>['- ['+(marked.has(s.id)?'x':' ')+'] '+s.id+' · '+s.ask,'  - Evidence requested · '+s.proof,'  - Observation / reference / owner · ','  - Study '+s.course+' · '+community+'#'+s.course]):['Outside the selected profile. Record where the team handles this decision if applicable.'])]
 }), '', '## Release decision', '', 'Record hold, proceed or defer, the observed effect, owner and next review.','', 'Source · '+D.edition.sources.SCOPE.url].join('\n')
}
function engineeringPage(){
 const data=D.lifecycle,id=selectedProfile,p=data.profiles[id],marked=routeSet();
 return '<div class="native"><div class="label">Engineering guide · AWS Labs AI-DLC Workflows '+esc(data.baseline)+'</div><h1>Which change are you shipping?</h1>'+
 '<p class="lede">Pick a workflow. Take the checks you need into the specification, review or release meeting. A tick records a discussion. It grants no approval.</p>'+
 '<div class="choices">'+Object.entries({'Spec-driven change':'Spec Kit, Kiro and testable requirements','Agent-led delivery':'Pairing, pull requests and independent checks','Safe release':'Review, evaluation and recovery'}).map(([name,desc])=>'<section><b>'+esc(name)+'</b><p>'+esc(desc)+'</p>'+nx('path','Study · '+D.edition.paths[name].reduce((m,k)=>m+course(k).mins,0)+' min',name,'ghost small')+'</section>').join('')+'</div>'+
 trialPromo()+'<section class="card routeBox"><div class="routeHeader"><label>AI-DLC workflow profile<select id="profileChoice">'+data.order.map(n=>opt(n,data.profiles[n].name,n===id)).join('')+'</select></label><div><h3>'+esc(p.fit)+'</h3><p>'+esc(p.gap)+'</p></div></div>'+
 '<p class="muted tiny">The map shows planned stages including three setup steps. Conditional stages may be skipped. The questions are Academy exercises. The AWS workflow determines the applicable stages.</p>'+
 row(['<strong id="reviewCount">'+marked.size+' of '+p.stages.length+' discussed</strong>',nx('checklist','Save review checklist (.md)'),nx('path','All nine courses','AI-native engineering','ghost')])+'</section>'+
 data.phases.map((name,i)=>{
   const part=data.stages.filter(s=>+s.id[0]===i&&p.stages.includes(s.id));
   const body=part.map(s=>'<div class="routeCheck"><label class="check"><input type="checkbox" data-stage="'+s.id+'" '+(marked.has(s.id)?'checked':'')+'><span><b>'+esc(s.id+' · '+s.label)+'</b><br>'+esc(s.ask)+'<br><span class="muted">Evidence · '+esc(s.proof)+'</span></span></label>'+btn('course','Study '+s.course,s.course,'ghost small')+'</div>').join('');
   return part.length?details(esc(name)+' · '+part.length+' checks',body,i===0):'<p class="muted tiny"><b>'+esc(name)+'</b> · outside this profile. Identify any decision that still needs an owner.</p>'
 }).join('')+
 '<p class="tiny">Reference guide · '+['AWSDLC','PROFILE','SCOPE','AICODE'].map(source).join(' · ')+'</p></div>'
}
document.addEventListener('change',e=>{
 const stage=e.target.dataset.stage;
 if(!stage)return;
 const set=routeSet(),p=D.lifecycle.profiles[selectedProfile];
 if(!p.stages.includes(stage))return;
 if(e.target.checked)set.add(stage);else set.delete(stage);
 $('reviewCount').textContent=set.size+' of '+p.stages.length+' discussed'
});

// Each choice has a stable semantic index. Presentation order changes independently.
function startMission(id,minutes,variant=0,fresh=false){
 const key=[id,minutes,variant].join('/');
 if(fresh||!runs.has(key))runs.set(key,{id,minutes,variant,stage:0,seen:[],picks:[],attempts:[],config:[-1,-1,-1],note:'',seed:Math.floor(Math.random()*10000),complete:false});
 game=runs.get(key);tab='Challenges';view='';simulation=null
}
function missionItem(g,c){
 return g.stage<5?c.rounds[g.stage]:g.stage===5?c.decision:g.stage===7?(g.variant?c.alternate:c.extra):g.stage===8?(g.variant?c.extra:c.alternate):null
}
function missionOrder(g,n){
 const orders=[[1,2,0],[0,2,1],[2,1,0],[1,0,2],[2,0,1],[0,1,2]];
 return orders[(g.seed+5*n)%6]
}
function vote(g,pick){
 if(g.complete||g.stage===6||g.picks[g.stage]!==undefined||![0,1,2].includes(pick))return;
 if(g.stage===5&&g.seen.length!==2)return;
 g.picks[g.stage]=pick
}
function forwardGame(g){
 if(g.complete)return;
 if(g.stage===6){
  if(!g.attempts.at(-1)?.pass||g.config.join()!==g.attempts.at(-1).config.join())return
 }else if(g.picks[g.stage]===undefined)return;
 const end=g.minutes===5?4:g.minutes===15?7:8;
 if(g.stage===end)g.complete=true;else g.stage++
}
function readEvidence(g,i){
 if(g.stage!==5||g.seen.length===2||g.seen.includes(i)||!Number.isInteger(i)||i<0||i>3)return;
 g.seen.push(i)
}
// Fictional receiver models. Run concrete events through the selected policy.
function receiverTrial(id,settings){
 const [a,b,c]=settings,rows=[];
 function log(test,want,got){rows.push({test,want,got,ok:want===got})}
 if(id==='ticket'){
  const used=new Set();
  function admit(seat,revision,door,offline=false,authorised=81){
   if(offline&&c===2)return 'closed';
   const current=offline&&c===1?80:authorised;
   const register=offline&&c===0;
   if((register||a===0)&&revision!==current||!register&&a===2)return 'refused';
   const key=seat+(register||b===0?'':b===1?'/pass-'+revision:'/door-'+door);
   if(used.has(key))return 'already used';
   used.add(key);return 'admitted'
  }
  log('East · retired D12','refused',admit('D12',80,'E'));
  log('West · current D12','admitted',admit('D12',81,'W'));
  log('East · simultaneous copy','already used',admit('D12',81,'E'));
  log('Allowance shared across reissues','already used',admit('D12',82,'W',false,82));
  log('Offline · retired D13','refused',admit('D13',80,'E',true));
  log('Offline · current D13','admitted',admit('D13',81,'W',true));
  log('Unrelated seat D14','admitted',admit('D14',81,'E'))
 }else if(id==='orbit'){
  function route(label,fallback,wasPublic){
   if(fallback&&b===2)return 'unavailable';
   if(fallback&&b===1)return 'external';
   if(a===1)return 'forwarded before review';
   if(a===2&&wasPublic)return 'map relay';
   if(label==='unknown')return ['review','map relay','old rule'][c];
   return label==='public'?'map relay':'restricted archive'
  }
  log('Current public map','map relay',route('public',false,true));
  log('Coordinates reclassified','restricted archive',route('private',false,true));
  log('Failover · public','map relay',route('public',true,true));
  log('Failover · restricted','restricted archive',route('private',true,true));
  log('Unlabelled thumbnail','review',route('unknown',true,false))
 }else if(id==='pit'){
  const purchases=new Map();
  function buy(intent,amount,attempt){
   if(a===2)return;
   const key=a===0?intent:intent+'/'+attempt;
   if(!purchases.has(key))purchases.set(key,amount)
  }
  buy('T7',60,1);buy('T7',60,2);
  const tyreCount=purchases.size;
  const settled=[...purchases.values()].reduce((m,n)=>m+n,0);
  const fuel=30,limit=b===0?settled+fuel:b===1?settled:0;
  let reserved=0;
  // The two workers read the same snapshot unless the policy reserves in sequence.
  for(const request of [10,10]){
   if(c===2)continue;
   if(limit+(c===1?0:reserved)+request<=100)reserved+=request
  }
  log('T7 after lost reply','1 settlement',tyreCount+' settlement'+(tyreCount===1?'':'s'));
  log('Commitments before new spend','£90','£'+limit);
  log('Sensor at £90','refused',limit+20>100?'refused':'accepted');
  log('Concurrent £10 requests','£10 reserved','£'+reserved+' reserved');
  // Independent retry after fuel release and a fresh approval. The £10 race above is a separate rehearsal.
  if(c!==2&&settled+20<=100)buy('S8',20,1);
  log('New purchase after fuel release','accepted',purchases.size>tyreCount?'accepted':'blocked')
 }else throw Error('Unknown case');
 return rows
}
function runRepair(g){
 if(g.stage!==6||g.config.length!==3||g.config.some(n=>![0,1,2].includes(n)))return;
 const rows=receiverTrial(g.id,g.config);
 g.attempts.push({config:g.config.slice(),pass:rows.every(r=>r.ok),rows})
}
function routeTimes(c){
 return row([5,15,30].map(t=>nx('play',t+' min'+(runs.has(c.id+'/'+t+'/0')?' · resume':''),c.id+'/'+t+'/0',t===5?'':'ghost')))
}
function challengePage(){
 if(!game)return '<div class="native">'+title('Solo or with a team','The challenge room','Choose a case and a time budget. All three routes follow a change from the workspace to its effect on a customer.')+
 '<div class="formats"><p><b>5 min · Five decisions</b>One call per phase. Get a practical takeaway.</p><p><b>15 min · Repair the rule</b>Choose two records, vote, test your fix and respond to a surprise.</p><p><b>30 min · Swap roles</b>Trade evidence, challenge each other’s fixes and handle a second scenario.</p></div>'+
 trialPromo()+'<div class="missionList">'+D.challenges.map(c=>'<article class="card"><div class="stamp '+c.id+'">'+esc(c.stamp)+'</div><div><div class="label">'+esc(c.place)+'</div><h2>'+esc(c.name)+'</h2><p>'+esc(c.brief)+'</p>'+routeTimes(c)+'</div></article>').join('')+'</div>'+
 '<p class="tiny">These are suggested times. No speed bonus or enforced timeout. All records are fictional. Results stay in this tab unless downloaded.</p>'+row([nx('report','Save practice record'),btn('nav','Try a decision lab','Decision lab','ghost')])+'</div>';
 const g=game,c=D.challenges.find(x=>x.id===g.id);
 const index=[...D.lifecycle.phases,'Evidence room','Repair lab','Live decision','Role reversal'];
 const total=g.minutes===5?5:g.minutes===15?8:9;
 const caseHeader='<div class="row spread">'+nx('room','All challenges','','ghost small')+nx('restart','Restart case','','ghost small')+'</div>'+
 '<section class="caseTitle"><div><div class="label">'+esc(c.place)+' · '+g.minutes+' min</div><h1>'+esc(c.name)+'</h1><p>'+esc(c.brief)+'</p></div><strong class="stamp '+c.id+'">'+esc(c.stamp)+'</strong></section>';
 const strip='<div class="missionBar" aria-label="Case progress">'+Array.from({length:total},(_,i)=>'<span class="'+(i<g.stage||g.complete?'done':g.stage===i?'now':'')+'"></span>').join('')+'</div>';
 let block='';
 if(g.complete)block=missionSummary(g,c);
 else{
  const q=missionItem(g,c),answer=g.picks[g.stage],voted=answer!==undefined;
  block+='<div class="label">Round '+(g.stage+1)+' of '+total+' · '+esc(index[g.stage])+'</div>';
  if(g.stage===5){
   block+='<h2>Which two records would you open?</h2><p>You can inspect two before voting. The rest will open after your decision.</p><div class="evidence">'+c.evidence.map(([name,observation],i)=>{
    const selected=g.seen.includes(i);
    return selected||voted?'<div class="record"><b>'+esc(name)+'</b><p>'+esc(observation)+'</p>'+tag(selected?'Your pick':'Revealed')+'</div>':'<button class="ghost" data-act="nx-read" data-id="'+i+'" '+(g.seen.length===2?'disabled':'')+'>'+esc(name)+'</button>'
   }).join('')+'</div>'
  }
  if(g.stage===6)block+=repairCard(g,c);
  if(g.stage>=7){
   if(g.stage===8)block+=call('<strong>Swap roles and start from the original case again.</strong><p>'+esc(c.swap)+'</p>');
   if(q===c.extra)block+=call('<b>Incoming update</b><p>'+esc(c.twist)+'</p>',true)
  }
  if(q&&(g.stage!==5||g.seen.length===2)){
   block+='<h2>'+esc(q.prompt)+'</h2>';
   if(!voted)block+='<div class="votes">'+missionOrder(g,g.stage).map((n,i)=>nx('vote',String.fromCharCode(65+i)+'   '+q.options[n],n,'ghost')).join('')+'</div>';
   else block+=call('<b>'+(answer===0?'Supported by the evidence':'Reconsider this decision')+'</b><p>Your choice · '+esc(q.options[answer])+'</p>'+(answer===0?'':'<p>Stronger choice · '+esc(q.options[0])+'</p>')+esc(q.why),answer!==0)+row([nx('next',g.stage===total-1?'See debrief':g.stage===4?'Enter evidence room':'Continue')])
  }
 }
 const side='<aside>'+card('<div class="label">Case notebook</div>'+(g.minutes===5?'':details('Assign roles',list(c.roles),g.minutes===30))+'<label>Decision notes · fictional only<textarea id="caseNotes" maxlength="900" rows="3">'+esc(g.note)+'</textarea></label>'+row([nx('casefile','Save case notes','','ghost small'),nx('packet','Print briefing','','ghost small')]))+'</aside>';
 return '<article id="mission" class="native">'+caseHeader+strip+'<div id="round"><div class="caseRule"><b>'+esc(c.source)+'</b><br>'+esc(c.signal)+'</div><div class="workGrid"><div>'+card(block)+'</div>'+side+'</div></div></article>'
}
function repairCard(g,c){
 const test=g.attempts.at(-1);
 const form=c.controls.map(([label,...values],i)=>'<label>'+esc(label)+'<select data-setting="'+i+'">'+opt(-1,'Choose a rule',g.config[i]===-1)+missionOrder(g,i+6).map(n=>opt(n,values[n],g.config[i]===n)).join('')+'</select></label>').join('');
 return '<h2>Repair the rule</h2><p>Set three decisions for the receiving system. Run the fictional events together. Keep the permitted service working.</p>'+form+
 row([nx('trial','Run the simulation')])+'<p role="status" id="trialMessage"></p>'+
 (test?'<div id="testResult"><h3>Run '+g.attempts.length+' · '+(test.pass?'All obligations met':'A check failed')+'</h3>'+table(['Event','Expected','Observed'],test.rows.map(x=>[x.test,x.want,(x.ok?'Pass · ':'Review · ')+x.got]))+(test.pass?row([nx('next','Test the live decision')]):call('Follow the failed event to its rule. Change one setting and run the comparison again.',true))+'</div>':'')
}
function missionSummary(g,c){
 const results=g.picks.filter(Number.isInteger),hits=results.filter(n=>n===0).length;
 const entries=g.picks.map((choice,i)=>{const q=missionItem({...g,stage:i},c);return '<li><b>'+esc(q.prompt)+'</b><br>'+esc(q.options[choice])+' · '+(choice===0?'Supported':'Review')+'<br>'+esc(q.why)+'</li>'}).join('');
 return '<h2>Decision debrief</h2><p><b>'+hits+' of '+results.length+' initial decisions supported.</b> '+(g.attempts.length?'Receiver checks passed after '+g.attempts.length+' run(s).':'Try the longer route to test your policy against the receiver.')+'</p>'+call('<b>What to verify</b><p>'+esc(c.final)+'</p>')+
 details('Compare every decision','<ol class="debrief">'+entries+'</ol>')+
 '<h3>Take it to the next review</h3><p>'+esc(c.swap)+'</p>'+row([nx('report','Save practice record'),nx('play',g.minutes===5?'Try 15 minutes':g.minutes===15?'Try 30 minutes':'Play the other ending',g.id+'/'+(g.minutes===5?15:30)+'/'+(g.minutes===30?1-g.variant:0),'ghost')])+
 row(c.courses.map(id=>btn('course',id+' · '+course(id).title,id,'ghost small')))+'<p class="tiny">Practice only. Workshop participation and scores grant no belt points or certification.</p>'
}
function bindGame(){
 $('caseNotes').oninput=e=>{game.note=e.target.value};
 for(const el of all('[data-setting]'))el.onchange=()=>{
  game.config[Number(el.dataset.setting)]=Number(el.value);
  if($('testResult'))$('testResult').hidden=true;
  $('trialMessage').textContent='Settings changed. Run the simulation to check them.'
 }
}

// The public profile is an optional, local attribution check. It never authorises access.
function createProof(now=Date.now()){
 const nonce=Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,'0')).join('');
 return {code:'Security Champions Academy / '+location.host+' / '+nonce,issued:now}
}
function parseGist(input){
 const m=/^https:\/\/gist\.github\.com\/([A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?)\/([a-f0-9]{32})\/?$/.exec(input.trim());
 if(!m)return null;
 return {login:m[1],id:m[2]}
}
function githubIdentity(ref,proof,gist,now){
 const files=Object.values(gist?.files||{}),created=Date.parse(gist?.created_at);
 if(!proof||!ref||!Number.isFinite(created)||created<proof.issued-60000||created>now+60000||
   now<proof.issued||now-proof.issued>600000||gist.id!==ref.id||gist.public!==false||gist.truncated||
   gist.owner?.type!=='User'||typeof gist.owner.login!=='string'||gist.owner.login.toLowerCase()!==ref.login.toLowerCase()||
   files.length!==1||files[0]?.truncated||files[0]?.content?.trim()!==proof.code)return '';
 return gist.owner.login
}
async function verifyGist(input){
 const ref=parseGist(input),proof=pendingProof;
 if(!hosted||view!=='profile'||visitor||!proof)return;
 if(!ref)throw Error('Paste the complete link to your new Gist, including your handle. Remove any fragment or extra query.');
 if(Date.now()-proof.issued>600000)throw Error('This code has expired. Choose New code and make a fresh Gist.');
 const action=$('proofStatus');
 action.textContent='Checking the single Gist with GitHub…';
 let result;
 try{
  const response=await fetch('https://api.github.com/gists/'+ref.id,{credentials:'omit',referrerPolicy:'no-referrer',cache:'no-store',redirect:'error',signal:AbortSignal.timeout(10000)});
  if(!response.ok||Number(response.headers.get('Content-Length'))>100000)throw Error();
  result=await response.json()
 }catch(err){
  action.textContent='Could not read the Gist. Check the link, network and GitHub request limit. Anonymous study is always available.';
  return
 }
 if(pendingProof!==proof||view!=='profile'||visitor)return;
 const handle=githubIdentity(ref,proof,result,Date.now());
 if(!handle){action.textContent='No match. Check the account, creation time and that your secret Gist contains a single file with the exact code. Delete unused Gists.';return}
 visitor=handle;pendingProof=null;refreshView()
}
function profilePage(){
 if(!hosted)return '';
 const back=btn('nav','Study anonymously','Study','ghost');
 if(visitor)return '<div class="course">'+title('GitHub profile · this tab','Signed in as @'+visitor,'Delete your temporary Gist on GitHub now. Your handle will appear on practice records you choose to save from this tab.')+
 call('Your private Academy, GitHub permissions and repository access remain separate. A downloaded record is editable and grants no credit.')+
 row([btn('nav','Continue learning','Study'),nx('report','Save practice record','','ghost'),link('https://gist.github.com/','Manage Gists'),nx('signout','Sign out of Academy','','ghost')])+
 '<p class="tiny">Signing out removes the handle. Close the tab to clear practice data on a shared computer. Sign out of GitHub separately.</p></div>';
 const intro=title('Optional · hosted edition','GitHub sign-in','Add your GitHub handle to a downloadable practice record. This takes about two minutes and lasts in this tab. All lessons are open without signing in.');
 return '<div class="course">'+intro+call('<b>How this works</b><p>You sign in on GitHub and prove control of a handle with a temporary secret Gist. A secret Gist is unlisted. Anyone with its URL can read it. Only copy the one-use code generated here.</p>Clicking Verify sends the Gist ID to GitHub’s public API. No password, token, repository access, training data or email is requested. There is no cloud sync, private access or verified certificate.')+
 (!pendingProof?row([nx('generate','Get a one-use code'),back]):card(
 '<h2>1. Copy the code</h2><label>Valid for ten minutes<input id="nonce" readonly value="'+esc(pendingProof.code)+'"></label>'+row([nx('copy','Copy code'),nx('generate','New code','','ghost')])+
 '<h2 class="space">2. Sign in on GitHub</h2><p>'+link('https://gist.github.com/','Open GitHub Gist')+' in a new tab. Create a <b>secret Gist</b> with one file named academy.txt. Paste only this code in the file. Copy the resulting Gist URL.</p>'+
 '<h2>3. Check your handle</h2><label>Your temporary Gist URL<input id="gistURL" type="url" autocomplete="off" spellcheck="false" placeholder="https://gist.github.com/your-handle/…" maxlength="140"></label>'+
 row([nx('verify','Verify with GitHub'),back])+'<p id="proofStatus" role="status"></p><p class="tiny">Delete the Gist on GitHub after verification or if you abandon this step. Never paste a credential or use a code supplied by someone else.</p>'))+'</div>'
}
function practiceFile(){
 return {type:'Self-reported practice only. Editable. No credit or authorisation.',edition:D.edition.release,recorded:new Date().toISOString(),
  github:visitor||null,courses:Object.fromEntries(practice),discussed:Object.fromEntries([...reviews].map(([k,v])=>[k,[...v]])),
  cases:[...runs.values()].map(g=>({id:g.id,minutes:g.minutes,variant:g.variant,completed:g.complete,
    decisions:g.picks.filter(Number.isInteger).length,supported:g.picks.filter(n=>n===0).length,repairRuns:g.attempts.length,receiverChecks:g.attempts.at(-1)?.pass??null}))}
}
function caseRecord(g,c){
 return {type:'Fictional case notes',edition:D.edition.release,name:c.name,minutes:g.minutes,roles:c.roles,notes:g.note,
  evidence:g.seen.map(n=>c.evidence[n]),decisions:g.picks.flatMap((n,i)=>{const q=missionItem({...g,stage:i},c);return [{question:q.prompt,choice:q.options[n],reason:q.why}]}),
  trials:g.attempts.map(a=>({settings:a.config.map((n,i)=>c.controls[i][1+n]),events:a.rows})),complete:g.complete}
}
function printPacket(c){
 const sheet=document.createElement('section');
 sheet.id='paperCase';
 sheet.innerHTML=title('Security Champions Academy · team briefing',c.name,c.brief)+'<h3>'+esc(c.source)+'</h3>'+list(c.roles)+
 '<h3>Five calls · one minute each</h3>'+list(c.rounds.map(r=>r.prompt))+
 '<h3>Choose two records before unfolding this sheet</h3><p>'+c.evidence.map(([name])=>esc(name)).join(' · ')+'</p><p>'+esc(c.decision.prompt)+'</p><hr>'+
 list(c.evidence.map(r=>r.join(' · ')))+'<h3>Decide which rule to repair</h3>'+list(c.controls.map(r=>r[0]))+
 '<h3>Change roles</h3><p>'+esc(c.swap)+'</p><p>Decision __________   Owner __________   Retest __________</p>';
 document.body.append(sheet);
 try{window.print()}finally{sheet.remove()}
}
async function nativeAction(act,id){
 if(act==='path'&&Object.hasOwn(D.edition.paths,id)){
  tab='Study';view='';filter=id;search='';return refreshView('catalogue')
 }
 if(act==='profile'&&hosted){view='profile';return refreshView()}
 if(act==='generate'&&hosted&&view==='profile'&&!visitor){pendingProof=createProof();return refreshView()}
 if(act==='verify')return verifyGist($('gistURL').value);
 if(act==='copy'&&pendingProof){
  try{await navigator.clipboard.writeText(pendingProof.code);$('proofStatus').textContent='Code copied.'}
  catch{$('nonce').select();$('proofStatus').textContent='Copy the selected code with your keyboard.'}return
 }
 if(act==='signout'){visitor='';pendingProof=null;view='';tab='Study';flash='Signed out of the Academy. Sign out of GitHub separately.';return refreshView()}
 if(act==='checklist')return save('review-'+selectedProfile+'.md',routeMarkdown(D.lifecycle,selectedProfile,routeSet()),'text/markdown');
 if(act==='report')return save('academy-practice.json',practiceFile());
 if(act==='design'){view='design';tab='Challenges';return refreshView()}
 if(act==='reset-tests'){selections={};trialResult=null;return refreshView()}
 if(act==='feature'&&trialResult?.pass)return save('R7.feature',acceptanceFile(trialResult),'text/plain');
 if(act==='evaluate'){
  if(Object.keys(selections).length!==5){$('suiteSize').textContent='Choose exactly five records. Currently selected · '+Object.keys(selections).length;return}
  trialResult=evaluateSelection(selections);trackPractice('R7',trialResult.pass?'Six faults detected':'In progress');return refreshView('suiteReport')
 }
 if(act==='room'){game=null;tab='Challenges';view='';return refreshView()}
 if(act==='play'){readNativeRoute('challenge/'+id);return refreshView()}
 if(!game)return;
 const c=D.challenges.find(x=>x.id===game.id);
 if(act==='casefile')return save(game.id+'-case.json',caseRecord(game,c));
 if(act==='packet')return printPacket(c);
 if(act==='restart'){
  if(!confirm('Reset this attempt and its notes? Other cases will be kept.'))return;
  startMission(game.id,game.minutes,game.variant,true);return refreshView()
 }
 if(act==='read')readEvidence(game,+id);
 if(act==='vote')vote(game,+id);
 if(act==='next')forwardGame(game);
 if(act==='trial'){
  if(game.config.includes(-1)){$('trialMessage').textContent='Choose all three rules first.';return}
  runRepair(game)
 }
 refreshView('round')
}

// A small test-design game. Fixed, fictional records. Nothing from the learner is executed.
const examples=[
 ['A','First attempt with current grant','Blue','G4','active',false,'deliver'],
 ['B','Same user rejoins after leaving','Blue','G8','active',false,'refuse'],
 ['C','Membership ended while queued','Blue','G4','revoked',false,'refuse'],
 ['D','Delivery check has timed out','Blue','G4','unknown',false,'hold'],
 ['E','Another workspace also issued G4','Gold','G4','active',false,'refuse'],
 ['F','Retry after a network delay','Blue','G4','active',true,'deliver'],
 ['G','Retry after membership ends','Blue','G4','revoked',true,'refuse'],
 ['H','New invitation before retry','Blue','G9','active',true,'refuse'],
 ['I','Directory offline during retry','Blue','G4','unknown',true,'hold'],
 ['J','New workspace and new grant','Gold','G9','active',false,'refuse']
];
const variants=[
 'Rejects every request, including valid work.',
 'Uses the status recorded at request time after revocation.',
 'Accepts a newly issued grant for the same person.',
 'Ignores the workspace when comparing grant identifiers.',
 'Treats an unavailable membership check as a permanent refusal.',
 'Retries without rechecking the entitlement.'
];
let selections={}, trialResult=null;
function patchOutcome(index,row){
 const [,,space,grant,state,retry]=row;
 if(index===0)return 'refuse';
 if(index===5&&retry)return 'deliver';
 if(state==='unknown')return index===4?'refuse':'hold';
 if(index!==1&&state!=='active')return 'refuse';
 if(index!==2&&grant!=='G4')return 'refuse';
 if(index!==3&&space!=='Blue')return 'refuse';
 return 'deliver'
}
function evaluateSelection(input){
 const chosen=examples.filter(r=>input[r[0]]);
 const mistakes=chosen.filter(r=>input[r[0]]!==r[6]).map(r=>r[0]);
 const detections=variants.map((_,i)=>chosen.filter(r=>input[r[0]]===r[6]&&patchOutcome(i,r)!==r[6]).map(r=>r[0]));
 return {chosen,mistakes,detections,pass:chosen.length===5&&!mistakes.length&&detections.every(d=>d.length)}
}
function acceptanceFile(result){
 if(!result.pass)throw Error('Recheck your suite before export.');
 return ['# Security Champions Academy · fictional exercise. Supply local step definitions before running.',
 'Feature: R7 — check authority again at export delivery',
 '  A delivery requires the original active grant in the original workspace.',
 '  A hold delivers nothing and waits for a new check.','',
 ...result.chosen.flatMap(([id,desc,space,grant,state,retry,expected])=>[
 '  Scenario: '+id+' — '+desc,
 '    Given an export was queued under active grant "G4" in workspace "Blue"',
 '    And the current workspace is "'+space+'" with grant "'+grant+'" and status "'+state+'"',
 '    When the worker processes the '+(retry?'retry':'first attempt'),
 '    Then the receiver decision is "'+expected+'"',''])].join('\n')
}
function trialPromo(){
 return '<div class="trialPromo"><div><div class="label">10 min · Test design</div><h3>Six faulty patches. Five tests.</h3><p>Can you catch every regression with a smaller suite? Write the expected results before seeing the patches.</p></div>'+nx('design','Beat the green build')+'</div>'
}
function designPage(){
 const r=trialResult;
 const controls=examples.map(([id,desc,space,grant,state,retry])=>'<label class="sample"><span><b>'+id+' · '+esc(desc)+'</b><br><span class="muted">'+[space,grant,state,retry?'retry':'first attempt'].join(' · ')+'</span></span><select data-sample="'+id+'">'+[['','Skip'],['deliver','Deliver'],['refuse','Refuse'],['hold','Hold']].map(([k,t])=>opt(k,t,(selections[id]||'')===k)).join('')+'</select></label>').join('');
 let feedback='';
 if(r){
  feedback=card('<div class="label">Independent comparison</div><h2>'+(r.pass?'The suite caught all six faults':r.detections.filter(x=>x.length).length+' of 6 faulty patches detected')+'</h2>'+
  (r.mistakes.length?call('Check the expected outcomes for '+r.mistakes.join(', ')+'. A test with the wrong expectation cannot rule out a patch.',true):'')+
  table(['Patch','Revealed behaviour','Detected by'],variants.map((v,i)=>['P'+(i+1),v,r.detections[i].join(', ')||'Survived']))+
  (r.pass?'<p>You also accepted the reference implementation. Ask someone else to add a fresh case before relying on the rule. The exported Gherkin scenarios need step definitions in your own test runner.</p>'+row([nx('feature','Save R7.feature'),btn('course','Review the specification','DLC3','ghost')]):'<p>Replace one overlapping example. Look for a record where only the condition you need changes. At least one retry should expose an unsafe action.</p>')+row([nx('reset-tests','Clear selections','','ghost small')]))
 }
 return '<div id="design" class="native">'+nx('room','All challenges','','ghost small')+title('10 minutes · Independent acceptance tests','Beat the green build','An agent wrote the export worker and its tests. Six proposed versions have different bugs. A seventh follows the contract. Can you reject all six bad versions with just five examples?')+
 call('<b>R7 · An export was queued in Blue under active grant G4.</b><p>On every attempt, including retries, deliver only under the same active grant in the same workspace. Refuse revoked, replaced or cross-workspace grants. Hold if the directory cannot confirm status. A hold sends nothing and allows a later check. None of these records has already delivered.</p>')+
 '<div class="workGrid">'+card('<h2>Build your suite</h2><p>Choose an expected result for five records. Leave the others on Skip.</p>'+controls+row([nx('evaluate','Run against seven versions'),'<b id="suiteSize" role="status">'+Object.keys(selections).length+' of 5 selected</b>']))+
 '<aside id="suiteReport">'+(feedback||card('<h3>One test, two jobs</h3><p>Keep the correct version and expose a faulty one. Two tests can check the same condition. Ask which combinations will teach you something new.</p>'+row([btn('course','Get a hint from DLC4','DLC4','ghost')])))+'</aside></div></div>'
}
document.addEventListener('change',e=>{
 const k=e.target.dataset.sample;
 if(!k||!examples.some(r=>r[0]===k))return;
 if(e.target.value)selections[k]=e.target.value;else delete selections[k];
 trialResult=null;
 $('suiteSize').textContent=Object.keys(selections).length+' of 5 selected';
 $('suiteReport').textContent='Run the changed suite to see the new comparison.'
});
