const $=id=>document.getElementById(id);const json=v=>JSON.stringify(v,null,2);
async function api(path,opt={}){const r=await fetch(path,{headers:{'Content-Type':'application/json'},...opt});const j=await r.json();if(!r.ok)throw Error(j.detail||r.statusText);return j}
const post=(path,body)=>api(path,{method:'POST',body:body?json(body):undefined});
async function act(id,dest,fn){$(id).disabled=true;$(dest).textContent='처리 중입니다. 잠시 기다려 주세요.';try{const v=await fn();$(dest).textContent=json(v)}catch(e){$(dest).textContent='확인 필요: '+e.message}finally{$(id).disabled=false}}
function node(tag,value,cls){const e=document.createElement(tag);e.textContent=value;if(cls)e.className=cls;return e}
async function refresh(){const s=await api('/api/neo/status');$('vector-status').textContent=s.connected?'연결됨':'연결 안 됨';$('graph-status').textContent=s.connected?'연결됨':'연결 안 됨';$('vector-detail').textContent=s.connected?`규정 ${s.chunks}개 · 인덱스 ${s.index}`:s.message;$('graph-detail').textContent=s.connected?`활성 그래프 ${s.snapshot||'미반영'}`:s.message}
$('refresh').onclick=()=>refresh().catch(e=>$('rule-result').textContent=e.message);
$('extract').onclick=()=>act('extract','rule-result',async()=>{const a=await post('/api/rules/extract');const b=await api('/api/rules/preview');return {...a,example:b.sample}});
$('embed').onclick=()=>act('embed','rule-result',()=>post('/api/rules/embed'));
$('load-vector').onclick=()=>act('load-vector','rule-result',async()=>{const r=await post('/api/rules/load');await refresh();return r});
$('index').onclick=()=>act('index','rule-result',async()=>{const r=await post('/api/rules/index');await refresh();return r});
$('convert').onclick=()=>act('convert','convert-result',()=>post('/api/rdf/convert'));
$('shacl').onclick=()=>act('shacl','rdf-result',()=>api('/api/rdf/shacl'));

$('sparql').onclick=()=>act('sparql','rdf-result',()=>post('/api/rdf/sparql',{query:$('query').value}));
$('sync').onclick=()=>act('sync','rdf-result',async()=>{const r=await post('/api/graph/sync');await refresh();return r});
$('agent').onclick=()=>act('agent','agent-result',()=>post('/api/agent/run'));
$('compare').onclick=async()=>{let b=$('compare');b.disabled=true;$('compare-state').textContent='조회 중입니다.';try{const r=await api('/api/compare?scenario='+encodeURIComponent($('scenario').value));$('question').textContent='질문  |  '+r.question;const v=$('vector-result'),g=$('graph-result');v.replaceChildren();g.replaceChildren();v.classList.remove('muted');g.classList.remove('muted');v.append(node('p',r.vector.summary));for(const h of r.vector.hits){const card=node('div','','hit');card.append(node('strong',h.section),node('small',`${h.source} · 유사도 ${h.score.toFixed(3)} · 시행일 ${h.effective_date}`),node('p',h.text));v.append(card)}g.append(node('p',r.graph.summary));if(r.graph.note)g.append(node('p',r.graph.note,'muted'));const detail=document.createElement('details');detail.append(node('summary','조회된 그래프 근거 보기'),node('pre',json(r.graph.evidence)));g.append(detail);$('compare-state').textContent='조회 완료'}catch(e){$('compare-state').textContent='확인 필요: '+e.message}finally{b.disabled=false}};
api('/api/rdf/files').then(r=>$('query').value=r.query).catch(e=>$('rdf-result').textContent=e.message);refresh().catch(e=>$('rule-result').textContent=e.message);
