'use strict';
// Appearance never holds a name, response, profile or course record.
const palettes={velvet:'Velvet',glacier:'Glacier',violet:'Violet',amber:'Amber',day:'Daylight'};
const lookOptions={
 tone: Object.keys(palettes),
 layout:['cinema','compact','focus'], size:['normal','large','largest'], type:['display','plain'],
 motion:['auto','still'], perspective:['0','1','2','3','4','5','6','7','8'],
 opening:['default','d12','supplier','data','release'], group:['solo','team']
};
const defaultLook=()=>Object.fromEntries(Object.entries(lookOptions).map(([k,values])=>[k,values[0]]));
function checkedLook(input){
 if(!input||typeof input!=='object'||Array.isArray(input)||Object.keys(input).length!==Object.keys(lookOptions).length)return null;
 const out=defaultLook();
 for(const [key,options] of Object.entries(lookOptions)){
  if(!Object.hasOwn(input,key)||!options.includes(input[key]))return null;
  out[key]=input[key];
 }
 return out
}
const device=typeof appearanceStore==='undefined'?null:appearanceStore;
const initialLook=checkedLook(device?.get());
let look=initialLook||defaultLook(), rememberLook=!!initialLook, editor=null;
const quiet=()=>look.motion==='still'||!!window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
function setLighting(){
 const el=document.documentElement;
 for(const k of ['tone','layout','size','type','motion'])el.dataset[k]=look[k];
}
setLighting();
const marks={
 sliders:'<path d="M3 6h4m4 0h10M3 17h10m4 0h4"/><circle cx="9" cy="6" r="2.3"/><circle cx="15" cy="17" r="2.3"/>',
 play:'<path fill="currentColor" stroke="none" d="M5 4.5a1.8 1.8 0 0 1 2.7-1.6L21 10.45a1.8 1.8 0 0 1 0 3.1L7.7 21.1A1.8 1.8 0 0 1 5 19.5Z"/>',
 clock:'<circle cx="12" cy="12" r="9"/><path d="M12 6.8V12l3.8 2.3"/>',
 solo:'<circle cx="12" cy="7" r="3.7"/><path d="M4.8 21v-2A5.3 5.3 0 0 1 10 14h4a5.3 5.3 0 0 1 5.2 5v2"/>',
 team:'<circle cx="9" cy="7" r="3.5"/><path d="M2 20v-1a5 5 0 0 1 5-5h4a5 5 0 0 1 5 5v1M16 4a3.3 3.3 0 0 1 0 6.5M18 14a5 5 0 0 1 4 5v1"/>',
 token:'<ellipse cx="10" cy="6" rx="7.5" ry="3"/><path d="M2.5 6v5c0 1.65 3.4 3 7.5 3m-7.5-3v5c0 1.65 3.4 3 7.5 3m7.5-13v3"/><circle cx="17" cy="16.6" r="5"/>',
 info:'<circle cx="12" cy="12" r="9.4"/><path d="M12 11v5.3m0-9v.1" stroke-width="2.4"/>',
 ticket:'<path d="M2 5h20v4a3 3 0 0 0 0 6v4H2v-4a3 3 0 0 0 0-6ZM15 5v2m0 4v2m0 4v2"/>',
 github:'<path fill="currentColor" stroke="none" d="M12 .85a11.4 11.4 0 0 0-3.6 22.2c.57.1.78-.25.78-.55v-2.13c-3.18.69-3.85-1.35-3.85-1.35-.51-1.32-1.27-1.67-1.27-1.67-1.04-.72.08-.7.08-.7 1.14.08 1.74 1.18 1.74 1.18 1.03 1.75 2.68 1.25 3.33.95.1-.74.4-1.24.73-1.53-2.53-.29-5.2-1.27-5.2-5.65 0-1.25.45-2.28 1.18-3.07-.12-.3-.5-1.46.12-3.03 0 0 .96-.31 3.14 1.17a10.8 10.8 0 0 1 5.72 0c2.18-1.48 3.14-1.17 3.14-1.17.62 1.57.23 2.73.12 3.03.73.8 1.18 1.82 1.18 3.07 0 4.39-2.67 5.35-5.22 5.64.42.35.78 1.05.78 2.13v3.13c0 .31.21.66.79.55A11.4 11.4 0 0 0 12 .85"/>',
 down:'<path d="m6 9 6 6 6-6"/>',close:'<path d="M5 5l14 14M19 5 5 19"/>',menu:'<path d="M3 6h18M3 12h18M3 18h18"/>',
 pause:'<path stroke-width="3.7" d="M8 5v14m8-14v14"/>',
 check:'<path stroke-width="2.6" d="m5 12 5 5L20 7"/>',
 bulb:'<path d="M9 17c0-3-4-4-4-9a7 7 0 1 1 14 0c0 5-4 6-4 9Zm1 4h4"/>',
 book:'<path d="M12 6v15C9 18 5 18 2 18V3c4 0 7 0 10 3 3-3 6-3 10-3v15c-3 0-7 0-10 3Z"/>',
 seat:'<path d="M5 11V7q0-4 4-4h6q4 0 4 4v4M5 19v2m14-2v2M6 14h12v-2a2 2 0 1 1 4 0v4q0 3-3 3H5q-3 0-3-3v-4a2 2 0 0 1 4 0Z"/>',
 chip:'<rect x="5" y="5" width="14" height="14" rx="3"/><path d="M9 2v3m6-3v3m-6 14v3m6-3v3M2 9h3m-3 6h3m14-6h3m-3 6h3M10 10h4v4h-4Z"/>',
 building:'<path d="M3 21h18M6 21V3h12v18M10 7h4m-4 4h4m-4 4h4"/>',
 search:'<circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/>',
 layers:'<path d="M2 7 12 2l10 5-10 5Zm0 5 10 5 10-5M2 17l10 5 10-5"/>'
};
function glyph(name){return `<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${marks[name]}</svg>`}
function theatreBtn(act,label,icon='',id='',cl='',extra=''){
 return `<button type="button" class="${cl}" data-act="${act}" data-id="${esc(id)}" ${extra}>${icon?glyph(icon):''}<span>${esc(label)}</span></button>`
}
const control=(act,label,icon='',id='',cl='')=>theatreBtn('house-'+act,label,icon,id,cl);
function mastControls(yes){
 return (yes?control('setup','Customise','sliders','','customise'):'')+
 (hosted?theatreBtn('nx-profile',visitor?'@'+visitor:'GitHub sign-in','github','','gitButton','title="GitHub sign-in"'):!offline&&yes?btn('logout','Sign out','','ghost small'):'')+
 (yes?control('menu','Open menu','menu','','hamburger'):'')
}
function trainingStart(){return trainingState?.start||startHere()}
function stageNav(){
 const start=!view&&tab==='Study'&&!filter;
 const active=(on)=>on?'on':'';
 return btn('nav','Home','Study',active(start))+
  control('scenes','Scenarios','','',active(view==='scenarios'||view==='stage'))+
  st('library','Courses','',active(view==='library'||view==='lesson'||(!view&&tab==='Study'&&filter)))+
  trainBtn('open','Agent training',trainingStart(),active(view==='training'))+
  `<button type="button" data-act="house-menu" aria-haspopup="dialog">More${glyph('down')}</button>`
}
function houseMenu(){
 const scenario=view==='stage'?venue:startHere();
 const suffix=scenario+((view==='stage'?inTeam:look.group==='team')?'/team':'');
 const group=(name,actions)=>`<section><h3>${esc(name)}</h3>${actions.join('')}</section>`;
 const go=(id,text=id)=>btn('nav',text,id);
 return group('The Empty Chair',[go('Study','Home'),control('scenes','All scenarios'),...Object.entries(plays).map(([key,name])=>entryButton(key+'/'+suffix,name)),control('guide','How it works')])+
 group('Academy',[st('library','All courses'),go('AI-native','AI-native engineering'),go('Challenges'),nx('design','Acceptance test challenge'),go('Workshop','15-minute workshop'),go('Decision lab'),go('Training needs'),go('Monthly briefing')])+
 group('Agents and teams',[trainBtn('open','Agent training',trainingStart()),go('Train your agent','Agent controls and audits'),orgButton('savings','Token savings'),orgButton('host','Host your own')])+
 group('Your Academy',[control('setup','Customise'),go(offline?'Resources':'Records'),...(offline?[materials()]:[tag(D.actor+' · '+D.role),btn('refresh','Refresh')])])
}
function startHere(){return look.opening==='default'?(localChair()?.case||'d12'):look.opening}
function entryPath(id=startHere()){return 'chair/'+id+(look.group==='team'?'/team':'')}
function heroActions(){
 const local=localChair(),id=startHere(),run=evenings.get(entryPath(id).slice(6));
 const name=run&&(run.round||run.ballots.length)?'Resume scenario':local?.case===id?'Practise your policy':'Take the chair';
 return theatreBtn('st-open',name,'play',entryPath(id),'launch')+control('guide','How it works','info','','how')
}
function atmosphere(){
 return `<div class="stageArt" aria-hidden="true"><div class="velvet"></div><div class="light"></div><div class="dust">${Array.from({length:16},()=>'<i></i>').join('')}</div></div>`
}
function pauseKey(){
 return control('motion',quiet()?'Play stage motion':'Pause stage motion',quiet()?'play':'pause','','motionKey')
}
function lighting(){
 return `<div class="spots" role="group" aria-label="Stage lighting">${Object.entries(palettes).map(([key,title])=>`<button class="swatch ${key}" data-act="house-tone" data-id="${key}" title="${title}" aria-label="${title} lighting" aria-pressed="${look.tone===key}"><i></i></button>`).join('')}</div>`
}
function marquee(){
 const local=localChair();
 return `<section class="feature" aria-label="The Empty Chair">
 ${atmosphere()}
 <div class="bounds">
 <div class="featureCopy">
 <div class="overline">${glyph('ticket')}Interactive security training</div>
 <h1>The Empty<br> Chair<span>.</span></h1>
 <p>Security is everyone’s responsibility.<br><strong>We are all in that chair.</strong></p>
 <div class="starts" id="starts">${heroActions()}</div>
 <div class="facts"><span>${glyph('solo')}5 min solo</span><span>${glyph('team')}15 min team</span><button type="button" data-act="site-savings">${glyph('token')}0 AI tokens</button></div>
 </div>
 <div class="lights"><div id="quickLights">${lighting()}</div><div id="motionToggle">${pauseKey()}</div></div>
 </div>
 </section>${local?'<div class="bounds localStrip"><div><b>'+esc(local.organisation)+' · '+esc(local.policy)+'</b><h2>'+esc(local.service)+'</h2><p>'+esc(local.rule)+'</p></div>'+entryButton('chair/'+local.case,'Practise your policy')+'</div>':''}`
}
const loglines={
 d12:'Would you sell a seat again if its owner hadn’t arrived?',
 supplier:'Two requests for access. Which one can you approve?',
 data:'A report is ready. Can both recipients still receive it?',
 release:'Two changes passed the build. Which can go live?'
};
function sceneList(){
 const key=startHere(), entries=Object.keys(cases());
 return [key,...entries.filter(k=>k!==key)].map(id=>{
  const s=cases()[id],path=entryPath(id),r=evenings.get(path.slice(6));
  const state=r?.round===2?'Review decision':r?.round||r?.ballots?.length?'Resume':'';
  return `<button type="button" class="poster" data-act="st-open" data-id="${path}">
  <span class="art ${id}">${state?'<b>'+state+'</b>':''}</span>
  <span class="posterInfo">${state?'<span aria-hidden="true" class="placeState">'+state+'</span>':''}<span class="location">${esc(s.place)}</span><strong>${esc(s.title)}</strong>
  <span class="synopsis">${esc(loglines[id])}</span></span></button>`
 }).join('')
}
function groupSwitch(){
 return ['solo','team'].map(id=>theatreBtn('house-mode',id==='solo'?'Solo':'Team',id,id,'','aria-pressed="'+(look.group===id)+'"')).join('')
}
function sceneShelf(full=false){
 const h=full?'h1':'h2';
 return `<section class="scenes" aria-labelledby="sceneTitle">
 <div class="shelfHead"><${h} id="sceneTitle">Choose a scenario</${h}>
 <div id="modeSwitch" class="segmented" role="group" aria-label="Play mode">${groupSwitch()}</div></div>
 ${full?'<p class="lead">The person who usually checks is away. Take their seat and make two decisions. Play solo in five minutes or pass one device around a team in fifteen.</p>':''}
 <div id="posters" class="posters">${sceneList()}</div>
 <div id="playStatus" role="status" class="srOnly"></div></section>`
}
function roleReading(){
 const [title,task,ids]=seats()[+look.perspective];
 return `<p>${esc(task)}</p><div class="studyList">${ids.map(id=>`<button type="button" data-act="course" data-id="${id}">${glyph('book')}<span>${esc(course(id).title)}</span><small>${course(id).mins} min</small></button>`).join('')}</div>`
}
function perspective(){
 return `<section class="perspective"><div><div class="overline">${glyph('seat')}Your role</div>
 <h2>We all take a turn.</h2><p>See the same decision from a different seat. Choose a role for new scenarios and find three lessons to match.</p>
 <label>My perspective<select id="myRole">${seats().map(([name],i)=>opt(i,name,+look.perspective===i)).join('')}</select></label></div>
 <div id="forRole">${roleReading()}</div></section>`
}
function otherWays(){return '<section class="alternates" id="alternates">'+otherContents()+'</section>'}
function otherContents(){
 const start=startHere();
 return `<h2>Beyond the first decision</h2>
 <div class="strands">
 <div>${glyph('team')}<h3>Run a workshop</h3><p>Give a team one problem and 15 minutes to agree who acts and what to check.</p>${btn('workshop','15-minute workshop','DLC3','minor')}</div>
 <div>${glyph('chip')}<h3>Did the agent remember?</h3><p>Test an agent or orchestrator. Check for the lesson in memory and try a fresh case.</p>${trainBtn('open','Test your agent',start,'minor')}</div>
 <div>${glyph('search')}<h3>The Inquiry</h3><p>Five records survive. Find the evidence that tells you what happened and who can put it right.</p>${entryButton('inquiry/'+start,'Open the inquiry','minor')}</div>
 </div>`
}
function stageHome(){
 return `<div class="frontPage">${marquee()}<div class="bounds">${sceneShelf()}${perspective()}${otherWays()}${savingsBand()}</div></div>`
}
function scenarioPage(){
 return `<div class="programme">${sceneShelf(true)}${otherWays()}${perspective()}</div>`
}
function helpContent(){
 const place=cases()[startHere()].place;
 return `<p class="lead">The Security Champion is away. You have the chair.</p>
 <ol class="directions">
 <li><b>Make the call.</b> Choose a scenario and a role. Decide what to allow and what to hold. In team mode, two or more people vote privately on the same device.</li>
 <li><b>Challenge the advice.</b> Compare the agent’s recommendation with new evidence. Keep or change your decision.</li>
 <li><b>See the consequences.</b> Find out who was protected and who lost access. Leave a rule the next person could use.</li>
 </ol>
 <p>Five minutes solo or fifteen as a team. This fictional exercise uses zero model tokens. Save your case record before closing the tab.</p>
 <div class="subtle">Up next · ${esc(place)} · ${look.group==='solo'?'Solo':'Team'}</div>
 <div class="actions">${theatreBtn('st-open','Take the chair','play',entryPath(),'launch')}${control('scenes','All scenarios','','','ghost')}</div>`
}

