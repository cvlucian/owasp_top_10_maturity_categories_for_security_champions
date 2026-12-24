// Exercise the same embedded scripts and CSS that are delivered to a visitor.
import vm from 'node:vm';
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {readFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
const cwd=fileURLToPath(new URL('../',import.meta.url));
const reader=readFileSync(cwd+'Security_Champions_Academy.html','utf8');
const site=execFileSync('python3',['-B','-c','from build import render;print(render(hosted=True),end="")'],{cwd,encoding:'utf8',maxBuffer:4000000});
const publicHost='https://example.org', storage=new Map();
const store={setItem:(k,v)=>storage.set(k,v),getItem:k=>storage.get(k),removeItem:k=>storage.delete(k)};
function boot(html,hash='',device=store){
 const nodes={}, saved=[], links=[], listeners={};
 const location={origin:publicHost,pathname:'/training/',search:'?private=query',hash};
 const web=html===site;
 const document={
  querySelector:()=>null,querySelectorAll:()=>[],documentElement:{dataset:{edition:web?'web':''}},
  getElementById(k){
   if(['mission','activeStep'].includes(k))return null;
   return nodes[k]??={dataset:{},focus(){},scrollIntoView(){},showModal(){this.open=true},close(){this.open=false}}
  },addEventListener(k,fn){(listeners[k]??=[]).push(fn)},body:{append(){}},
  createElement:()=>({click(){saved.push([this.download,this.href])},remove(){}})
 };
 const w={document,URL:{createObjectURL:b=>b},atob,Blob,clearInterval,setTimeout(){},window:{scrollTo(){},addEventListener(){},localStorage:device},
  navigator:{clipboard:{async writeText(s){links.push(s)}}},location,history:{pushState(_,__,h){location.hash=h},replaceState(_,__,h){location.hash=h}},
  fetch:()=>{throw Error('Appearance must not request the network')},
  FileReader:class{readAsText(file){this.result=file.content;this.onload()}}};
 const js=html.split('<script>')[1].split('</script>')[0];
 const hooks=';({get look(){return look},get start(){return startHere()},get role(){return evening().role},get editor(){return editor},get kept(){return rememberLook},play(){stageAct("open",entryPath())},test(){evening().note="hidden-data";visitor="hidden-user"},roleReading,seats,checkedLook,defaultLook,changeLook,lookOptions,lookHash,parseLookHash,openStudio,dismissStudio,houseAction,loadLook,readNativeRoute,currentURL,publicLookLink,houseMenu,evening,sceneList})';
 const api=vm.runInNewContext(js+hooks,w);
 return {api,nodes,saved,links,location}
}
for(const html of [reader,site]){
 const {api:a,nodes}=boot(html);
 assert.match(nodes.main.innerHTML,/Security is everyone’s responsibility/);
 assert.match(nodes.main.innerHTML,/We are all in that chair/);
 assert.match(nodes.main.innerHTML,/0 AI tokens/);
 assert.equal(a.seats().length,9);
 assert.ok(a.readNativeRoute('scenarios'));assert.equal(a.currentURL(),'#scenarios');
 for(const name of ['Agent training','Token savings','AI-native engineering','Host your own','All courses','15-minute workshop','Challenges','The Inquiry','Decision lab'])assert.ok(a.houseMenu().includes(name),name);
 assert.ok(!html.includes('unsafe-inline'));
}
assert.equal(storage.size,0);
const {api:a,nodes,links,saved}=boot(site);
let combinations=0;
for(const tone of a.lookOptions.tone)for(const layout of a.lookOptions.layout)
 for(const size of a.lookOptions.size)for(const type of a.lookOptions.type)
 for(const motion of a.lookOptions.motion)for(const group of a.lookOptions.group)
 for(const opening of a.lookOptions.opening)for(const perspective of a.lookOptions.perspective){
  const x={tone,layout,size,type,motion,group,opening,perspective};
  const hash=a.lookHash(x);
  assert.deepEqual({...a.parseLookHash(hash.slice(1))},x);
  combinations++
 }
for(let n=0;n<9;n++){
 a.changeLook('perspective',String(n));
 for(const id of a.seats()[n][2])assert.ok(a.roleReading().includes('data-id="'+id+'"'))
}
for(const value of [null,[],{},{...a.look,visitor:'hidden'},{...a.look,tone:'__proto__'},{...a.look,perspective:'-1'},{...a.look,group:1},{...a.look,opening:'unknown'}])assert.equal(a.checkedLook(value),null);
for(const invalid of ['look/2','look/3','look/3/__proto__/cinema/normal/display/auto/1/data/team','look/3/velvet/cinema/normal/display/auto/1/data/team/private'])assert.equal(a.parseLookHash(invalid),null);
a.changeLook('perspective','1');a.changeLook('tone','glacier');a.changeLook('opening','data');a.changeLook('group','team');
a.test();a.openStudio('setup');
await a.houseAction('save');await a.houseAction('copy');
const [name,blob]=saved[0], exported=await blob.text();
assert.equal(name,'academy-settings.json');
assert.doesNotMatch(exported,/hidden|query|visitor|policy|evidence|http/);
assert.deepEqual(Object.keys(JSON.parse(exported).appearance),Object.keys(a.lookOptions));
assert.equal(links[0],publicHost+'/training/#look/3/glacier/cinema/normal/display/auto/1/data/team');
assert.equal(storage.size,0);
await a.houseAction('reset');assert.equal(a.look.tone,'velvet');
await a.loadLook({content:'{"schema":"sca-look-1","appearance":{}}',size:44});assert.equal(a.look.tone,'velvet');
await a.loadLook({content:exported,size:exported.length});assert.equal(a.look.tone,'glacier');
nodes.rememberLook.checked=true;await a.houseAction('done');
assert.equal(storage.size,1);
const {api:b,nodes:bn,location:bl}=boot(site);
assert.equal(b.kept,true);assert.equal(b.look.tone,'glacier');assert.equal(b.start,'data');
b.play();assert.equal(bl.hash,'#chair/data/team');assert.equal(b.role,1);
b.evening().initial=[0,1];b.openStudio('setup');b.changeLook('perspective','6');b.dismissStudio();
assert.equal(b.look.perspective,'1');assert.equal(b.role,1);assert.deepEqual(b.evening().initial,[0,1]);
const incoming=boot(site,'#look/3/amber/focus/large/plain/still/2/release/solo');
assert.ok(incoming.nodes.studio.open);assert.equal(incoming.api.look.layout,'focus');
assert.equal(boot(site).api.look.layout,'cinema');
incoming.api.dismissStudio();assert.equal(incoming.api.look.tone,'glacier');
b.openStudio('setup');await b.houseAction('reset');await b.houseAction('done');
assert.equal(b.role,1);assert.equal(storage.size,0);assert.equal(boot(site).api.look.tone,'velvet');
const blocked=boot(site,'',{getItem(){throw Error('Denied')},setItem(){throw Error('Denied')}});
blocked.api.openStudio('setup');blocked.nodes.rememberLook={checked:true};await blocked.api.houseAction('done');
assert.match(blocked.nodes.studioNote.textContent,/unavailable/);
const {api:portable,nodes:pn}=boot(reader);
portable.openStudio('setup');assert.ok(!pn.studio.innerHTML.includes('Copy setup link'));
await portable.loadLook({content:exported,size:exported.length});
await portable.houseAction('done');assert.equal(portable.start,'data');assert.equal(storage.size,0);
console.log(combinations,'setup links round-tripped. Role selections, shared previews, cancellation, storage, blocked storage and portable settings passed.');
