'use strict';
const assert=require('node:assert/strict');
const nt=require(require('node:fs').existsSync(__dirname+'/search.js')?'./search':'./notetrace');
const H=require('./hybrid');
const corpus="# 数据库\n## 事务回滚\n转账时，扣款和入账需要作为一个整体执行。如果扣款后入账失败，回滚可以撤销尚未提交的扣款，体现事务的原子性。\n## 故障恢复\n磁盘损坏属于介质故障。先把备份还原到可用设备，再利用完好的日志重做需要恢复的已提交事务。只有转储文件时，恢复点可能早于故障时刻。\n## 视图\n普通视图把查询定义保存为虚拟表。面向部门主管的视图可以仅展示员工编号、姓名和项目进度，隐藏与工作无关的个人信息。\n## 联合索引\n对 (班级, 学号) 建立有序联合索引后，同一班级的记录相邻。仅按学号查找时，通常不能直接利用最左列定位范围。\n## 读写冲突\n一个事务读到了另一个事务尚未提交、之后又被撤销的数据，这种现象称为脏读。\n# 软件工程\n## 边界值测试\n若分数只接受 0 到 100 的整数，可选 -1、0、1、99、100、101，分别检查上下界及相邻取值。\n## 数据流图\n分解加工时，子图对外的输入、输出要与父图对应加工保持平衡，内部可以增加中间数据流。\n## 用例关系\n购买商品时必须计算订单总价，可建模为 include。可选的优惠券抵扣可在满足条件时通过 extend 扩展结算用例。\n# 计算机系统结构\n## 流水线\n理想条件下，k 级等时流水线完成 n 个任务需要 k+n-1 个时钟周期。首个任务走完 k 级，剩余 n-1 个任务各增加一个周期。\n## 缓存命中\n若每次先查缓存，未命中时额外访问主存，则平均时间为缓存查询时间加上未命中率乘以额外代价。\n# 信息检索\n## 倒排索引\n倒排表把每个词项映射到出现它的文档列表。查询时可以先取相关列表，缩小需要逐一评分的候选范围。\n## 检索评测\n若每个问题只有一个目标段落，Hit@3 统计前三条结果包含目标段落的问题占比。它不能说明最终回答是否正确。\n"+"\n# 工程实践\n## 打包部署\n使用 Docker 隔离应用与依赖环境。\n## 流水检查\n在 CI 上运行单元测试和接口回归。\n## 知识问答\nRAG 用检索到的资料约束生成。\n## 名次融合\n用 RRF 合并候选名次，保留来源编号。\n## 运行排查\n容器启动失败时先检查端口映射和日志。\n";
const cases=[
  ["转账扣款之后入账失败怎么办","事务回滚"],
  ["磁盘损坏后怎么恢复已提交的事务","故障恢复"],
  ["如何给主管隐藏员工的个人信息","视图"],
  ["只查学号能利用班级索引吗","联合索引"],
  ["读到了未提交的数据","读写冲突"],
  ["分数为0到100如何选测试值","边界值测试"],
  ["父图和子图的输入输出","数据流图"],
  ["优惠券用include还是extend","用例关系"],
  ["首个任务需要多少周期","流水线"],
  ["平均访存时间怎么算","缓存命中"],
  ["按词项找文档列表","倒排索引"],
  ["Hit@3能否判断回答正确","检索评测"],
  ["硬盘坏了怎么办","故障恢复"],
  ["撤销汇款","事务回滚"],
  ["临界点怎么挑","边界值测试"]
,
  ['容器化','打包部署'],['持续集成','流水检查'],['单测','流水检查'],
  ['检索增强生成','知识问答'],['倒数排名融合','名次融合'],
  ['Docker 环境','打包部署'],['检查端口日志','运行排查'],
  ['RRF 来源','名次融合'],['RAG 资料','知识问答'],['CI 接口回归','流水检查']
];
const search=H.build(nt,nt.split('fixture.md',corpus));
const negatives=['量子纠缠','Kafka','红楼梦','气象预报','Photoshop'];
const find=H.build(nt,nt.split('same.md','alpha beta\n\nalpha beta'));
const tie=find('alpha');
assert.deepEqual(tie.map(h=>h.start),[1,3]);
assert.equal(tie[0].score,2/61);
assert.equal(tie[1].score,2/62);
assert.deepEqual(search(' '),[]);
assert.deepEqual(H.build(nt,[])('alpha'),[]);
assert.equal(search('持续集成',3,'bm25').length,0);
assert.equal(search('持续集成')[0].rrf,1/61);
assert.equal(search('BM25',0).length,0);
for(const mode of ['bm25','vector','hybrid']){
  let one=0,three=0,rr=0;
  for(const [q,title] of cases){
    const hits=search(q,3,mode);
    const rank=hits.findIndex(h=>h.title.endsWith(' / '+title))+1;
    if(rank===1)one++;
    if(rank){three++;rr+=1/rank}
    if(process.argv.includes('--details'))console.log(mode,q,title,rank||'MISS',hits[0]?.title);
  }
  const rejected=negatives.filter(q=>!search(q,3,mode).length).length;
  console.log(mode,'Hit@1',one+'/'+cases.length,'Hit@3',three+'/'+cases.length,'MRR@3',(rr/cases.length).toFixed(3),'empty',rejected+'/'+negatives.length);
  assert.equal(rejected,negatives.length);
  if(mode==='hybrid')assert.ok(three>=22);
}
