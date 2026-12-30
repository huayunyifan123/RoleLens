/* Shared by the browser and Node. No network or local storage. */
(function(root) {
  "use strict";
  const sample = {
    title:'大模型应用开发实习生',
    jd:'岗位职责\n使用 Python 和 FastAPI 搭建文档问答接口。\n参与 RAG 链路优化，实践 BM25、向量检索与混合检索。\n编写单元测试，能用 Docker 在本地复现服务。\n加分项\n具备 Agent 工具调用经验，了解 LangGraph。',
    cv:'林可｜计算机科学与技术｜本科在读\n求职方向：应用开发\n项目经历\n课程资料问答助手\n使用 Python 与 FastAPI 搭建文档上传和问答接口，保留来源页码。\n实现 RAG 检索流程，结合 BM25 和向量检索构建混合检索，按命中排名合并候选段落。\n编写 12 个单元测试，覆盖空文件、重复上传与无匹配问题。\n专业技能\n了解 Docker、Agent 和工具调用的基础概念。'
  };
  const groups=('Python|python3,FastAPI|fast api,RAG|检索增强生成|检索增强|retrieval augmented generation,Agent|智能体|agents|agentic,工具调用|function calling|tool calling|工具编排,向量检索|语义检索|向量搜索|dense retrieval,Embedding|embeddings|文本向量化|向量嵌入,BM25,RRF|倒数排名融合,混合检索|hybrid search|hybrid retrieval,重排|rerank|reranker|重排序,提示词|prompt|prompting|提示工程|prompts,LangChain,LangGraph,LlamaIndex,Milvus,FAISS,pgvector,Chroma|chromadb,Qdrant,向量数据库|向量库|vector database,SQL,SQLite,MySQL,PostgreSQL|postgres,Redis,MongoDB,单元测试|unit test|unit tests|unittest|pytest|单测,自动化测试|自动测试|automated testing,模型评测|模型评估|检索评测|检索评估|离线评测,PyTorch|torch,NumPy,pandas,Transformers|transformer,微调|fine-tuning|fine tuning|sft,LoRA,vLLM,Ollama,大语言模型|大模型|llm|llms,MCP,知识库|knowledge base,Docker|dockerfile|容器化,Kubernetes|k8s,Linux,Git,GitHub Actions,CI/CD|持续集成|持续交付,REST API|restful|restful api,异步编程|asyncio|async/await|异步开发,Flask,Django,接口开发|api开发|api 开发,HTTP,WebSocket|websockets,SSE,Java,Spring Boot|springboot,Spring Cloud,C++,C#|c sharp,Go|golang,Rust,JavaScript|js,TypeScript|ts,React|react.js|reactjs,Vue|vue3|vue.js|vuejs,Node.js|nodejs,HTML|html5,CSS|css3,数据分析|data analysis,Excel,数据清洗,数据可视化|可视化分析,数据结构,计算机网络,操作系统,英语四级|cet-4|cet4,英语六级|cet-6|cet6').split(',').map(s=>s.split('|'));
  groups.push(
    ['Playwright'], ['Selenium'], ['JSON Schema','json-schema','jsonschema'], ['OpenAPI'],
    ['Pydantic'], ['pypdf'], ['Uvicorn'], ['SQLAlchemy'], ['pytest-cov'], ['OCR','文字识别'],
    ['Docker Compose','docker-compose'], ['GitLab CI','gitlab ci/cd']
  );
  const norm = s => s.normalize('NFKC').toLowerCase();
  function compile(group) {
    const expr=group.map(norm).map(s=>
      (s==='js'?'(?<![a-z0-9_.])':/^[a-z0-9]/.test(s)?'(?<![a-z0-9_])':'')+s.replace(/[.*+?^$(){}|[\]\\]/g,'\\$&')+
      (/[a-z0-9+#]$/.test(s)?'(?![a-z0-9_])':''));
    return {name:group[0],aliases:group.map(norm),re:new RegExp(expr.join('|'),'u')};
  }
  const dict=groups.map(compile);
  // An incident report alone gives no evidence that the candidate acted on it.
  function withoutStartupSymptoms(text) {
    return text.replace(/(?:无法|不能|未能|没能|没法|未成功|未)(?:正常|成功)?启动|启动(?:不了|不起来|失败|报错|异常|出错)/g,' ');
  }
  const action=/我(?:先|又|还|再|随后|分别)?(?:检查|对比|查看|核对|断言|复现)|开发|编写|搭建|构建|实现|重构|测试了|维护|接入|约束|限制模型|启动|持久化|保存|召回|融合|联调(?!记录)|部署|导入|解析|调优|排查|优化|设计|验证|集成|迁移|基于|上线|修复|封装|built|implemented|tested|developed|deployed|created|wrote|improved|integrated/i;
  const weak=/了解|在学|正在学习|只学|入门|学习计划|学习中|接触过|基础概念|计划|拟用|会使用|希望|准备学习|将学习|打算|learning|plan to|familiar with/i;
  const neg=/不会|没用过|没做过|未使用|未实践|未做过|没使用|未接触|未掌握|不熟悉|不具备|缺乏|尚未|从未|没有使用|没有.{0,8}经验|\bno experience|\bnever used|\bnot familiar|\b(?:have )?not (?:used|worked with)|\bno (?:prior )?experience/i;
  const optional=/加分|优先|可选|非必需|plus\b|bonus|preferred|nice to have/i;
  const lines = s => s.replace(/\r\n?/g,'\n').split('\n').map((text,i)=>({no:i+1,text:text.trim()})).filter(l=>l.text);
  // Keep decimal versions and Node.js intact. A contrasting clause has its own
  // evidence level; leave lists joined when no new qualification follows.
  function clauses(text) {
    return norm(text).split(/[。;!?]|\.(?=\s|$)|(?:,\s*)?(?:但是|不过|但|而非|\bbut\b)|,\s*(?=(?:我|仅|也|目前|只|本人|还|对|曾|i |have )*(?:了解|计划|准备|从未|没有|尚未|未|不熟悉|不会|没用过|使用|用|实现|负责|通过|开发|部署|学习|no experience|not |never |learning|built|implemented))/iu);
  }
  function analyze(cv,jd,additional='') {
    if(!cv.trim()||!jd.trim())throw Error('请同时填写简历和岗位描述。');
    if(cv.length>40000||jd.length>12000)throw Error('简历限 4 万字，岗位描述限 1.2 万字。');
    const keys=dict.slice(), custom=additional.split(/[,，;；\n]/).map(t=>t.trim()).filter(Boolean);
    if(custom.length>15||custom.some(t=>t.length>36))throw Error('自定义要求最多 15 项，每项不超过 36 字。');
    const extras=[];
    for(const k of custom) {
      let entry=keys.find(d=>d.aliases.includes(norm(k)));
      if(!entry){entry=compile([k]);keys.push(entry)}
      extras.push(entry);
    }
    const found=new Map();
    let bonus=false;
    for(const l of lines(jd)) {
      const txt=norm(l.text);
      if(/必备|基本要求|任职要求|任职资格|岗位职责|requirements|required|must have/i.test(txt))bonus=false;
      if(/^[^\p{L}]*(加分项|优先条件|bonus|nice to have|preferred)[:\s]*$/iu.test(txt))bonus=true;
      for (const clause of txt.split(/[。;!?]|\.(?=\s|$)|,(?=[^,]*(?:优先|加分|可选|非必需|必须|必备|无需|不要求|preferred|optional|required))/)) {
        const extra=bonus||optional.test(clause)||/\boptional\b/.test(clause);
        for(const k of keys) {
          const match=k.re.exec(clause);
          if(!match)continue;
          if(/不要求|无须|无需|不需要|not required/i.test(clause.slice(0,match.index))||/^\s*(?:is )?not required/.test(clause.slice(match.index+match[0].length)))continue;
          if(!found.has(k)||(!extra&&found.get(k).extra))found.set(k,{name:k.name,jd:l.text,jobLine:l.no,extra});
        }
      }
    }
    for(const k of extras)if(!found.has(k))found.set(k,{name:k.name,jd:'手动补充的要求',jobLine:0,extra:false});
    if(!found.size)throw Error('没有识别到技术要求。请在下方补充岗位关键词，例如「文档解析，技术写作」。');
    const source=lines(cv).map(l=>({...l,parts:clauses(l.text)}));
    const items=[...found].map(([k,r],i)=>{
      const evidence=[];
      for(const l of source){
        let level=0;
        for(const part of l.parts) {
          const m=k.re.exec(part);
          if(!m)continue;
          const clause=part.slice(0,m.index).split(',').pop()+part.slice(m.index).split(',')[0];
          if(neg.test(clause)||/没有使用|从未使用|未使用/.test(part.slice(0,m.index).split(/,|但|而/).pop()))continue;
          // A section label such as 应用开发 before a skill list is not a project action.
          const narrative=part.replace(/^\s*(?:应用开发|前端开发|后端开发|全栈开发|软件开发|移动开发|系统开发|开发技能|开发工具|开发语言|开发环境|开发框架|开发技术|开发平台|开发栈|开发基础)(?:\s*[:|]|\s+)/u,'');
          const strong=action.test(withoutStartupSymptoms(narrative))&&!weak.test(part)&&!neg.test(part)&&!/(?:求职意向|意向岗位|求职方向)/.test(part);
          level=Math.max(level,strong?2:1);
        }
        if(level)evidence.push({no:l.no,text:l.text,level});
      }
      evidence.sort((a,b)=>b.level-a.level||a.no-b.no);
      return {...r,id:i,level:evidence[0]?.level||0,evidence};
    });
    const counts=[0,0,0];
    for(const item of items)counts[item.level]++;
    return {items,counts,total:items.length,percent:Math.round(counts[2]*100/items.length)};
  }
  const levels=['未找到','仅提及','有实践描述'];
  const guides = new Map(Object.entries({
    'Playwright':['怎样验证简历导出只替换了已采纳的内容？','准备两条草稿，只采纳一条。等待下载完成，读回文件并断言采纳行已替换、未采纳行保持原文。'],
    'JSON Schema':['如果模型返回的 JSON 语法正确，但选了未授权工具，你会怎样处理？','用枚举限定工具名，检查字段和类型，程序执行前再校验。失败时按任务回退或明确拒绝。'],
    'GitHub Actions':['浏览器测试通过，模型任务失败。如何判断问题出在下载、推理还是应用断言？','看失败步骤和状态码，分开核对运行环境、模型就绪状态、原始输出与断言。用虚构数据复现。'],
    'RRF':['两路都排第 2 和只在一路排第 1 的候选，哪个会排前面？','若 k=60，前者是 2/62，后者是 1/61。用名次融合时也要留意重复候选和召回范围。'],
    'SQLite':['同名文档导入到一半出错，如何保留旧数据？','先在内存中校验，再使用同一个事务删除旧行并写入新行，失败回滚，用异常测试确认旧内容仍可查。'],
    'RAG':['从用户提问到带出处的回答，数据依次经过哪些步骤？','区分文档切分、召回、排序与生成，最后说明依据不足时如何处理。'],
    'BM25':['用户搜“硬盘”，文档只写“磁盘”。为什么会漏掉？','先看分词后是否有共同词项，再讨论同义词降权和负例测试。'],
    '混合检索':['怎样合并量纲不同的两路检索结果？','给一个两路排名相反的例子，解释用名次做 RRF 融合，再说明评估办法。'],
    '向量检索':['怎么确认向量检索真的改善了召回？','固定语料，比较关键词与向量方案。把同义表达和近义干扰项分开看。'],
    'FastAPI':['上传接口收到空文件或错误格式时会怎样？','说明在哪层校验、返回什么状态码、失败时会不会覆盖旧数据。'],
    'Python':['你如何定位一段 Python 数据处理代码的性能问题？','分开统计读取、解析、计算和写入时间，说明使用的输入与对照组。'],
    'Docker':['应用在你的电脑能跑，在同事电脑启动失败。你怎样复现？','从基础镜像、依赖版本、端口和卷挂载讲起，再补一个健康检查。'],
    'Agent':['模型调用工具前，系统如何决定给它哪些权限？','讲清工具白名单、参数校验、调用次数上限和失败回退。'],
    '工具调用':['如果模型返回未知工具或无效参数，你怎么处理？','先检查工具名和参数类型，拒绝越权调用，并给出可解释的降级结果。'],
    'LangGraph':['怎样把资料检索、证据检查和追问画成一个有终止条件的流程？','说清共享状态、节点、条件边和最大轮数。没有实践时明确说明是设计思路。'],
    '单元测试':['怎样证明测试能抓到你刚修过的问题？','让用例先在旧实现上失败，再验证新实现和不应改变的场景。']
  }));
  function guide(r) {
    return guides.get(r.name)||['围绕 '+r.name+'，你会怎样设计一个可重复验证的最小例子？','说明输入、实际操作、期望输出和一种失败情况。没有做过的部分可以直接说是计划。'];
  }
  function advice(r) {
    const n=r.name;
    return r.level===2 ? '保留原句中的具体动作。补一项可核验的结果，例如复现命令或测试记录，并标清个人负责的部分。' :
      r.level===1 ? '简历提到了 '+n+'，还缺少操作细节。若有实践，补上你做过的步骤和验证结果；仅了解概念就保留原措辞。' :
      '简历里没有找到 '+n+' 的肯定描述。先完成一个小练习并保留结果，确认做过再写入简历。';
  }
  function plan(report,focus) {
    const order=[focus,...[...report.items].sort((a,b)=>Number(a.extra)-Number(b.extra)||a.level-b.level)];
    return [...new Set(order.filter(Boolean))].slice(0,5);
  }
  function coach(answer,r) {
    const steps=withoutStartupSymptoms(answer);
    const points=[
      ['场景','说明当时要解决的具体问题。',/因为|为了|遇到|当时|项目|问题|目标|场景|用户|输入|需求|任务/],
      ['行动','补充你亲手做过的一步和选择理由。',action],
      ['验证','补上检查方式、对照组或一个真实结果。',/对比|测试|通过|验证|结果|复现|检查|失败|命中|评测|断言|基准/],
      ['边界','指出局限或失败时的处理方式。',/如果|但是|局限|限制|风险|异常|不过|回退|不足|缺点|仍会|可能|边界/]
    ].map(([name,hint,re])=>({name,hint,seen:re.test(name==='行动'||name==='验证'?steps:answer)}));
    return {points,follow:points.find(v=>!v.seen)?.hint||'如果换一种输入，这个结论还成立吗？请举一个反例。',guide:guide(r)[1]};
  }
  // Keep the full history in the page. The model sees one answer, one prompt
  // and a small list of directions already practised on this question.
  function practiceContext(turn,question) {
    const rows=turn.followups||[],last=rows.at(-1);
    return {question:last?.question||question,answer:last?.reply||turn.text,
      used_focus:rows.map(row=>row.focus)};
  }
  function reviewTurn(turn,r) {
    const rows=turn.followups||[],used=rows.map(row=>row.focus);
    const first=coach(turn.text,r);
    const combined=coach([turn.text,...rows.map(row=>row.reply)].join('\n'),r);
    const gained=combined.points.filter((point,i)=>point.seen&&!first.points[i].seen).map(p=>p.name);
    const directions=['场景','操作','验证','局限'];
    const prompts=combined.points.map((point,i)=>({
      focus:directions[i],follow:point.hint,seen:point.seen
    }));
    prompts.push({focus:'取舍',follow:'还有哪种可行方案？你为什么选择了当前做法？',seen:false});
    const remaining=prompts.filter(p=>!used.includes(p.focus));
    const next=remaining.find(p=>!p.seen)||remaining[0];
    return {...combined,gained,focus:next?.focus||null,
      follow:next?.follow||'本题已练完五个方向，可以进入下一题或复盘。'};
  }
  function warnings(before,after) {
    const nums=s=>norm(s).match(/\d+(?:\.\d+)?%?/g)||[];
    const added=nums(after).filter(t=>!nums(before).includes(t));
    const newSkills=dict.filter(k=>k.re.test(norm(after))&&!k.re.test(norm(before))).map(k=>k.name);
    const risk=[...new Set([...added,...newSkills])];
    if((weak.test(before)||neg.test(before))&&action.test(withoutStartupSymptoms(after)))risk.push('经验程度变化');
    return risk;
  }
  const api={analyze,guide,coach,reviewTurn,practiceContext,advice,plan,warnings,sample,levels};
  if(typeof module!=='undefined')module.exports=api;
  else root.RoleLens=api;
})(globalThis);
