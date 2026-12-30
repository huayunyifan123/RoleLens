"""Offline metrics on the actual top-three results exported by semantic_eval."""
import asyncio
import json
import os
import statistics
from pathlib import Path

os.environ['RAGAS_DO_NOT_TRACK']='true'
from ragas.dataset_schema import SingleTurnSample
from ragas.metrics import IDBasedContextPrecision, IDBasedContextRecall


async def main():
    rows=json.loads(Path('ranking.json').read_text(encoding='utf8'))
    assert len(rows)==30
    metrics=[IDBasedContextPrecision(),IDBasedContextRecall()]
    for metric in metrics:
        values=[]
        for row in rows:
            sample=SingleTurnSample(**row)
            score=await metric.single_turn_ascore(sample) if row['retrieved_context_ids'] else 0.
            assert 0<=score<=1
            values.append(score)
        print(f'* RAGAS {metric.name}@3 (30 queries): {statistics.mean(values):.4f}')


if __name__=='__main__':
    asyncio.run(main())
