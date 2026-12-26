import os, json, urllib.request, urllib.error, base64

VT = os.environ.get('VT', '')
H = {'Authorization': 'Bearer ' + VT, 'Accept': 'application/json', 'User-Agent': 'wb'}
PID = 'prj_x0QflGzkyAg1HOdOfelWb6CpglKQ'

def getj(u, headers):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers=headers), timeout=25)
        return r.status, r.read().decode('utf-8', 'ignore')
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode('utf-8', 'ignore')

def shape(v):
    if not isinstance(v, str):
        return 'type=' + type(v).__name__
    s = v.strip()
    tags = []
    if s.startswith('{'): tags.append('jsonobj')
    if s.startswith('['): tags.append('jsonarr')
    if '\n' in s: tags.append('multiline')
    if ',' in s: tags.append('comma')
    if '=' in s: tags.append('equals')
    if s.startswith('eyJ'): tags.append('jwt-ish')
    return 'len=%d tags=%s head=%r' % (len(s), '+'.join(tags) or 'plain', s[:3])

urls = [
    f'https://api.vercel.com/v10/projects/{PID}/env?decrypt=true&source=vercel-cli:env:pull',
    f'https://api.vercel.com/v3/env/pull/{PID}/production?source=vercel-cli:env:pull',
    f'https://api.vercel.com/v9/projects/{PID}/env',
]
for u in urls:
    st, txt = getj(u, H)
    print('URL', u.split('api.vercel.com')[1][:80], 'HTTP', st, 'len', len(txt))
    try:
        e = json.loads(txt)
    except Exception:
        print('  NOT JSON; head chars=', repr(txt[:120].replace('\n', '\\n'))[:160])
        # .env 文本格式：只打印 key 和形态，不打印值
        for line in txt.splitlines():
            if '=' in line and not line.startswith('#'):
                k, v = line.split('=', 1)
                print('  DOTENV KEY', k.strip(), shape(v.strip().strip('"\'')))
        continue
    if isinstance(e, dict):
        print('  topkeys', list(e.keys()))
        env = e.get('env')
        if isinstance(env, dict):
            print('  env dict keys', list(env.keys()))
            for k, v in env.items():
                print('    KEY', k, shape(v))
        envs = e.get('envs')
        if isinstance(envs, list):
            print('  envs list len', len(envs))
            for x in envs:
                if isinstance(x, dict):
                    print('    KEY', x.get('key'), 'target=', x.get('target'), 'type=', x.get('type'), shape(x.get('value')))
