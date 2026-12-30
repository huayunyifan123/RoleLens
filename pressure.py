"""Integration/load test for a disposable Compose stack only."""
import base64
import concurrent.futures
import json
import os
import statistics
import time
import urllib.request
from pathlib import Path
from urllib.error import HTTPError

if os.getenv('DISPOSABLE_TEST')!='yes':
    raise SystemExit('Run only on a disposable volume (see TEAM.md).')
note=Path('knowledge.py').is_file()
origin='http://127.0.0.1:'+('8765' if note else '8787')
accounts=json.loads(Path('/data/accounts.json').read_text())
api='/api' if note else '/api/project'
users=['alice','bob']


def post(user,body,invalid=False):
    password='bad' if invalid else accounts[user]
    token=base64.b64encode(f'{user}:{password}'.encode()).decode()
    req=urllib.request.Request(origin+api,json.dumps(dict(body,user='bob',tenant='../bob')).encode(),
        headers={'Content-Type':'application/json','Authorization':'Basic '+token,'Origin':origin})
    with urllib.request.urlopen(req,timeout=30) as r:
        return json.load(r),r.headers.get('X-Cache')


def put(user,mark):
    text='缓存测试 '+mark
    body=dict(op='upload',name='same.txt',raw=base64.b64encode(text.encode()).decode()) if note else dict(
        op='save',name='same.txt',raw=text)
    post(user,body)


def check(user,mark):
    t=time.perf_counter()
    obj,hit=post(user,dict(op='ask',q='缓存测试') if note else dict(op='search',query='缓存测试'))
    result=obj['turns'][-1][2][0]['text'] if note else obj['hits'][0]
    assert result=='缓存测试 '+mark and users[1-users.index(user)] not in json.dumps(obj)
    return (time.perf_counter()-t)*1000,hit


try:
    post('alice',{},True)
except HTTPError as exc:
    assert exc.code==401
else:
    raise AssertionError('bad credentials accepted')
for u in users:
    # Same bytes and query across tenants must still cause two misses.
    put(u,'shared')
    assert check(u,'shared')[1]=='MISS'
    credentials=base64.b64encode(f'{u}:{accounts[u]}'.encode()).decode()
    with urllib.request.urlopen(urllib.request.Request(origin+'/',headers={
            'Authorization':'Basic '+credentials}),timeout=10) as page:
        html=page.read()
        assert (b'knowledge' in html.lower() or b'id="file"' in html) if note else b'name="team"' in html
for u in users:
    put(u,u+'-before')
    assert check(u,u+'-before')[1]=='MISS'
    assert check(u,u+'-before')[1]=='HIT'
    put(u,u)
    assert check(u,u)[1]=='MISS'
for workers in (1,8,16):
    n=160
    with concurrent.futures.ThreadPoolExecutor(workers) as pool:
        start=time.perf_counter()
        results=list(pool.map(lambda i:check(users[i%2],users[i%2]),range(n)))
        elapsed=time.perf_counter()-start
    times=sorted(t for t,h in results)
    assert all(h=='HIT' for t,h in results)
    print(f'| {workers} | {n} | {n/elapsed:.1f} | {statistics.median(times):.2f} | {times[151]:.2f} |')
post('alice',dict(op='remove',name='same.txt') if note else dict(op='delete'))
if note:
    assert not post('alice',dict(op='state'))[0]['files']
else:
    try:
        post('alice',dict(op='load'))
    except HTTPError as e:
        assert e.code==422
    else:
        raise AssertionError('deleted project still visible')
check('bob','bob')
