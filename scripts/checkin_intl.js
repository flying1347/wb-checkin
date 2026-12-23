// GitHub Actions 内运行：国际版 WorkBuddy 每日签到（用 curl，避开 Node fetch 的网关 401）
// 环境变量 TOKEN_INTL = {access_token, refresh_token, uid, domain}
const cp = require('child_process');
const t = JSON.parse(process.env.TOKEN_INTL || '{}');
if (!t.access_token || !t.uid) { console.log('[intl] missing TOKEN_INTL'); process.exit(0); }
console.log('[intl] diag uid=' + t.uid.slice(0, 8) + ' ATlen=' + t.access_token.length + ' RTlen=' + (t.refresh_token || '').length + ' domain=' + t.domain);

function post(path, extraHeaders) {
  const args = ['-sS', '-m', '30', '-o', '/tmp/intl_resp.txt', '-w', '%{http_code}',
    '-X', 'POST', 'https://www.workbuddy.ai' + path,
    '-H', 'Content-Type: application/json', '-H', 'Accept: application/json'];
  for (const [k, v] of Object.entries(extraHeaders)) args.push('-H', k + ': ' + v);
  args.push('-d', '{}');
  let code = '000';
  try { code = cp.execFileSync('curl', args, { encoding: 'utf8' }).trim(); } catch (e) { code = 'ERR'; }
  let j = null, raw = '';
  try { raw = require('fs').readFileSync('/tmp/intl_resp.txt', 'utf8'); j = JSON.parse(raw); } catch {}
  return { code, j, raw };
}

const authHeaders = access => ({
  'Authorization': 'Bearer ' + access,
  'X-User-Id': t.uid,
  'X-Domain': t.domain || 'www.workbuddy.ai',
});
const path = '/v2/billing/meter/daily-checkin';
let res = post(path, authHeaders(t.access_token));
if (res.code === '401' || (res.j && /invalid_token|session expired/i.test(res.j.msg || ''))) {
  const rf = post('/v2/plugin/auth/token/refresh', {
    'X-Refresh-Token': t.refresh_token,
    'X-Auth-Refresh-Source': 'plugin',
  });
  const d = rf.j && (rf.j.data || rf.j);
  if (rf.code === '200' && d && d.accessToken) {
    console.log('[intl] token refreshed in Actions (must persist to Secret)');
    t.access_token = d.accessToken;
    if (d.refreshToken) t.refresh_token = d.refreshToken;
    res = post(path, authHeaders(t.access_token));
  } else {
    console.log('[intl] refresh failed code=' + (d && d.code) + ' msg=' + (d && d.msg));
  }
}
const code = res.j && res.j.code;
const ok = (res.code === '200' || res.code === '400') && (code === 0 || code === 10001);
console.log('[intl] HTTP=' + res.code + ' code=' + code + ' msg=' + (res.j && res.j.msg) + ' ok=' + ok);
if (!ok) console.log('[intl] response=' + String(res.raw).replace(/\s+/g, ' ').slice(0, 200));
