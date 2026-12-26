import os, json, base64, time, urllib.request, urllib.error

VT = os.environ.get('VT', '')
H = {'Authorization': 'Bearer ' + VT, 'Accept': 'application/json', 'User-Agent': 'wb'}
files = []
for rel in ['api/checkin.js', 'api/sum.js', 'api/res.js', 'package.json']:
    data = open(os.path.join('_vercel_src', rel), 'rb').read()
    files.append({'file': rel, 'data': data.decode('utf-8')})
    print('PREPARE', rel, len(data))
payload = {'name': 'wb-checkin', 'target': 'production', 'files': files}
req = urllib.request.Request('https://api.vercel.com/v13/deployments',
    data=json.dumps(payload).encode(),
    headers={**H, 'Content-Type': 'application/json'}, method='POST')
try:
    d = json.load(urllib.request.urlopen(req, timeout=40))
except urllib.error.HTTPError as e:
    print('DEPLOY HTTP', e.code, e.read().decode('utf-8', 'ignore')[:400]); raise SystemExit(1)
uid = d.get('id') or d.get('uid')
print('DEPLOY CREATED', uid)
for i in range(45):
    s = json.load(urllib.request.urlopen(urllib.request.Request(f'https://api.vercel.com/v13/deployments/{uid}', headers=H), timeout=25))
    if i % 4 == 0: print('DEPLOY state', s.get('readyState'), 'i', i)
    if s.get('readyState') in ('READY', 'ERROR', 'CANCELED'):
        print('DEPLOY FINAL', s.get('readyState'), 'errorCode', s.get('errorCode'))
        break
    time.sleep(4)
else:
    print('DEPLOY TIMEOUT'); raise SystemExit(1)
try:
    r = urllib.request.urlopen(urllib.request.Request('https://wb-checkin.vercel.app/api/rescue', headers={'x-rescue-key': 'x'}), timeout=15)
    print('WARNING rescue endpoint STILL ALIVE HTTP', r.status)
except urllib.error.HTTPError as e:
    print('RESCUE ENDPOINT REMOVED HTTP', e.code)
