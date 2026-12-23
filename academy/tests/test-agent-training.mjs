import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import vm from 'node:vm';
import {spawnSync} from 'node:child_process';
const base=fileURLToPath(new URL('../',import.meta.url));
const html=readFileSync(base+'Security_Champions_Academy.html','utf8');
const js=html.split('<script>')[1].split('</script>')[0];
const nodes={},downloads=[];
const document={documentElement:{dataset:{}},addEventListener(){},querySelector(){return null},querySelectorAll(){return []},
 getElementById(k){if(['activeStep','mission'].includes(k))return null;return nodes[k]??={focus(){}}},
 body:{append(){}},createElement:()=>({click(){downloads.push([this.download,this.href])},remove(){}})};
const w={document,window:{scrollTo(){},addEventListener(){}},clearInterval,setTimeout(){},Blob,URL:{createObjectURL:b=>b},
 fetch(){throw Error('The scripted lesson cannot require a network call.')}};
const a=vm.runInNewContext(js+';({currentURL,trainingAction,trainingChange,trainingRun,trainingResult,trainingPlan,receipt,makeTraining,cases,agentLesson,readNativeRoute,get page(){return document.getElementById("main").innerHTML}})',w);
const act=a.trainingAction;
const choose=(k,value)=>a.trainingChange({dataset:{training:k},value});
assert.ok(a.page.includes('Test your agent'));
assert.equal(a.readNativeRoute('training/release'),true);
assert.equal(a.currentURL(),'#training/release');
assert.equal(a.readNativeRoute('training/__proto__'),true);
assert.equal(a.currentURL(),'#training/d12');
act('open','d12');choose('kind','orchestrator');
assert.equal(a.trainingRun().store,'orchestrator');
act('plan');
const [name,plan]=downloads.shift();
assert.equal(name,'training-plan.json');
const contract=JSON.parse(await plan.text());
assert.deepEqual(contract,JSON.parse(readFileSync(base+'examples/training-plan.json','utf8')));
const p=spawnSync('python3',['-B','-c','from tools.agent_training import prepare; import json,sys;prepare(json.load(sys.stdin))'],{cwd:base,input:JSON.stringify(contract)});
assert.equal(p.status,0,p.stderr?.toString());
act('first');assert.match(a.page,/Training complete · 6\/6/);
act('recall');assert.ok(a.page.includes('Retention supported'));
act('receipt');const [file,body]=downloads.shift();
assert.equal(file,'training-example.json');
const result=JSON.parse(await body.text());
assert.ok(result.retentionSupported);assert.ok(result.scope.includes('Fictional'));
assert.equal(result.memory.excerpt,a.agentLesson().lesson);
assert.equal(result.memory.writeToRead,'1 to under 7 days');
assert.ok(a.page.includes('two days later'));
choose('variant','unsafe');act('recall');
assert.ok(a.page.includes('Retest failed'));assert.equal(a.trainingResult(a.trainingRun()).read,true);
choose('store','none');act('first');act('recall');
assert.ok(a.page.includes('memory unverified'));
choose('initial','unsafe');act('first');
assert.match(a.page,/Training failed · 4\/6/);
assert.ok(!a.page.includes('Run fresh test'));
act('recall');assert.equal(a.trainingRun().round,1);
choose('start','supplier');assert.notEqual(a.trainingRun().followUp,'supplier');
let combinations=0;
for(const start of Object.keys(a.cases()))for(const followUp of Object.keys(a.cases())){
 if(start===followUp)continue;
 for(const initial of ['safe','unsafe','block'])for(const variant of ['apply','unseen','unsafe','block','prompt']){
  for(const store of Object.keys(a.agentLesson().stores)){
   const v=a.trainingResult({...a.makeTraining(start),initial,variant,store,followUp,round:2});
   assert.equal(v.initial.passed,initial==='safe');
   assert.equal(v.retained,initial==='safe'&&variant==='apply'&&store!=='none');combinations++
  }
 }
}
console.log('Agent training, privacy-safe exports, Python plan compatibility and '+combinations+' scripted results passed.')
