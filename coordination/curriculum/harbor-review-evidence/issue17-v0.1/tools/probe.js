const vm=require('vm');const fs=require('fs');const SRC=fs.readFileSync('/tmp/nq-engine.js','utf8');
let NOW=new Date('2026-12-01T15:00:00').getTime();const RD=Date;global.Date=class extends RD{constructor(...a){super(...(a.length?a:[NOW]))}static now(){return NOW}};
let STORE={};global.window=global;global.navigator={};global.localStorage={getItem:k=>k in STORE?STORE[k]:null,setItem:(k,v)=>{STORE[k]=String(v)},removeItem:k=>{delete STORE[k]}};
global.btoa=s=>Buffer.from(s,'binary').toString('base64');global.atob=s=>Buffer.from(s,'base64').toString('binary');
vm.runInThisContext(SRC);const NQ=window.NQ;NQ.start();
const out=(k,v)=>console.log(k.padEnd(58),JSON.stringify(v));
NQ.profiles.create('Probe','🐱');try{NQ.placement.dismiss()}catch(e){}
// 1. stop gating: can U05-S01 (live meaning) be started before U04 complete?
out('U05 stop unlocked at start',NQ.learn.stopStatus('NQ-00-U05').unlocked);
out('learn.start NQ-00-U05-S01 check (fresh)',NQ.learn.start('NQ-00-U05-S01','check').reason||'ok');
// 2. 8/10 pass bar on a non-human skill (U01-S01 keyGroup)
NQ.learn.markLearned('NQ-00-U01');
let r=NQ.learn.start('NQ-00-U01-S01','check');let id=r.roundId;let q=r.question,res;let n=0;
let missIdx=new Set([0,1]);let tried={};for(let i=0;i<60&&!res;i++){const g=q.group;const ok=g===2?61:66;const bad=g===2?66:61;const first=!tried[q.index];tried[q.index]=1;const v=(first&&missIdx.has(q.index))?bad:ok;const a=NQ.learn.answer(id,v);if(a.done)res=a.result;q=a.next}
out('U01-S01 check with 2 first-try misses',{correct:res.correct,total:res.total,pass:res.pass,state:res.stateAfter});
// 3. self-report reaches secure in 2 days (live U06-S01 'Choose one short task' == canonical 'Name C, D and E')
const s=NQ.learn.curriculum().skills.find(x=>x.id==='NQ-00-U02-S01');
NQ.learn.markLearned('NQ-00-U02');
for(let d=0;d<2;d++){const st=NQ.learn.start('NQ-00-U02-S01','check');out('start',st.reason||st.question&&st.question.type);const a=NQ.learn.answer(st.roundId,true);out('day '+d+' self-report U02-S01 check',a.result?{pass:a.result.pass,state:a.result.stateAfter}:a);NOW+=864e5}
// 4. placement sets secure
NQ.profiles.create('Placed','🐰');
out('place at NQ-00-U06',NQ.learn.place?NQ.learn.place('NQ-00-U06'):'n/a');
const st=NQ.learn.stopStatus('NQ-00-U05');out('after placement U05 skills',st.skills.map(x=>x.id.slice(-7)+':'+x.state));
NQ.profiles.create('Self','🐰');NQ.learn.place('NQ-00-U06');
// U06 stop is open now; its live skills are all 'self' type (canonical meanings: Name C/D/E, C-D-E patterns, Note values)
NQ.learn.markLearned('NQ-00-U06');
for(let d=0;d<2;d++){for(const sk of ['NQ-00-U06-S01','NQ-00-U06-S03']){const st=NQ.learn.start(sk,'check');const a=NQ.learn.answer(st.roundId,true);out('day '+d+' '+sk+' "I tried this" x1',a.result?{total:a.result.total,pass:a.result.pass,state:a.result.stateAfter}:a)}NOW+=864e5}
