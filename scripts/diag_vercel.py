import json, urllib.request, urllib.error, urllib.parse, subprocess, os

CID = 'cl_HYyOPBNtFMfHhaUn9L4QPfTZz6TP47bp'
MODE = os.environ.get('DIAG_MODE', 'init')

def post(url, params):
    body = urllib.parse.urlencode(params).encode()
    req = urllib.request.Request(url, data=body, headers={
        'Content-Type': 'application/x-www-form-urlencoded', 'Accept': 'application/json', 'User-Agent': 'wb'}, method='POST')
    try:
        r = urllib.request.urlopen(req, timeout=25)
        return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        try: return e.code, json.load(e)
        except: return e.code, {}

if MODE == 'init':
    st, j = post('https://api.vercel.com/login/oauth/device-authorization',
                 {'client_id': CID, 'scope': 'openid offline_access'})
    print('DEVICE init HTTP', st)
    if st != 200: print('BODY', str(j)[:300]); raise SystemExit(1)
    print('USER_CODE=' + str(j.get('user_code')))
    print('VERIFY_URI=' + str(j.get('verification_uri_complete') or j.get('verification_uri')))
    print('EXPIRES_IN=' + str(j.get('expires_in')))
    with open('/tmp/device_code.txt', 'w') as f: f.write(j['device_code'])
    print(subprocess.check_output(['node', 'scripts/gh_set_secret.js', 'VERCEL_DEVICE_CODE', '/tmp/device_code.txt'], text=True).strip())
else:
    dc = os.environ.get('DEVICE_CODE', '')
    print('POLL start dclen=', len(dc))
    for i in range(60):
        st, j = post('https://api.vercel.com/login/oauth/token',
                     {'client_id': CID, 'grant_type': 'urn:ietf:params:oauth:grant-type:device_code', 'device_code': dc})
        if st == 200 and j.get('access_token'):
            print('POLL OK iteration', i)
            with open('/tmp/vca.txt', 'w') as f: f.write(j['access_token'])
            print(subprocess.check_output(['node', 'scripts/gh_set_secret.js', 'VERCEL_DIAG_TOKEN', '/tmp/vca.txt'], text=True).strip())
            if j.get('refresh_token'):
                with open('/tmp/vcr.txt', 'w') as f: f.write(j['refresh_token'])
                print(subprocess.check_output(['node', 'scripts/gh_set_secret.js', 'VERCEL_DIAG_REFRESH', '/tmp/vcr.txt'], text=True).strip())
            raise SystemExit(0)
        err = str(j.get('error', ''))
        if err in ('expired_token', 'access_denied'):
            print('POLL STOP', err); raise SystemExit(1)
        if i % 6 == 0: print('POLL pending', i, err)
        import time; time.sleep(5)
    print('POLL TIMEOUT')
