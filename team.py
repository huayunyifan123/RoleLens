"""Local Compose service. Single process; identity never comes from a request body."""
import base64
import hashlib
import json
import os
import secrets
import threading
from pathlib import Path

import sqlite3
from contextlib import closing
from access import Access
from pipeline import stream
from prometheus_client import start_http_server, Counter, Histogram
import time
import redis
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse
import semantic

NOTE = Path('knowledge.py').is_file()
if NOTE:
    import knowledge
else:
    import server

PORT = 8765 if NOTE else 8787
ORIGIN = f'http://127.0.0.1:{PORT}'
ROOT = Path(os.getenv('TEAM_DATA','/data'))
ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
AUTH = ROOT/'accounts.json'
if not AUTH.exists():
    with AUTH.open('x') as f:
        os.chmod(AUTH,0o600)
        json.dump({u:secrets.token_urlsafe(24) for u in ('alice','bob')},f)
accounts = json.loads(AUTH.read_text())
if not accounts or any(not isinstance(p,str) or len(p)<20 for p in accounts.values()):
    raise RuntimeError("Invalid local accounts")
locks = {u:threading.Lock() for u in accounts}
cache = redis.Redis(host=os.getenv('CACHE_HOST','redis'), socket_connect_timeout=.3,
                    socket_timeout=.3, retry_on_timeout=False)
app = FastAPI(docs_url=None,redoc_url=None,openapi_url=None)


access=Access(ROOT,accounts,ORIGIN)
start_http_server(9091)
requests=Counter('kb_http','Responses',['code','cache'])
latency=Histogram('kb_http_seconds','Time to HTTP headers')


@app.middleware('http')
async def observe(request,call_next):
    start=time.monotonic()
    response=await call_next(request)
    latency.observe(time.monotonic()-start)
    requests.labels(str(response.status_code),response.headers.get('X-Cache','NONE')).inc()
    return response


def identify(header):
    if header.lower().startswith('bearer '):
        return access.verify(header)
    try:
        scheme, encoded = header.split()
        user, password = base64.b64decode(encoded,validate=True).decode('ascii').split(':',1)
        if scheme.lower()=='basic' and secrets.compare_digest(
                accounts.get(user, '!'*32).encode(), password.encode()) and user in accounts:
            return user
    except (ValueError,UnicodeError):
        pass
    raise HTTPException(401,headers={'WWW-Authenticate':'Basic realm="Local KB"'})


def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True).encode()).hexdigest()


def execute(user, path, data, response):
    tenant = digest(user)
    home = ROOT/tenant
    home.mkdir(mode=0o700,exist_ok=True)
    def cached(inputs, calculate):
        key = 'kb:v1:'+tenant+':'+digest(inputs)
        try:
            raw = cache.get(key)
            if raw is not None:
                response.headers['X-Cache']='HIT'
                return json.loads(raw)
        except (redis.RedisError,ValueError):
            pass
        result = calculate()
        try:
            cache.setex(key,300,json.dumps(result))
            response.headers['X-Cache']='MISS'
        except redis.RedisError:
            response.headers['X-Cache']='BYPASS'
        return result

    def retrieve(query,docs):
        return semantic.search(query,docs,cache_dir=home)[:3]

    if NOTE and path=='internal/retrieve':
        with locks[user]:
            if not (home/'notes.sqlite').exists():
                return []
            with closing(sqlite3.connect(home/'notes.sqlite')) as db:
                rows=db.execute('SELECT name,loc,body,vec FROM notes').fetchall()
            q=data['q']
            hits=cached(['notes',os.getenv('NT_NEURAL'),knowledge.VECTOR_ID,q,rows],
                        lambda:knowledge.rank(rows,q,cache_dir=home))
            return [h['text'] for h in hits[:3]]
    if NOTE and path=='api':
        def rank(rows,query):
            return cached(['notes',os.getenv('NT_NEURAL'),knowledge.VECTOR_ID,query,rows],
                          lambda:knowledge.rank(rows,query,cache_dir=home))
        with locks[user]:
            return knowledge.dispatch(data,home=home,ranker=rank)
    if not NOTE:
        if path=='api/parse':
            return {'text':server.extract(data['ext'],base64.b64decode(data['data'],validate=True))}
        if path=='api/agent':
            if not server.agents.ready():
                raise ValueError('模型服务未启动，请使用规则练习。')
            return server.agents.run(data)
        if path=='api/semantic':
            query, docs = data['query'],data['docs']
            return {'hits':cached(['semantic',query,docs],lambda:retrieve(query,docs))}
        if path=='api/project':
            project = home/'project.json'
            with locks[user]:
                if data['op']=='save':
                    name,raw=data['name'],data['raw']
                    if not (isinstance(name,str) and 0<len(name)<=255 and
                            isinstance(raw,str) and 0<len(raw)<=262144):
                        raise ValueError('项目文件格式或长度不符合要求')
                    tmp=project.with_suffix('.tmp')
                    tmp.write_text(json.dumps(dict(name=name,raw=raw)))
                    tmp.replace(project)
                    return {'saved':True}
                if data['op']=='delete':
                    project.unlink(missing_ok=True)
                    return {'deleted':True}
                if not project.exists():
                    raise ValueError('当前账号没有已保存的项目')
                obj=json.loads(project.read_text())
            if data['op']=='load':
                return obj
            if data['op']=='search':
                query=data['query']
                if not isinstance(query,str) or not 0<len(query)<=1000:
                    raise ValueError('查询格式错误')
                def find():
                    lines=[line for line in obj['raw'].splitlines() if line.strip()]
                    if not lines:
                        return []
                    scores=semantic.lexical(query,lines)
                    return [lines[i] for i in sorted(range(len(lines)),key=scores.__getitem__,
                            reverse=True)[:3] if scores[i]>0]
                return {'hits':cached(['bm25',obj,query],find)}
    raise HTTPException(404)


