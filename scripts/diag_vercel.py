import json, urllib.request, urllib.error, urllib.parse, subprocess

CID = 'cl_HYyOPBNtFMfHhaUn9L4QPfTZz6TP47bp'
body = urllib.parse.urlencode({'client_id': CID, 'scope': 'openid offline_access'}).encode()
req = urllib.request.Request('https://api.vercel.com/login/oauth/device-authorization', data=body,
    headers={'Content-Type': 'application/x-www-form-urlencoded', 'Accept': 'application/json', 'User-Agent': 'wb'}, method='POST')
try:
    r = urllib.request.urlopen(req, timeout=25)
    j = json.load(r)
except urllib.error.HTTPError as e:
    print('DEVICE INIT HTTP', e.code, e.read().decode('utf-8', 'ignore')[:300])
    raise SystemExit(1)
print('DEVICE init HTTP', r.status)
print('USER_CODE=' + str(j.get('user_code')))
print('VERIFY_URI=' + str(j.get('verification_uri_complete') or j.get('verification_uri')))
print('EXPIRES_IN=' + str(j.get('expires_in')) + ' INTERVAL=' + str(j.get('interval')))
with open('/tmp/device.json', 'w') as f: json.dump(j, f)
try:
    pk = json.load(urllib.request.urlopen('https://api.github.com/repos/flying1347/wb-checkin/actions/secrets/public-key', timeout=20))
    with open('/tmp/pk.json', 'w') as f: json.dump(pk, f)
    sealed = subprocess.check_output(['node', 'scripts/seal_out.js', '/tmp/pk.json', '/tmp/device.json'], text=True).strip()
    print('SEALED_DEVICE=' + sealed)
except Exception as e:
    print('SEAL ERR', str(e)[:200])
