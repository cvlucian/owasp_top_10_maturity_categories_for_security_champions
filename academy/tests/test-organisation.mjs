// Exercise actual release bytes, browser download handlers and both customer build paths.
import vm from 'node:vm';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
const dir=fileURLToPath(new URL('../',import.meta.url));
const render=arg=>execFileSync('python3',['-B','-c','from build import render;print(render('+arg+'),end="")'],{cwd:dir,encoding:'utf8',maxBuffer:3000000});
const hosted=render('hosted=True'),plain=readFileSync(dir+'Security_Champions_Academy.html','utf8');
const template=JSON.parse(readFileSync(dir+'examples/harbour.json','utf8'));
function launch(source,hash=''){
 const downloads=[],nodes={},network=[];
 const js=source.split('<script>')[1].split('</script>')[0];
 for(const body of [js,source.split('<style>')[1].split('</style>')[0]]){
  const sum=createHash('sha256').update(body).digest('base64');
  assert.ok(source.includes("'sha256-"+sum+"'"));
 }
 const edition=source.match(/<html lang="en-GB" data-edition="(\w+)"/)?.[1];
 const encoded=source.match(/<meta name="sca-context" content="([^"]*)">/)[1];
 const document={documentElement:{dataset:{edition}},addEventListener(){},body:{append(){}},
  querySelector(k){if(k.includes('sca-context'))return {content:encoded};return null},querySelectorAll(){return []},
  getElementById(k){if(['activeStep','mission'].includes(k))return null;return nodes[k]??={focus(){},scrollIntoView(){}}},
  createElement:()=>({click(){downloads.push([this.download,this.href])},remove(){}})};
 const scope={window:{scrollTo(){},addEventListener(){}},document,Blob,atob,btoa,TextEncoder,TextDecoder,clearInterval,setTimeout(){},
  URL:{createObjectURL:b=>b},location:{hash},history:{pushState(){}},fetch:(...args)=>{network.push(args);throw Error('No network expected')}};
 const a=vm.runInNewContext(js+'\n;({chairExample,validLocal,asProfile,siteAction,localChair,updateLocal,avoided,chairEstimate,editionFile,caseExport,story,evening,stageAct,stageDraft,stageFeature,testPlan,handoverText,get page(){return document.getElementById("main").innerHTML},simulate(){visitor="hidden-visitor";evening().note="secret-session-note"}})',scope);
 return {a,nodes,downloads,network}
}
const {a,nodes,downloads,network}=launch(hosted,'#host');
assert.ok(a.page.includes('Download index.html'));
assert.deepEqual(JSON.parse(JSON.stringify(a.asProfile(a.chairExample))),template);
assert.equal(a.avoided('full','1').avoided,1385);
assert.equal(a.avoided('brief','100').avoided,107300);
assert.equal(a.avoided('full','100').avoided,138500);
assert.equal(a.avoided('own','12','1550','450').avoided,24000);
assert.equal(a.avoided('none','22').avoided,0);
assert.equal(a.avoided('full','0').avoided,0);
for(const bad of ['','-2','0.1','1e7','99999999',' '])assert.equal(a.avoided('full',bad),null);
for(const bad of ['','-1','3.5','1e4','999999999'])assert.equal(a.avoided('own','4',bad,'1'),null);
for(const bad of [{case:'__proto__'},{rule:'no'},{extra:'reject me'},{evidence:'X\nY'},{owner:'A'.repeat(181)}])
 assert.throws(()=>a.validLocal({...a.chairExample,...bad}));
assert.throws(()=>a.editionFile(hosted,a.chairExample));
a.simulate();
for(const key of ['d12','data','supplier','release']){
 const info={...a.chairExample,case:key,organisation:'Atelier & Co. · Iași',policy:'Policy <Q> 7',owner:'Équipe 4',evidence:'Receipt 3',service:'Ticket desk – '+key};
 for(const [id,value] of Object.entries(info))nodes['local-'+id]={value};
 nodes.buildStatus={};nodes.labelPreview={};
 await a.siteAction('edition');await a.siteAction('profile');
 const [[name,html],[profileName,profile]]=downloads.splice(0);
 assert.equal(name,'index.html');assert.equal(profileName,'customer-profile.json');
 assert.equal(JSON.parse(await profile.text()).chair.case,key);
 const file=await html.text();
 assert.ok(file.includes("connect-src 'none'"));
 assert.doesNotMatch(file,/secret-session-note|hidden-visitor|window\.ACADEMY_FILE='|<script [^>]*src=/);
 assert.equal(file.split('<script>')[1],plain.split('<script>')[1]);
 const x=launch(file);assert.equal(x.a.localChair().case,key);
 assert.ok(x.a.page.includes('Atelier &amp; Co. · Iași'));
 assert.match(x.a.page,/Policy &lt;Q&gt; 7/);
 assert.ok(x.a.page.includes('data-id="chair/'+key+'"'));
 const y=launch(file,'#chair/'+key);
 assert.ok(y.a.page.includes('Équipe 4'));assert.ok(y.a.page.includes('Receipt 3'));
 const r=y.a.evening(),s=y.a.story();
 const note=v=>y.a.stageDraft({dataset:{draft:'localAnswer'},value:v});
 note('first decision');y.a.stageAct('part','audition');note('second decision');
 const record=y.a.caseExport(s,r);
 assert.equal(record.localReasoning.chair,'first decision');
 assert.equal(record.localReasoning.audition,'second decision');
 assert.equal(record.customerContext.service,info.service);
 assert.ok(y.a.stageFeature(s,r).includes('Équipe 4'));
 assert.equal(y.a.testPlan(s,r).customerContext.evidence,info.evidence);
 assert.doesNotMatch(y.a.handoverText(r),/github\.io|Équipe 4|Receipt 3/);
 assert.equal(y.network.length+x.network.length,0);
}
const cli=launch(render("'examples/harbour.json'"),'#inquiry/d12');
assert.ok(cli.a.page.includes('Box office supervisor'));
assert.equal(cli.network.length+network.length,0);
assert.equal(launch(plain).a.localChair(),null);
assert.match(launch(hosted,'#savings').a.page,/138,500/);
console.log('Token baselines, private profiles, hashes, exports and four isolated customer editions passed.');
