const {test}=require('node:test');
const a=require('node:assert/strict');
const e=require('./engine');
const {cv,jd}=e.sample;
const report=e.analyze(cv,jd);
const row=(text,skill)=>e.analyze(text,skill).items.find(r=>r.name===skill);
test('sample count and exact references',()=>{
  a.deepEqual(report.counts,[1,3,7]);
  a.equal(report.percent,64);
  a.equal(report.items.find(x=>x.name==='RAG').evidence[0].no,6);
  a.equal(report.items.find(x=>x.name==='Docker').level,1);
});
test('English skill boundaries',()=>{
  for(const [word,skill] of [['JavaScript','Java'],['SQLite','SQL'],['GitHub','Git'],['Django','Go']])
    a.equal(row('负责开发 '+word,skill).level,0);
});
test('punctuation and regex escaping',()=>{
  for(const language of ['C#','C++','Node.js','CI/CD'])a.equal(row('实现 '+language,language).level,2);
  a.equal(e.analyze('开发 A[B]','职责','A[B]').counts[2],1);
});
test('unknown technical requirement can be added',()=>{
  a.throws(()=>e.analyze('写作','招聘编辑'));
  a.equal(e.analyze('编写产品说明书','招聘编辑','产品说明书').percent,100);
  a.throws(()=>e.analyze('x','y','a'.repeat(37)));
});
test('negative evidence',()=>{
  for(const l of ['从未使用 Python','没有使用过 Python','Python 未实践','不熟悉 Python','没有 Python 经验','No experience in Python'])
    a.equal(row(l,'Python').level,0);
});
test('alias, case and width handling',()=>{
  a.equal(row('使用检索增强生成开发知识库','RAG').level,2);
  a.equal(row('使用 Ｐｙｔｈｏｎ 编写脚本','Python').level,2);
  a.equal(row('基于 pytest 编写测试','单元测试').level,2);
});
test('dedup and optional sections',()=>{
  let r=e.analyze('Python','加分项\nPython\nLangGraph\n岗位职责\nPython\n无需 Docker');
  a.equal(r.total,2);a.equal(r.items[0].extra,false);a.equal(r.items[1].extra,true);
});
test('different action strengths kept, best evidence first',()=>{
  a.deepEqual(row('了解 RAG\r\n\r\n实现 RAG 问答','RAG').evidence.map(x=>x.no),[3,1]);
  a.equal(row('计划学习 Docker 并部署应用','Docker').level,1);
});
test('evidence scope is local to its sentence',()=>{
  a.equal(row('Docker。使用 Python 开发。','Docker').level,1);
  a.equal(row('Docker 未实践。部署 Python。','Docker').level,0);
});
test('plans do not imply practice',()=>{
  a.equal(row('学习计划：用 Docker 部署网站','Docker').level,1);
  a.equal(row('计划用 Python 实现','Python').level,1);
});
test('bounded unique practice plan',()=>{
  const p=e.plan(report,report.items[2]);a.equal(p.length,5);a.equal(p[0].name,'RAG');a.equal(new Set(p).size,5);
});
test('flag additions and inflated responsibility',()=>{
  a.deepEqual(e.warnings('了解 Python','使用 Python 开发 Redis，提速 30%'),['30%','Redis','经验程度变化']);
  a.deepEqual(e.warnings('写了 12 个测试','编写 12 个测试'),[]);
});
test('report prompts distinguish structure from correctness',()=>{
  a.equal(e.coach('用户遇到问题，我开发脚本，通过测试，但可能漏检',report.items[0]).points.filter(x=>x.seen).length,4);
});
test('bounds and defensive custom input',()=>{
  a.throws(()=>e.analyze('','Java'));a.throws(()=>e.analyze('hi','a'.repeat(13000)));
  a.equal(e.analyze('实现 __proto__','岗位','__proto__').total,1);
});


test('qualifications are scoped to the right skill in mixed clauses',()=>{
  for(const [text,docker] of [
    ['用 Python 开发接口，但没用过 Docker',0],
    ['用 Python 开发接口，了解 Docker',1],
    ['用 Python 开发接口，但没有使用过 Docker',0],
    ['没有使用 Docker，但用 Python 开发接口',0],
    ['Built an API using Python. Docker is on my learning list.',1],
    ['Built a Python interface, but never used Docker.',0]
  ]){
    const items=e.analyze(text,'Python, Docker').items;
    a.deepEqual(items.map(x=>x.level),[2,docker],text);
  }
  a.equal(row('用 Node.js 开发接口。','Node.js').level,2);
});
test('custom aliases do not count twice',()=>{
  a.equal(e.analyze('用 pytest 编写测试','要求单元测试','pytest').total,1);
});
test('required and preferred on the same line',()=>{
  const items=e.analyze('了解 Docker','Python 必备，Docker 优先，无需 Java').items;
  a.deepEqual(items.map(x=>[x.name,x.extra]),[['Python',false],['Docker',true]]);
});

