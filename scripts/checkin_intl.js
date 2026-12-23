// GitHub Actions 内运行：国际版 WorkBuddy 每日签到
// 环境变量 TOKEN_INTL = {access_token, refresh_token, uid, domain}
(async () => {
  const t = JSON.parse(process.env.TOKEN_INTL || '{}');
  if (!t.access_token || !t.uid) { console.log('[intl] missing TOKEN_INTL'); process.exit(0); }
  const base = t.domain === 'www.workbuddy.ai' ? 'https://www.workbuddy.ai' : 'https://www.workbuddy.ai';
  const headers = access => ({
    'Content-Type': 'application/json',
    'Accept': 'application/json',
    'Authorization': 'Bearer ' + access,
    'X-User-Id': t.uid,
    'X-Domain': t.domain || 'www.workbuddy.ai',
    'User-Agent': 'WorkBuddy/5.12.5',
  });
  const post = async (path, body, hdr) => {
    const r = await fetch(base + path, { method: 'POST', headers: hdr, body: JSON.stringify(body || {}) });
    const text = await r.text();
    let j = null; try { j = JSON.parse(text); } catch {}
    return { status: r.status, j, text };
  };
  const path = '/v2/billing/meter/daily-checkin';
  let res = await post(path, {}, headers(t.access_token));
  if (res.status === 401 || (res.j && /invalid_token|session expired/i.test(res.j.msg || res.j.error_description || ''))) {
    const rf = await post('/v2/plugin/auth/token/refresh', {}, {
      'Content-Type': 'application/json',
      'X-Refresh-Token': t.refresh_token,
      'X-Auth-Refresh-Source': 'plugin',
    });
    const d = rf.j && (rf.j.data || rf.j);
    if (rf.status === 200 && d && d.accessToken) {
      console.log('[intl] token refreshed in Actions (must persist to Secret)');
      t.access_token = d.accessToken;
      if (d.refreshToken) t.refresh_token = d.refreshToken;
      res = await post(path, {}, headers(t.access_token));
    } else {
      console.log('[intl] refresh failed code=' + (d && d.code) + ' msg=' + (d && d.msg));
    }
  }
  const code = res.j && res.j.code;
  const ok = res.status === 200 && (code === 0 || code === 10001);
  console.log('[intl] HTTP=' + res.status + ' code=' + code + ' msg=' + (res.j && res.j.msg) + ' ok=' + ok);
  if (!ok) console.log('[intl] response=' + String(res.text).slice(0, 300));
})().catch(e => { console.log('[intl] ERROR ' + e.message); });
