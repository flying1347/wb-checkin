// GitHub Actions 内运行：用 TOKEN_49450D 独立签 49450d（Vercel 侧该号 refresh token 失效的兜底）
// 用 curl 而非 Node fetch，避开网关 401（与 checkin_intl.js 同策略）
const cp = require('child_process');
const t = JSON.parse(process.env.TOKEN_49450D || '{}');
if (!t.access_token || !t.uid) { console.log('[49450d] missing TOKEN_49450D'); process.exit(0); }
console.log('[49450d] diag uid=' + t.uid.slice(0, 8) + ' ATlen=' + t.access_token.length + ' domain=' + t.domain);

function post(path, extraHeaders) {
  const args = ['-sS', '-m', '30', '-o', '/tmp/wb494_resp.txt', '-w', '%{http_code}',
    '-X', 'POST', 'https://www.workbuddy.cn' + path,
    '-H', 'Content-Type: application/json', '-H', 'Accept: application/json'];
  for (const [k, v] of Object.entries(extraHeaders)) args.push('-H', k + ': ' + v);
  args.push('-d', '{}');
  let code = '000';
  try { code = cp.execFileSync('curl', args, { encoding: 'utf8' }).trim(); } catch (e) { code = 'ERR'; }
  let j = null, raw = '';
  try { raw = require('fs').readFileSync('/tmp/wb494_resp.txt', 'utf8'); j = JSON.parse(raw); } catch {}
  return { code, j, raw };
}

const authHeaders = access => ({
  'Authorization': 'Bearer ' + access,
  'X-User-Id': t.uid,
  'X-Domain': t.domain || 'www.codebuddy.cn',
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
    console.log('[49450d] token refreshed in Actions (must persist to Secret)');
    t.access_token = d.accessToken;
    if (d.refreshToken) t.refresh_token = d.refreshToken;
    res = post(path, authHeaders(t.access_token));
  } else {
    console.log('[49450d] refresh failed code=' + (d && d.code) + ' msg=' + (d && d.msg));
  }
}
const code = res.j && res.j.code;
const ok = (res.code === '200' || res.code === '400') && (code === 0 || code === 10001);
console.log('[49450d] HTTP=' + res.code + ' code=' + code + ' msg=' + (res.j && res.j.msg) + ' ok=' + ok);
if (!ok) console.log('[49450d] response=' + String(res.raw).replace(/\s+/g, ' ').slice(0, 200));
