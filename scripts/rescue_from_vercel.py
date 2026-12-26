import os, json, urllib.request, urllib.error
VT=os.environ.get('VT','')
PID='prj_x0QflGzkyAg1HOdOfelWb6CpglKQ'
H={'Authorization':'Bearer '+VT,'Accept':'application/json','User-Agent':'wb'}
def get(u):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=25)
        return r.status,json.load(r)
    except urllib.error.HTTPError as e:
        try: return e.code,json.load(e)
        except: return e.code,{}
st,p=get(f'https://api.vercel.com/v9/projects/{PID}')
print('PROJECT HTTP',st,'name',p.get('name'),'rootDirectory',p.get('rootDirectory'),'framework',p.get('framework'),'gitRepo',p.get('link'))
st,d=get(f'https://api.vercel.com/v6/deployments?projectId={PID}&limit=4')
print('DEPLOYMENTS HTTP',st)
for x in (d.get('deployments') or []):
    print('  ',x.get('uid'),x.get('state'),x.get('target'),x.get('createdAt'),'sha',str(x.get('gitSource',{}).get('sha'))[:8])
    if x.get('state')=='READY':
        st2,f=get(f'https://api.vercel.com/v2/deployments/{x["uid"]}/files')
        print('   FILES HTTP',st2,[z.get('path') or z.get('name') for z in (f.get('files') or [])][:30])