@app.get('/health')
def health():
    return {'up':True}


@app.api_route('/{path:path}',methods=['GET','POST'])
async def gateway(path:str,request:Request,response:Response):
    if request.headers.get('host')!=ORIGIN[7:]:
        raise HTTPException(403)
    user=identify(request.headers.get('authorization',''))
    response.headers['Cache-Control']='no-store'
    if request.method=='GET':
        if not NOTE and path=='api/status':
            return await run_in_threadpool(server.agents.status)
        files={'/':'knowledge.html'} if NOTE else server.FILES
        if path!='workspace' and '/'+path not in files:
            raise HTTPException(404)
        if path=='workspace':
            return FileResponse('workspace.html',headers={'Cache-Control':'no-store'})
        if not path:
            html=Path(files['/']).read_text().replace('<header>','<header><a href="/workspace">智能工作流</a>',1).replace('<head>','<head><meta name="team" content="1">')
            return Response(html,media_type='text/html',headers={'Cache-Control':'no-store'})
        return FileResponse(files['/'+path],headers={'Cache-Control':'no-store'})
    if request.headers.get('origin')!=ORIGIN or request.headers.get('content-type')!='application/json':
        raise HTTPException(403)
    if not request.headers.get('content-length','').isdigit():
        raise HTTPException(411)
    if request.headers.get('transfer-encoding') or not 0<int(request.headers.get('content-length',0))<=12000000:
        raise HTTPException(413)
    try:
        data=await request.json()
        if not isinstance(data,dict):
            raise ValueError()
        if path=='api/token':
            if not request.headers.get('authorization','').lower().startswith('basic '):
                raise HTTPException(401)
            return access.issue(user)
        if path=='api/roles':
            return access.manage(user,data)
        if not path.startswith('api/'):
            raise HTTPException(404)
        access.allow(user,path,data.get('op'))
        if path=='api/stream':
            if not request.headers.get('authorization','').lower().startswith('bearer '):
                raise HTTPException(401)
            q=data.get('q')
            if not isinstance(q,str) or not 1<=len(q.strip())<=500:
                raise HTTPException(422)
            def lookup(query):
                if NOTE:
                    return execute(user,'internal/retrieve',dict(q=query),Response())
                matches=execute(user,'api/project',dict(op='search',query=query),Response())
                return [s[:800] for s in matches['hits']]
            return stream(q,lookup)
        return await run_in_threadpool(execute,user,path,data,response)
    except (ValueError,KeyError,TypeError,AttributeError,ImportError) as exc:
        return JSONResponse({'error':str(exc)[:140] if type(exc)==ValueError else '输入无效或依赖未安装'},422)
    except HTTPException:
        raise
    except Exception:
        return JSONResponse({'error':'服务暂不可用'},503)
