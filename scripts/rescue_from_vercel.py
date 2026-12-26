import os, json, base64, datetime, subprocess, time, urllib.request, urllib.error

VT = os.environ.get('VT', '')
RK = os.environ.get('RESCUE_KEY', '')
PID = 'prj_x0QflGzkyAg1HOdOfelWb6CpglKQ'
H = {'Authorization': 'Bearer ' + VT, 'Accept': 'application/json', 'User-Agent': 'wb'}
SRC = '_vercel_src'

files = []
for rel in ['api/checkin.js', 'api/sum.js', 'api/res.js', 'api/rescue.js', 'package.json']:
    p = os.path.join(SRC, rel)
    data = open(p, 'rb').read()
    files.append({'file': rel, 'data': base64.b64encode(data).decode()})
    print('PREPARE', rel, len(data))

payload = {'name': 'wb-checkin', 'target': 'production', 'files': files}
req = urllib.request.Request('https://api.vercel.com/v13/deployments',
    data=json.dumps(payload).encode(),
    headers={**H, 'Content-Type': 'application/json'}, method='POST')
try:
    r = urllib.request.urlopen(req, timeout=40)
    d = json.load(r)
except urllib.error.HTTPError as e:
    print('DEPLOY HTTP', e.code, e.read().decode('utf-8', 'ignore')[:500]); raise SystemExit(1)
uid = d.get('id') or d.get('uid')
print('DEPLOY CREATED', uid, 'state', d.get('readyState'), 'url', d.get('url'))

for i in range(45):
    try:
        rr = urllib.request.urlopen(urllib.request.Request(f'https://api.vercel.com/v13/deployments/{uid}', headers=H), timeout=25)
        s = json.load(rr)
        st = s.get('readyState')
        if i % 4 == 0: print('DEPLOY state', st, 'i', i)
        if st in ('READY', 'ERROR', 'CANCELED'):
            print('DEPLOY FINAL', st, 'error', s.get('error'))
            break
    except Exception as e:
        print('DEPLOY poll err', str(e)[:100])
    time.sleep(4)
else:
    print('DEPLOY TIMEOUT'); raise SystemExit(1)

obj = None
for i in range(20):
    try:
        req = urllib.request.Request('https://wb-checkin.vercel.app/api/rescue', headers={'x-rescue-key': RK, 'User-Agent': 'wb'})
        j = json.load(urllib.request.urlopen(req, timeout=25))
        v = j.get('wb_tokens')
        if isinstance(v, str) and v.strip():
            obj = json.loads(v)
            print('RESCUE endpoint OK iteration', i, 'keys=', list(obj.keys()))
            break
        print('endpoint empty', i, j.get('ok'))
    except urllib.error.HTTPError as e:
        print('endpoint HTTP', e.code, 'i', i)
    except Exception as e:
        print('endpoint ERR', str(e)[:100], 'i', i)
    time.sleep(4)
if not obj:
    print('RESCUE FAILED'); raise SystemExit(1)

def jwtexp(t):
    try:
        p = t.split('.')[1]; p += '=' * (-len(p) % 4)
        j = json.loads(base64.urlsafe_b64decode(p))
        return datetime.datetime.fromtimestamp(j['exp'], datetime.timezone(datetime.timedelta(hours=8))).strftime('%Y-%m-%d %H:%M')
    except: return 'n/a'

def set_secret(name, val):
    with open('/tmp/_secval.txt', 'w', encoding='utf-8') as f: f.write(val)
    print(subprocess.check_output(['node', 'scripts/gh_set_secret.js', name, '/tmp/_secval.txt'], text=True).strip())

def postj(url, headers):
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, data=b'{}', headers=headers, method='POST'), timeout=20)
        return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        try: return e.code, json.load(e)
        except: return e.code, {}
    except Exception as e: return 0, {'err': str(e)}

for uid, v in obj.items():
    if not isinstance(v, dict): continue
    at = v.get('access_token') or ''
    rt = v.get('refresh_token') or ''
    dom = v.get('domain') or 'www.workbuddy.cn'
    print('=== ACCOUNT', uid[:8], 'ATexp=', jwtexp(at), 'RTexp=', jwtexp(rt), 'domain=', dom)
    good = False
    for base in ['https://www.workbuddy.cn', 'https://copilot.tencent.com']:
        for path in ['/v2/billing/meter/daily-checkin', '/billing/meter/daily-checkin']:
            h = {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + at,
                 'X-User-Id': uid, 'X-Domain': dom, 'Accept': 'application/json', 'User-Agent': 'wb'}
            st, j = postj(base + path, h)
            code = j.get('code')
            print('  ', base.split('//')[1], path, 'HTTP', st, 'code', code, 'msg', str(j.get('msg'))[:80])
            if code in (0, 10001):
                good = True; break
        if good: break
    if good:
        name = 'TOKEN_' + uid[:6].upper()
        set_secret(name, json.dumps({'uid': uid, 'access_token': at, 'refresh_token': rt, 'domain': dom}))
        print('RESCUED', uid[:8], '-> Secret', name)
    else:
        print('UNRESCUED', uid[:8], 'needs re-login')
