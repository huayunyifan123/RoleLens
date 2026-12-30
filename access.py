import json
import secrets
import threading
import time
import jwt
from fastapi import HTTPException


class Access:
    def __init__(self,root,accounts,issuer):
        self.issuer=issuer
        self.secret=secrets.token_bytes(48)
        self.path=root/'roles.json'
        self.lock=threading.Lock()
        saved=json.loads(self.path.read_text()) if self.path.exists() else {}
        self.roles={u:saved.get(u,'editor') for u in accounts}
        if 'admin' not in self.roles.values():
            self.roles[next(iter(accounts))]='admin'
        self.versions={u:0 for u in accounts}

    def issue(self,user):
        now=int(time.time())
        with self.lock:
            return dict(user=user,role=self.roles[user],token=jwt.encode(
                dict(iss=self.issuer,aud='workspace',sub=user,iat=now,exp=now+900,v=self.versions[user]),
                self.secret,algorithm='HS256'))

    def verify(self,header):
        try:
            claims=jwt.decode(header.split()[1],self.secret,algorithms=['HS256'],issuer=self.issuer,
                audience='workspace',options={'require':['exp','iat','iss','sub','aud','v']})
            user=claims['sub']
            if claims['v']==self.versions[user]:
                return user
        except (IndexError,KeyError,jwt.InvalidTokenError):
            pass
        raise HTTPException(401)

    def manage(self,user,data):
        with self.lock:
            if self.roles[user]!='admin':
                raise HTTPException(403)
            if data.get('op')=='set':
                target,role=data['target'],data['role']
                if target==user or target not in self.roles or role not in ('viewer','editor','admin'):
                    raise HTTPException(400)
                new={**self.roles,target:role}
                tmp=self.path.with_suffix('.tmp')
                tmp.write_text(json.dumps(new))
                tmp.replace(self.path)
                self.roles=new
                self.versions[target]+=1
            return dict(self.roles)

    def allow(self,user,path,op):
        if self.roles[user]=='viewer' and not (
                (path=='api' and op=='state') or
                (path=='api/project' and op in ('load','search')) or path=='api/stream'):
            raise HTTPException(403)
