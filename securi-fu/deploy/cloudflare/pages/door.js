// The door of the house on Cloudflare Pages. Pictures, fonts, styles and scripts come from Pages itself, everything else comes from the house behind it.
// This is a template: `python3 -m securifu export site` fills in the next two lines and writes it next to the files as _worker.js.
const FILES = {}; // address → its version, its type and whether other websites may show it
const HEADERS = {}; // what every answer carries

const READS = new Set(['GET', 'HEAD']);

/** One of our own files. An address with a version never changes its content, so everybody may keep it for a year. */
async function file(url, request, env) {
  const [, type, shared] = FILES[url.pathname], known = request.headers.get('if-none-match');
  const found = await env.ASSETS.fetch(new Request(new URL(url.pathname, url), { method: request.method, headers: known ? { 'if-none-match': known } : {} }));
  if (found.status !== 200 && found.status !== 304) return null;
  const answer = new Response(found.body, found);
  for (const [name, value] of Object.entries(HEADERS)) answer.headers.set(name, value);
  answer.headers.set('content-type', type);
  answer.headers.set('cache-control', url.searchParams.has('v') ? 'public, max-age=31536000, immutable' : 'public, max-age=3600');
  answer.headers.set('cross-origin-resource-policy', shared ? 'cross-origin' : 'same-origin');
  if (shared) answer.headers.set('access-control-allow-origin', '*');
  if (type.startsWith('image/svg')) answer.headers.set('content-security-policy', "default-src 'none'; style-src 'unsafe-inline'");
  return answer;
}

/** The question as the house wants to hear it: at its own address, and with the address of the visitor from Cloudflare and from nobody else. */
function pass(url, request, env) {
  const inside = new URL(url.pathname + url.search, `https://${env.HOST}`), headers = new Headers(request.headers);
  headers.set('x-forwarded-for', request.headers.get('cf-connecting-ip') ?? '');
  if (headers.get('origin') === url.origin) headers.set('origin', `https://${env.HOST}`);
  return new Request(inside, { method: request.method, headers, body: request.body, redirect: 'manual' });
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url), read = READS.has(request.method), trial = url.hostname !== env.HOST;
    // A house has one address. Until it is connected, the owner can look at everything under the address that Pages gives.
    if (trial && (env.TRIAL !== 'yes' || url.hostname === `www.${env.HOST}`)) return Response.redirect(`https://${env.HOST}${url.pathname}${url.search}`, 301);

    const version = url.searchParams.get('v');
    if (read && FILES[url.pathname] && (!version || version === FILES[url.pathname][0])) { // While a new version goes out, the page may ask for the other one. The house has it.
      const answer = await file(url, request, env);
      if (answer) return answer;
    }

    // What the house calls public is the same for everybody, so it stays here for as long as the house says.
    const key = new Request(url, { headers: request.headers.has('if-none-match') ? { 'if-none-match': request.headers.get('if-none-match') } : {} });
    if (request.method === 'GET') {
      const kept = await caches.default.match(key);
      if (kept) return kept;
    }
    let answer;
    try {
      answer = await env.HOUSE.fetch(pass(url, request, env));
    } catch (problem) {
      console.error('The house does not answer:', problem);
      return new Response('The house is closed for a moment. Please come back in a minute.', { status: 503, headers: { ...HEADERS, 'content-type': 'text/plain; charset=utf-8', 'retry-after': '60', 'cache-control': 'no-store' } });
    }
    answer = new Response(answer.body, answer);
    answer.headers.delete('server');
    if (trial) {
      answer.headers.set('x-robots-tag', 'noindex');
      const next = answer.headers.get('location');
      if (next?.startsWith(`https://${env.HOST}/`)) answer.headers.set('location', url.origin + next.slice(`https://${env.HOST}`.length));
    }
    if (request.method === 'GET' && answer.status === 200 && /^public\b/.test(answer.headers.get('cache-control') ?? '') && !answer.headers.has('set-cookie')) ctx.waitUntil(caches.default.put(new Request(url), answer.clone()));
    return answer;
  },
};
