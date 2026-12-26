const el=(id)=>document.getElementById(id);
const make=(tag,cls,text)=>{const n=document.createElement(tag); if(cls)n.className=cls; if(text!==undefined)n.textContent=text; return n;};
let report, active=0, timer=null;
function selectStage(index){
  if(!report)return;
  active=index;
  [...el('stages').children].forEach((n,i)=>{n.classList.toggle('active',i===index);n.setAttribute('aria-pressed',String(i===index));});
  const stage=report.stages[index];
  el('stage-detail').replaceChildren(make('span','eyebrow',stage.name+' · '+stage.status),make('p','',stage.detail));
}
function runReplay(){
  if(!report||timer!==null)return;
  const btn=el('replay'); btn.disabled=true;btn.textContent='Playing recorded evidence…';
  const reduce=matchMedia('(prefers-reduced-motion: reduce)').matches;
  let i=0;selectStage(i);el('replay-status').textContent='Recorded stage 1 / '+report.stages.length;
  timer=setInterval(()=>{
    i++;
    if(i>=report.stages.length){
      clearInterval(timer);timer=null;btn.disabled=false;btn.textContent='▶ Replay recorded pipeline';el('replay-status').textContent='Recorded run complete';
    }else{selectStage(i);el('replay-status').textContent='Recorded stage '+(i+1)+' / '+report.stages.length;}
  },reduce?80:650);
}
function cell(test){
  const td=make('td');
  td.append(make('strong',test.passed?'success':'danger',test.passed?'PASS':'FAIL'),make('small','',test.actual+' / '+test.expected+' expected'));
  return td;
}
function render(r){
  report=r;
  if(r.mode!=='fixture'||!Array.isArray(r.tests?.baseline)||!Array.isArray(r.tests?.corrected)||r.status!=='draft_ready')throw Error('Invalid fixture');
  el('baseline').textContent=r.tests.baseline.filter(t=>!t.passed).length+'/'+r.tests.baseline.length;
  el('corrected').textContent=r.tests.corrected.filter(t=>t.passed).length+'/'+r.tests.corrected.length;
  el('decision').textContent='Draft ready';
  r.stages.forEach((s,i)=>{
    const btn=make('button','stage');
    btn.append(make('span','number',String(i+1).padStart(2,'0')),make('strong','',s.name),make('small',s.status==='review'?'review':'',s.status));
    btn.addEventListener('click',()=>{if(timer!==null){clearInterval(timer);timer=null;el('replay').disabled=false;el('replay').textContent='▶ Replay recorded pipeline';el('replay-status').textContent='Recorded run';}selectStage(i);});
    el('stages').append(btn);
  });
  selectStage(0);
  r.findings.forEach(f=>{
    const card=make('div','finding');card.append(make('strong','',f.severity+' · '+f.rule),make('h3','',f.file),make('p','',f.detail));el('findings').append(card);
  });
  r.tests.baseline.forEach((test,i)=>{const row=make('tr');row.append(make('td','',test.name),cell(test),cell(r.tests.corrected[i]));el('tests').append(row);});
  r.patch.split('\n').filter((v,i,a)=>i!==a.length-1||v!=='').forEach(line=>{
    const cls=line.startsWith('+++')||line.startsWith('---')||line.startsWith('@@')?'meta':line.startsWith('+')?'add':line.startsWith('-')?'del':'';
    el('diff').append(make('span','diffrow '+cls,line||' '));
  });
  el('pr-title').textContent=r.draft_pr.title;el('pr-body').textContent=r.draft_pr.body;
  el('replay').disabled=false;el('replay').addEventListener('click',runReplay);
}
fetch('fixture-report.json',{cache:'no-store'}).then(r=>{if(!r.ok)throw Error('report');return r.json();}).then(render).catch(()=>{el('error').hidden=false;el('stage-detail').querySelector('p').textContent='Report unavailable.';});
