"""Independent Chinese retrieval benchmark. Does not use the legacy 36-case collection."""
from collections import defaultdict
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import semantic


def load():
    data=json.loads(Path(__file__).with_name('zh108.json').read_text(encoding='utf8'))
    docs,rows=data['passages'],data['cases']
    assert len(set(docs))==len(docs)==24
    assert len(set(r['q'] for r in rows))==len(rows)==108
    assert sum(r['target'] is None for r in rows)==12
    assert all(sum(r['target']==i for r in rows)==4 for i in range(len(docs)))
    return docs,rows


def run():
    docs,rows=load()
    totals=defaultdict(lambda:[0,0,0.,0])
    with TemporaryDirectory() as cache:
        for row in rows:
            target=row['target']
            results=semantic.search(row['q'],docs,detail=True,cache_dir=cache)
            print(json.dumps([row,results],ensure_ascii=False),flush=True)
            for name,ids in results.items():
                values=totals[name]
                if target is None:
                    values[3]+=not ids
                elif target in ids[:3]:
                    pos=ids.index(target)+1
                    values[0]+=pos==1
                    values[1]+=1
                    values[2]+=1/pos
    lines=['## Chinese retrieval · 108 queries','',
           '| Mode | Hit@1 | Hit@3 | MRR@3 | Empty |','|---|---:|---:|---:|---:|']
    for name,(one,three,mrr,empty) in totals.items():
        lines.append(f'| zh-{name} | {one}/96 | {three}/96 | {mrr/96:.3f} | {empty}/12 |')
    print(*lines,sep='\n')
    if os.getenv('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'],'a',encoding='utf8') as f:
            print(*lines,sep='\n',file=f)
    assert totals['reranked'][1]>0


if __name__=='__main__':
    run()