// A public link consists only of a version and eight allow-listed values.
// Keep the site path, drop the query and never serialise a visitor or task.
function lookHash(current){
 const safe=checkedLook(current);
 if(!safe)throw Error('Choose valid Academy settings.');
 return '#look/3/'+Object.values(safe).join('/')
}
function parseLookHash(address){
 const parts=address.split('/');
 if(parts.shift()!=='look'||parts.shift()!=='3'||parts.length!==Object.keys(lookOptions).length)return null;
 return checkedLook(Object.fromEntries(Object.keys(lookOptions).map((key,i)=>[key,parts[i]])))
}
function publicLookLink(){
 return location.origin+location.pathname+lookHash(look)
}
function setupBody(){
 const segment=(key,label,values)=>`<div class="setLine"><strong>${label}</strong>
 <div role="group" aria-label="${label}" class="segmented">${Object.entries(values).map(([v,name])=>
 `<button type="button" data-act="house-setting" data-setting="${key}" data-id="${v}" aria-pressed="${look[key]===v}">${name}</button>`).join('')}</div></div>`;
 const dropdown=(key,label,values)=>`<label>${label}<select data-look="${key}">${Object.entries(values).map(([k,v])=>opt(k,v,look[key]===k)).join('')}</select></label>`;
 return `<div class="settings">
 <div class="setLine"><strong>Stage lighting</strong><div class="themes" role="group" aria-label="Stage lighting">
 ${Object.entries(palettes).map(([k,name])=>`<button type="button" class="theme ${k}" data-act="house-setting" data-setting="tone" data-id="${k}" aria-pressed="${look.tone===k}"><i></i>${name}</button>`).join('')}</div></div>
 ${segment('layout','Layout',{cinema:'Cinema',compact:'Compact',focus:'Focus'})}
 <p class="hint">Compact switches to lists. Focus hides decorative artwork and keeps the reading column narrow.</p>
 ${segment('size','Text size',{normal:'Default',large:'Large',largest:'Largest'})}
 ${segment('type','Typeface',{display:'Academy',plain:'System'})}
 ${segment('motion','Motion',{auto:'Follow device',still:'Off'})}
 <h3>Your starting point</h3>
 ${dropdown('perspective','Role for new scenarios',Object.fromEntries(seats().map(([name],i)=>[i,name])))}
 ${dropdown('opening','Opening scenario',{default:'Academy default · '+cases()[localChair()?.case||'d12'].place,...Object.fromEntries(Object.entries(cases()).map(([k,s])=>[k,s.place]))})}
 ${segment('group','Play mode',{solo:'Solo',team:'Team'})}
 <p class="hint">Your role and scenario apply to new plays. Existing decisions stay in this tab.</p>
 <div class="fileActions">${control('save','Export settings','','','ghost small')}<label class="btn ghost small loadFile">Import settings<input id="loadLook" type="file" accept=".json,application/json"></label></div>
 <p class="hint">The file contains only these eight choices. It leaves out notes, answers, identity and company policies.</p>
 ${hosted?'<h3>Pass the chair</h3><p>Invite someone to try your setup. They can preview the eight settings before accepting.</p><label>Setup link<input id="lookURL" type="text" readonly value="'+esc(publicLookLink())+'"></label>'+control('copy','Copy setup link','','','ghost'):''}
 </div>`
}
function setupFoot(){
 return `<div id="studioNote" role="status"></div>${device?'<label class="check"><input type="checkbox" id="rememberLook" '+(rememberLook?'checked':'')+'>Remember these settings on this device</label>':'<p class="hint">For this tab only. Export to use your settings again.</p>'}
 <div class="row">${control('reset','Reset defaults','','','minor')}${control('done','Done')}</div>`
}
function previewLook(){
 setLighting();
 const fill=(k,fn)=>{const n=$(k);if(n)n.innerHTML=fn()};
 if(hosted&&$('lookURL'))$('lookURL').value=publicLookLink();
 if($('posters')){
  fill('posters',sceneList);fill('modeSwitch',groupSwitch);fill('starts',heroActions);
  fill('forRole',roleReading);if($('myRole'))$('myRole').value=look.perspective;
  fill('quickLights',lighting);fill('motionToggle',pauseKey);
  fill('alternates',otherContents);
  const link=document.querySelector('#nav [data-act="train-open"]');if(link)link.dataset.id=trainingStart();
 }
 for(const b of all('#studio [data-setting]'))b.setAttribute('aria-pressed',String(look[b.dataset.setting]===b.dataset.id));
 for(const n of all('#studio [data-look]'))n.value=look[n.dataset.look];
}
function commitLook(saveIt){
 if(device&&(saveIt||rememberLook||$('studio')?.dataset?.reset==='yes')&&!device.set(saveIt?look:null)){
  const note=$('studioNote')||$('notice');
  if(note)note.textContent='Browser storage is unavailable. Choose Export settings to keep this look.';
  return false
 }
 rememberLook=saveIt;return true
}
function changeLook(key,value){
 if(!Object.hasOwn(lookOptions,key)||!lookOptions[key].includes(value))return;
 look={...look,[key]:value};previewLook();
 if(!editor&&rememberLook)commitLook(true)
}
function dismissStudio(revert=true){
 const dialog=$('studio');
 if(editor&&revert){look=editor;previewLook()}
 editor=null;
 if(dialog?.open)dialog.close();
 if(dialog)dialog.innerHTML='';
 if(routing&&(location.hash==='#customise'||location.hash.startsWith('#look/')))history.replaceState(null,'',currentURL())
}
function openStudio(name,shared=null){
 const dialog=$('studio'),setup=name==='setup',menu=name==='menu';
 const title=setup?'Customise':menu?'Explore the Academy':'How it works';
 if(setup){
  editor={...look};
  if(shared){look=shared;previewLook()}
 }
 dialog.className=name;
 dialog.dataset.shared=shared?'yes':'no';dialog.dataset.reset='no';
 dialog.innerHTML=`<div class="sheet">
 <div class="sheetHead"><h2 id="studioTitle">${title}</h2>${control('close',setup?'Cancel changes':'Close','close','','iconOnly')}</div>
 <div class="sheetBody">${setup?setupBody():menu?houseMenu():helpContent()}</div>
 ${setup?'<div class="sheetFoot">'+setupFoot()+'</div>':''}
 </div>`;
 if(shared){
  if($('rememberLook'))$('rememberLook').checked=false;
  $('studioNote').textContent='Previewing a shared setup. Close to cancel. Done applies the new look to this tab.';
 }
 dialog.oncancel=e=>{e.preventDefault();dismissStudio()};
 dialog.onclick=e=>{if(e.target===dialog)dismissStudio()};
 if(!dialog.open)dialog.showModal();
}
async function loadLook(file){
 if(!file||!editor)return;
 const token=editor;
 try{
  const input=await getFile(file);
  if(token!==editor)return;
  const safe=checkedLook(input?.appearance);
  if(input?.schema!=='sca-look-1'||!safe||Object.keys(input).length!==2)throw Error('Invalid settings');
  look=safe;previewLook();$('studioNote').textContent='Previewing your settings. Choose Done to keep them.'
 }catch{if(token===editor)$('studioNote').textContent='Use a settings JSON file exported from Customise.'}
}
async function houseAction(a,id,el){
 if(['setup','menu','guide'].includes(a))return openStudio(a);
 if(a==='close')return dismissStudio();
 if(a==='setting')return changeLook(el.dataset.setting,id);
 if(a==='done'){
  if(editor&&$('studio')?.dataset.shared==='yes'&&!$('rememberLook')?.checked){
   rememberLook=false;dismissStudio(false)
  }else if(commitLook(!!$('rememberLook')?.checked))dismissStudio(false);
  return
 }
 if(a==='reset'){
  look=defaultLook();previewLook();$('studio').dataset.reset='yes';$('studio').dataset.shared='no';
  if($('rememberLook'))$('rememberLook').checked=false;
  $('studioNote').textContent='Choose Done to restore defaults and clear saved settings.';return
 }
 if(a==='copy'&&hosted&&editor){
  const field=$('lookURL'),feedback=$('studioNote'),value=publicLookLink();
  try{
   await navigator.clipboard.writeText(value);
   feedback.textContent='Setup link copied. It includes only the eight settings.'
  }catch{
   field.focus();field.select();feedback.textContent='Select and copy this link to share your setup.'
  }
  return
 }
 if(a==='save')return save('academy-settings.json',{schema:'sca-look-1',appearance:{...look}});
 if(a==='scenes'){view='scenarios';tab='Study';filter=search='';return refreshView()}
 if(a==='mode'){
  changeLook('group',id);
  $('playStatus').textContent=id==='team'?'Team mode. Allow fifteen minutes and share one device.':'Solo mode. Allow five minutes.';
  document.querySelector('#modeSwitch [aria-pressed=true]')?.focus({preventScroll:true});return
 }
 if(a==='tone'){
  changeLook('tone',id);
  document.querySelector('#quickLights [aria-pressed=true]')?.focus({preventScroll:true});return
 }
 if(a==='motion'){
  changeLook('motion',quiet()?'auto':'still');
  document.querySelector('#motionToggle button')?.focus({preventScroll:true})
 }
}
function theatreFoot(yes){
 if(!yes)return 'Security Champions Academy · Private installation';
 return `<div><b>Security Champions Academy</b><span>Lucian Corlan · ${esc(D.org.organisation)} · ${esc(D.edition.release)}</span></div>
 <div>${offline?materials():tag(D.actor+' · '+D.role)+btn('refresh','Refresh','','ghost small')}<span>${offline?'Save your work before closing this tab.':'Keep all records private.'}</span></div>`
}


// Follow the light across the set. Never move content, or the chair itself.
document.addEventListener('pointermove',e=>{
 if(e.pointerType!=='mouse'||quiet())return;
 const region=e.target.closest('.feature');
 if(!region)return;
 const stage=region.querySelector('.stageArt');
 if(!stage)return;
 const rect=region.getBoundingClientRect();
 stage.style.setProperty('--cueX',Math.round((e.clientX-rect.left)*100/rect.width)+'%');
 stage.style.setProperty('--cueY',Math.round((e.clientY-rect.top)*100/rect.height)+'%')
},{passive:true});

