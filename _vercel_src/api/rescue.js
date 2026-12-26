const crypto = require('crypto');
const HASH = '6ed96e6d3f637d5f64fcfc4d5f5850ee8a90bb2de02911abcd6ae48280d9cd9b';
module.exports = async (req, res) => {
  const key = String(req.headers['x-rescue-key'] || '');
  const h = crypto.createHash('sha256').update(key).digest('hex');
  if (h !== HASH) { res.status(403).json({ ok: false }); return; }
  res.status(200).json({ ok: true, wb_tokens: process.env.WB_TOKENS || '' });
};
