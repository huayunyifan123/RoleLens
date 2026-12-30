// Browser and Node. No document text leaves this index.
(function(root){
  'use strict';
  const modes={hybrid:'混合 · RRF',bm25:'BM25',vector:'向量 · 余弦'};
  function features(text){
    const normalized=text.normalize('NFKC').toLowerCase()
      .replace(/硬盘/g,'磁盘').replace(/临界点/g,'边界值')
      .replace(/汇款/g,'转账').replace(/回退事务/g,'事务回滚')
      .replace(/容器化/g,' docker ').replace(/持续集成/g,' ci ')
      .replace(/单测/g,'单元测试').replace(/倒排表/g,'倒排索引')
      .replace(/检索增强生成/g,' rag ').replace(/倒数排名融合/g,' rrf ');
    const words=normalized.match(/[a-z0-9]+|[\p{Script=Han}]+/gu)||[];
    const tf=new Map();
    function add(t){tf.set(t,1+(tf.get(t)||0))}
    for(const w of words){
      if(/^[a-z0-9]/.test(w)){add(w);continue}
      const chars=[...w];
      chars.forEach((c,i)=>{add(c);if(i)add(chars[i-1]+c)});
    }
    return tf;
  }
  function build(nt,parts){
    const docs=parts.map((p,id)=>({...p,id}));
    const lexical=nt.build(docs), df=new Map();
    const vectors=docs.map(p=>features(p.title+' '+p.body));
    for(const v of vectors)for(const t of v.keys())df.set(t,(df.get(t)||0)+1);
    function unit(v){
      let norm=0;
      for(const [t,f] of v){
        const x=(1+Math.log(f))*(1+Math.log((docs.length+1)/(1+(df.get(t)||0))));
        v.set(t,x);norm+=x*x;
      }
      if(norm)for(const [t,x] of v)v.set(t,x/Math.sqrt(norm));
      return v;
    }
    vectors.forEach(unit);
    return function search(query,k=3,mode='hybrid'){
      if(!Object.hasOwn(modes,mode))throw Error('未知检索模式');
      if(!nt.tokens(query).length)return [];
      const q=unit(features(query));
      const bm=lexical(query,20);
      const cos=[];
      vectors.forEach((v,id)=>{
        let score=0,anchor=false;
        for(const [t,x] of q)if(v.has(t)){
          score+=x*v.get(t);
          if(t.length>1||/[a-z0-9]/.test(t))anchor=true;
        }
        if(anchor&&score>=0.06)cos.push({id,score});
      });
      cos.sort((a,b)=>b.score-a.score);
      const fused=new Map();
      for(const [key,list] of [['bm25',bm],['vector',cos.slice(0,20)]]){
        list.forEach(({id,score},i)=>{
          const hit=fused.get(id)||{...docs[id],rrf:0};
          hit[key]={rank:i+1,score};
          hit.rrf+=1/(60+i+1);
          fused.set(id,hit);
        });
      }
      return [...fused.values()].filter(h=>mode==='hybrid'||h[mode])
        .map(h=>({...h,score:mode==='hybrid'?h.rrf:h[mode].score}))
        .sort((a,b)=>b.score-a.score||a.id-b.id).slice(0,Math.min(20,Math.max(0,k)));
    };
  }
  function explain(h){
    return 'BM25 #'+(h.bm25?.rank||'—')+' · 向量 #'+(h.vector?.rank||'—')+' · RRF '+h.rrf.toFixed(5);
  }
  function selector(mode='hybrid'){
    return '<label>排序方式 <select id="ranking" style="font:inherit;padding:6px;border-radius:6px">'+
      Object.entries(modes).map(([key,label])=>'<option value="'+key+'"'+(key===mode?' selected':'')+'>'+label+'</option>').join('')+'</select></label>';
  }
  const api={build,explain,selector,modes};
  if(typeof module!=='undefined')module.exports=api;else root.Hybrid=api;
})(globalThis);
