"""One private, lazily reconciled FAISS snapshot per local application."""
import hashlib
import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path


def scores(docs, query, embed, version, path):
    import numpy as np
    import faiss
    path = Path(path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    q = np.asarray(query, dtype='float32').reshape(1, -1)
    if not np.isfinite(q).all():
        raise ValueError("查询向量异常")
    keys = [hashlib.sha256(s.encode()).hexdigest() for s in docs]
    current = dict(zip(keys, docs))
    version = json.dumps([version, faiss.__version__, q.size])
    with closing(sqlite3.connect(path, timeout=60)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS snapshot(id INTEGER PRIMARY KEY, version, ids, payload, digest)")
        row = db.execute("SELECT version,ids,payload,digest FROM snapshot WHERE id=1").fetchone()
        index, ids = faiss.IndexFlatIP(q.size), []
        if row and row[0] == version and hashlib.sha256(row[1].encode()+row[2]).digest() == row[3]:
            index = faiss.deserialize_index(np.frombuffer(row[2], dtype=np.uint8).copy())
            ids = json.loads(row[1])
        stale = [i for i,k in enumerate(ids) if k not in current]
        if stale:
            index.remove_ids(np.array(stale, dtype=np.int64))
            ids = [k for k in ids if k in current]
        known = set(ids)
        missing = [k for k in current if k not in known]
        for start in range(0,len(missing),12):
            batch = missing[start:start+12]
            vectors = np.asarray(embed([current[k] for k in batch]), dtype='float32')
            if vectors.shape != (len(batch),q.size) or not np.isfinite(vectors).all():
                raise ValueError("文档向量异常")
            index.add(vectors)
            ids.extend(batch)
        if missing or stale:
            payload = faiss.serialize_index(index).tobytes()
            meta = json.dumps(ids)
            db.execute("INSERT OR REPLACE INTO snapshot VALUES(1,?,?,?,?)",
                       (version,meta,payload,hashlib.sha256(meta.encode()+payload).digest()))
        if not ids:
            return [], 0
        distances, positions = index.search(q, len(ids))
        lookup = {ids[i]:float(v) for i,v in zip(positions[0],distances[0])}
        return [lookup[k] for k in keys], len(missing)


def audit(text, refs, selected=None):
    """Conservative sentence flags; never certify truth."""
    flags = set()
    for line in re.split(r'[\n。！？!?；]+',text):
        cites = [selected] if selected is not None else [int(x) for x in re.findall(r'\[(\d{1,6})\]',line)]
        claim = re.sub(r'\[\d+\]', '', line).strip()
        if not re.search(r'\w', claim):
            continue
        if not cites:
            flags.add('缺少引用')
            continue
        if any(i<1 or i>len(refs) for i in cites):
            flags.add('引用越界')
            continue
        evidence = ' '.join(refs[i-1] for i in cites).lower()
        numbers = lambda s: set(re.findall(r'-?\d+(?:\.\d+)?[%％]?',s))
        if numbers(claim)-numbers(evidence):
            flags.add('数字缺少依据')
        terms = set(re.findall(r'[a-z_]{2,}',claim.lower())) | set(re.findall(r'(?=([一-鿿]{2}))',claim))
        if terms and not any(t in evidence for t in terms):
            flags.add('与引文缺少共同词')
    return sorted(flags)
