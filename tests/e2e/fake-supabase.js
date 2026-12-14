// Stands in for Supabase (sign-in, file storage) and for Google's account page in the account
// tests. It checks what the real service checks: PKCE, one-time codes, refresh token rotation and
// the server key. For tests only: it listens on 127.0.0.1 and invents every identity.
const http = require('http');
const crypto = require('crypto');

const PORT = Number(process.env.FAKE_SUPABASE_PORT || 8030);
const ISSUER = `http://127.0.0.1:${PORT}/auth/v1`;
const SERVER_KEY = process.env.SUPABASE_SECRET_KEY;
const { privateKey, publicKey } = crypto.generateKeyPairSync('ec', { namedCurve: 'P-256' });
const jwk = { ...publicKey.export({ format: 'jwk' }), kid: 'test', alg: 'ES256', use: 'sig' };

const users = new Map(); // email or phone -> user
const codes = new Map(); // one-time code -> { user, challenge }
const sessions = new Map(); // refresh token -> user id
const messages = new Map(); // phone -> code
const files = new Map(); // object path -> { type, body }
let lifetime = 3600;

const base64url = (value) => Buffer.from(typeof value === 'string' ? value : JSON.stringify(value)).toString('base64url');

function sign(claims) {
  const body = `${base64url({ alg: 'ES256', typ: 'JWT', kid: 'test' })}.${base64url(claims)}`;
  return `${body}.${crypto.sign('sha256', Buffer.from(body), { key: privateKey, dsaEncoding: 'ieee-p1363' }).toString('base64url')}`;
}

function userFor(provider, contact, name) {
  if (!users.has(contact)) {
    const now = new Date().toISOString();
    users.set(contact, {
      id: crypto.randomUUID(), aud: 'authenticated', role: 'authenticated', created_at: now, updated_at: now, identities: [],
      email: provider === 'google' ? contact : '', phone: provider === 'phone' ? contact.replace('+', '') : '',
      app_metadata: { provider, providers: [provider] }, user_metadata: name ? { full_name: name } : {},
    });
  }
  return users.get(contact);
}

function sessionFor(user) {
  const refresh = crypto.randomBytes(12).toString('hex');
  sessions.set(refresh, user.id);
  const now = Math.floor(Date.now() / 1000);
  const { id, email, phone, aud, role, app_metadata, user_metadata } = user;
  return {
    access_token: sign({ iss: ISSUER, sub: id, aud, role, email, phone, app_metadata, user_metadata, is_anonymous: false, iat: now, exp: now + lifetime, session_id: crypto.randomUUID() }),
    token_type: 'bearer', expires_in: lifetime, expires_at: now + lifetime, refresh_token: refresh, user,
  };
}

const byId = (id) => [...users.values()].find((user) => user.id === id);

