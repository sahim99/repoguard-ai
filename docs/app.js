'use strict';
const el=id=>document.getElementById(id);
const make=(tag,cls,text)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(text!==undefined)n.textContent=text;return n;};
const text=(v,n=12000)=>typeof v==='string'&&v.length<=n;
const record=v=>v!==null&&typeof v==='object'&&!Array.isArray(v);
let report=null,active=0,timer=null,busy=false,online=false,downloadURL=null,execution='recorded';
const backendLabel=label=>el('backend-state').textContent=label;
function validate(r){
  if(!record(r)||!['fixture','public'].includes(r.mode)||!['draft_ready','needs_review'].includes(r.status)||!text(r.repository,180)||!text(r.coverage,500)||!Array.isArray(r.stages)||r.stages.length!==6||!r.stages.every(s=>record(s)&&text(s.name,100)&&text(s.status,40)&&text(s.detail,500))||!Array.isArray(r.findings)||r.findings.length>100||!r.findings.every(f=>record(f)&&text(f.rule,120)&&text(f.file,300)&&text(f.detail,1000)&&text(f.severity,40))||!record(r.draft_pr)||!text(r.draft_pr.title,300)||!text(r.draft_pr.body,3000))throw Error('Invalid report');
  if(r.mode==='fixture'){
    if(!record(r.tests)||!text(r.patch,12000)||!Array.isArray(r.tests.baseline)||!Array.isArray(r.tests.corrected)||r.tests.baseline.length<1||r.tests.baseline.length>100||r.tests.corrected.length!==r.tests.baseline.length)throw Error('Invalid fixture tests');
    const test=t=>record(t)&&text(t.name,200)&&Number.isFinite(t.expected)&&Number.isFinite(t.actual)&&typeof t.passed==='boolean'&&t.passed===(t.expected===t.actual);
    if(!r.tests.baseline.every(test)||!r.tests.corrected.every(test)||!r.tests.baseline.every((t,i)=>t.name===r.tests.corrected[i].name&&t.expected===r.tests.corrected[i].expected))throw Error('Test matrix mismatch');
    if(r.status==='draft_ready'&&(!r.tests.baseline.some(t=>!t.passed)||!r.tests.corrected.every(t=>t.passed)))throw Error('Invalid verified status');
  }else if(r.status!=='needs_review'||r.tests!==null||r.patch!==null)throw Error('Invalid metadata review');
  return r;
}
function stopReplay(){if(timer!==null){clearInterval(timer);timer=null;}el('replay').disabled=busy||!report;el('replay').textContent='▶ Replay evidence pipeline';}
function selectStage(index){if(!report||index<0||index>=report.stages.length)return;active=index;[...el('stages').children].forEach((n,i)=>{n.classList.toggle('active',i===index);n.setAttribute('aria-pressed',String(i===index));});const s=report.stages[index];el('stage-detail').replaceChildren(make('span','eyebrow',s.name+' · '+s.status),make('p','',s.detail));}
function runReplay(){if(!report||timer!==null||busy)return;const btn=el('replay');btn.disabled=true;btn.textContent='Playing evidence…';const reduce=matchMedia('(prefers-reduced-motion: reduce)').matches;let i=0;selectStage(0);el('replay-status').textContent='Stage 1 / 6';timer=setInterval(()=>{i++;if(i>=report.stages.length){stopReplay();el('replay-status').textContent='Replay complete';}else{selectStage(i);el('replay-status').textContent='Stage '+(i+1)+' / '+report.stages.length;}},reduce?80:650);}
function cell(t){const td=make('td');td.append(make('strong',t.passed?'success':'danger',t.passed?'PASS':'FAIL'),make('small','',t.actual+' / '+t.expected+' expected'));return td;}
function render(input,source='recorded'){
  const r=validate(input); // Validate everything before changing a visible report.
  stopReplay();report=r;execution=source;const fixture=r.mode==='fixture';
  el('baseline').textContent=fixture?r.tests.baseline.filter(t=>!t.passed).length+'/'+r.tests.baseline.length:'—';
  el('corrected').textContent=fixture?r.tests.corrected.filter(t=>t.passed).length+'/'+r.tests.corrected.length:'—';
  el('decision').textContent=r.status==='draft_ready'?'Draft ready':'Needs review';
  el('run-mode').textContent=source==='recorded'?'RECORDED RUN':'FRESH BACKEND RUN';
  el('scope-label').textContent=fixture?'SYNTHETIC FIXTURE · '+(source==='recorded'?'RECORDED EVIDENCE':'EXECUTED NOW'):'PUBLIC METADATA · OWNER-ALLOWLISTED';
  el('source').textContent='SOURCE · '+r.repository;
  el('finding-scope').textContent=r.coverage;
  el('replay-status').textContent=source==='recorded'?'Recorded report':source==='n8n-private-webhook'?'Private n8n execution':'Python worker execution';
  el('stages').replaceChildren();el('findings').replaceChildren();el('tests').replaceChildren();el('diff').replaceChildren();
  r.stages.forEach((s,i)=>{const btn=make('button','stage');btn.append(make('span','number',String(i+1).padStart(2,'0')),make('strong','',s.name),make('small',s.status==='review'?'review':'',s.status));btn.addEventListener('click',()=>{stopReplay();selectStage(i);});el('stages').append(btn);});
  selectStage(0);
  if(!r.findings.length)el('findings').append(make('p','subtle','No observations in this bounded scope. Not evidence of security.'));
  r.findings.forEach(f=>{const card=make('div','finding');card.append(make('strong','',f.severity+' · '+f.rule),make('h3','',f.file),make('p','',f.detail));el('findings').append(card);});
  if(fixture){r.tests.baseline.forEach((t,i)=>{const tr=make('tr');tr.append(make('td','',t.name),cell(t),cell(r.tests.corrected[i]));el('tests').append(tr);});el('patch-title').textContent='fixtures/billing.py · Unified diff';
    r.patch.split('\n').filter((v,i,a)=>i!==a.length-1||v!=='').forEach(line=>{const cls=line.startsWith('+++')||line.startsWith('---')||line.startsWith('@@')?'meta':line.startsWith('+')?'add':line.startsWith('-')?'del':'';el('diff').append(make('span','diffrow '+cls,line||' '));});
  }else{const tr=make('tr');const td=make('td','','No remote tests executed.');td.colSpan=3;tr.append(td);el('tests').append(tr);el('patch-title').textContent='Metadata review · No patch';el('diff').textContent='No repository code was executed or modified.';}
  el('pr-title').textContent=r.draft_pr.title;el('pr-body').textContent=r.draft_pr.body;
  if(downloadURL)URL.revokeObjectURL(downloadURL);
  downloadURL=URL.createObjectURL(new Blob([JSON.stringify({execution:source,report:r},null,2)],{type:'application/json'}));el('download').href=downloadURL;el('download').download='repoguard-report.json';
  el('replay').disabled=busy;el('error').hidden=true;
}
function setBusy(v){busy=v;el('run-now').disabled=v||!online;el('review-now').disabled=v||!online;el('replay').disabled=v||!report;}
async function liveRun(payload){
  if(busy||!online)return;stopReplay();setBusy(true);backendLabel('Executing bounded review…');
  const controller=new AbortController(),id=setTimeout(()=>controller.abort(),52000);
  try{const r=await fetch('api/run',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload),signal:controller.signal,cache:'no-store'});const b=await r.json();if(!r.ok||b.status!=='ok'||!['python-worker','n8n-private-webhook'].includes(b.execution))throw Error(text(b?.reason,200)?b.reason:'Review unavailable.');
    // Show the actual response, not a replay or fabricated progress timer.
    render(b.report,b.execution);backendLabel((b.execution==='n8n-private-webhook'?'Private n8n workflow':'Python worker')+' completed. '+b.elapsed_ms+' ms. No repository writes.');
  }catch(e){backendLabel('Run failed: '+(e.name==='AbortError'?'Timed out.':String(e.message||'Unavailable').slice(0,220))+' Previous report unchanged.');}
  finally{clearTimeout(id);setBusy(false);}
}
async function initialize(){
  try{const r=await fetch('fixture-report.json',{cache:'no-store'});if(!r.ok)throw Error();render(await r.json());}catch{el('error').hidden=false;el('stage-detail').querySelector('p').textContent='Report unavailable.';}
  try{const r=await fetch('api/health',{cache:'no-store',signal:AbortSignal.timeout(3000)});const b=await r.json();if(!r.ok||b.status!=='ok'||!['python-worker','n8n-private-webhook'].includes(b.configured_execution))throw Error();online=true;el('review-form').hidden=b.local_review!==true;backendLabel('Gateway ready · '+(b.configured_execution==='n8n-private-webhook'?'private n8n configured':'Python fixture execution')+'. Runner verified when a run completes.');}
  catch{online=false;backendLabel('Recorded demo only · backend not connected. Run locally or deploy the gateway to execute a fresh fixture.');}
  setBusy(false);
}
el('replay').addEventListener('click',runReplay);
el('run-now').addEventListener('click',()=>liveRun({mode:'fixture'}));
el('review-form').addEventListener('submit',e=>{e.preventDefault();liveRun({mode:'public',repository:el('repository').value.trim()});});
addEventListener('pagehide',()=>{if(downloadURL)URL.revokeObjectURL(downloadURL);});
initialize();
