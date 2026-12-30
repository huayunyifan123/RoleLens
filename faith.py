"""RAGAS Faithfulness with a local Ollama structured-output judge."""
import asyncio
import json
import math
import os
import statistics
import urllib.request
from pathlib import Path

os.environ['RAGAS_DO_NOT_TRACK']='true'
from langchain_core.outputs import Generation, LLMResult
from ragas.dataset_schema import SingleTurnSample
from ragas.llms.base import BaseRagasLLM
from ragas.metrics import Faithfulness
from ragas.run_config import RunConfig


class Judge(BaseRagasLLM):
    def is_finished(self,response):
        return True

    def generate_text(self,prompt,n=1,temperature=None,stop=None,callbacks=None,**kwargs):
        text=prompt.to_string()
        schema=self.nli if 'verdict' in text.lower() else self.claims
        payload=dict(model='qwen2.5:3b',stream=False,format=schema,
            messages=[dict(role='user',content=text)],
            options=dict(temperature=0,num_ctx=8192,num_predict=512))
        req=urllib.request.Request(os.environ['JUDGE_URL']+'/api/chat',json.dumps(payload).encode(),
                                   headers={'Content-Type':'application/json'})
        with urllib.request.urlopen(req,timeout=240) as r:
            result=json.load(r)['message']['content']
        return LLMResult(generations=[[Generation(text=result)]])

    async def agenerate_text(self,*args,**kwargs):
        return await asyncio.to_thread(self.generate_text,*args,**kwargs)


async def main():
    judge=Judge(run_config=RunConfig(timeout=300,max_retries=2))
    metric=Faithfulness(llm=judge)
    judge.claims=metric.statement_generator_prompt.output_model.model_json_schema()
    judge.nli=metric.nli_statements_prompt.output_model.model_json_schema()
    rows=json.loads(Path('answers.json').read_text())
    assert len(rows)==3
    scores=[]
    modes=[row.pop('mode') for row in rows]
    print(f'Final answer modes: {modes}')
    drafts=[row.pop('draft') for row in rows]
    raw=[]
    for row,draft in zip(rows,drafts):
        score=await metric.single_turn_ascore(SingleTurnSample(**{**row,'response':draft}))
        assert math.isfinite(score) and 0<=score<=1
        raw.append(score)
        value=await metric.single_turn_ascore(SingleTurnSample(**row))
        assert math.isfinite(value) and 0<=value<=1
        scores.append(value)
    print(f'RAGAS Faithfulness (3 drafts): {statistics.mean(raw):.4f} per case {raw}')
    print(f'RAGAS Faithfulness (3 final answers): {statistics.mean(scores):.4f} per case {scores}')


if __name__=='__main__':
    asyncio.run(main())
