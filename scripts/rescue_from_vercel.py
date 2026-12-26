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
st,f=get('https://api.vercel.com/v2/deployments/dpl_4fnaTHEdN1AhCudughSWHwT4pqGz/files')
print('FILES HTTP',st,'type',type(f).__name__)
if isinstance(f,list):
    for z in f: print('  FILE',z.get('path') or z.get('name'), z.get('type'), z.get('size'))
else: print(str(f)[:500])
