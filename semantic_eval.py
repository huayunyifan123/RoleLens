"""Fixed retrieval holdout. No edits to synonyms, thresholds or questions after scoring."""
import json
import os
from pathlib import Path
import subprocess
from collections import defaultdict

import semantic

# Each passage has two query paraphrases. No overlap with evaluate.js fixtures.
ITEMS = [
("更改系统时区仅影响时间展示，不会改变已记录的 UTC 时间戳。","出差后切换城市会改掉原有记录的时刻吗","为什么换地区后日历显示的钟点不同"),
("为减轻数据库压力，热点键失效后只允许一个请求回源，其余等待。","大量用户同时读同一条过期数据怎么避免打垮后端","怎么防止缓存击穿"),
("使用幂等键标记支付请求，同一标识重复到达时复用首次处理结果。","网络断线重试时怎样避免二次扣费","付款按钮连点两下如何只执行一次"),
("数据脱敏时将手机号中间四位替换为星号，只保留首尾。","客服怎样核对号码又不暴露完整联系方式","电话号码展示要遮住哪一部分"),
("客户端收到 429 响应时遵守 Retry-After，并使用带随机抖动的指数退避。","请求被限流以后等多久再发","怎么避免所有调用方在同一秒重试"),
("大文件分块传输时，服务端记录已经接收的分片编号，恢复时只补传缺失块。","上传到一半断网了怎样接着传","怎么避免重发已经收到的文件内容"),
("乐观锁在更新时比较版本号，版本不符则拒绝覆盖并通知冲突。","两个人编辑同一份表单如何避免后保存的人覆盖前者","记录版本变了还能直接写入吗"),
("令牌到期后，客户端使用刷新凭据获取新的短期访问令牌。","登录态失效怎样免去重新输入密码","短期通行凭证过期怎么办"),
("为防止队列积压，生产者在下游处理不过来时降低发送速率。","消费者来不及处理消息时上游应该怎么做","消息越堆越多如何实施背压"),
("标注者意见不一致时，引入第三位审核者裁决并修订标注指南。","两名评审给同一样本打了不同标签该听谁的","人工分类分歧怎样处理"),
("分页使用上一页最后一条记录的唯一标识作为游标，避免大偏移量扫描。","翻到很靠后的页面越来越慢如何改进","下一页从哪条数据接着查"),
("数据库异步复制有延迟，写入后短时间内从主节点读取可保证读到自己的修改。","保存成功立刻刷新为什么还是旧值","怎样解决从库尚未追上写入的问题"),
("定时任务用分布式租约选出执行者，到期未续约则允许其他实例接管。","多个节点如何保证只有一个在跑每日作业","调度机器宕机后谁来继续工作"),
("客服工单按紧急程度排序，同等级按提交时刻先后处理。","同样严重的报障应该先处理谁的","晚提交的紧急问题能否插队"),
("模型上下文不足时保留最近几轮原话，较早的消息压缩为摘要。","聊天记录太长塞不进提示词怎么办","多轮问答为什么只保留近期对话全文"),
]
NEGATIVE = ["水稻什么时候插秧","小提琴怎么调音","火星有几颗卫星","红烧茄子怎么做","如何计算圆的面积","杜甫出生在哪一年"]
docs = [r[0] for r in ITEMS]
cases = [(q,i) for i,row in enumerate(ITEMS) for q in row[1:]] + [(q,None) for q in NEGATIVE]


