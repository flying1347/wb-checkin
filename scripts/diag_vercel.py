import os, json, urllib.request, urllib.error, base64, datetime

import urllib.parse
VTR = os.environ.get('VTR', '')
VT = os.environ.get('VT', '')

def refresh_vercel(rt):
    cid = 'cl_HYyOPBNtFMfHhaUn9L4QPfTZz6TP47bp'
    eps = ['https://api.vercel.com/login/oauth/token']
    try:
        meta = json.load(urllib.request.urlopen('https://vercel.com/.well-known/openid-configuration', timeout=20))
        print('discovery token_endpoint=', meta.get('token_endpoint'))
        if meta.get('token_endpoint'): eps.insert(0, meta['token_endpoint'])
    except Exception as e:
        print('discovery ERR', str(e)[:100])
    for ep in eps:
        try:
            body = urllib.parse.urlencode({'client_id': cid, 'grant_type': 'refresh_token', 'refresh_token': rt}).encode()
            req = urllib.request.Request(ep, data=body, headers={'Content-Type': 'application/x-www-form-urlencoded', 'Accept': 'application/json', 'User-Agent': 'wb'}, method='POST')
            r = urllib.request.urlopen(req, timeout=20)
            j = json.load(r)
            print('VERCEL REFRESH', ep.split('/')[-1], 'HTTP', r.status, 'got_token=', bool(j.get('access_token') or j.get('token')))
            if j.get('access_token'): return j['access_token']
            if j.get('token'): return j['token']
        except urllib.error.HTTPError as e:
            print('VERCEL REFRESH', ep.split('/')[-1], 'HTTP', e.code, e.read().decode('utf-8', 'ignore')[:200])
        except Exception as e:
            print('VERCEL REFRESH', ep.split('/')[-1], 'ERR', str(e)[:120])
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
print('projects HTTP', st, 'count=', len(d.get('projects', [])) if isinstance(d, dict) else '-')
proj = next((p for p in (d.get('projects') or []) if 'wb-checkin' in p.get('name', '')), None)
if not proj:
    print('project not found', str(d)[:300]); raise SystemExit(0)
pid = proj['id']
print('project', proj['name'], pid)
st, e = get(f'https://api.vercel.com/v9/projects/{pid}/env')
print('env HTTP', st, 'count=', len(e.get('envs', [])) if isinstance(e, dict) else '-')
envs = e.get('envs') or []
obj = None
for x in envs:
    val = x.get('value')
    print('ENV', x.get('key'), 'len=', len(val) if isinstance(val, str) else val,
          'type=', x.get('type'), 'target=', x.get('target'), 'updated=', x.get('updatedAt'))
    if x.get('key') in ('WB_TOKENS', 'TOKENS') and isinstance(val, str) and val.strip().startswith('{'):
        try:
            obj = json.loads(val)
            print('  parsed keys=', list(obj.keys()) if isinstance(obj, dict) else type(obj).__name__)
        except Exception as ex:
            print('  parse fail', ex)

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
        print('=== ACCOUNT key=', str(k)[:16], 'uid=', uid[:8], 'domain=', dom,
              'ATexp=', jwtexp(at), 'RTexp=', jwtexp(rt), 'ATlen=', len(at), 'RTlen=', len(rt))
        for base in ['https://www.workbuddy.cn', 'https://copilot.tencent.com']:
            h = {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + at,
                 'X-User-Id': uid, 'X-Domain': dom, 'Accept': 'application/json', 'User-Agent': 'wb'}
            st2, j = post(base, '/v2/billing/meter/daily-checkin', h)
            print('  checkin', base.split('//')[1], 'HTTP', st2, 'code', j.get('code'), 'msg', str(j.get('msg'))[:90])
            if st2 == 401:
                rf = {'Content-Type': 'application/json', 'X-Refresh-Token': rt,
                      'X-Auth-Refresh-Source': 'plugin', 'Accept': 'application/json', 'User-Agent': 'wb'}
                st3, j2 = post(base, '/v2/plugin/auth/token/refresh', rf)
                d2 = j2.get('data') or {}
                print('  refresh', base.split('//')[1], 'HTTP', st3, 'code', j2.get('code'),
                      'msg', str(j2.get('msg'))[:90], 'gotAT=', bool(d2.get('accessToken')))
