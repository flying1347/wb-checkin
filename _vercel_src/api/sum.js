// WorkBuddy 四号积分汇总 — Vercel Serverless（2026-11-11 新增）
// 复用 checkin 的 WB_TOKENS 环境变量，逐号拉 get-user-resource-summary 并求和
// 只输出聚合数字与昵称，不含任何令牌 / 完整 uid
export const maxDuration = 60;

const HOST = "https://copilot.tencent.com";
const HOST2 = "https://www.workbuddy.cn";
const SUM = "/billing/meter/get-user-resource-summary";
const ACCOUNTS = "/console/accounts";
const REFRESH = "/v2/plugin/auth/token/refresh";

async function postJSON(url, headers, body) {
  const r = await fetch(url, { method: "POST", headers, body: body || "{}" });
  const txt = await r.text();
  try { return { status: r.status, j: JSON.parse(txt) }; } catch (e) { return { status: r.status, j: { raw: txt.slice(0, 120) } }; }
}

async function tryRefresh(rt) {
  const r = await fetch(HOST + REFRESH, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Refresh-Token": rt, "X-Auth-Refresh-Source": "plugin" },
  });
  const txt = await r.text();
  try { return JSON.parse(txt); } catch (e) { return null; }
}

function mkHeaders(uid, at, domain) {
  return {
    "Content-Type": "application/json",
    "Accept": "application/json",
    "Authorization": "Bearer " + at,
    "X-User-Id": uid,
    "X-Domain": domain || "",
  };
}

async function getSummary(uid, acc, state) {
  let at = acc.access_token;
  for (const host of [HOST, HOST2]) {
    let r = await postJSON(host + SUM, mkHeaders(uid, at, acc.domain));
    if (r.j && (r.j.code === 401 || r.j.code === 403 || r.status === 401) && acc.refresh_token) {
      const nf = await tryRefresh(acc.refresh_token);
      if (nf && nf.code === 0 && nf.data && nf.data.accessToken) {
        at = nf.data.accessToken;
        state.refreshed = true;
        r = await postJSON(host + SUM, mkHeaders(uid, at, acc.domain));
      }
    }
    if (r.j && r.j.code === 0 && r.j.data) return { ok: true, data: r.j.data, host };
  }
  return { ok: false };
}

async function getNick(uid, acc) {
  try {
    const r = await fetch(HOST2 + ACCOUNTS, { headers: mkHeaders(uid, acc.access_token, acc.domain) });
    const j = await r.json();
    const list = (j && j.data && j.data.accounts) || [];
    const hit = list.find((a) => a.uid === uid);
    return hit ? hit.nickname : "";
  } catch (e) { return ""; }
}

function pick(d) {
  const groups = d.CreditGroups || [];
  const base = groups.find((g) => g.Kind === "plan_base");
  const bonus = groups.find((g) => g.Kind === "plan_bonus");
  const benefit = groups.find((g) => g.Kind === "benefit");
  return {
    total: Number(d.TotalCredits || 0),
    base: base ? Number(base.CycleRemainCapacity || 0) : 0,
    bonus: bonus ? Number(bonus.CycleRemainCapacity || 0) : 0,
    benefit: benefit ? Number(benefit.CycleRemainCapacity || 0) : 0,
    plan: d.SubscriptionPackageName || "",
  };
}

// 逐包明细：算 7 天内要过期的积分（2026-09 那笔 1600 整包过期后加的监控）
const RESOURCE = "/billing/meter/get-user-resource";
const WEEK = 7 * 86400000;

async function getExpiring(uid, acc, state) {
  const hosts = [HOST2, HOST];
  for (const host of hosts) {
    try {
      const r = await postJSON(host + RESOURCE, mkHeaders(uid, acc.access_token, acc.domain));
      if (!(r.j && r.j.code === 0 && r.j.data)) continue;
      const pk = r.j.data.Packages || r.j.data.packages || [];
      const now = Date.now();
      let total = 0, soonest = 0;
      for (const p of pk) {
        const remain = Number(p.CapacityRemain || 0);
        const end = Number(p.DeductionEndTime || 0);
        if (remain <= 0 || !end) continue;
        if (end > now && end - now < WEEK) {
          total += remain;
          if (!soonest || end < soonest) soonest = end;
        }
      }
      return {
        exp7d: Number(total.toFixed(2)),
        soonest: soonest ? new Date(soonest).toISOString() : "",
      };
    } catch (e) { /* 换下一个域 */ }
  }
  return { exp7d: null, soonest: "" };
}

export default async function handler(req, res) {
  res.setHeader("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0");
  let accounts = {};
  try { accounts = JSON.parse(process.env.WB_TOKENS || "{}"); } catch (e) {}
  const uids = Object.keys(accounts);
  if (!uids.length) return res.status(200).json({ summary: "WB_TOKENS 为空" });

  const state = { refreshed: false };
  const rows = await Promise.all(uids.map(async (uid, i) => {
    const acc = accounts[uid] || {};
    const [s, ex] = await Promise.all([getSummary(uid, acc, state), getExpiring(uid, acc, state)]);
    const nick = s.ok ? await getNick(uid, acc) : "";
    if (!s.ok) return { idx: i + 1, tag: uid.slice(0, 6), nick, ok: false };
    const p = pick(s.data);
    return Object.assign({ idx: i + 1, tag: uid.slice(0, 6), nick, ok: true, exp7d: ex.exp7d, expireAt: ex.soonest }, p);
  }));

  const total = rows.reduce((a, r) => a + (r.ok ? r.total : 0), 0);
  const okCount = rows.filter((r) => r.ok).length;
  const expTotal = rows.reduce((a, r) => a + (r.ok && r.exp7d != null ? r.exp7d : 0), 0);
  const out = {
    time: new Date().toISOString(),
    summary: "四号合计 " + total.toFixed(2) + "（" + okCount + "/" + uids.length + " 成功）7天内到期 " + expTotal.toFixed(2),
    total: Number(total.toFixed(2)),
    expiring7d: Number(expTotal.toFixed(2)),
    accounts: rows.map((r) => ({
      no: r.idx, uid6: r.tag, nick: r.nick || "(未取到昵称)",
      ok: r.ok, remain: r.ok ? Number(r.total.toFixed(2)) : null,
      base: r.ok ? Number(r.base.toFixed(2)) : null,
      bonus: r.ok ? Number(r.bonus.toFixed(2)) : null,
      benefit: r.ok ? Number(r.benefit.toFixed(2)) : null,
      exp7d: r.ok ? r.exp7d : null,
      expireAt: r.expireAt || "",
      plan: r.plan || "",
    })),
    tokenRefreshed: state.refreshed,
  };
  console.log("[sum] " + JSON.stringify(out));
  res.status(200).json(out);
}
