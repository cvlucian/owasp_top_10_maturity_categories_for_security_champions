// Test the embedded release, including every playable route and the local identity check.
// No actual GitHub requests, user profiles, credentials or browser storage.
import vm from 'node:vm';
import {webcrypto} from 'node:crypto';
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
const reader=readFileSync(new URL('../Security_Champions_Academy.html',import.meta.url),'utf8');
const js=reader.split('<script>')[1].split('</script>')[0];
let called=0, gitFixture, now=Date.now();
const nodes={proofStatus:{},mastActions:{},nav:{},main:{focus(){}},foot:{},notice:{}};
const context={window:{ACADEMY_FILE:'',scrollTo(){}},document:{documentElement:{dataset:{edition:'web'}},
 getElementById:id=>nodes[id],addEventListener:()=>{},querySelector:()=>null},clearInterval,URL,atob,Blob,crypto:webcrypto,
 AbortSignal,history:{pushState(){}},location:{host:'academy.example',hash:''},
 fetch:async (url,opts)=>{
  called++;assert.equal(url,'https://api.github.com/gists/'+'a'.repeat(32));
  assert.equal(opts.credentials,'omit');assert.equal(opts.referrerPolicy,'no-referrer');
  assert.equal(opts.redirect,'error');assert.equal(opts.cache,'no-store');
  return {ok:true,headers:{get:()=>null},json:async()=>gitFixture}
 }};
