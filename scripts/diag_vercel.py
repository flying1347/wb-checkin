import os, json, urllib.request, urllib.error, urllib.parse, base64, datetime, subprocess

VTR = os.environ.get('VTR', '')
VT = os.environ.get('VT', '')

def refresh_vercel(rt):
    cid = 'cl_HYyOPBNtFMfHhaUn9L4QPfTZz6TP47bp'
    body = urllib.parse.urlencode({'client_id': cid, 'grant_type': 'refresh_token', 'refresh_token': rt}).encode()
    req = urllib.request.Request('https://api.vercel.com/login/oauth/token', data=body,
        headers={'Content-Type': 'application/x-www-form-urlencoded', 'Accept': 'application/json', 'User-Agent': 'wb'}, method='POST')
    try:
        r = urllib.request.urlopen(req, timeout=20)
        j = json.load(r)
        print('VERCEL REFRESH HTTP', r.status, 'got=', bool(j.get('access_token')))
        return j.get('access_token')
    except urllib.error.HTTPError as e:
        print('VERCEL REFRESH HTTP', e.code, 'body=', e.read().decode('utf-8', 'ignore')[:300])
        return None
    except Exception as e:
        print('VERCEL REFRESH ERR', str(e)[:200])
        return None

if VTR:
    newvt = refresh_vercel(VTR)
    if newvt: VT = newvt
print('VT len=', len(VT))
H = {'Authorization': 'Bearer ' + VT, 'Accept': 'application/json', 'User-Agent': 'wb'}

def get(u):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=25)
        return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        try: return e.code, json.load(e)
        except: return e.code, {}
    except Exception as e: return 0, {'err': str(e)}

st, d = get('https://api.vercel.com/v9/projects')
proj = next((p for p in (d.get('projects') or []) if 'wb-checkin' in p.get('name', '')), None)
if not proj:
    print('project not found', str(d)[:200]); raise SystemExit(0)
pid = proj['id']
print('project', proj['name'], pid)

obj = None
for u in [f'https://api.vercel.com/v10/projects/{pid}/env?decrypt=true&source=vercel-cli:env:pull',
          f'https://api.vercel.com/v3/env/pull/{pid}/production?source=vercel-cli:env:pull']:
    st, e = get(u)
    print('FETCH', u.split('api.vercel.com')[1][:70], 'HTTP', st, 'keys=', list(e.keys()) if isinstance(e, dict) else '-')
    if st == 200:
        envs = e.get('envs') or []
        if isinstance(e.get('env'), dict):
            print('  pull env keys=', list(e['env'].keys()))
            val = e['env'].get('WB_TOKENS')
            if isinstance(val, str) and val.strip().startswith('{'):
                try: obj = json.loads(val); print('  parsed from /v3/env/pull keys=', list(obj.keys())); break
                except Exception as ex: print('  parse err', ex)
        for x in envs:
            val = x.get('value')
            print('  ENV', x.get('key'), 'vallen=', len(val) if isinstance(val, str) else val, 'challenge=', e.get('error'))
            if x.get('key') == 'WB_TOKENS' and isinstance(val, str) and val.strip().startswith('{'):
                try: obj = json.loads(val); print('  parsed from /v10 keys=', list(obj.keys())); break
                except Exception as ex: print('  parse err', ex)
        if obj: break

diag = {}
if obj:
    def jwtexp(t):
        try:
            p = t.split('.')[1]; p += '=' * (-len(p) % 4)
            j = json.loads(base64.urlsafe_b64decode(p))
            return datetime.datetime.fromtimestamp(j['exp'], datetime.timezone(datetime.timedelta(hours=8))).strftime('%Y-%m-%d %H:%M')
        except: return 'n/a'

    def post(base, path, headers):
        req = urllib.request.Request(base + path, data=b'{}', headers=headers, method='POST')
        try:
            r = urllib.request.urlopen(req, timeout=20); return r.status, json.load(r)
        except urllib.error.HTTPError as ex:
            try: return ex.code, json.load(ex)
            except: return ex.code, {}
        except Exception as ex: return 0, {'err': str(ex)}

    items = obj.items() if isinstance(obj, dict) else [(str(i), v) for i, v in enumerate(obj)]
    for k, v in items:
        if not isinstance(v, dict):
            print('ITEM', str(k)[:8], type(v).__name__); continue
        uid = v.get('uid') or v.get('userId') or ''
        at = v.get('access_token') or v.get('accessToken') or ''
        rt = v.get('refresh_token') or v.get('refreshToken') or ''
        dom = v.get('domain') or 'www.workbuddy.cn'
        print('=== ACCOUNT', str(k)[:8], 'uid=', uid[:8], 'domain=', dom,
              'ATexp=', jwtexp(at), 'RTexp=', jwtexp(rt), 'ATlen=', len(at), 'RTlen=', len(rt))
        row = {'uid': uid, 'ATexp': jwtexp(at), 'RTexp': jwtexp(rt), 'domain': dom}
        for base in ['https://www.workbuddy.cn', 'https://copilot.tencent.com']:
            h = {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + at,
                 'X-User-Id': uid, 'X-Domain': dom, 'Accept': 'application/json', 'User-Agent': 'wb'}
            st2, j = post(base, '/v2/billing/meter/daily-checkin', h)
            print('  checkin', base.split('//')[1], 'HTTP', st2, 'code', j.get('code'), 'msg', str(j.get('msg'))[:90])
            row[base] = {'http': st2, 'code': j.get('code'), 'msg': str(j.get('msg'))[:120]}
            if st2 == 401:
                rf = {'Content-Type': 'application/json', 'X-Refresh-Token': rt,
                      'X-Auth-Refresh-Source': 'plugin', 'Accept': 'application/json', 'User-Agent': 'wb'}
                st3, j2 = post(base, '/v2/plugin/auth/token/refresh', rf)
                d2 = j2.get('data') or {}
                print('  refresh', base.split('//')[1], 'HTTP', st3, 'code', j2.get('code'),
                      'msg', str(j2.get('msg'))[:90], 'gotAT=', bool(d2.get('accessToken')))
                row[base]['refresh'] = {'http': st3, 'code': j2.get('code'), 'msg': str(j2.get('msg'))[:120]}
        diag[str(k)[:8]] = row

payload = {'vt': VT, 'wb': obj, 'diag': diag}
with open('/tmp/rescue_payload.json', 'w', encoding='utf-8') as f:
    json.dump(payload, f)
try:
    pk = json.load(urllib.request.urlopen('https://api.github.com/repos/flying1347/wb-checkin/actions/secrets/public-key', timeout=20))
    with open('/tmp/pk.json', 'w') as f: json.dump(pk, f)
    sealed = subprocess.check_output(['node', 'scripts/seal_out.js', '/tmp/pk.json', '/tmp/rescue_payload.json'], text=True).strip()
    print('SEALED=' + sealed)
except Exception as e:
    print('SEAL ERR', str(e)[:200])