test('recognize tools in quality engineering and local inference jobs',()=>{
  const cv='用 Playwright 验证文档导出。用 JSON Schema 约束模型结果。';
  const r=e.analyze(cv,'Playwright、json-schema 和 Selenium');
  a.deepEqual(r.items.map(v=>[v.name,v.level]),[['Playwright',2],['Selenium',0],['JSON Schema',2]]);
  a.ok(e.guide(r.items[0])[0].includes('导出'));
});
test('skill list headings must not count as implementation',()=>{
  for(const line of ['应用开发　JavaScript、SQLite','后端开发：JavaScript、Git','开发语言 | JavaScript']){
    a.equal(row(line,'JavaScript').level,1);
  }
  a.equal(row('应用开发：用 JavaScript 实现页面交互','JavaScript').level,2);
  a.equal(row('使用 JavaScript 开发交互页面','JavaScript').level,2);
});

test('JS short form must not pick up unrelated dotted suffixes',()=>{
  for(const runtime of ['Node.js','React.js','Vue.js']){
    a.equal(row('用 '+runtime+' 构建服务','JavaScript').level,0);
  }
  a.equal(row('用 JS 实现分页','JavaScript').level,2);
});
test('service start and persistence are actions, link captions are not',()=>{
  a.equal(row('在 GitHub Actions 启动 FastAPI','FastAPI').level,2);
  a.equal(row('用 SQLite 保存对话','SQLite').level,2);
  a.equal(row('Ollama / 联调记录','Ollama').level,1);
});
test('a saved reply updates feedback without including the prompt',()=>{
  const turn={text:'用户提出需求。',followups:[{focus:'操作',question:'测试失败风险？',reply:'我编写了接口。'}]};
  const result=e.reviewTurn(turn,report.items[0]);
  a.deepEqual(result.gained,['行动']);
  a.equal(result.focus,'验证');
  a.deepEqual(result.points.map(p=>p.seen),[true,true,false,false]);
});
test('only the newest answer and its prompt enter a follow-up request',()=>{
  const turn={text:'旧回答',followups:[]};
  a.deepEqual(e.practiceContext(turn,'初始问题'),{answer:'旧回答',question:'初始问题',used_focus:[]});
  turn.followups.push({focus:'验证',question:'旧问题',reply:'旧回复'},
                      {focus:'局限',question:'新问题',reply:'新回复'});
  a.deepEqual(e.practiceContext(turn,'初始问题'),{answer:'新回复',question:'新问题',used_focus:['验证','局限']});
});
test('offline mixed practice ends after five different directions',()=>{
  const turn={text:'用户提出需求。',followups:[{focus:'取舍',question:'为什么？',reply:'速度'}]};
  for(let i=0;i<4;i++){
    const {focus,follow}=e.reviewTurn(turn,report.items[0]);
    a.ok(focus);
    turn.followups.push({focus,question:follow,reply:'还不确定'});
  }
  a.equal(new Set(turn.followups.map(x=>x.focus)).size,5);
  a.equal(e.reviewTurn(turn,report.items[0]).focus,null);
});
test('removing a reply also removes its signals and reopens the direction',()=>{
  const turn={text:'用户提出需求。',followups:[{focus:'操作',question:'做过什么？',reply:'编写测试'}]};
  a.deepEqual(e.reviewTurn(turn,report.items[0]).gained,['行动','验证']);
  turn.followups.pop();
  const after=e.reviewTurn(turn,report.items[0]);
  a.deepEqual(after.gained,[]);
  a.equal(after.focus,'操作');
});
test('a container startup symptom alone does not count as an action or verification',()=>{
  for(const symptom of ['无法启动','不能正常启动','未能启动','启动失败','启动不了','启动报错']){
    const line='同事的电脑上遇到 Docker 容器'+symptom+'的问题。';
    a.equal(row(line,'Docker').level,1,line);
    const review=e.reviewTurn({text:line},report.items[0]);
    a.equal(review.focus,'操作',line);
    a.deepEqual(review.points.slice(1,3).map(p=>p.seen),[false,false]);
  }
});
test('a troubleshooting step still counts alongside the symptom',()=>{
  const text='同事的电脑上遇到 Docker 容器无法启动的问题。';
  const turn={text,followups:[{focus:'操作',reply:'我对比两台电脑的端口映射，并检查了容器日志。'}]};
  a.deepEqual(e.reviewTurn(turn,report.items[0]).gained,['行动','验证']);
  a.equal(row('排查 Docker 启动失败的问题','Docker').level,2);
  a.equal(row('我在本机启动 Docker 服务','Docker').level,2);
});

test('NoteTrace ranks project passages and preserves source lines',()=>{
  const n=require('./notetrace');
  const search=n.build(n.split('repo.md','# 检索\nBM25 词频\n\nDocker 服务'));
  a.equal(search('BM25')[0].start,2);
  a.deepEqual(search('Redis'),[]);
});

test('shared hybrid retrieval benchmark',()=>require('./evaluate.js'));
