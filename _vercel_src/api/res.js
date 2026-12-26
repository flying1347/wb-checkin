// WorkBuddy 四号积分逐包到期分析 — Vercel Serverless（2026-11-13）
// 余额以 get-user-resource-summary 为准（官方口径），逐包明细只用来算到期风险
// 关键结论（2026-11-13 实测）：
//   1) get-user-resource 只在 www.workbuddy.cn 域可用，copilot 域 400 EOF
//   2) 真实结构 data.Response.Data.Accounts[]，字段 PascalCase
//   3) 精确余额看 CapacityRemainPrecise（CapacityRemain 是整数截断）
//   4) PackageCode 含 TCACA_code_008_ 的是「体验版 500 基础月额度」，官方 TotalCredits 不计入 → 加总时必须剔除
export const maxDuration = 60;

const HOSTS = ["https://www.workbuddy.cn", "https://copilot.tencent.com"];
const PATHS = ["/billing/meter/get-user-resource", "/v2/billing/meter/get-user-resource"];
const SUM = "/billing/meter/get-user-resource-summary";
const ACCOUNTS = "/console/accounts";
const REFRESH = "/v2/plugin/auth/token/refresh";

const EXCLUDE = /_008_|体验版/;

async function postJSON(url, headers, body) {
  const r = await fetch(url, { method: "POST", headers, body: body || "{}" });
  const txt = await r.text();
  try { return { status: r.status, j: JSON.parse(txt) }; } catch (e) { return { status: r.status, j: { raw: txt.slice(0, 120) } }; }
}

