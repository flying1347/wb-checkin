import os, json, urllib.request, urllib.error
VT=os.environ.get('VT','')
PID='prj_x0QflGzkyAg1HOdOfelWb6CpglKQ'
H={'Authorization':'Bearer '+VT,'Accept':'application/json','User-Agent':'vercel-cli/50.0.0',
   'x-vercel-cli-session-id':'diag','x-vercel-cli-invocation-id':'diag'}
urls=[
 f'https://api.vercel.com/v10/projects/{PID}/env?decrypt=true&source=vercel-cli%3Aenv%3Apull',
 f'https://api.vercel.com/v10/projects/{PID}/env?decrypt=true&source=vercel-cli:env:pull&target=production',
 f'https://api.vercel.com/v3/env/pull/{PID}/production?source=vercel-cli:env:pull',
]
for u in urls:
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=25)
        body=r.read().decode('utf-8','ignore')
        print('URL',u.split('api.vercel.com')[1][:95],'HTTP',r.status)
        print('  HEADERS',{k:v for k,v in r.headers.items() if k.lower() in ('www-authenticate','x-vercel-id','content-type')})
        try:
            e=json.loads(body)
            envs=e.get('envs') or []
            for x in envs: print('  ENV',x.get('key'),'type',x.get('type'),'vallen',len(str(x.get('value') or '')),'extra keys',[k for k in x.keys() if k not in ('key','value','type','target','id','createdAt','updatedAt')])
            if 'env' in e:
                for k,v in e['env'].items():
                    if k in ('WB_TOKENS','RUNKEY'): print('  DOTENV',k,'vallen',len(str(v or '')))
        except Exception as ex: print('  parse',ex,'head',repr(body[:80]))
    except urllib.error.HTTPError as e:
        print('URL',u.split('api.vercel.com')[1][:95],'HTTP',e.code,'HEADERS',{k:v for k,v in e.headers.items() if 'auth' in k.lower()})
        print('  BODY',e.read().decode('utf-8','ignore')[:300])
