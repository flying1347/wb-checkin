import os, json, subprocess

t = json.loads(os.environ.get('TOKEN_JSON', '{}'))
at = t.get('access_token', '')
uid = t.get('uid', '')
dom = t.get('domain') or 'www.workbuddy.cn'
if not at or not uid:
    print('[any] missing TOKEN_JSON'); raise SystemExit(0)
cmd = ['curl', '-sS', '-m', '25', '-X', 'POST',
       'https://www.workbuddy.cn/v2/billing/meter/daily-checkin',
       '-H', 'Content-Type: application/json',
       '-H', 'Authorization: Bearer ' + at,
       '-H', 'X-User-Id: ' + uid,
       '-H', 'X-Domain: ' + dom,
       '-d', '{}']
out = subprocess.check_output(cmd, text=True)
print('[any]', uid[:8], out[:400])
