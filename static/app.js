'use strict';
const $=id=>document.getElementById(id);
const sample={python:{code:`# Find the sum of the supplied integers.\ndef solve(nums):\n    total = 0\n    for n in nums:\n        total += n\n    return total\n\nnums = list(map(int, input().split()))\nprint(solve(nums))\n`,stdin:'1 4 2 8',expected:'15'},java:{code:`import java.util.Scanner;\n\npublic class Main {\n    public static void main(String[] args) {\n        Scanner sc = new Scanner(System.in);\n        int total = 0;\n        while (sc.hasNextInt()) {\n            total += sc.nextInt();\n        }\n        System.out.println(total);\n    }\n}\n`,stdin:'1 4 2 8',expected:'15'}};
let flagged=new Set(),language='python',lastRun=null,lastSignature='',reviewSignature='',busy=false,config={};
let drafts={};try{drafts=JSON.parse(localStorage.getItem('entor-drafts-v1')||'{}')||{};language=localStorage.getItem('entor-language-v1')==='java'?'java':'python';}catch(e){}
const signature=()=>JSON.stringify([language,$('code').value,$('stdin').value,$('checkTest').checked,$('expected').value]);
function save(){drafts[language]={code:$('code').value,stdin:$('stdin').value,expected:$('expected').value,check:$('checkTest').checked};try{localStorage.setItem('entor-drafts-v1',JSON.stringify(drafts));localStorage.setItem('entor-language-v1',language);$('saved').textContent='Saved locally';}catch(e){$('saved').textContent='Not saved';}}
function editorInfo(){const c=$('code');const count=c.value.split('\n').length;$('lines').replaceChildren(...Array.from({length:count},(_,i)=>el('span',flagged.has(i+1)?'flag':'',i+1)));$('lines').scrollTop=c.scrollTop;const a=c.value.slice(0,c.selectionStart).split('\n');$('cursor').textContent=`Ln ${a.length}, Col ${a[a.length-1].length+1}`;}
function changed(){if(flagged.size){flagged=new Set();}save();editorInfo();if(lastRun&&lastSignature!==signature()){hideExplain();$('runStatus').textContent='Stale';$('runStatus').className='status';$('testResult').hidden=true;}if(reviewSignature&&reviewSignature!==signature())$('reviewState').textContent='Code or test changed — review again';}
const AGENT_HINTS=['Finds bugs, runtime failures and missed edge cases','Weighs your approach and points out faster ones','Explains your solution and the habits behind better code'];
const cap=t=>{t=String(t||'');return t.charAt(0).toUpperCase()+t.slice(1);};
const lref=n=>el('span','lref','L'+n);
// All AI text is untrusted: build DOM nodes and set textContent only, never innerHTML.
const el=(tag,cls,text)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(text!==undefined&&text!==null)e.textContent=String(text);return e;};
const kids=(parent,...nodes)=>{parent.append(...nodes.filter(Boolean));return parent;};
const sevClass=s=>['low','medium','high'].includes(s)?s:'medium';
const stanceClass=s=>['agree','challenge','add'].includes(s)?s:'agree';
const AGENT_BY_PREFIX={D:'Debugger',O:'Optimizer',M:'Mentor'};
const plural=(n,word)=>n+' '+word+(n===1?'':'s');
const short=(t,n=90)=>{t=String(t||'');return t.length>n?t.slice(0,n-1)+'…':t;};
const side=(label,text)=>text?kids(el('span','side'),el('b','',label),document.createTextNode(text)):null;
// Finding ids (D1, O+1…) are internal; show reviewer names and the finding's text instead.
let findingIndex={};
function indexFindings(data){
  findingIndex={};
  (Array.isArray(data.round1)?data.round1:[]).forEach(a=>(a.findings||[]).forEach(f=>{findingIndex[f.id]={agent:a.name,f};}));
  flagged=new Set(Object.values(findingIndex).map(x=>Number(x.f.line)).filter(n=>Number.isInteger(n)&&n>0));
  (Array.isArray(data.debate)?data.debate:[]).forEach(d=>(d.stances||[]).forEach(s=>{if(s.stance==='add'&&s.finding){findingIndex[s.finding.id]={agent:d.name,f:s.finding};const n=Number(s.finding.line);if(Number.isInteger(n)&&n>0)flagged.add(n);}}));
}
function raisedBy(ids){
  if(!Array.isArray(ids))return null;
  const names=[...new Set(ids.map(i=>AGENT_BY_PREFIX[String(i)[0]]).filter(Boolean))];
  const lines=[...new Set(ids.map(i=>findingIndex[i]&&Number(findingIndex[i].f.line)).filter(n=>Number.isInteger(n)&&n>0))].sort((a,b)=>a-b);
  if(!names.length&&!lines.length)return null;
  return kids(el('span','who'),...lines.map(lref),names.length&&el('span','','Raised by '+names.join(', ')));
}
function aboutTarget(id){
  if(!id)return null;
  const x=findingIndex[id];
  return el('span','target',x?`On ${x.agent}’s point: “${short(x.f.issue)}”`:'On point '+id);
}
function findingCard(f){
  const s=sevClass(f.severity);
  const meta=typeof f.confidence==='number'?Math.round(f.confidence*100)+'% sure':'';
  return kids(el('div','finding sev-'+s),
    kids(el('div','finding-head'),el('span','sev-badge',cap(s)),f.line>0&&lref(f.line),meta&&el('span','meta',meta)),
    el('p','',f.issue),
    f.fix&&kids(el('p','finding-fix'),el('b','','Fix: '),document.createTextNode(f.fix)));
}
function renderVerdict(v){
  $('verdictSource').textContent=v.source==='ai'?'AI':'Rules';
  const list=k=>Array.isArray(v[k])?v[k]:[];
  const fixes=list('fix_list'),agreed=list('agreed_issues'),disputed=list('disputed_issues');
  const fixBox=kids(el('div','vblock'),el('h4','','Fix these, in order'));
  if(fixes.length){const ol=el('ol','fix-list');fixes.forEach(x=>ol.append(kids(el('li'),el('strong','',x.issue),x.fix&&el('span','fix-how',x.fix),raisedBy(x.ids))));fixBox.append(ol);}
  else fixBox.append(el('p','empty','Nothing to fix'));
  const disputeBox=kids(el('div','vblock'),el('h4','','Where reviewers disagree'+(disputed.length?` (${disputed.length})`:'')));
  if(disputed.length)disputed.forEach(x=>disputeBox.append(kids(el('div','dispute'),el('strong','',x.issue),side('For: ',x.for),side('Against: ',x.against))));
  else disputeBox.append(el('p','empty','No disagreements, the reviewers were on the same page'));
  let agreeBox=null;
  if(agreed.length){
    agreeBox=kids(el('details','vblock agreed'),el('summary','','All reviewers agreed on '+plural(agreed.length,'issue')));
    const ul=el('ul');agreed.forEach(x=>{const s=sevClass(x.severity);ul.append(kids(el('li'),el('span','sev-badge sev-'+s,cap(s)),document.createTextNode(' '+x.issue)));});
    agreeBox.append(ul);
  }
  $('verdict').replaceChildren(fixBox,kids(el('div','vrow'),disputeBox,agreeBox));
}
function renderDebate(debate){
  if(!Array.isArray(debate)||!debate.length){$('debateCounts').textContent='';$('debate').replaceChildren(el('p','muted small','No debate, it runs only when AI review is configured'));return;}
  const counts={agree:0,challenge:0,add:0};
  const cols=debate.map(d=>{
    const st=Array.isArray(d.stances)?d.stances:[];
    st.forEach(s=>counts[stanceClass(s.stance)]++);
    const col=kids(el('div','debate-col dc-'+String(d.name).toLowerCase().replace(/[^a-z]/g,'')),el('h4','',d.name+(d.source==='ai'?'':' · unavailable')));
    if(!st.length)return kids(col,el('p','muted small','No stances.'));
    // Challenges and new points matter most: show them in full. Agreements fold into one line.
    st.filter(s=>stanceClass(s.stance)!=='agree').forEach(s=>{
      const c=stanceClass(s.stance),reason=s.reason||(c==='challenge'?'(no reason given)':'');
      col.append(kids(el('div','stance st-box-'+c),el('span','stance-tag st-'+c,c==='add'?'New point':'Challenge'),aboutTarget(s.target),reason&&el('span','reason',reason),c==='add'&&s.finding&&findingCard(s.finding)));
    });
    const agrees=st.filter(s=>stanceClass(s.stance)==='agree');
    if(agrees.length){
      const det=kids(el('details','agrees'),el('summary','','Agrees with '+plural(agrees.length,'other point')));
      agrees.forEach(s=>det.append(kids(el('div','agree-item'),aboutTarget(s.target),s.reason&&el('span','reason',s.reason))));
      col.append(det);
    }
    return col;
  });
  $('debateCounts').textContent=`${plural(counts.challenge,'challenge')} · ${plural(counts.add,'new point')} · ${counts.agree} agree`;
  $('debate').replaceChildren(...cols);
}
function renderAgents(data){data.agents.forEach((a,i)=>{const box=$('agent'+i),r=Array.isArray(data.round1)?data.round1[i]:null;if(r&&Array.isArray(r.findings)&&r.findings.length){box.className='agent-content cards';box.replaceChildren(...r.findings.map(findingCard));}else{box.className='agent-content';box.textContent=a.text;}$('source'+i).className='source';$('source'+i).textContent=a.source==='ai'?'AI':'Rules';});editorInfo();}
function setAgents(text,source){const busyCls=source==='Working'?' loading':'';for(let i=0;i<3;i++){$('agent'+i).className='agent-content'+busyCls;$('source'+i).className='source'+busyCls;$('agent'+i).textContent=typeof text==='string'?text:text[i];$('source'+i).textContent=source;}}
function resetResults(){flagged=new Set();hideExplain();lastRun=null;lastSignature='';reviewSignature='';$('runStatus').textContent='Not run';$('runStatus').className='status';$('output').textContent='Output appears here after a run';$('runtime').textContent='Ready';$('testResult').hidden=true;$('reviewState').textContent='Awaiting code review';setAgents(AGENT_HINTS,'Idle');$('summary').textContent='Run a review to get a prioritized next step';$('verdictSource').textContent='Idle';$('verdict').replaceChildren();$('debateCounts').textContent='';$('debate').replaceChildren(el('p','muted small','The debate appears after an AI review'));}
function load(){const d=drafts[language]||sample[language];$('language').value=language;$('filename').textContent=language==='python'?'main.py':'Main.java';$('code').value=d.code;$('stdin').value=d.stdin;$('expected').value=d.expected;$('checkTest').checked=d.check!==false;$('expected').disabled=!$('checkTest').checked;resetResults();editorInfo();}
function accessCode(){const c=window.prompt('Enter the Entor project access code (from the deployment owner).');if(c!==null){try{sessionStorage.setItem('entor-access',c);}catch(e){}return c;}return '';}
async function api(path,data){let access='';try{access=sessionStorage.getItem('entor-access')||'';}catch(e){}if(config.protected&&!access)access=accessCode();const call=code=>fetch(path,{method:'POST',headers:{'Content-Type':'application/json','X-Entor-Code':code},body:JSON.stringify(data)});let r=await call(access);if(r.status===401){const retry=accessCode();if(retry)r=await call(retry);}const j=await r.json();if(!r.ok)throw new Error(j.error||'Request failed');return j;}
function label(id,t){$(id).querySelector('.label').textContent=t;}
function lock(v){busy=v;['run','review','explain','language','reset'].forEach(id=>$(id).disabled=v);$('code').readOnly=v;$('stdin').readOnly=v;$('expected').readOnly=v;$('checkTest').disabled=v;}
async function run(){if(busy)return;lock(true);label('run','Running…');$('runStatus').textContent='Running';$('runStatus').className='status';$('output').textContent='Executing your program…';$('testResult').hidden=true;hideExplain();lastRun=null;try{const r=await api('/api/run',{language,code:$('code').value,stdin:$('stdin').value,expected:$('checkTest').checked?$('expected').value:null});lastRun=r;lastSignature=signature();$('output').textContent=(r.stdout||'')+(r.stderr?(r.stdout?'\n\n':'')+'[stderr / diagnostic]\n'+r.stderr:'')||'(No output)';$('runStatus').textContent=cap(r.status.replaceAll('_',' '));$('runStatus').className='status '+(r.status==='ok'?'good':'bad');$('runtime').textContent=r.elapsed_ms==null?'Finished':r.elapsed_ms+' ms';$('explainRow').hidden=!(['compile_error','runtime_error','timeout'].includes(r.status)||r.test===false);if(r.test!==null&&r.test!==undefined){$('testResult').hidden=false;$('testResult').className='test-result '+(r.test?'good':'bad');$('testResult').textContent=r.test?'Passed · output matches expected':'Failed\nExpected: '+$('expected').value+'\nActual: '+r.stdout;}}catch(e){$('output').textContent=e.message;$('runStatus').textContent='Error';$('runStatus').className='status bad';}finally{lock(false);label('run','Run code');}}
function hideExplain(){$('explainRow').hidden=true;$('explanation').hidden=true;$('explanation').replaceChildren();}
const EXPLAIN_LABEL={compile_error:'Compile error',runtime_error:'Runtime error',timeout:'Timeout',wrong_output:'Wrong output'};
function renderExplanation(x,errorText){
  const box=$('explanation');
  if(!x){box.replaceChildren(el('p','ex-what',errorText||'Nothing to explain for this run'));box.hidden=false;return;}
  if(x.line>0){flagged.add(x.line);editorInfo();}
  const part=(title,text)=>text?kids(el('div','ex-part'),el('h5','',title),el('p','',text)):null;
  box.replaceChildren(...[
    kids(el('div','ex-head'),el('span','ex-type',x.error&&x.error!=='CompileError'?x.error:(EXPLAIN_LABEL[x.kind]||'Error')),x.line>0&&lref(x.line),el('span','source',x.source==='ai'?'AI':'Rules')),
    x.message&&el('p','ex-msg',x.message),
    el('p','ex-what',x.what),
    part('Why',x.why),part('Try this',x.hint),
    x.concept&&el('span','ex-concept','Concept · '+x.concept)].filter(Boolean));
  box.hidden=false;
}
async function explain(){if(busy||!lastRun||lastSignature!==signature())return;lock(true);label('explain','Explaining…');try{const r=await api('/api/explain',{language,code:$('code').value,run:{status:lastRun.status,stdout:lastRun.stdout||'',stderr:lastRun.stderr||'',test:lastRun.test},expected:$('checkTest').checked?$('expected').value:null});renderExplanation(r.explanation);}catch(e){renderExplanation(null,e.message);}finally{lock(false);label('explain','Explain error');}}
async function review(){if(busy)return;lock(true);label('review','Reviewing…');$('reviewState').textContent='Round 1 → debate → Nexus verdict (can take up to a minute)';setAgents('Analyzing…','Working');$('summary').textContent='Reviewers are finding issues, debating them, then Nexus will decide…';$('verdictSource').textContent='Working';$('verdict').replaceChildren();$('debateCounts').textContent='';$('debate').replaceChildren(el('p','muted small','Waiting for round 1…'));try{const data=await api('/api/review',{language,code:$('code').value,last_run:lastSignature===signature()?lastRun:null});indexFindings(data);renderAgents(data);$('summary').textContent=data.summary;if(data.verdict)renderVerdict(data.verdict);else{$('verdictSource').textContent='—';$('verdict').replaceChildren();}renderDebate(data.debate);$('reviewState').textContent=data.mode==='ai'?'AI review complete':data.mode==='mixed'?'Partial AI / fallback review':'Static review complete';reviewSignature=signature();}catch(e){setAgents('Review unavailable','Error');$('summary').textContent=e.message;$('verdictSource').textContent='Error';$('verdict').replaceChildren();$('debate').replaceChildren();$('reviewState').textContent='Review failed';}finally{lock(false);label('review','Review with agents');}}
$('language').addEventListener('change',()=>{save();language=$('language').value;load();save();});$('reset').addEventListener('click',()=>{if(confirm('Replace this language’s code and test with the sample?')){drafts[language]={...sample[language]};load();save();}});$('code').addEventListener('input',changed);['click','keyup','select','scroll'].forEach(e=>$('code').addEventListener(e,editorInfo));$('stdin').addEventListener('input',changed);$('expected').addEventListener('input',changed);$('checkTest').addEventListener('change',()=>{$('expected').disabled=!$('checkTest').checked;changed();});$('code').addEventListener('keydown',e=>{if(e.key==='Tab'&&!busy){e.preventDefault();const c=$('code');c.setRangeText('    ',c.selectionStart,c.selectionEnd,'end');changed();}});document.addEventListener('keydown',e=>{if((e.ctrlKey||e.metaKey)&&e.key==='Enter'){e.preventDefault();run();}});$('run').addEventListener('click',run);$('review').addEventListener('click',review);$('explain').addEventListener('click',explain);$('copy').addEventListener('click',async()=>{try{await navigator.clipboard.writeText($('code').value);$('copy').textContent='Copied';setTimeout(()=>$('copy').textContent='Copy',1000);}catch(e){$('code').select();}});$('access').addEventListener('click',accessCode);
load();fetch('/api/status').then(r=>r.json()).then(c=>{config=c;$('connection').className='conn online';$('connectionText').textContent='Backend online';$('access').hidden=!c.protected;$('reviewMode').textContent=c.ai?'AI reviews configured':'Rule-based review · no API key';$('runnerNote').textContent=c.runner==='local'?'Local execution · trusted code only'+(c.java?' · Java ready':' · Java JDK missing'):c.runner==='judge0'?(c.remote_configured?'Remote Judge0 execution · code sent to provider':'Remote runner not configured · set JUDGE0_URL'):'Execution disabled · configure a remote runner';}).catch(()=>{$('connection').className='conn offline';$('connectionText').textContent='Backend offline';$('reviewMode').textContent='Backend unavailable';$('runnerNote').textContent='Start the backend and reload this page';});
