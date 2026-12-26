import os, json, base64, datetime, subprocess, time, urllib.request, urllib.error

RK = os.environ.get('RESCUE_KEY', '')
URL = 'https://wb-checkin.vercel.app/api/rescue'
obj = None
for i in range(30):
    try:
        req = urllib.request.Request(URL, headers={'x-rescue-key': RK, 'User-Agent': 'wb'})
        r = urllib.request.urlopen(req, timeout=25)
        j = json.load(r)
        v = j.get('wb_tokens')
        if isinstance(v, str) and v.strip():
            try: obj = json.loads(v)
            except Exception as e: print('WB_TOKENS parse fail', e, 'len', len(v)); raise SystemExit(1)
            print('RESCUE endpoint OK iteration', i, 'keys=', list(obj.keys()))
            break
        print('endpoint ready but WB_TOKENS empty', i, 'ok=', j.get('ok'))
    except urllib.error.HTTPError as e:
        print('endpoint HTTP', e.code, 'iteration', i)
    except Exception as e:
        print('endpoint ERR', type(e).__name__, str(e)[:100], 'iteration', i)
    time.sleep(5)
if not obj:
    print('RESCUE FAILED: no WB_TOKENS'); raise SystemExit(1)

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