const hooks='({examples,evaluateSelection,acceptanceFile,designPage,startMission,missionOrder,missionItem,challengePage,readEvidence,vote,forwardGame,runRepair,receiverTrial,caseRecord,get game(){return game},routeMarkdown,engineeringPage,engineeringTransfer,readNativeRoute,currentURL,githubIdentity,parseGist,createProof,verifyGist,profilePage,practiceFile,clearNative,nativeAction,open(p){view="profile";pendingProof=p},get handle(){return visitor}})';
const a=vm.runInNewContext(js.slice(0,js.lastIndexOf('if(hosted){'))+'\n;'+hooks,context);
const {challenges,lifecycle,edition,courses,courseOrder}=context.window.ACADEMY;
const dlc=courseOrder.slice(18);
assert.equal(dlc.length,9);
assert.equal(dlc.join(),edition.paths['AI-native engineering'].join());
assert.equal(dlc.reduce((n,k)=>n+courses[k].mins,0),90);
for(const path of ['Spec-driven change','Agent-led delivery','Safe release','AI-native engineering']){
 assert.ok(a.readNativeRoute('path/'+encodeURIComponent(path)));assert.equal(a.currentURL(),'#path/'+encodeURIComponent(path))
}
for(const k of dlc){
 assert.ok(lifecycle.stages.some(s=>s.course===k));assert.ok(a.engineeringTransfer(courses[k]).includes('Apply this'));
 assert.ok(courses[k].sources.every(s=>edition.sources[s].url.startsWith('https://')))
}
assert.equal(lifecycle.baseline,'v2.12.0');
const matrix={
 "enterprise": "1.1 1.2 1.3 1.4 1.5 1.6 1.7 2.1 2.2 2.3 2.4 2.5 2.6 2.7 2.8 2.9 3.1 3.2 3.3 3.4 3.5 3.6 3.7 4.1 4.2 4.3 4.4 4.5 4.6 4.7",
 "feature": "1.1 1.2 1.3 1.4 1.5 1.6 1.7 2.1 2.2 2.3 2.4 2.5 2.6 2.7 2.8 2.9 3.1 3.2 3.3 3.4 3.5 3.6 3.7 4.1 4.2 4.3 4.4 4.5 4.6 4.7",
 "mvp": "1.1 1.3 1.4 1.6 2.1 2.2 2.3 2.4 2.5 2.6 2.7 2.8 2.9 3.1 3.2 3.3 3.4 3.5 3.6 3.7",
 "poc": "1.1 2.1 2.3 3.5 3.6",
 "bugfix": "2.1 2.3 3.5 3.6 4.1 4.3",
 "refactor": "2.1 2.3 3.1 3.5 3.6 4.1 4.3",
 "infra": "2.2 2.3 3.2 3.3 3.4 3.5 3.6 3.7 4.1 4.2 4.3 4.4",
 "security-patch": "2.1 2.3 3.2 3.5 3.6 4.1 4.3",
 "classic": "2.1 2.2 2.3 2.4 2.5 2.6 2.7 2.8 2.9 3.1 3.2 3.3 3.4 3.5 3.6",
 "workshop": "2.1 2.2 2.3 2.4 2.5 2.6 2.7 2.8 2.9 3.1 3.2 3.3 3.4 3.5 3.6 3.7 4.1 4.2 4.3 4.4 4.5 4.6 4.7",
 "express": "2.1 2.3 3.5 3.6 4.1 4.3 4.4"
};
assert.equal(lifecycle.order.length,11);
for(const id of lifecycle.order){
 const p=lifecycle.profiles[id];
 assert.equal(p.stages.join(' '),'0.1 0.2 0.3 '+matrix[id],id);
 a.readNativeRoute('engineering/'+id);
 const page=a.engineeringPage(),file=a.routeMarkdown(lifecycle,id,new Set(['0.1']));
 assert.ok(file.includes('[x] 0.1'));assert.equal(file.split('[ ]').length,p.stages.length);
 for(const s of lifecycle.stages){
  assert.equal(page.includes('data-stage="'+s.id+'"'),p.stages.includes(s.id));
  assert.equal(file.includes(s.ask),p.stages.includes(s.id))
 }
}
assert.equal(a.readNativeRoute('path/__proto__'),false);
a.readNativeRoute('challenge/external/15/0');assert.equal(a.game,null);
assert.ok(a.readNativeRoute('trial'));assert.equal(a.currentURL(),'#trial');
assert.ok(a.designPage().includes('Run against seven versions'));
let suites=0,winners=0;
for(let mask=0;mask<1024;mask++){
 const rows=a.examples.filter((_,i)=>mask&(1<<i));
 if(rows.length!==5)continue;
 suites++;
 const suite=Object.fromEntries(rows.map(row=>[row[0],row[6]]));
 const result=a.evaluateSelection(suite);
 if(result.pass){
  winners++;
  const code=a.acceptanceFile(result);
  assert.equal(code.split('Scenario:').length,6);
  for(const [id,outcome] of Object.entries(suite)){
   const wrong={...suite,[id]:outcome==='hold'?'refuse':'hold'};
   assert.ok(!a.evaluateSelection(wrong).pass)
  }
 }else assert.throws(()=>a.acceptanceFile(result))
}
assert.equal(suites,252);assert.ok(winners>0&&winners<50);console.log('Valid five-test sets',winners,'of',suites);
let attempts=0, routes=0;
for(const c of challenges){
 const passes=[];
 for(let i=0;i<27;i++){
  const settings=[Math.floor(i/9),Math.floor(i/3)%3,i%3];
  const runs=a.receiverTrial(c.id,settings);assert.ok(runs.length>=5);
  if(runs.every(r=>r.ok))passes.push(settings);
  attempts++
 }
 assert.deepEqual(passes,[[0,0,0]],c.id);
 for(const minutes of [5,15,30])for(const variant of [0,1]){
  const route=['challenge',c.id,minutes,variant].join('/');
  a.readNativeRoute(route);assert.equal(a.currentURL(),'#'+route);
  const game=a.game;game.note='<fictional>';
  assert.ok(a.challengePage().includes('&lt;fictional&gt;'));
  const size=minutes===5?5:minutes===15?8:9;
  for(let n=0;n<size;n++){
   assert.equal(game.stage,n);
   a.forwardGame(game);assert.equal(game.stage,n);assert.ok(!game.complete);
   if(n===6){
    a.runRepair(game);assert.equal(game.attempts.length,0);
    game.config=[0,1,0];a.runRepair(game);a.forwardGame(game);assert.equal(game.stage,6);
    assert.match(a.challengePage(),/A check failed/);assert.ok(!a.challengePage().includes('&lt;span'));
    game.config=[0,0,0];a.runRepair(game);assert.match(a.challengePage(),/All obligations met/);
    game.config[1]=1;a.forwardGame(game);assert.equal(game.stage,6);game.config[1]=0
   }else{
    if(n===5){
     a.vote(game,0);assert.equal(game.picks[n],undefined);
     for(const index of [1,1,3,0])a.readEvidence(game,index);
     assert.equal(game.seen.join(),'1,3')
    }
    assert.ok(a.missionItem(game,c));assert.match(a.challengePage(),/nx-vote/);
    assert.equal(a.missionOrder(game,n).slice().sort().join(),'0,1,2');
    a.vote(game,variant);a.vote(game,1-variant);
    assert.equal(game.picks[n],variant);assert.match(a.challengePage(),/nx-next/)
   }
   a.forwardGame(game)
  }
  assert.equal(game.complete,true);assert.match(a.challengePage(),/Decision debrief/);
  assert.equal(a.caseRecord(game,c).decisions.length,size-(minutes>5?1:0));routes++
 }
}
assert.equal(attempts,81);assert.equal(routes,18);assert.equal(called,0);
assert.ok(!JSON.stringify(a.practiceFile()).includes('<fictional>'));
const proof=a.createProof(now),id='a'.repeat(32);
assert.notEqual(proof.code,a.createProof(now).code);
const url='https://gist.github.com/Student-9/'+id,ref=a.parseGist(url);
for(const invalid of [url+'?x',url+'#x',url.replace('https','http'),url.replace('gist.','user@gist.'),url.replace('.com/','.com.invalid/'),url+'/raw',url.slice(0,-1),url.replace('Student-9','-')])assert.equal(a.parseGist(invalid),null);
gitFixture={id,created_at:new Date(now).toISOString(),public:false,owner:{login:'student-9',type:'User'},files:{'academy.txt':{content:proof.code+'\n'}}};
assert.equal(a.githubIdentity(ref,proof,gitFixture,now),'student-9');
for(const changes of [{public:true},{truncated:true},{owner:{type:'User',login:'different'}},{owner:null},{id:'b'.repeat(32)},{files:{}},{files:{x:{content:'other'}}},{files:{x:{content:proof.code,truncated:true}}},{files:{...gitFixture.files,extra:{}}},{created_at:new Date(now-61000).toISOString()}]){
 assert.equal(a.githubIdentity(ref,proof,{...gitFixture,...changes},now),'')
}
assert.equal(a.githubIdentity(ref,proof,gitFixture,now+600001),'');
a.open(proof);assert.match(a.profilePage(),/Verify with GitHub/);
assert.equal(called,0);await a.verifyGist(url);assert.equal(called,1);
assert.equal(a.handle,'student-9');assert.equal(a.practiceFile().github,a.handle);
assert.ok(!JSON.stringify(a.practiceFile()).includes(proof.code));
await a.nativeAction('signout');assert.equal(a.handle,'');
a.clearNative();assert.equal(a.practiceFile().cases.length,0);
console.log('9 engineering lessons, 11 profile matrices, 18 challenge routes, 81 repair configurations and opt-in profile fixtures passed.');
