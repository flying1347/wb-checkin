// GitHub Actions 内运行：独立签 87adee（Vercel 侧该号 refresh token 失效的兜底）
// 环境变量 TOKEN_87ADEE = {access_token, refresh_token, uid, domain}
(async () => {
  const t = JSON.parse(process.env.TOKEN_87ADEE || '{}');
  if (!t.access_token || !t.uid) { console.log('[87adee] missing TOKEN_87ADEE'); process.exit(0); }
  const base = 'https://copilot.tencent.com';
  const headers = access => ({
    'Content-Type': 'application/json',
    'Authorization': 'Bearer ' + access,
    'X-User-Id': t.uid,
    ...(t.domain ? { 'X-Domain': t.domain } : {}),
  });
  const post = async (path, body, hdr) => {
    const r = await fetch(base + path, { method: 'POST', headers: hdr, body: JSON.stringify(body || {}) });
    let j = null; try { j = await r.json(); } catch {}
    return { status: r.status, j };
  };
  let res = await post('/v2/billing/meter/daily-checkin', {}, headers(t.access_token));
  // access token 401 时先按官方刷新接口换新再签
  if (res.status === 401 || (res.j && /invalid_token|session expired/i.test(res.j.msg || res.j.error_description || ''))) {
    const rf = await post('/v2/plugin/auth/token/refresh', {}, {
      'Content-Type': 'application/json',
      'X-Refresh-Token': t.refresh_token,
      'X-Auth-Refresh-Source': 'plugin',
    });
    const d = rf.j && (rf.j.data || rf.j);
    if (rf.status === 200 && d && d.accessToken) {
      console.log('[87adee] token refreshed in Actions (must persist to Secret)');
      t.access_token = d.accessToken;
      if (d.refreshToken) t.refresh_token = d.refreshToken;
      res = await post('/v2/billing/meter/daily-checkin', {}, headers(t.access_token));
    } else {
      console.log('[87adee] refresh failed code=' + (d && d.code) + ' msg=' + (d && d.msg));
    }
  }
  console.log('[87adee] HTTP=' + res.status + ' code=' + (res.j && res.j.code) + ' msg=' + (res.j && res.j.msg));
})().catch(e => { console.log('[87adee] ERROR ' + e.message); });
