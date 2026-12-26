// GitHub Actions 内运行：用 TOKEN_49450D 独立签 49450d（Vercel 侧该号 refresh token 失效的兜底）
(async () => {
  const t = JSON.parse(process.env.TOKEN_49450D || '{}');
  if (!t.access_token || !t.uid) { console.log('[49450d] missing TOKEN_49450D'); process.exit(0); }
  const base = 'https://www.workbuddy.cn';
  const headers = access => ({
    'Content-Type': 'application/json',
    'Authorization': 'Bearer ' + access,
    'X-User-Id': t.uid,
    'X-Domain': t.domain || 'www.codebuddy.cn',
  });
  const post = async (path, body, hdr) => {
    const r = await fetch(base + path, { method: 'POST', headers: hdr, body: JSON.stringify(body || {}) });
    let j = null; try { j = await r.json(); } catch {}
    return { status: r.status, j };
  };
  let res = await post('/v2/billing/meter/daily-checkin', {}, headers(t.access_token));
  if (res.status === 401 || (res.j && /invalid_token|session expired/i.test(res.j.msg || res.j.error_description || ''))) {
    const rf = await post('/v2/plugin/auth/token/refresh', {}, {
      'Content-Type': 'application/json',
      'X-Refresh-Token': t.refresh_token,
      'X-Auth-Refresh-Source': 'plugin',
    });
    const d = rf.j && (rf.j.data || rf.j);
    if (rf.status === 200 && d && d.accessToken) {
      console.log('[49450d] token refreshed in Actions (must persist to Secret)');
      res = await post('/v2/billing/meter/daily-checkin', {}, headers(d.accessToken));
    } else {
      console.log('[49450d] refresh failed code=' + (d && d.code) + ' msg=' + (d && d.msg));
    }
  }
  console.log('[49450d] HTTP=' + res.status + ' code=' + (res.j && res.j.code) + ' msg=' + (res.j && res.j.msg));
})().catch(e => { console.log('[49450d] ERROR ' + e.message); });
