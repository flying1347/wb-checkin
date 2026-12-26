// WorkBuddy 多账号每日签到 — Vercel Serverless 版（2026-09-30 从 CF Worker 移植）
// 环境变量: WB_TOKENS = {"uid": {"access_token","refresh_token","domain"}, ...}（vercel env add 注入）
// 定时: vercel.json cron "0 0 * * *" = UTC 00:00 = 北京时间每天 08:00
// GET /api/checkin           → 跑一轮签到（幂等）并返回结果；带 x-vercel-cron 头（定时触发）或 ?key=<RUNKEY> 放行
// token 自愈: access 剩余 <10 天或签到异常时自动刷新（刷新结果仅本次会话内生效；
//            无持久存储，refresh_token 轮换后旧 RT 仍在复用窗口内可用；
//            兜底：access 全失效前（约 55 天）本机跑 refresh+vercel env add 更新一次）
// Hobby 档函数有执行时限，显式声明 60 秒（4 账号并行后远用不满）
export const maxDuration = 60;

const API = "https://copilot.tencent.com";
const CHECKIN = "/v2/billing/meter/daily-checkin";
const REFRESH = "/v2/plugin/auth/token/refresh";
const REFRESH_BEFORE_DAYS = 10;

function jwtExp(t) {
  try {
    let p = t.split(".")[1];
    p += "=".repeat((4 - (p.length % 4)) % 4);
    const j = JSON.parse(Buffer.from(p.replace(/-/g, "+").replace(/_/g, "/"), "base64").toString("utf8"));
    return j.exp || 0;
  } catch (e) { return 0; }
}

async function postJSON(url, headers) {
  const r = await fetch(url, { method: "POST", headers });
  const txt = await r.text();
  try { return JSON.parse(txt); } catch (e) { return { raw: txt.slice(0, 200) }; }
}

async function tryRefresh(rt) {
  return postJSON(API + REFRESH, {
    "Content-Type": "application/json",
    "X-Refresh-Token": rt,
    "X-Auth-Refresh-Source": "plugin",
  });
}

async function checkinOne(accounts, uid, acc) {
  const tag = "uid=" + uid.slice(0, 8) + "…";
  const at = acc.access_token;
  const rt = acc.refresh_token;
  const exp = jwtExp(at);
  const remain = exp ? (exp - Date.now() / 1000) / 86400 : null;

  const headers = {
    "Content-Type": "application/json",
    "Accept": "application/json",
    "Authorization": "Bearer " + at,
    "X-User-Id": uid,
    "X-Domain": acc.domain || "",
  };
  let j = await postJSON(API + CHECKIN, headers);
  let code = j && j.code;

  const needRefresh = (remain !== null && remain < REFRESH_BEFORE_DAYS) || (code !== 0 && code !== 10001);
  if (needRefresh && rt) {
    const r = await tryRefresh(rt);
    if (r && r.code === 0 && r.data && r.data.accessToken) {
      const newAt = r.data.accessToken;
      accounts[uid] = Object.assign({}, acc, { access_token: newAt, refreshed_at: new Date().toISOString() });
      j = await postJSON(API + CHECKIN, Object.assign({}, headers, { "Authorization": "Bearer " + newAt }));
      code = j && j.code;
    } else {
      return "fail|[" + tag + "] token刷新失败，需本机刷新后 vercel env add 更新: " + JSON.stringify(r).slice(0, 120);
    }
  }

  if (code === 0) {
    const d = j.data || {};
    return "ok|[" + tag + "] 签到成功 credit=" + (d.credit != null ? d.credit : d.today_credit != null ? d.today_credit : "?") + " streak=" + (d.streak_days != null ? d.streak_days : "?");
  }
  if (code === 10001) return "ok|[" + tag + "] 今日已签到(幂等)";
  return "fail|[" + tag + "] 失败 code=" + code + " body=" + JSON.stringify(j).slice(0, 160);
}

async function runAll() {
  const raw = process.env.WB_TOKENS || "";
  let accounts = {};
  try { accounts = raw ? JSON.parse(raw) : {}; } catch (e) {}
  const uids = Object.keys(accounts);
  // 并行签到：串行 4 账号约 15 秒逼近 Hobby 时限，并行压到 ~5 秒
  const results = await Promise.all(uids.map(async (uid) => {
    try {
      const r = await checkinOne(accounts, uid, accounts[uid]);
      return { r, err: null };
    } catch (e) {
      return { r: null, err: "[uid=" + uid.slice(0, 8) + "…] 异常 " + (e && e.message) };
    }
  }));
  const lines = [];
  let ok = 0;
  for (const { r, err } of results) {
    if (r) {
      if (r.startsWith("ok")) ok++;
      lines.push(r.slice(r.indexOf("|") + 1));
    } else {
      lines.push(err);
    }
  }
  return {
    time: new Date().toISOString(),
    summary: "签到完成 " + ok + "/" + uids.length,
    detail: lines,
  };
}

export default async function handler(req, res) {
  const isCron = !!(req.headers && req.headers["x-vercel-cron"]);
  const key = req.url && req.url.indexOf("key=") >= 0 ? (req.url.split("key=")[1] || "").split("&")[0] : "";
  if (!isCron && process.env.RUNKEY && key !== process.env.RUNKEY) {
    console.log("[checkin] 403 forbidden (isCron=false, key mismatch)");
    res.status(403).send("forbidden");
    return;
  }
  try {
    const out = await runAll();
    console.log("[checkin] " + JSON.stringify(out)); // 2026-10-13: 结果落日志，便于云端验收
    // 防缓存：Vercel cron 命中缓存会静默跳过函数且不留日志（2026-10-01 实测踩坑）
    res.setHeader("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0");
    res.status(200).json(out);
  } catch (e) {
    console.error("[checkin-error] " + String(e && e.stack || e));
    res.status(500).json({ summary: "异常", error: String(e && e.message) });
  }
}