http.createServer(async (request, response) => {
  const url = new URL(request.url, `http://127.0.0.1:${PORT}`);
  const chunks = [];
  for await (const chunk of request) chunks.push(chunk);
  const raw = Buffer.concat(chunks);
  const json = () => JSON.parse(raw.toString() || '{}');
  const send = (status, body, headers = {}) => {
    response.writeHead(status, {
      'Access-Control-Allow-Origin': request.headers.origin || '*', 'Access-Control-Allow-Headers': request.headers['access-control-request-headers'] || '*',
      'Access-Control-Allow-Methods': '*', 'Content-Type': typeof body === 'string' ? 'text/html' : 'application/json', ...headers,
    });
    response.end(typeof body === 'string' || Buffer.isBuffer(body) ? body : JSON.stringify(body));
  };
  const path = url.pathname;
  if (request.method === 'OPTIONS') return send(204, '');
  if (path === '/health') return send(200, {});

  // Switches for the tests.
  if (path === '/test/lifetime') { lifetime = json().seconds; return send(200, {}); }
  if (path === '/test/end-sessions') { sessions.clear(); return send(200, {}); }
  if (path === '/test/state') return send(200, { users: [...users.keys()], files: [...files.keys()], messages: Object.fromEntries(messages) });

  if (path === '/auth/v1/.well-known/jwks.json') return send(200, { keys: [jwk] });
  if (path === '/auth/v1/authorize') {
    if (url.searchParams.get('provider') !== 'google' || url.searchParams.get('code_challenge_method')?.toLowerCase() !== 's256') return send(400, { msg: 'unsupported request' });
    const back = (extra) => `/google?${new URLSearchParams({ to: url.searchParams.get('redirect_to'), challenge: url.searchParams.get('code_challenge'), ...extra })}`.replace(/&/g, '&amp;');
    return send(200, `<h1>Choose an account</h1>${['Asha Rao', 'Ravi Menon'].map((name) => `<p><a href="${back({ name })}">${name}</a></p>`).join('')}<p><a href="${back({})}">Cancel</a></p>`);
  }
  if (path === '/google') {
    const to = new URL(url.searchParams.get('to'));
    const name = url.searchParams.get('name');
    if (name) {
      const code = crypto.randomUUID();
      codes.set(code, { user: userFor('google', `${name.split(' ')[0].toLowerCase()}@example.com`, name), challenge: url.searchParams.get('challenge') });
      to.searchParams.set('code', code);
    } else to.searchParams.set('error', 'access_denied');
    return send(302, '', { Location: to.toString() });
  }
  if (path === '/auth/v1/token') {
    const body = json();
    if (url.searchParams.get('grant_type') === 'pkce') {
      const entry = codes.get(body.auth_code);
      codes.delete(body.auth_code);
      const verified = entry && crypto.createHash('sha256').update(body.code_verifier || '').digest('base64url') === entry.challenge;
      return verified ? send(200, sessionFor(entry.user)) : send(400, { error_code: 'bad_code_verifier', msg: 'invalid code' });
    }
    const user = byId(sessions.get(body.refresh_token));
    sessions.delete(body.refresh_token);
    return user ? send(200, sessionFor(user)) : send(400, { error_code: 'refresh_token_not_found', msg: 'Invalid Refresh Token' });
  }
  if (path === '/auth/v1/logout') return send(204, '');
  if (path === '/auth/v1/otp') {
    const { phone } = json();
    messages.set(phone, String(crypto.randomInt(100000, 1000000)));
    return send(200, {});
  }
  if (path === '/auth/v1/verify') {
    const { phone, token } = json();
    if (!token || messages.get(phone) !== token) return send(403, { error_code: 'otp_expired', msg: 'Token has expired or is invalid' });
    messages.delete(phone);
    return send(200, sessionFor(userFor('phone', phone)));
  }

  // Everything below belongs to the API server and needs its key.
  if (request.headers.apikey !== SERVER_KEY) return send(401, { msg: 'server key required' });
  if (path.startsWith('/auth/v1/admin/users/') && request.method === 'DELETE') {
    const user = byId(path.split('/').pop());
    if (!user) return send(404, {});
    users.delete(user.email || `+${user.phone}`);
    return send(200, {});
  }
  if (path.startsWith('/storage/v1/bucket/')) return send(200, { id: path.split('/').pop(), public: false });
  if (path.startsWith('/storage/v1/object/')) {
    const key = path.replace('/storage/v1/object/', '').replace(/^authenticated\//, '');
    if (request.method === 'POST') { files.set(key, { type: request.headers['content-type'], body: raw }); return send(200, {}); }
    if (request.method === 'GET') { const file = files.get(key); return file ? send(200, file.body, { 'Content-Type': file.type }) : send(404, {}); }
    if (request.method === 'DELETE') { json().prefixes.forEach((name) => files.delete(`${key}/${name}`)); return send(200, []); }
  }
  return send(404, {});
}).listen(PORT, '127.0.0.1');