async function tryRefresh(rt) {
  const r = await fetch(HOSTS[1] + REFRESH, {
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

function findPkgs(node, depth) {
  if (!node || typeof node !== "object" || depth > 4) return null;
  if (Array.isArray(node)) {
    const hit = node.find((x) => x && typeof x === "object" && ("CapacityRemain" in x || "CapacityType" in x));
    return hit ? node : null;
  }
  const prefer = ["Accounts", "Data", "Response"];
  const keys = prefer.filter((k) => k in node).concat(Object.keys(node).filter((k) => !prefer.includes(k)));
  for (const k of keys) {
    const r = findPkgs(node[k], depth + 1);
    if (r && r.length) return r;
  }
  return null;
}

async function getResource(uid, acc, state) {
  let at = acc.access_token;
  let lastErr = "";
  for (const host of HOSTS) {
    for (const p of PATHS) {
      let r = await postJSON(host + p, mkHeaders(uid, at, acc.domain));
      if (r.j && (r.j.code === 401 || r.j.code === 403 || r.status === 401) && acc.refresh_token && !state.refreshed) {
        const nf = await tryRefresh(acc.refresh_token);
        if (nf && nf.code === 0 && nf.data && nf.data.accessToken) {
          at = nf.data.accessToken;
          state.refreshed = true;
          r = await postJSON(host + p, mkHeaders(uid, at, acc.domain));
        }
      }
      if (r.j && r.j.code === 0 && r.j.data) {
        const list = findPkgs(r.j.data, 0);
        if (list && list.length) return { ok: true, list };
        lastErr = "empty @" + host.replace("https://", "");
      } else {
        lastErr = "http" + r.status + " code" + (r.j && r.j.code);
      }
    }
  }
  return { ok: false, err: lastErr };
}

async function getSummary(uid, acc, state) {
  let at = acc.access_token;
  for (const host of HOSTS) {
    let r = await postJSON(host + SUM, mkHeaders(uid, at, acc.domain));
    if (r.j && (r.j.code === 401 || r.j.code === 403 || r.status === 401) && acc.refresh_token && !state.refreshed) {
      const nf = await tryRefresh(acc.refresh_token);
      if (nf && nf.code === 0 && nf.data && nf.data.accessToken) {
        at = nf.data.accessToken;
        state.refreshed = true;
        r = await postJSON(host + SUM, mkHeaders(uid, at, acc.domain));
      }
    }
    if (r.j && r.j.code === 0 && r.j.data) return { ok: true, d: r.j.data };
  }
  return { ok: false };
}

async function getNick(uid, acc) {
  try {
    const r = await fetch(HOSTS[0] + ACCOUNTS, { headers: mkHeaders(uid, acc.access_token, acc.domain) });
    const j = await r.json();
    const list = (j && j.data && j.data.accounts) || [];
    const hit = list.find((a) => a.uid === uid);
    return hit ? hit.nickname : "";
  } catch (e) { return ""; }
}

function norm(pk, now) {
  const remain = Number(pk.CapacityRemainPrecise ?? pk.CapacityRemain ?? 0);
  const end = Number(pk.DeductionEndTime ?? 0);
  const h = end ? Math.round((end - now) / 36e5) : null;
  const attrs = {};
  for (const a of pk.AccountAttributes || []) attrs[a.Key] = a.Value;
  return {
    code: String(pk.PackageCode || ""),
    n: String(pk.PackageName || "?").replace("CodeBuddy个人版", "").slice(0, 14),
    r: Number(remain.toFixed(2)),
    size: Number(pk.CapacitySize || 0),
    used: Number(pk.CapacityUsed || 0),
    c: pk.CreateTime ? new Date(Number(pk.CreateTime)).toISOString().slice(0, 16).replace("T", " ") : "",
    src: attrs.grantSource || "",
    d: end ? new Date(end).toISOString().slice(0, 10) : "常驻",
    h,
    s: Number(pk.Status ?? 0),
    b: h === null ? "" : h <= 24 ? "24h" : h <= 72 ? "3d" : "",
  };
}

// 同名包归并（每天一个 100 分活动包，只关心最近到期日和合计）
function group(pkgs) {
  const m = new Map();
  for (const p of pkgs) {
    const g = m.get(p.n) || { n: p.n, r: 0, cnt: 0, d: p.d, h: p.h, b: p.b };
    g.r = Number((g.r + p.r).toFixed(2));
    g.cnt++;
    if (p.h !== null && (g.h === null || p.h < g.h)) { g.h = p.h; g.d = p.d; g.b = p.b; }
    m.set(p.n, g);
  }
  return [...m.values()].sort((a, b) => (a.h ?? 9e9) - (b.h ?? 9e9));
}

export default async function handler(req, res) {
  res.setHeader("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0");
  let accounts = {};
  try { accounts = JSON.parse(process.env.WB_TOKENS || "{}"); } catch (e) {}
  const uids = Object.keys(accounts);
  if (!uids.length) return res.status(200).json({ summary: "WB_TOKENS 为空" });

  const now = Date.now();
  const state = { refreshed: false };
  const rows = await Promise.all(uids.map(async (uid, i) => {
    const acc = accounts[uid] || {};
    const [s, sum, nick] = await Promise.all([getResource(uid, acc, state), getSummary(uid, acc, state), getNick(uid, acc)]);
    const base = { no: i + 1, uid6: uid.slice(0, 6), nick };
    if (!sum.ok) return Object.assign(base, { ok: false, err: "summary 拉取失败" });
    const official = Number(sum.d.TotalCredits || 0);
    const groups = {};
    for (const g of sum.d.CreditGroups || []) groups[g.Kind] = Number(g.CycleRemainCapacity || 0);
    if (!s.ok) return Object.assign(base, { ok: true, total: Number(official.toFixed(2)), plan: sum.d.SubscriptionPackageName || "", pkgs: [], err: s.err });
    const live = s.list.map((p) => norm(p, now)).filter((p) => p.s === 0 && p.r > 0 && !EXCLUDE.test(p.code));
    const exp7 = live.filter((p) => p.h !== null && p.h <= 168).reduce((a, p) => a + p.r, 0);
    const exp30 = live.filter((p) => p.h !== null && p.h <= 720).reduce((a, p) => a + p.r, 0);
    const g = group(live);
    const soon = g.find((x) => x.h !== null) || null;
    const byDate = {};
    for (const p of live) if (p.h !== null) byDate[p.d] = Number(((byDate[p.d] || 0) + p.r).toFixed(2));
    // 全部补偿/返还款项（不限时间，含已用完的）
    const grants = s.list
      .map((p) => norm(p, now))
      .filter((p) => /compensation|refund|rebate/i.test(p.src) || /返还|补偿|退还/.test(p.n))
      .sort((a, b) => (a.c < b.c ? 1 : -1));
    return Object.assign(base, {
      ok: true,
      total: Number(official.toFixed(2)),
      plan: sum.d.SubscriptionPackageName || "",
      expiring: Number(live.reduce((a, p) => a + p.r, 0).toFixed(2)),
      nPkgs: live.length,
      exp7: Number(exp7.toFixed(2)),
      exp30: Number(exp30.toFixed(2)),
      soonest: soon ? soon.d : "",
      urgent: live.filter((p) => p.b).length,
      byDate,
      grants,
      pkgs: g.slice(0, 5),
    });
  }));

  const ok = rows.filter((r) => r.ok);
  const sum = (k) => Number(ok.reduce((a, r) => a + (r[k] || 0), 0).toFixed(2));
  const out = {
    time: new Date().toISOString(),
    summary: "四号合计 " + sum("total") + "；7天内到期 " + sum("exp7") + "；30天内到期 " + sum("exp30") +
      "；最快到期 " + (ok.map((r) => r.soonest).filter(Boolean).sort()[0] || "-"),
    total: sum("total"),
    exp7: sum("exp7"),
    exp30: sum("exp30"),
    accounts: rows,
    tokenRefreshed: state.refreshed,
  };
  console.log("[res] " + JSON.stringify(out));
  res.status(200).json(out);
}
