"""Run inside an isolated CI container with test-only credentials."""
import base64
import json
import os
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError

assert os.environ.get('DISPOSABLE_TEST')=='yes'
note=Path('knowledge.py').exists()
origin='http://127.0.0.1:'+('8765' if note else '8787')
keys=json.loads(Path('/data/accounts.json').read_text())
basic={u:'Basic '+base64.b64encode(f'{u}:{keys[u]}'.encode()).decode() for u in keys}


def post(path,credential,data,expected=200):
    req=Request(origin+'/api'+path,json.dumps(data).encode(),headers={
        'Origin':origin,'Content-Type':'application/json','Authorization':credential})
    try:
        with urlopen(req,timeout=260) as r:
            assert r.status==expected
            if path!='/stream':
                return json.load(r)
            assert r.headers.get_content_type()=='text/event-stream'
            events=[]
            for line in r:
                if line.startswith(b'event: '):
                    name=line.decode().strip()[7:]
                if line.startswith(b'data: '):
                    events.append((name,json.loads(line[6:])))
            assert events[-1][0]=='done',events
            return events
    except HTTPError as e:
        assert e.code==expected,(path,e.code,expected)
        return None


def token(u):
    return 'Bearer '+post('/token',basic[u],{})['token']


def save(auth,text,expected=200):
    if note:
        post('',auth,dict(op='upload',name='demo.txt',raw=base64.b64encode(text.encode()).decode()),expected)
    else:
        post('/project',auth,dict(op='save',name='demo.txt',raw=text),expected)


with urlopen(Request(origin+'/workspace',headers={'Authorization':basic['alice']})) as page:
    assert b'TextDecoderStream' in page.read()
a,b=token('alice'),token('bob')
post('/stream','Bearer invalid',{'q':'hello'},401)
post('/roles',b,dict(op='set',target='alice',role='viewer'),403)
save(b,'Private source: the Atlas release was cancelled.')
post('/roles',a,dict(op='set',target='bob',role='viewer'))
post('/stream',b,dict(q='Atlas'),401)
save(basic['bob'],'forbidden',403)
save(token('bob'),'forbidden',403)
post('/roles',a,dict(op='set',target='bob',role='editor'))
save(a,'The Atlas team released the app in 2024.\nThe Delta project uses Redis for caching.\nThe Orion service runs in Paris.')
rows=[]
for q in ['When did the Atlas team release the app?', 'What does the Delta project use for caching?', 'Where does the Orion service run?']:
    events=post('/stream',a,dict(q=q,user='bob'))
    data=dict(events)
    assert 'Private source' not in str(data) and data['retrieve']['refs']
    assert 'flags' in data['review']
    tokens=[]
    for name,value in events:
        if name=='retry':
            tokens.clear()
        if name=='token':
            tokens.append(value)
    assert ''.join(tokens)==data['compose']['draft']
    assert data['finalize']['source']==1 and data['finalize']['final']
    if 'correct' in data:
        assert sum(k=='review' for k,v in events)==2
        assert data['finalize']['final'] in data['retrieve']['refs'][0]
    assert data['start']['mode']=='ollama'
    rows.append(dict(user_input=q,response=data['finalize']['final'],mode=data['finalize']['mode'],draft=data['compose']['draft'],retrieved_contexts=data['retrieve']['refs']))
assert 'review' not in dict(post('/stream',a,dict(q='zzzzmissing')))
print(json.dumps(rows))
