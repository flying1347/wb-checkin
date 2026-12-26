import json, urllib.request, urllib.error, urllib.parse, subprocess, os, time, base64, datetime

CID = 'cl_HYyOPBNtFMfHhaUn9L4QPfTZz6TP47bp'
DC = os.environ.get('DEVICE_CODE', '')

def post_form(url, params):
    body = urllib.parse.urlencode(params).encode()
    req = urllib.request.Request(url, data=body, headers={
        'Content-Type': 'application/x-www-form-urlencoded', 'Accept': 'application/json', 'User-Agent': 'wb'}, method='POST')
    try:
        r = urllib.request.urlopen(req, timeout=25)
        return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        try: return e.code, json.load(e)
        except: return e.code, {}

def set_secret(name, val):
    p = '/tmp/_secval.txt'
    with open(p, 'w', encoding='utf-8') as f: f.write(val)
    print(subprocess.check_output(['node', 'scripts/gh_set_secret.js', name, p], text=True).strip())

def getj(url, headers):
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=25)
        return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        try: return e.code, json.load(e)
        except: return e.code, {}

def postj(url, headers):
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, data=b'{}', headers=headers, method='POST'), timeout=20)
        return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        try: return e.code, json.load(e)
        except: return e.code, {}
    except Exception as e: return 0, {'err': str(e)}

print('POLL start dclen=', len(DC))
vt = None
for i in range(60):
    st, j = post_form('https://api.vercel.com/login/oauth/token',
                      {'client_id': CID, 'grant_type': 'urn:ietf:params:oauth:grant-type:device_code', 'device_code': DC})
    if st == 200 and j.get('access_token'):
        print('AUTHORIZED iteration', i)
        vt = j['access_token']
        set_secret('VERCEL_DIAG_TOKEN', vt)
        if j.get('refresh_token'): set_secret('VERCEL_DIAG_REFRESH', j['refresh_token'])
        break
    err = str(j.get('error', ''))
    if err in ('expired_token', 'access_denied'):
        print('POLL STOP', err); raise SystemExit(1)
    if i % 6 == 0: print('POLL pending', i, err)
    time.sleep(5)
if not vt:
    print('POLL TIMEOUT - user did not authorize'); raise SystemExit(1)

H = {'Authorization': 'Bearer ' + vt, 'Accept': 'application/json', 'User-Agent': 'wb'}
st, d = getj('https://api.vercel.com/v9/projects', H)
proj = next((p for p in (d.get('projects') or []) if 'wb-checkin' in p.get('name', '')), None)
if not proj:
    print('project not found', str(d)[:200]); raise SystemExit(1)
pid = proj['id']
print('project', proj['name'], pid)

obj = None
for u in [f'https://api.vercel.com/v10/projects/{pid}/env?decrypt=true&source=vercel-cli:env:pull',
          f'https://api.vercel.com/v3/env/pull/{pid}/production?source=vercel-cli:env:pull']:
    st, e = getj(u, H)
    print('FETCH', u.split('api.vercel.com')[1][:65], 'HTTP', st)
    if st == 200:
        if isinstance(e.get('env'), dict) and isinstance(e['env'].get('WB_TOKENS'), str):
            try: obj = json.loads(e['env']['WB_TOKENS']); print('parsed WB_TOKENS keys=', list(obj.keys())); break
            except Exception as ex: print('parse err', ex)
        for x in (e.get('envs') or []):
            if x.get('key') == 'WB_TOKENS' and isinstance(x.get('value'), str) and x['value'].strip().startswith('{'):
                try: obj = json.loads(x['value']); print('parsed WB_TOKENS keys=', list(obj.keys())); break
                except Exception as ex: print('parse err', ex)
        if obj: break
if not obj:
    print('NO WB_TOKENS'); raise SystemExit(1)

def jwtexp(t):
    try:
        p = t.split('.')[1]; p += '=' * (-len(p) % 4)
        j = json.loads(base64.urlsafe_b64decode(p))
        return datetime.datetime.fromtimestamp(j['exp'], datetime.timezone(datetime.timedelta(hours=8))).strftime('%Y-%m-%d %H:%M')
    except: return 'n/a'

for uid, v in obj.items():
    if not isinstance(v, dict): continue
    at = v.get('access_token') or ''
    rt = v.get('refresh_token') or ''
    dom = v.get('domain') or 'www.workbuddy.cn'
    print('=== ACCOUNT', uid[:8], 'ATexp=', jwtexp(at), 'RTexp=', jwtexp(rt), 'domain=', dom)
    good = False
    for base in ['https://www.workbuddy.cn', 'https://copilot.tencent.com']:
        h = {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + at,
             'X-User-Id': uid, 'X-Domain': dom, 'Accept': 'application/json', 'User-Agent': 'wb'}
        st2, j = postj(base + '/v2/billing/meter/daily-checkin', h)
        print('  checkin', base.split('//')[1], 'HTTP', st2, 'code', j.get('code'), 'msg', str(j.get('msg'))[:80])
        if j.get('code') in (0, 10001):
            good = True; break
        if st2 == 401 and rt:
            rf = {'Content-Type': 'application/json', 'X-Refresh-Token': rt,
                  'X-Auth-Refresh-Source': 'plugin', 'Accept': 'application/json', 'User-Agent': 'wb'}
            st3, j2 = postj(base + '/v2/plugin/auth/token/refresh', rf)
            d2 = j2.get('data') or {}
            print('  refresh', base.split('//')[1], 'HTTP', st3, 'code', j2.get('code'), 'msg', str(j2.get('msg'))[:80], 'gotAT=', bool(d2.get('accessToken')))
            if st3 == 200 and d2.get('accessToken'):
                at = d2['accessToken']; v['access_token'] = at
                if d2.get('refreshToken'): v['refresh_token'] = d2['refreshToken']; rt = d2['refreshToken']
                st4, j4 = postj(base + '/v2/billing/meter/daily-checkin',
                                {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + at,
                                 'X-User-Id': uid, 'X-Domain': dom, 'Accept': 'application/json', 'User-Agent': 'wb'})
                print('  re-checkin HTTP', st4, 'code', j4.get('code'), 'msg', str(j4.get('msg'))[:80])
                if j4.get('code') in (0, 10001): good = True; break
    if good:
        name = 'TOKEN_' + uid[:6].upper()
        set_secret(name, json.dumps({'uid': uid, 'access_token': v.get('access_token'), 'refresh_token': v.get('refresh_token'), 'domain': dom}))
        print('RESCUED', uid[:8], '-> Secret', name)
    else:
        print('UNRESCUED', uid[:8], 'needs re-login')
