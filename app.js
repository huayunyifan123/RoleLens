'use strict';
const $=id=>document.getElementById(id), E=window.RoleLens;
const html=s=>String(s??'').replace(/[&<>"']/g,x=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[x]));
const paths={
  edit:'M14 5l5 5 M4 20l5-1L21 7l-5-5L4 14Z',
  arrow:'M4 12h16m-7-7 7 7-7 7',
  down:'M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4',
  right:'m9 5 7 7-7 7',
  file:'M5 2h9l5 5v15H5ZM14 2v6h5M9 12h6M9 16h5',
  list:'M8 5h13M8 12h13M8 19h13M3 5h.5M3 12h.5M3 19h.5',
  aim:'M20 12a8 8 0 1 1-8-8 M16 12a4 4 0 1 1-4-4 M12 12l9-9 M17 3v4h4',
  spark:'M10 4l2.5 7L19 13l-6.5 2L10 22l-2-7-6-2 6-2ZM19 2v5M16.5 4.5h5',
  chat:'M3 4h18v13H9l-6 4ZM7 9h10M7 13h7',
  check:'M4 12l5 5L20 6'
};
const icon=k=>'<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+paths[k]+'"/></svg>';
const tag=(level,text=E.levels[level])=>'<span class="badge s'+level+'"><i></i>'+html(text)+'</span>';
const local=location.origin==='http://127.0.0.1:8787';
let ai=false, state, seq=0, noticeTimer;
function toast(t){$('notice').textContent=t;$('notice').hidden=false;clearTimeout(noticeTimer);noticeTimer=setTimeout(()=>$('notice').hidden=true,4200)}
function setup(values,demo){
  const report=E.analyze(values.cv,values.jd,values.extra);
  seq++;
  state={...values,demo,report,tab:0,filter:-1,focus:report.items.find(i=>i.level!==2&&!i.extra)||report.items[0],
    drafts:new Map(),chosen:new Set(),edits:new Map(),line:0,answers:new Map(),rounds:[],q:0,completed:false};
  draw();
}
function goto(n){
  seq++;state.tab=n;
  if(n===2&&!state.rounds.length)state.rounds=E.plan(state.report,state.focus);
  draw();window.scrollTo(0,0);
}
function draw(){
  const s=state;
  $('kind').textContent=s.demo?'演示数据':'我的资料';
  $('phase').textContent=['对照岗位与简历原文','逐条检查，确认后采纳','按岗位要求进行练习'][s.tab];
  $('role').textContent=s.title;
  document.querySelectorAll('[data-tab]').forEach(b=>{
    b.classList.toggle('current',+b.dataset.tab===s.tab);
    if(+b.dataset.tab===s.tab)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current');
  });
  $('start').innerHTML=s.tab===2?'查看对照'+icon('arrow'):(s.rounds.length?'继续面试':'开始面试')+icon('arrow');
  $('screen').innerHTML=[compare,polish,interview][s.tab]();
  if(s.tab===1&&$('draft'))checkDraft();
}
function compare(){
  let {report:r,focus:f,filter}=state;
  const colors=['#a7bec6','#ffbf70','#ccf180'];
  const counts=[2,1,0].map(i=>'<div><b>'+r.counts[i]+'</b><label><i style="background:'+colors[i]+'"></i>'+E.levels[i]+'</label></div>').join('');
  const bars=[2,1,0].filter(i=>r.counts[i]).map(i=>'<span style="flex:'+r.counts[i]+';background:'+colors[i]+'"></span>').join('');
  const tabs=[-1,2,1,0].map(i=>'<button data-filter="'+i+'" class="'+(filter===i?'active':'')+'" aria-pressed="'+(filter===i)+'" '+(r.counts[i]===0?'disabled':'')+'>'+(i===-1?'全部 '+r.total:E.levels[i]+' '+r.counts[i])+'</button>').join('');
  const rows=r.items.filter(i=>filter===-1||i.level===filter).map(i=>'<button data-focus="'+i.id+'" class="item '+(f===i?'active':'')+'" aria-pressed="'+(f===i)+'"><strong>'+html(i.name)+'</strong><small>'+(i.extra?'加分项':'常规项')+'</small>'+tag(i.level)+icon('right')+'</button>').join('');
  const lines=Array.from({length:17},(_,i)=>'<ellipse cx="155" cy="153" rx="'+(58+i*6)+'" ry="'+(110+i*5)+'" transform="rotate('+(30+i*3)+' 155 153)"/>').join('');
  return '<section class="stats"><svg class="topo" aria-hidden="true" width="285" height="300" fill="none" stroke="#79b9a3" stroke-width=".8">'+lines+'</svg>'+
    '<div class="metric"><div class="ring"><svg viewBox="0 0 120 120" width="100%" height="100%" fill="none" stroke-width="9"><circle cx="60" cy="60" r="53" stroke="#ffffff28"/><circle cx="60" cy="60" r="53" stroke="#d7f58a" pathLength="100" stroke-dasharray="'+r.percent+' 100" stroke-linecap="'+(r.percent?'round':'butt')+'"/></svg><b>'+r.percent+'%</b></div>'+
    '<div><h2>实践描述覆盖率</h2><p>识别到 '+r.total+' 项要求，其中 '+r.counts[2]+' 项有实践描述。包含加分项，仅供自查。</p></div></div>'+
    '<div class="statdata"><div class="numbers">'+counts+'</div><div class="bar">'+bars+'</div></div></section>'+
    '<div class="grid"><section class="card"><div class="pad"><div class="between"><h2 class="paneltitle">'+icon('list')+'岗位要求</h2><span class="pill">共 '+r.total+' 项</span></div><div class="tabs">'+tabs+'</div></div>'+rows+'</section>'+
    '<section class="card side pad" id="detail"><div class="paneltitle">'+icon('aim')+'<strong>对照详情</strong></div><div class="between"><h2>'+html(f.name)+'</h2>'+tag(f.level)+'</div>'+
    '<div class="label">岗位原文'+(f.jobLine?' · 第 '+f.jobLine+' 行':'')+'</div><p>'+html(f.jd)+'</p>'+
    '<div class="label">'+icon('file')+'简历依据</div>'+
    (f.evidence.length?f.evidence.slice(0,3).map(l=>'<blockquote><small>第 '+l.no+' 行</small><br>'+html(l.text)+'</blockquote>').join(''):'<p>未检索到肯定描述。检查简称或换一种写法后重新分析。</p>')+
    '<div class="suggest"><strong>'+icon('spark')+'修改建议</strong><p>'+html(E.advice(f))+'</p></div>'+
    '<div class="actions"><button class="outline grow" data-act="polish">打磨原文</button><button class="primary grow" data-act="practice">练习这一项'+icon('arrow')+'</button></div>'+
    '<details><summary>如何判断？</summary><p>匹配技术词和别名，排除部分否定表述。同句出现操作动词、且没有学习意向等弱信号时，标为有实践描述。复杂句、同一行多项技术和 PDF 换行可能误判，请核对原文。建议一行一条经历。</p></details></section></div>';
}
function sourceLines(){
  const map=new Map();
  for(const r of state.report.items)for(const l of r.evidence){
    if(!map.has(l.no))map.set(l.no,{...l,keys:[]});
    map.get(l.no).keys.push(r);
  }
  return [...map.values()].sort((a,b)=>a.no-b.no);
}
function currentLine(){return sourceLines().find(l=>l.no===state.line)||sourceLines()[0]}
function polish(){
  const s=state, lines=sourceLines(),l=currentLine();
  if(!l)return '<div class="card pad"><h2>还没有可以打磨的相关原文</h2><p>请先添加真实经历，或练习岗位要求。系统不会凭空生成项目经验。</p><button data-act="input" class="primary">编辑资料</button></div>';
  s.line=l.no;
  const a=s.edits.get(l.no);
  return '<div class="grid work"><aside class="card pad"><h2>选一条经历</h2><small>已采纳 '+s.chosen.size+' 条 · 共 '+lines.length+' 条关联原文</small><div class="queue">'+
    lines.map(v=>'<button data-line="'+v.no+'" class="'+(v.no===l.no?'current':'')+'"><small>第 '+v.no+' 行'+(s.chosen.has(v.no)?' · 已采纳':'')+'</small>'+html(v.text.slice(0,62))+(v.text.length>62?'…':'')+'</button>').join('')+'</div><button class="outline" data-act="export">导出修改结果</button></aside>'+
    '<section class="card pad"><h2>让经历有据可查</h2><div class="signals">'+l.keys.map(r=>tag(r.level,r.name)).join('')+'</div><blockquote>'+html(l.text)+'</blockquote>'+
    '<div class="suggest"><strong>'+icon('spark')+'打磨方向</strong><p>'+html(E.advice(l.keys[0]))+'</p><p>可以按「要解决的问题 → 你的动作 → 如何验证」组织。不要填入未经确认的结果。</p></div>'+
    '<label for="draft">修改草稿</label><textarea id="draft" maxlength="4000">'+html(s.drafts.get(l.no)??l.text)+'</textarea>'+
    '<div id="risk" class="error" role="status"></div><div class="actions"><button data-act="adopt" class="primary">采纳本条</button><button data-act="resetline" class="outline">恢复原句</button><button data-act="rewrite" class="light">'+icon('spark')+'模型改写建议</button></div>'+
    '<small>采纳仅影响导出的简历。对照结果和面试始终使用原文。</small>'+agentBox(a,true)+'</section></div>';
}
function checkDraft(){
  const l=currentLine(),problems=E.warnings(l.text,$('draft').value);
  $('risk').textContent=problems.length?'请核实新增内容：'+problems.join('、')+'。':'';
}
function agentBox(a,rewrite=false){
  if(!a)return '';
  if(a.error)return '<div class="suggest">'+html(a.error)+'</div>';
  const warnings=rewrite?E.warnings(currentLine().text,a.output):[];
  const keep=rewrite&&a.trace.includes('保留原句');
  const label=a.trace.includes('规则追问')?'规则追问':'本机模型建议 · 需自行核实';
  return '<div class="feedback"><strong>'+label+'</strong><pre>'+html(a.output)+'</pre>'+
    (keep?'<p>建议保留原句。需要更具体时，请手动补充已核实的细节。</p>':rewrite?(warnings.length?'<p class="error">建议中可能新增了 '+html(warnings.join('、'))+'。请对照原文手动校正。</p>':'<button class="link" data-act="usedraft">放入草稿，继续检查</button>'):'')+
    '<details><summary>查看工具调用</summary><small>'+html(a.trace.join(' → '))+'</small></details></div>';
}
function getTurn(){
  const s=state,r=s.rounds[s.q];
  if(!s.answers.has(r.id))s.answers.set(r.id,{text:'',feedback:null,ai:null});
  return s.answers.get(r.id);
}
function followups(a){
  const rows=a.followups||[], n=rows.length;
  const history=rows.map((row,i)=>'<details><summary>补充回答 '+(i+1)+' · '+html(row.focus)+'</summary><blockquote>'+html(row.question)+'</blockquote><pre>'+html(row.reply)+'</pre><button class="link" data-prune="'+i+'">删除这条补充</button></details>').join('');
  if(!a.feedback)return '<div class="answer-history">'+history+'</div>';
  const active=a.ai||a.feedback;
  const box=n>=5?'':'<label for="supplement">第 '+(n+1)+' 次补充 · '+html(active.focus)+'</label><textarea id="supplement" rows="3" maxlength="1800" placeholder="补充你的做法、实际结果或局限…">'+html(a.note||'')+'</textarea>'+
    '<button class="outline" data-act="record">保存补充回答</button><small>保存后更新结构反馈。每题最多补充 5 次，刷新前请导出。</small>';
  return '<div class="follow">'+box+history+'</div>';
}
function progressText(a){
  const n=a.followups?.length||0;
  if(!n||!a.feedback)return '';
  const gained=a.feedback.gained;
  return '已补充 '+n+' / 5 次 · '+(gained.length?'比初答多提到'+gained.join('、'):'暂未识别出新的结构要点');
}
function projectPanel(s,r,a){
  const k=s.kb;
  const source=a.custom?.source;
  return (source?'<div class="suggest"><strong>本题依据 · '+html(source.ref)+'</strong><pre style="white-space:pre-wrap;overflow-wrap:anywhere">'+html(source.body)+'</pre><small>请核对题目与原文。资料不代表个人经历。</small></div>':'')+
    '<details class="suggest" '+(k?.open?'open':'')+'><summary>项目知识库 · NoteTrace</summary>'+
    '<p>按岗位技能查找项目依据，或试试内置源码。仅使用可分享的材料，文件内容会作为文本读取。</p>'+
    '<label for="kbfile">导入项目文件（文本 256 KB，本机服务另支持 PDF / DOCX 5 MB）</label><input id="kbfile" type="file" style="max-width:100%" accept=".md,.txt,.py,.js,.ts,.pdf,.docx">'+
    (document.querySelector('meta[name="team"]')?'<div class="actions"><button class="outline" data-act="teamsave">保存到账号（覆盖旧项目）</button><button class="outline" data-act="teamload">读取我的项目</button><button class="outline" data-act="teamdelete">删除账号副本</button></div><small>项目保存在本机 Docker 数据卷，每账号一份。清除页面不会删除副本。</small>':'')+
    Hybrid.selector(k?.mode)+'<p>'+html(k?.name||'未加载文件')+'</p><label for="kbquery">检索词</label><input id="kbquery" maxlength="80" value="'+html(k?.query??r.name)+'">'+
    '<div class="actions"><button class="outline" data-act="samplekb">试用 BM25 源码</button><button class="primary" data-act="findkb">检索原文</button></div>'+
    (local&&k?'<button class="outline" data-act="deepkb">语义检索与重排</button><small> 本机 BGE · 启用后向量缓存在磁盘，清除页面不会删除索引。模型准备与清理见 SEMANTIC.md，最多 256 段。</small>':'')+
    '<div id="kbresults" aria-live="polite">'+(k?.result||'')+'</div></details>';
}
function searchProject(s){
  const k=s.kb;
  if(!k){toast('请先导入文件或试用源码。');return}
  seq++;
  k.open=true;k.query=$('kbquery').value.trim();
  k.mode=$('ranking').value;
  k.hits=k.search(k.query,3,k.mode).map(h=>({body:h.body,ref:h.name+' · '+h.title+' L'+h.start+'–'+h.end+' · '+Hybrid.modes[k.mode]+' · '+Hybrid.explain(h)}));
  renderProject(k);
}
async function semanticProject(s){
  const k=s.kb,query=$('kbquery').value.trim();
  if(!query||k.parts.length>256){toast('请输入查询，资料不能超过 256 段。');return}
  const id=++seq;
  k.query=query;k.hits=[];k.result='';
  $('kbresults').textContent='本机 BGE 正在编码和重排…';
  try{
    const {hits}=await request('/api/semantic',{query,docs:k.parts.map(p=>p.title.slice(0,160)+' '+p.body)});
    if(id!==seq)return;
    k.hits=hits.map(h=>{
      const p=k.parts[h.id];
      return {body:p.body,ref:p.name+' · '+p.title+' L'+p.start+'–'+p.end+
        ' · BGE '+h.cos.toFixed(3)+' · RRF '+h.rrf.toFixed(5)+' · 重排 '+h.logit.toFixed(2)};
    });
    renderProject(k);
  }catch(e){if(id===seq)$('kbresults').textContent=e.message}
}
function renderProject(k){
  k.result=k.hits.length?k.hits.map((h,i)=>'<details><summary>['+(i+1)+'] '+html(h.ref)+'</summary><pre style="white-space:pre-wrap;overflow-wrap:anywhere">'+html(h.body)+'</pre></details>').join('')+
    '<div class="actions"><button class="outline" data-act="readkb">用首段练习</button><button class="primary" data-act="askkb">模型依据原文出题</button></div><small>模型仅接收命中的正文片段和岗位信息。替换当前题目后可继续追问。</small>':
    '<p>没有匹配原文。请换一个技术词，当前题目保留。</p>';
  draw();
}
function loadProject(s,name,raw,query){
  const nt=window.NoteTrace;
  const parts=nt.split(name,raw);
  s.kb={name,raw,parts,search:Hybrid.build(nt,parts)};
  $('kbquery').value=query;
  searchProject(s);
}
async function projectTurn(s,useModel){
  const hits=s.kb?.hits;
  if(!hits?.length)return;
  if(useModel&&(!local||!ai)){openHelp();return}
  const a=getTurn(),r=s.rounds[s.q];
  if((a.text.trim()||a.note?.trim()||a.followups?.length)&&!confirm('替换本题并清空本题的作答和补充？'))return;
  const id=++seq;
  try{
    if(useModel)toast('正在依据项目资料出题…');
    const res=useModel?await request('/api/agent',{mode:'question',skill:r.name,job:r.jd.slice(0,600),sources:hits.map(h=>h.body)}):
      {source:1,output:'结合下方原文，这段实现解决什么问题？你会用哪组输入验证它？',trace:['规则出题','NoteTrace 检索']};
    if(id!==seq)return;
    const source=hits[res.source-1];
    if(!source)throw Error('未能核对引用，保留原题。');
    s.kb.open=false;
    s.answers.set(r.id,{text:'',custom:{...res,source}});
    draw();
  }catch(e){if(id===seq)toast(e.message)}
}
function interview(){
  const s=state,r=s.rounds[s.q],a=getTurn(),done=[...s.answers.values()].filter(v=>v.feedback).length;
  const question=E.guide(r)[0];
  const list=s.rounds.map((v,i)=>'<button class="'+(s.q===i&&!s.completed?'current':'')+'" data-question="'+i+'"><small>第 '+(i+1)+' 题 · '+(s.answers.get(v.id)?.feedback?'已复盘':'待作答')+'</small><strong>'+html(v.name)+'</strong></button>').join('');
  const left='<aside class="card pad"><div class="between"><h2>岗位模拟面试</h2><small>'+done+' / '+s.rounds.length+'</small></div><div class="steps">'+s.rounds.map(v=>'<span class="'+(s.answers.get(v.id)?.feedback?'on':'')+'"></span>').join('')+'</div><div class="queue">'+list+'</div><button data-act="finish" class="outline">本轮复盘</button></aside>';
  if(s.completed){
    const missing=new Map();
    for(const v of s.answers.values())if(v.feedback)for(const x of v.feedback.points)if(!x.seen)missing.set(x.name,(missing.get(x.name)||0)+1);
    return '<div class="grid work">'+left+'<section class="card pad"><h2>本轮完成 '+done+' / '+s.rounds.length+' 题</h2><p class="muted">检查回答结构，不对录用机会或技术正确性打分。</p>'+
      (done?'<div class="suggest"><h3>建议补充</h3><p>'+([...missing].map(([k,n])=>n+' 题缺少「'+k+'」提示词').join('，')||'结构提示齐全，再检查数据来源和技术细节。')+'</p></div>':'<p>选择左侧题目作答，提交后可查看结构反馈。</p>')+
      s.rounds.map((v,i)=>{
        const a=s.answers.get(v.id);
        return '<hr><p><b>'+html(v.name)+'</b></p>'+(a?.followups?.length?'<small>'+html(progressText(a))+'</small>':'')+
          '<p>'+html(a?.ai?.follow||a?.feedback?.follow||'尚未完成')+'</p><button class="link" data-question="'+i+'">回到此题</button>';
      }).join('')+
      '<div class="actions"><button class="primary" data-act="export">导出复盘</button><button class="outline" data-act="restart">重新练习</button></div></section></div>';
  }
  const n=a.followups?.length||0;
  const feedback=a.feedback?'<div class="feedback"><strong>结构反馈</strong><div class="signals">'+a.feedback.points.map(v=>tag(v.seen?2:1,(v.seen?'已提及':'可补充')+' · '+v.name)).join('')+'</div>'+
    (n?'<p role="status">'+html(progressText(a))+'</p>':'')+
    (!a.ai?'<p>'+html(a.feedback.follow)+'</p>':'')+'<small>按关键词判断，不能代替技术核验。</small></div>':'';
  const ask=n>=5?'':'<button class="outline" data-act="feedback">'+(n?'追问最新补充':'模型追问')+'</button>';
  return '<div class="grid work">'+left+'<section class="card pad"><div class="between">'+tag(r.level,r.name)+'<small>第 '+(s.q+1)+' 题</small></div>'+
    '<p class="question">'+html(a.custom?.output||question)+'</p>'+
    (a.custom?'<small>'+(a.custom.trace.includes('规则出题')?'规则出题':'本机模型出题')+' · '+html(a.custom.trace.join(' → '))+'</small>':'<button data-act="question" class="link">'+icon('spark')+'本机模型定制题目</button>')+
    projectPanel(s,r,a)+
    '<details><summary>岗位原文和答题思路</summary><blockquote>'+html(r.jd)+'</blockquote><p>'+html(E.guide(r)[1])+'</p></details>'+
    '<label for="answer">你的回答</label><textarea id="answer" maxlength="3000" placeholder="说清场景、你做的事、验证方法，以及还没解决的限制。">'+html(a.text)+'</textarea>'+
    '<div class="actions"><button class="primary" data-act="review">检查回答</button>'+ask+'<button class="link" data-act="next">'+(s.q===s.rounds.length-1?'本轮复盘':'下一题')+icon('arrow')+'</button></div>'+
    feedback+agentBox(a.ai)+followups(a)+'</section></div>';
}
function openInputs(){
  for(const k of ['title','jd','cv','extra'])$(k).value=state?.[k]||'';
  $('err').textContent='';$('inputs').showModal();
}
async function modelStatus(){
  if(!local)return;
  const detail=$('modelinfo');
  let caption='服务未连接',message='无法连接 RoleLens。请重新启动本机服务。';
  ai=false;
  try{
    const response=await fetch('/api/status',{cache:'no-store',signal:AbortSignal.timeout(6500)});
    if(!response.ok)throw Error();
    const status=await response.json();
    ai=status.ready===true;
    caption=ai?'本机模型在线':status.service?'模型待下载':'Ollama 未连接';
    message=ai?status.model+' 已安装，可进行本机推理。首次回答需要加载模型。':
      status.service?'Ollama 已连接，缺少本地模型 '+status.model+'。运行 RoleLens-AI.cmd 下载并自检。':
      '暂未连接到本机 Ollama。请在解压后的目录中双击 RoleLens-AI.cmd。安装完成后点击下方按钮重新检测，本页的作答会保留。';
  }catch{}
  $('local').querySelector('span').textContent=caption;
  $('local').setAttribute('aria-label',caption+'，查看使用说明');
  $('local').querySelector('i').style.background=ai?'#42a387':'#bd7b11';
  if(detail&&detail.isConnected)detail.textContent=message;
}
function openHelp(){
  $('guide').innerHTML='<p>① 在“编辑资料”中粘贴简历和岗位描述，或导入纯文本。演示使用虚构资料。</p><p>② 选择岗位要求，检查对应简历行；修改后点击采纳，随后导出文本。简历原文件不会被改写。</p><p>③ 练习最多五道题。结构反馈只识别表达信号，请自己核对技术结论。</p><hr>'+
    (local?'<p>当前运行于本机 Python 服务。PDF / DOCX 仅在本机解析。点击模型功能时，只将选中的岗位句、相关经历或本题回答传给本机 Ollama。请使用可信的本地模型，不要输入密钥。</p>':'<p>本页使用离线规则。若需要 PDF / DOCX 或模型功能，下载完整源码，按 README 启动 Python 服务，然后打开 http://127.0.0.1:8787 。</p>')+
    '<p>页面不会自动保存或投递简历。导出的文件由你管理；使用第三方浏览器扩展或开启模型日志时请留意隐私。</p>';
  if(local){
    $('guide').insertAdjacentHTML('afterbegin','<div class="suggest"><strong>本机模型状态</strong><p id="modelinfo" role="status">正在检测…</p><button class="outline" id="refreshmodel">重新检测模型</button></div>');
    $('refreshmodel').onclick=modelStatus;
    modelStatus();
  }
  if(!$('help').open)$('help').showModal();
}
function resume(){
  return state.cv.replace(/\r\n?/g,'\n').split('\n').map((l,i)=>state.chosen.has(i+1)?state.drafts.get(i+1):l).join('\n');
}
function reportText(){
  const s=state,r=s.report;
  const out=['# '+s.title+' · 求职复盘',s.demo?'虚构示例':'个人练习','## 岗位对照',
    '含加分项共 '+r.total+' 项，有实践描述 '+r.counts[2]+' 项。仅提及 '+r.counts[1]+' 项，未找到 '+r.counts[0]+' 项。规则匹配仅供核对。'];
  for(const v of r.items)out.push('### '+v.name+' · '+E.levels[v.level]+(v.extra?'（加分）':''),v.jd,
    ...v.evidence.slice(0,3).map(l=>'第 '+l.no+' 行：'+l.text),E.advice(v));
  out.push('## 简历改动');
  for(const [n,v] of s.drafts)out.push('第 '+n+' 行 · '+(s.chosen.has(n)?'已采纳':'未采纳')+'：'+v);
  out.push('## 面试练习');
  for(const v of s.rounds){
    const a=s.answers.get(v.id);
    out.push('### '+v.name,a?.custom?.output||E.guide(v)[0],a?.text||'未作答',E.guide(v)[1]);
    for(const [i,item] of (a?.followups||[]).entries())out.push('第 '+(i+1)+' 次补充 · '+item.focus,item.question,'补充回答：'+item.reply);
    if(a?.followups?.length&&a.feedback)out.push(progressText(a));
    if(a?.custom?.source)out.push('项目依据 · '+a.custom.source.ref,a.custom.source.body);
    if(a?.ai?.output)out.push('下一条追问（待核实）：'+a.ai.output);
    else if(a?.feedback)out.push(a.feedback.follow);
    if(a?.note?.trim())out.push('补充草稿：'+a.note.trim());
  }
  return out.join('\n\n');
}
function download(name,text){
  const a=document.createElement('a');
  a.href=URL.createObjectURL(new Blob(['\uFEFF',text],{type:'text/plain;charset=utf-8'}));a.download=name;
  a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000);
}
async function request(path,body){
  const controller=new AbortController(), timer=setTimeout(()=>controller.abort(),125000);
  try{
    const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),signal:controller.signal});
    const data=await r.json();if(!r.ok||data.error)throw Error(data.error||'服务暂不可用。');return data;
  }finally{clearTimeout(timer)}
}
async function agent(mode,button){
  if(!local){openHelp();return}
  const s=state,l=mode==='rewrite'?currentLine():null,r=l?l.keys[0]:s.rounds[s.q],a=l?null:getTurn();
  if(l&&l.text.length>1200){toast('原文超过 1200 字，请分行或手动打磨，避免截断后覆盖内容。');return}
  if(mode==='feedback'&&a.note?.trim()){toast('请先保存补充回答，再切换追问。');return}
  if(mode==='feedback'&&!a.text.trim()){toast('请先写一段回答。');return}
  if(mode==='question'&&(a.text.trim()||a.followups?.length||a.note?.trim())&&!confirm('换题将清除本题回答和补充记录，继续吗？'))return;
  if(!ai){openHelp();return}
  const context=mode==='feedback'?E.practiceContext(a,a.custom?.output||E.guide(r)[0]):{};
  const version=++seq;
  button.disabled=true;button.textContent='正在请求本机模型…';
  try{
    const res=await request('/api/agent',{mode,skill:r.name,job:r.jd.slice(0,600),evidence:(l?.text||r.evidence[0]?.text||'').slice(0,1200),
      ...context,hint:E.guide(r)[1]});
    if(version!==seq)return;
    if(l)s.edits.set(l.no,res);
    else if(mode==='question')Object.assign(a,{text:'',feedback:null,ai:null,note:'',followups:[],custom:res});
    else if(!res.focus||!res.follow||context.used_focus.includes(res.focus)){
      toast('追问记录不匹配，请重新启动最新版 RoleLens 服务。')
    }else{a.ai=res;a.feedback=E.reviewTurn(a,r)}
  }catch(e){if(version===seq){toast(e.name==='AbortError'?'模型超时。请稍后重试。':e.message);modelStatus()}}
  finally{if(version===seq)draw();
    else if(button.isConnected){
      button.disabled=false;
      button.textContent={question:'本机模型定制题目',feedback:a?.followups?.length?'追问最新补充':'模型追问',rewrite:'模型改写建议'}[mode];
    }}
}
function action(key,b){
  const s=state;
  if(key==='samplekb')loadProject(s,'NoteTrace/search.js',window.NoteTrace.demo,'BM25');
  else if(['teamsave','teamload','teamdelete'].includes(key)){
    const op=key.slice(4);
    if(op==='save'&&!s.kb){toast('请先加载项目');return}
    if(op==='delete'&&!confirm('删除当前账号保存的项目副本？'))return;
    const id=++seq,query=$('kbquery').value;
    request('/api/project',op==='save'?{op,name:s.kb.name,raw:s.kb.raw}:{op}).then(obj=>{
      if(id!==seq)return;
      if(op==='load')loadProject(s,obj.name,obj.raw,query);
      else toast(op==='save'?'已保存到当前账号':'已删除账号副本');
    }).catch(e=>toast(e.message));
  }
  else if(key==='deepkb')semanticProject(s);
  else if(key==='findkb')searchProject(s);
  else if(key==='readkb'||key==='askkb')projectTurn(s,key==='askkb');
  else if(key==='input')openInputs();
  else if(key==='export')$('exports').showModal();
  else if(key==='polish'){
    if(!s.focus.evidence.length){openInputs();$('err').textContent='请补充与该要求相关的真实经历后重新分析。';return}
    s.line=s.focus.evidence[0].no;goto(1);
  }else if(key==='practice'){
    const r=s.focus;
    if(!s.rounds.length)s.rounds=E.plan(s.report,r);
    if(!s.rounds.includes(r)){
      if(!confirm('该要求不在本轮题目中。重新组题会清除本轮练习，建议先导出。继续吗？'))return;
      s.rounds=E.plan(s.report,r);s.answers.clear();
    }
    s.q=s.rounds.indexOf(r);s.completed=false;goto(2);
  }else if(key==='adopt'){
    const value=$('draft').value.trim();
    if(!value){toast('请填写修改后的原文。');return}
    if($('risk').textContent&&!confirm($('risk').textContent+'已核实这些内容并确认采纳？'))return;
    s.drafts.set(s.line,value);s.chosen.add(s.line);draw();toast('已采纳。导出简历时会替换这一行。');
  }else if(key==='resetline'){s.drafts.delete(s.line);s.chosen.delete(s.line);draw()}
  else if(key==='usedraft'){s.drafts.set(s.line,s.edits.get(s.line).output);s.chosen.delete(s.line);draw()}
  else if(['feedback','rewrite','question'].includes(key))agent(key,b);
  else if(key==='record'){
    const a=getTurn();
    const reply=a.note?.trim();
    if(!reply){toast('先补充一段回答。');return}
    a.followups??=[];
    if(a.followups.length>=5){toast('每题最多保存五条补充，请先导出或删除旧记录。');return}
    const active=a.ai||a.feedback;
    if(!active?.focus||a.followups.some(row=>row.focus===active.focus)){toast('请先重新检查回答。');return}
    seq++;
    a.followups.push({question:active.follow,focus:active.focus,reply});
    a.note='';a.ai=null;a.feedback=E.reviewTurn(a,s.rounds[s.q]);
    draw();toast('补充已保存，结构反馈已更新。');
    document.querySelector('.feedback').scrollIntoView({block:'nearest'});
  }else if(key==='review'){
    const a=getTurn();if(!a.text.trim()){toast('请先写一段回答。');return}
    seq++;a.feedback=E.reviewTurn(a,s.rounds[s.q]);draw();document.querySelector('.feedback').scrollIntoView({block:'nearest'});
  }else if(key==='next'||key==='finish'){
    if(key==='next'&&s.q<s.rounds.length-1)s.q++;else s.completed=true;
    goto(2);
  }else if(key==='restart'&&confirm('清除本轮作答并重新练习？')){s.q=0;s.completed=false;s.answers.clear();goto(2)}
}
document.addEventListener('click',e=>{
  const b=e.target.closest('button');if(!b)return;
  const d=b.dataset,s=state;
  if('close'in d){b.closest('dialog').close();return}
  if(!s)return;
  if(d.prune!==undefined){
    const a=getTurn();
    if(a.note?.trim()){toast('请先保存或清空补充草稿。');return}
    if(confirm('删除这条补充回答并重新计算反馈？')){
      seq++;a.followups.splice(+d.prune,1);a.ai=null;
      a.feedback=a.text.trim()?E.reviewTurn(a,s.rounds[s.q]):null;
      draw();
    }
    return;
  }
  if(d.tab!==undefined)goto(+d.tab);
  if(d.act)action(d.act,b);
  if(d.filter!==undefined){s.filter=+d.filter;if(s.filter!==-1)s.focus=s.report.items.find(v=>v.level===s.filter);draw()}
  if(d.focus!==undefined){s.focus=s.report.items[+d.focus];draw();if(matchMedia('(max-width:760px)').matches)$('detail').scrollIntoView()}
  if(d.line!==undefined){seq++;s.line=+d.line;draw()}
  if(d.question!==undefined){seq++;s.completed=false;s.q=+d.question;draw()}
});
document.addEventListener('change',async e=>{
  if(e.target.id==='ranking'&&state.kb){searchProject(state);return}
  if(e.target.id!=='kbfile')return;
  const f=e.target.files[0],s=state,query=$('kbquery').value,id=++seq;
  if(!f)return;
  if(/\.(pdf|docx)$/i.test(f.name)){
    if(!local||f.size>5000000){toast('请启动本机服务并使用 5 MB 以内的文档。');return}
    try{
      const buf=new Uint8Array(await f.arrayBuffer());
      let payload='';for(let i=0;i<buf.length;i+=8192)payload+=String.fromCharCode(...buf.subarray(i,i+8192));
      const {text}=await request('/api/parse',{ext:f.name.split('.').pop().toLowerCase(),data:btoa(payload)});
      if(id===seq)loadProject(s,f.name,text,query);
    }catch(ex){if(id===seq)toast(ex.message)}
    return;
  }
  if(f.size>262144||!(/\.(md|txt|py|js|ts)$/i.test(f.name))){toast('请使用 256 KB 以内的文本或源码。');return}
  try{
    const raw=new TextDecoder('utf-8',{fatal:true}).decode(await f.arrayBuffer());
    if(id===seq)loadProject(s,f.name,raw,query);
  }catch{toast('文件读取失败，请使用 UTF-8 编码。')}
});
document.addEventListener('input',e=>{
  if(e.target.id==='kbquery'){
    seq++;$('kbresults').textContent='';
    if(state.kb)Object.assign(state.kb,{query:e.target.value,hits:[],result:''});
  }
  if(e.target.id==='draft'){state.drafts.set(state.line,e.target.value);if(state.chosen.delete(state.line)){document.querySelector('.queue .current small').textContent='第 '+state.line+' 行';document.querySelector('.work aside small').textContent='已采纳 '+state.chosen.size+' 条 · 共 '+sourceLines().length+' 条关联原文'}checkDraft()}
  if(e.target.id==='supplement'){getTurn().note=e.target.value;seq++}
  if(e.target.id==='answer'){
    const a=getTurn();
    if(a.note?.trim()){
      e.target.value=a.text;toast('请先保存或清空补充草稿，再改初答。');return;
    }
    if(a.feedback){
      const done=[...state.answers.values()].filter(v=>v.feedback).length-1;
      document.querySelector('.work aside .between small').textContent=done+' / '+state.rounds.length;
      document.querySelector('.work .queue .current small').textContent='第 '+(state.q+1)+' 题 · 待作答';
      document.querySelectorAll('.work .steps span')[state.q].classList.remove('on');
    }
    a.text=e.target.value;a.feedback=null;a.ai=null;seq++;
    document.querySelectorAll('.feedback,.follow').forEach(n=>n.remove());
    if(a.followups?.length&&!document.querySelector('.work section .answer-history')){
      document.querySelector('.work section').insertAdjacentHTML('beforeend',followups(a));
    }
  }
});
$('save').innerHTML=icon('down')+'导出报告';$('edit').innerHTML=icon('edit')+'编辑资料';
$('edit').onclick=openInputs;$('local').onclick=openHelp;
$('start').onclick=()=>goto(state.tab===2?0:2);
$('save').onclick=()=>$('exports').showModal();
$('plain').onclick=()=>download('RoleLens-简历.txt',resume());
$('report').onclick=()=>download('RoleLens-复盘.md',reportText().replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('](','] ('));
$('print').onclick=()=>{$('exports').close();$('paper').textContent=reportText();window.print();$('paper').textContent=''};
$('wipe').onclick=()=>{
  if(!confirm('清除当前页面中的个人资料、草稿和回答，恢复演示？'))return;
  $('entry').reset();$('file').value='';setup(E.sample,true);window.scrollTo(0,0);toast('已清除个人内容，现为演示资料。');
};
$('demo').onclick=()=>{for(const k of ['title','cv','jd','extra'])$(k).value=E.sample[k]||'';$('err').textContent=''};
$('template').onclick=()=>{$('jd').value=E.sample.jd;$('title').value=E.sample.title};
$('entry').onsubmit=e=>{
  e.preventDefault();
  const values=Object.fromEntries(['title','cv','jd','extra'].map(k=>[k,$(k).value.trim()]));
  try{
    if(!values.title)throw Error('请填写目标岗位。');
    setup(values,values.cv===E.sample.cv);$('inputs').close();window.scrollTo(0,0);
  }catch(ex){$('err').textContent=ex.message}
};
$('importhelp').textContent=local?'支持 PDF、DOCX、TXT、MD，最大 5 MB。扫描版 PDF 需先 OCR。':'离线版支持 UTF-8 TXT / MD。PDF、Word 可复制正文粘贴，或启动 Python 版解析。';
$('import').onclick=()=>$('file').click();
let importId=0;
$('inputs').onclose=()=>{importId++;$('submit').disabled=false;$('import').disabled=false};
$('file').onchange=async e=>{
  const f=e.target.files[0];e.target.value='';if(!f)return;
  const id=++importId;
  $('err').textContent='正在读取…';$('submit').disabled=true;$('import').disabled=true;
  try{
    if(f.size>5000000)throw Error('文件超过 5 MB。');
    const buf=new Uint8Array(await f.arrayBuffer());let text;
    if(/\.(md|txt)$/i.test(f.name))text=new TextDecoder('utf-8',{fatal:true}).decode(buf);
    else if(local&&/\.(pdf|docx)$/i.test(f.name)){
      let payload='';for(let i=0;i<buf.length;i+=8192)payload+=String.fromCharCode(...buf.subarray(i,i+8192));
      text=(await request('/api/parse',{ext:f.name.split('.').pop().toLowerCase(),data:btoa(payload)})).text;
    }else throw Error($('importhelp').textContent);
    if(id!==importId)return;
    if(!text.trim()||text.length>40000)throw Error('没有可用正文或超过 4 万字，请复制选段。');
    $('cv').value=text;$('err').textContent='';
  }catch(ex){if(id===importId)$('err').textContent=ex.message}
  finally{if(id===importId){$('submit').disabled=false;$('import').disabled=false}}
};
setup(E.sample,true);
if(local){
  modelStatus();
  window.addEventListener('focus',modelStatus);
}
