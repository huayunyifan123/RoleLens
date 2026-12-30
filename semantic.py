"""Local BGE search. Only the explicit --prepare command fetches weights."""
import math
import re
import threading
from collections import Counter
from functools import lru_cache

ENCODER = "BAAI/bge-small-zh-v1.5"
RERANKER = "BAAI/bge-reranker-base"
LOCK = threading.Lock()


@lru_cache(maxsize=1)
def models(download=False):
    from transformers import AutoModel, AutoModelForSequenceClassification, AutoTokenizer
    options = dict(local_files_only=not download, trust_remote_code=False)
    encoder, reranker = ENCODER, RERANKER
    if not download:
        # Some fast tokenizers query Hub metadata even with local_files_only.
        from huggingface_hub import snapshot_download
        encoder = snapshot_download(ENCODER, local_files_only=True)
        reranker = snapshot_download(RERANKER, local_files_only=True)
    return (AutoTokenizer.from_pretrained(encoder, **options),
            AutoModel.from_pretrained(encoder, **options).eval(),
            AutoTokenizer.from_pretrained(reranker, **options),
            AutoModelForSequenceClassification.from_pretrained(reranker, **options).eval())


def encode(texts):
    import torch
    tokenizer, model, _, _ = models()
    with torch.inference_mode():
        batch = tokenizer(texts, padding=True, truncation=True, max_length=512, return_tensors="pt")
        cls = model(**batch).last_hidden_state[:, 0]
        return torch.nn.functional.normalize(cls.float(), dim=-1)


def cross(query, passages):
    import torch
    _, _, tokenizer, model = models()
    with torch.inference_mode():
        batch = tokenizer([query]*len(passages), passages, padding=True,
                          truncation=True, max_length=512, return_tensors="pt")
        return model(**batch).logits.flatten().tolist()


def terms(text):
    for w in re.findall(r"[一-鿿]+|[a-z0-9_]+", text.lower()):
        if w.isascii() or len(w)==1:
            yield w
        else:
            yield from (w[i:i+2] for i in range(len(w)-1))


def lexical(query, docs):
    counts = [Counter(terms(d)) for d in docs]
    avg = sum(sum(c.values()) for c in counts)/len(docs) or 1
    terms_q = set(terms(query))
    df = Counter(t for c in counts for t in terms_q if c[t])
    return [sum(math.log(1+(len(docs)-df[t]+.5)/(df[t]+.5))*c[t]*2.5 /
                (c[t]+1.5*(.25+.75*sum(c.values())/avg)) for t in terms_q if c[t])
            for c in counts]


def combine(bm, dense):
    if len(bm)!=len(dense) or not all(map(math.isfinite, bm+dense)):
        raise ValueError("模型分数异常")
    rows = {}
    for key, scores, floor in (("bm25",bm,0),("dense",dense,.35)):
        order = sorted(range(len(scores)),key=scores.__getitem__,reverse=True)
        for pos,i in enumerate(order[:20],1):
            if scores[i]<=floor:
                break
            row = rows.setdefault(i,dict(id=i,rrf=0.,cos=dense[i],bm=bm[i]))
            row[key+"_rank"] = pos
            row["rrf"] += 1/(60+pos)
    return sorted(rows.values(),key=lambda x:(-x["rrf"],x["id"]))


def finish(query, docs, rows, scorer=cross):
    pool = rows[:8]
    if not pool:
        return []
    logits = scorer(query,[docs[h["id"]] for h in pool])
    if len(logits)!=len(pool) or not all(map(math.isfinite,logits)):
        raise ValueError("重排分数异常")
    return sorted([dict(h,logit=s) for h,s in zip(pool,logits) if s>=-4],
                  key=lambda h:-h["logit"])


def search(query, docs, detail=False):
    if not isinstance(query,str) or not query.strip() or len(query)>1001:
        raise ValueError("查询为空或过长")
    if not isinstance(docs,list) or len(docs)>256 or any(
            not isinstance(d,str) or not d.strip() or len(d)>1000 for d in docs):
        raise ValueError("语义检索最多处理 256 段，每段 1 至 1000 字")
    if not docs:
        return []
    with LOCK:
        try:
            q = encode(["为这个句子生成表示以用于检索相关文章："+query])[0]
            import os
            from pathlib import Path
            from vector_store import scores
            revision = Path(models()[1].config.name_or_path).name
            path = Path(os.getenv("RAG_CACHE_DIR", Path.home()/".rolelens"))/"vectors.sqlite"
            dense, _ = scores(docs, q.numpy(), lambda batch: encode(batch).numpy(),
                              [ENCODER, revision, "cls-512-v1"], path)
            bm = lexical(query,docs)
            fused = combine(bm,dense)
            final = finish(query,docs,fused)
        except (ImportError,OSError,RuntimeError) as e:
            raise ValueError("本机语义模型不可用，请按 SEMANTIC.md 安装并运行 python semantic.py --prepare") from e
    if detail:
        return dict(bm25=[h["id"] for h in combine(bm,[0.]*len(docs))],
                    dense=[h["id"] for h in combine([0.]*len(docs),dense)],
                    fusion=[h["id"] for h in fused],reranked=[h["id"] for h in final])
    return final[:4]


if __name__ == "__main__":
    import sys
    if sys.argv[1:] != ["--prepare"]:
        raise SystemExit("Usage: python semantic.py --prepare")
    for obj in models(True):
        if hasattr(obj,"config"):
            print(obj.config.name_or_path, obj.config._commit_hash)
