import os, json, urllib.request, urllib.error
VT=os.environ.get('VT','')
H={'Authorization':'Bearer '+VT,'Accept':'application/json','User-Agent':'wb'}
def get(u):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=25)
        return r.status,json.load(r)
    except urllib.error.HTTPError as e:
        try: return e.code,json.load(e)
        except: return e.code,{}
uid='dpl_14eKdjtBsqY7N22gjWewLC5mmWfM'
st,d=get(f'https://api.vercel.com/v13/deployments/{uid}')
print('DEPLOY HTTP',st,'readyState',d.get('readyState'),'error',d.get('error'),'status',d.get('status'))
print('KEYS',list(d.keys()))
for k in ['errorCode','errorMessage','build','readyStateAt','createdAt','target']:
    if k in d: print(' ',k,'=',str(d[k])[:300])
st,e=get(f'https://api.vercel.com/v2/deployments/{uid}/events')
print('EVENTS HTTP',st,'type',type(e).__name__,'len',len(e) if hasattr(e,'__len__') else '-')
arr = e if isinstance(e,list) else (e.get('events') or [])
for x in arr[:20]: print('  EV',str(x)[:300])