def benchmark():
    import tempfile
    import statistics
    from time import perf_counter
    from vector_store import scores, audit
    from docx import Document
    import io
    from pypdf import PdfWriter
    from pypdf.generic import NameObject as N,DecodedStreamObject,DictionaryObject as D
    pdf=PdfWriter()
    page=pdf.add_blank_page(200,200)
    page["/Resources"][N("/Font")]=D({N("/F1"):D({N("/Type"):N("/Font"),N("/Subtype"):N("/Type1"),N("/BaseFont"):N("/Helvetica")})})
    stream=DecodedStreamObject()
    stream.set_data(b"BT /F1 12 Tf 10 100 Td (Python) Tj ET")
    page[N("/Contents")]=stream
    doc=Document()
    doc.add_table(rows=1,cols=1).cell(0,0).text="Python"
    for ext,write in [('pdf',pdf.write),('docx',doc.save)]:
        f=io.BytesIO()
        write(f)
        if Path(__file__).with_name('knowledge.py').exists():
            import knowledge
            assert 'Python' in knowledge.chunks('a.'+ext,f.getvalue())[0][1]
        else:
            import server
            assert 'Python' in server.extract(ext,f.getvalue())
    refs=['延迟为 12 ms']
    checks=[('延迟为 12 ms [1]',False),('延迟为 120 ms [1]',True),
            ('延迟为 12 ms [2]',True),('无出处',True),('今天天晴 [1]',True),
            ('延迟为 12 ms [1]。速度提高20% [1]',True)]
    for text,flag in checks:
        assert bool(audit(text,refs))==flag
    query=semantic.encode(['检索'])[0].numpy()
    def embed(batch):
        return semantic.encode(batch).numpy()
    with tempfile.TemporaryDirectory() as temp:
        path=Path(temp)/'bench.db'
        def run(rows,n,version='test'):
            start=perf_counter()
            result, count=scores(rows,query,embed,version,path)
            elapsed=(perf_counter()-start)*1000
            assert count==n,(count,n)
            return result, elapsed
        base,cold=run(docs,len(docs))
        direct=(semantic.encode(docs) @ semantic.encode(['检索'])[0]).tolist()
        assert max(abs(a-b) for a,b in zip(base,direct))<1e-4
        hot=statistics.median(run(docs,0)[1] for _ in range(20))
        assert run(docs[::-1],0)[0]==base[::-1]
        changed=docs[1:]+['新增项目文档']
        def interrupted(batch):
            raise RuntimeError("interrupted update")
        try:
            scores(changed,query,interrupted,'test',path)
        except RuntimeError as error:
            assert str(error) == "interrupted update"
        else:
            raise AssertionError("expected interrupted update")
        assert run(docs,0)[0] == base
        values,delta=run(changed,1)
        assert values[:-1]==base[1:]
        assert run(changed[-1:]*2,0)[0]==values[-1:]*2
        run(changed[-1:],1,'new')
    return (f'FAISS 15 chunks (ms): build {cold:.2f}, warm median (20) {hot:.2f}, '
            f'replace one {delta:.2f}. Audit fixtures 6/6. PDF + DOCX passed.')




def main():
    from time import perf_counter
    import statistics
    report=benchmark()
    elapsed=[]
    samples=[]
    root=Path(__file__).resolve().parent
    js = """
    const nt=require(require('fs').existsSync('search.js')?'./search':'./notetrace');
    const [docs,qs]=JSON.parse(require('fs').readFileSync(0,'utf8'));
    const find=require('./hybrid').build(nt,docs.map((body,i)=>({body,title:'',name:String(i)})));
    console.log(JSON.stringify(qs.map(q=>find(q,3).map(h=>h.id))));
    """
    old=json.loads(subprocess.check_output(["node","-e",js],cwd=root,
        input=json.dumps([docs,[q for q,_ in cases]]).encode()))
    scores=defaultdict(lambda:[0,0,0.,0])
    for (q,target),base in zip(cases,old,strict=True):
        start=perf_counter()
        ranks=semantic.search(q,docs,detail=True)
        elapsed.append((perf_counter()-start)*1000)
        if target is not None:
            samples.append(dict(user_input=q,reference_context_ids=[str(target)],
                                retrieved_context_ids=list(map(str,ranks["reranked"][:3]))))
        ranks["offline"]=base
        print(q, target, {k:v[:3] for k,v in ranks.items()},flush=True)
        for name,hits in ranks.items():
            r=scores[name]
            if target is None:
                r[3]+=not hits
            elif target in hits[:3]:
                pos=1+hits.index(target)
                r[0]+=pos==1
                r[1]+=1
                r[2]+=1/pos
    out=["| Mode | Hit@1 | Hit@3 | MRR@3 | Empty |","|---|---:|---:|---:|---:|"]
    for name,(first,top,rr,empty) in scores.items():
        out.append(f"| {name} | {first}/30 | {top}/30 | {rr/30:.3f} | {empty}/6 |")
    out += ["",report,"",f"Full search (36, ms) p50 {statistics.median(elapsed):.1f}, p95 {sorted(elapsed)[34]:.1f}"]
    if os.getenv('EXPORT_RAGAS')=='1':
        Path('ranking.json').write_text(json.dumps(samples),encoding='utf8')
    print(*out,sep="\n")
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"],"a",encoding="utf8") as f:
            print(*out,sep="\n",file=f)
    assert scores["dense"][1] and scores["reranked"][1]


if __name__=="__main__":
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["RAG_CACHE_DIR"]=tmp
        main()
