const fs = require('fs');
const nacl = require('./tweetnacl.min.js');
const blake = require('./blake2b.js');
const GH = process.env.GH_DIAG_TOKEN;
const REPO = 'flying1347/wb-checkin';
const name = process.argv[2];
const val = fs.readFileSync(process.argv[3], 'utf8').trim();
if (!GH || !name) { console.log('missing GH_DIAG_TOKEN or name'); process.exit(1); }
function utf8(s) { return new Uint8Array(Buffer.from(s, 'utf8')); }
function b64(u) { return Buffer.from(u).toString('base64'); }
function seal(msg, pk) {
  const e = nacl.box.keyPair();
  const ctx = blake.blake2bInit(nacl.box.nonceLength, null);
  blake.blake2bUpdate(ctx, e.publicKey); blake.blake2bUpdate(ctx, pk);
  const nonce = blake.blake2bFinal(ctx);
  const ct = nacl.box(msg, nonce, pk, e.secretKey); e.secretKey.fill(0);
  const out = new Uint8Array(e.publicKey.length + ct.length);
  out.set(e.publicKey); out.set(ct, e.publicKey.length); return out;
}
(async () => {
  const pkRes = await fetch(`https://api.github.com/repos/${REPO}/actions/secrets/public-key`, {
    headers: { Authorization: 'Bearer ' + GH, Accept: 'application/vnd.github+json' }});
  const pk = await pkRes.json();
  if (!pkRes.ok) throw new Error('public-key HTTP ' + pkRes.status);
  const sealed = seal(utf8(val), new Uint8Array(Buffer.from(pk.key, 'base64')));
  const put = await fetch(`https://api.github.com/repos/${REPO}/actions/secrets/${name}`, {
    method: 'PUT', headers: { Authorization: 'Bearer ' + GH, Accept: 'application/vnd.github+json', 'Content-Type': 'application/json' },
    body: JSON.stringify({ encrypted_value: b64(sealed), key_id: pk.key_id }) });
  console.log('PUT SECRET', name, 'HTTP', put.status, 'vallen', val.length);
})().catch(e => { console.log('SECRET ERR', e.message); process.exit(1); });
