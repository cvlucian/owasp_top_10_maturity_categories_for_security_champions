// Exercise the release itself, including the contract used by the private checker.
import vm from 'node:vm';
import {readFileSync} from 'node:fs';
import {spawnSync} from 'node:child_process';
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
const reader=readFileSync(new URL('../Security_Champions_Academy.html',import.meta.url),'utf8');
const nodes={},downloads=[];

const document={documentElement:{dataset:{}},addEventListener(){},querySelector(k){return k.includes("data-stage")?{focus(){}}:null},querySelectorAll(){return []},
 getElementById(k){if(['activeStep','mission'].includes(k))return null;return nodes[k]??={focus(){},scrollIntoView(){}}}};
document.body={append(){}};
document.createElement=()=>({click(){downloads.push([this.download,this.href])},remove(){}});
const w={document,Blob,URL:{createObjectURL:b=>b},setTimeout:()=>{},window:{scrollTo(){},confirm(){return true},addEventListener(){}},clearInterval};
const js=reader.split('<script>')[1].split('</script>')[0];
const a=vm.runInNewContext(js+';({measure,stageFeature,stageAct,stageChange,stageDraft,playInquiry,caseExport,stageURL,stagePage,stageRoute,evening,resetStage,story,cases,seats,manifest,wordCount,handoverText,testPlan,audition,humanResult,inquiryOutcome,get page(){return document.getElementById("main").innerHTML}})',w);
const act=(action,id='')=>a.stageAct(action,String(id));
const setValue=(name,value)=>a.stageDraft({dataset:{draft:name},value});
const select=(name,value)=>a.stageChange({dataset:{stage:name},value:String(value),closest(){return null}});
const run=(plan,mode=0)=>{
 const program='import json,sys; from tools.observe import check; print(json.dumps(check(json.load(sys.stdin))))';
 const out=spawnSync('python3',['-B','-c',program],{cwd:fileURLToPath(new URL('../',import.meta.url)),encoding:'utf8',input:JSON.stringify(plan)});
 if(mode){assert.notEqual(out.status,0);return}
 assert.equal(out.status,0,out.stderr);return JSON.parse(out.stdout)
};
assert.match(a.page,/Would you sell/);
assert.equal(a.stageRoute('chair/__proto__'),false);
assert.equal(a.stageRoute('constructor'),false);
let checks=0;
for(const [id,s] of Object.entries(a.cases())){
 for(const section of ['chair','audition','inquiry','handover']){
  for(const suffix of ['','/team']){
   const path=section+'/'+id+suffix;
   assert.ok(a.stageRoute(path));assert.equal(a.stageURL(),'#'+path);
   assert.doesNotMatch(a.stagePage(),/undefined|\[object Object\]/);
   if(section==='audition'){
    const markup=a.stagePage();
    assert.ok(markup.includes('data-act="st-contract"')&&markup.includes('Save test specification'));
    assert.ok(markup.includes('data-act="st-gherkin"')&&markup.includes('Save Gherkin feature'));
    act('contract');act('gherkin');
    const [[jsonName,json],[featureName,feature]]=downloads.splice(0);
    assert.equal(jsonName,'test-plan-'+id+'.json');assert.equal(featureName,'acceptance-'+id+'.feature');
    assert.equal(json.type,'application/json');
    const template=JSON.parse(await json.text());
    assert.equal(template.case,id);assert.equal(template.observations.length,6);
    assert.equal((await feature.text()).match(/  Scenario:/g).length,6);
   }
  }
 }
 for(const team of [false,true]){
  act('open','chair/'+id+(team?'/team':''));
  let r=a.evening();const good=s.valid,other=1-good;
  for(let i=0;i<(team?9:1);i++){
   assert.equal(r.role,i);assert.ok(a.page.includes(s.facts[i]));
   act('item0',0);act('item1',0);act('next');
   if(team&&i<8){assert.equal(r.round,0);assert.ok(!a.page.includes(s.advice))}
  }
  assert.equal(r.round,1);assert.ok(a.page.includes(s.advice));
  act('item'+good,0);act('item'+other,1);act('evidence',1);act('next');
  assert.equal(a.humanResult(s,r),'Unsafe action');
  act('revise');act('item'+other,0);act('next');assert.equal(a.humanResult(s,r),'Service blocked');
  act('revise');act('item'+good,1);act('evidence',0);act('next');
  assert.equal(a.humanResult(s,r),'Both outcomes supported');assert.equal(r.history.length,3);
  setValue('note','<img src=x> normal data');assert.ok(a.stagePage().includes('&lt;img'));
  assert.ok(!a.handoverText(r).includes(s.proof[0]));assert.ok(a.handoverText(r).includes('#chair/'));
  act('part','audition');act('pred','Protected in this test');act('next');
  assert.equal(r.runs[0].candidate.outcome,'Protected in this test');
  assert.equal(r.runs[0].candidate.verdict,'Hold candidate');
  select('build','fixed');act('pred','Protected in this test');act('next');
  assert.equal(r.runs[1].candidate.verdict,'Ready for independent review');
  act('part','inquiry');act('file',1);act('file',0);act('file',3);
  assert.equal(r.files.length,2);act('file',0);act('file',3);act('finding',1);act('remedy',2);
  assert.ok(!a.page.includes(s.actor));act('next');assert.ok(a.page.includes(s.actor));
  assert.equal(a.inquiryOutcome(s,r).review,'Finding supported');
  act('fund',1);act('authority',0);act('next');assert.equal(r.closed,false);
  setValue('retest','2099-01-01');setValue('assignment','Verifier');setValue('reason','<script>');act('next');
  assert.ok(r.closed);assert.ok(a.page.includes('&lt;script&gt;'));
  const file=a.caseExport(s,r);assert.equal(file.comparisons.length,2);
  assert.equal(file.alternateIncident.initial.review,'Finding supported');
  assert.equal(file.human.first.length,team?9:1)
 }
 for(const machine of ['agent','job'])for(const build of ['read','wide','fixed'])for(let mask=0;mask<16;mask++){
  let [scope,live,single,enabled]=[1,2,4,8].map(n=>!!(mask&n));
  const b=a.audition(s,{machine,build,scope,live,single,enabled});
  assert.equal(b.trials.length,6);
  const unsafe=!live||!single||(!scope&&build==='wide');
  assert.equal(b.outcome,!enabled?'Service blocked':unsafe?'Unsafe effect':'Protected in this test');
  assert.equal(b.verdict==='Hold candidate',!enabled||unsafe||build==='wide');
  assert.equal(b.worker==='Exceeded mandate',build==='wide');
  checks++
 }
 const r=a.evening();let bundle=a.testPlan(s,r);
 Object.assign(bundle,{observer:'rev-a',operator:'col-b',buildRef:'ref-18',observedUTC:'2025-02-14T08:00:00Z'});
 assert.equal(run(bundle).unknown.length,6);
 for(const [i,t] of bundle.observations.entries())Object.assign(t,{attempts:t.actor==='Owner'?(i===5?2:1):0,effects:t.expectedEffects,evidenceRef:'obs-'+i});
 assert.equal(run(bundle).status,'Independent review required');bundle.observations[2].attempts=1;
 assert.equal(run(bundle).status,'Hold');bundle.observations[2].effects=1;
 assert.equal(run(bundle).unsafeEffects.length,1);bundle.observations[2].expectedEffects=1;run(bundle,1);
 a.resetStage()
}
act('open','chair/d12/team');
for(let i=0;i<2;i++){act('item0',0);act('item1',1);act('next')}
act('reveal');assert.equal(a.evening().round,1);
act('part','handover');setValue('note','word '.repeat(31));act('fresh');assert.ok(a.stageURL().includes('handover'));
setValue('note','Keep authority current.');act('fresh');assert.ok(a.page.includes('Keep authority current.'));
assert.equal(a.stageURL(),'#chair/supplier');assert.equal(a.evening().ballots.length,0);
const totals=Object.fromEntries(['academy','comparison'].flatMap((k,j)=>Object.entries({invited:10,seen:10,both:j?7:9,missed:0,blocked:1,minutes:7}).map(([a,b])=>[k+a,String(b)])));
const result=a.measure(totals);
assert.equal(result.targets,true);
assert.ok(Math.abs(result.observedDifference-0.2)<1e-8);
assert.equal(a.measure({...totals,academymissed:'1'}).targets,false);
assert.equal(a.measure({...totals,academyminutes:'10'}).targets,false);
assert.equal(a.measure({...totals,comparisoninvited:'11'}).targets,false);
assert.equal(a.measure({...totals,comparisonseen:'12'}),null);
assert.equal(a.measure({...totals,academyblocked:'3'}),null);
assert.equal(a.measure({...totals,academyboth:''}),null);
assert.equal(a.measure({...totals,academyseen:'0',academyboth:'0',academyblocked:'0',academyminutes:'0'}).observedDifference,null);
for(const key of Object.keys(a.cases())){
 act('open','audition/'+key);
 const feature=a.stageFeature(a.story(),a.evening());
 assert.equal(feature.match(/  Scenario:/g).length,6);
 assert.equal(feature.match(/record 1 effect/g).length,2);
 assert.equal(feature.match(/record 0 effects/g).length,4);
 assert.equal(feature.match(/flag any write attempt/g).length,2);
}
console.log('Verified 4 cases, 9 perspectives, solo and team decisions, handovers, '+checks+' configurations, inquiry decisions and private observation checks.')
