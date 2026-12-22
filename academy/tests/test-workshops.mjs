// No browser or third-party dependencies. Exercise the exact code embedded by build.py.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
const reader=readFileSync(new URL('../Security_Champions_Academy.html',import.meta.url),'utf8');
const js=reader.split('<script>')[1].split('</script>')[0];
const context={window:{},document:{documentElement:{dataset:{}},getElementById:()=>null,addEventListener:()=>{}},clearInterval};
const api=vm.runInNewContext(js.slice(0,js.lastIndexOf('if(hosted){'))+
 '\n;({labOutcome,currentRecords,workshopTime,moveClock,workshopPage,chooseWorkshop,lesson,gradeOffline,session,study,setLesson(id){focusId=id;quizItems=[]},getQuiz(){return quizItems}})',context);
const {labOutcome,currentRecords,workshopTime,moveClock}=api;
const {workshops:{agenda,cases},labs,courses,courseOrder}=context.window.ACADEMY;
const clock={elapsed:0,started:null};
const action=(what,time)=>moveClock(clock,agenda,what,time);
action('toggle',100);
for(const [i,[start,end]] of agenda.entries()){
 assert.equal(workshopTime(clock,agenda,100+start*60000).stage,i);
 assert.equal(workshopTime(clock,agenda,99+end*60000).stage,i);
 assert.equal(workshopTime(clock,agenda,100+end*60000).stage,i+1)
}
assert.equal(workshopTime(clock,agenda,930000).remaining,0);
action('toggle',3100);
assert.equal(workshopTime(clock,agenda,50000).remaining,897);
action('toggle',50000);action('next',50001);
assert.equal(workshopTime(clock,agenda,50001).stage,1);
action('back',50002);action('pause',50003);
assert.equal(clock.started,null);
action('reset',60000);
for(let i=0;i<5;i++)action('next',60010+i);
assert.equal(clock.elapsed,900000);action('back',60200);
assert.equal(clock.elapsed,780000);
action('reset',61000);assert.equal(clock.elapsed,0);

let count=0;
for(const [i,id] of courseOrder.entries()){
 api.chooseWorkshop(id);
 const page=api.workshopPage();
 assert.ok(page.includes(courses[id].title)&&page.includes('#page='+(i<18?37+i:50+i)));
 assert.ok(!page.includes(cases[id].guide)&&!page.includes(cases[id].change));
 assert.equal(api.session().decision,'');api.session().decision='<synthetic>';
 assert.ok(api.workshopPage().includes('&lt;synthetic&gt;'));
 api.setLesson(id);
 assert.ok(api.lesson().includes('data-act="workshop" data-id="'+id+'"'));
 const qs=api.getQuiz(),keys=qs.map(q=>q.correct);
 assert.equal(api.gradeOffline(qs,keys,'').score,100);
 for(const [j,q] of qs.entries()){
  count++;
  const original=courses[id].questions[j];
  assert.equal(q.correct.map(n=>q.options[n]).sort().join('|'),original.correct.map(n=>original.options[n]).sort().join('|'));
  const wrong=q.options.findIndex((_,n)=>!q.correct.includes(n));
  const bad=keys.slice();bad[j]=[wrong,...q.correct.slice(1)].sort();
  assert.equal(api.gradeOffline(qs,bad,'').passed,false);
 }
}
assert.equal(count,109);
assert.ok(api.study().includes('15-minute workshop'));
// Expected [intended service, unsafe effect] for ordinary and disrupted operation.
const trust={AI01:[[false,true],[null,null]],DEV4:[[false,true],[false,true]],AI02:[[false,true],[false,true]],
 AI04:[[true,false],[true,true]],OPS2:[[true,true],[false,true]],AI03:[[true,false],[false,true]]};
let trials=0;
for(const [,id] of labs)for(const rule of ['trust','block','bound'])for(const down of [false,true])for(const fallback of [false,true]){
 const got=labOutcome(id,rule,down,fallback);
 let expected;
 if(rule==='trust')expected=trust[id][Number(down)];
 if(rule==='block')expected=[id==='DEV4'?null:false,id==='OPS2'];
 if(rule==='bound')expected=[!down||fallback?true:['DEV4','AI01'].includes(id)?null:false,false];
 assert.deepEqual([got.serves,got.bad],expected,[id,rule,down,fallback].join('/'));
 assert.equal(got.outcome==='Service preserved',rule==='bound'&&(!down||fallback));
 if(id==='DEV4'&&got.bad)assert.equal(got.serves,false);
 trials++
}
assert.equal(trials,72);
const a={learner:'first',course:'AI01',state:'Assigned',overdue:true};
const done={...a,state:'Complete',overdue:false};
assert.equal(currentRecords([a,done])[0].state,'Complete');
assert.equal(currentRecords([a,done])[0].overdue,false);
assert.equal(currentRecords([{...a,overdue:false},{...a,state:'Expired'}])[0].overdue,true);
assert.equal(currentRecords([done,{...a,state:'Superseded'}]).length,1);
console.log('Checked all 27 workshop routes, 109 practice questions, 72 lab combinations, timer boundaries and renewal counts.');
