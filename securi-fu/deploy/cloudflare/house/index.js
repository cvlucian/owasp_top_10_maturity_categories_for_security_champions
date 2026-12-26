// The house behind the door: one container with everything in it, one Durable Object that looks after it, and one R2 bucket that keeps its running copy.
import { DurableObject, WorkerEntrypoint } from 'cloudflare:workers';

const PORT = 8000, MINUTE = 60_000;
const NAMES = /^(last|days\/\d{4}-\d{2}-\d{2}|blocks\/[0-9a-f]{64})$/;
const sleep = (ms) => new Promise((done) => setTimeout(done, ms));
const name = (env) => env.NAME || 'house'; // Another name is another house, with nothing in it.
const closed = () => Response.json({ error: 'The house is closed for a moment. Please try again in a minute.' }, { status: 503, headers: { 'retry-after': '60', 'cache-control': 'no-store', 'x-house': 'closed' } });

/** The house writes its running copy here. It is locked before it leaves the container, and only this Worker reaches the bucket. */
export class Vault extends WorkerEntrypoint {
  async fetch(request) {
    const url = new URL(request.url), what = decodeURIComponent(url.pathname.slice(1)), home = `${name(this.env)}/`, box = this.env.STORE;
    if (request.method === 'GET' && !what) {
      const page = await box.list({ prefix: home + (url.searchParams.get('list') ?? ''), cursor: url.searchParams.get('after') || undefined });
      return Response.json({ names: page.objects.map((item) => item.key.slice(home.length)), next: page.truncated ? page.cursor : null });
    }
    if (!NAMES.test(what)) return new Response(null, { status: 400 });
    if (request.method === 'GET') {
      const found = await box.get(home + what);
      return found ? new Response(found.body, { headers: { etag: found.httpEtag } }) : new Response(null, { status: 404 });
    }
    if (request.method === 'DELETE') {
      await box.delete(home + what);
      return new Response(null, { status: 204 });
    }
    if (request.method !== 'PUT') return new Response(null, { status: 405 });
    const only = new Headers();
    for (const rule of ['if-match', 'if-none-match']) if (request.headers.has(rule)) only.set(rule, request.headers.get(rule));
    const done = await box.put(home + what, await request.arrayBuffer(), [...only].length ? { onlyIf: only } : undefined);
    return new Response(null, done ? { status: 204, headers: { etag: done.httpEtag } } : { status: 412 }); // 412: another house has written since.
  }
}

/** The way out for mails, without a password. The binding takes only our own address as the sender. */
export class Mail extends WorkerEntrypoint {
  async fetch(request) {
    if (request.method !== 'POST') return new Response(null, { status: this.env.MAIL ? 204 : 503 });
    const { from, to, subject, text, headers } = await request.json(), parts = /^\s*(.*?)\s*<([^<>]+)>\s*$/.exec(from);
    try {
      await this.env.MAIL.send({ from: parts ? { name: parts[1].replace(/^"|"$/g, ''), email: parts[2] } : from, to, subject, text, headers });
      return new Response(null, { status: 204 });
    } catch (problem) {
      const later = /LIMIT|THROTTL|INTERNAL|DELIVERY/.test(problem.code ?? 'INTERNAL');
      console.error('A mail was not taken:', problem.code ?? problem.name);
      return new Response(String(problem.code ?? ''), { status: later ? 503 : 422 });
    }
  }
}

/** Looks after the container: opens it, closes it when a new version is there, and opens it again when it stops. */
export class House extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    this.fresh = true; // This object starts again with every deployment, so then it looks whether the container has the right image.
    if (ctx.container.running) {
      this.watch();
      ctx.blockConcurrencyWhile(() => this.connect());
    }
  }

  async fetch(request) {
    const url = new URL(request.url), tries = request.method === 'GET' || request.method === 'HEAD' ? 3 : 1; // Only a question may be asked again.
    url.protocol = 'http:';
    for (let left = tries; left; left--) {
      try {
        await this.open();
        return await this.ctx.container.getTcpPort(PORT).fetch(url, request);
      } catch (problem) {
        console.error('The house does not answer:', problem);
        await sleep(300);
      }
    }
    return closed();
  }

  /** The lines out of the container, for the running copy and for mails. They have to lead to the Worker of today, so they are laid again after every deployment. */
  async connect() {
    const box = this.ctx.container;
    await box.interceptOutboundHttp('vault.internal', this.ctx.exports.Vault);
    await box.interceptOutboundHttp('mail.internal', this.ctx.exports.Mail);
    if (box.running) await box.setInactivityTimeout(60 * MINUTE);
  }

  /** Every few minutes: is it open, and do its lines hold? Once there is a running copy, the house never begins from nothing again. */
  async look() {
    await this.open();
    await this.connect();
    if (!(await this.ctx.storage.get('known')) && (await this.env.STORE.head(`${name(this.env)}/last`))) await this.ctx.storage.put('known', true);
  }

  /** Everybody who waits for the house waits for the same opening. */
  open() {
    this.opening ??= this.start().finally(() => { this.opening = undefined; });
    return this.opening;
  }

  async start() {
    const box = this.ctx.container;
    if (this.ready && box.running && !this.fresh) return;
    if (this.fresh && box.running && (await this.ctx.storage.get('mark')) !== (await this.settings()).mark) await this.close(); // It was opened with another image or other settings than today's.
    this.fresh = false;
    if (!box.running) await this.begin();
    for (const last = Date.now() + 2 * MINUTE; ; await sleep(250)) {
      const answer = await box.getTcpPort(PORT).fetch('http://house/healthz').catch(() => null);
      if (answer?.ok) break;
      if (!box.running || Date.now() > last) throw new Error('The house did not open. Its log says why.');
    }
    this.ready = true;
  }

  /** Every variable and secret of this Worker that the house gets, and a mark that changes with them and with the image. */
  async settings() {
    const env = {
      SECURIFU_MODE: 'live', SECURIFU_PROXIES: '1', SECURIFU_VAULT: 'http://vault.internal', ...(this.env.MAIL ? { SECURIFU_MAIL_DOOR: 'http://mail.internal' } : {}),
      ...Object.fromEntries(Object.entries(this.env).filter(([key, value]) => typeof value === 'string' && (key.startsWith('SECURIFU_') || key === 'ANTHROPIC_API_KEY')).sort()),
    };
    const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(JSON.stringify([this.ctx.container.images.house, this.env.SIZE, env])));
    return { env, mark: [...new Uint8Array(digest)].map((byte) => byte.toString(16).padStart(2, '0')).join('') };
  }

  async begin() {
    const box = this.ctx.container, { env, mark } = await this.settings();
    await this.connect();
    box.start({
      image: box.images.house, instance: this.env.SIZE || 'basic', enableInternet: true,
      env: { ...env, SECURIFU_VAULT_KNOWN: (await this.ctx.storage.get('known')) ? 'yes' : 'no' },
    });
    this.watch();
    await this.ctx.storage.put('mark', mark);
    await box.setInactivityTimeout(60 * MINUTE);
  }

  watch() {
    this.gone = this.ctx.container.monitor().then(() => console.log('The house is closed.'), (problem) => console.error('The house has stopped:', problem)).finally(() => { this.ready = false; });
  }

  /** The house finishes its work and sends the last running copy. That takes seconds. It closes later only when the copy does not get through. */
  async close() {
    this.ctx.container.signal(15);
    await Promise.race([this.gone, sleep(3 * MINUTE)]);
    if (this.ctx.container.running) await this.ctx.container.destroy();
  }
}

const house = (env) => (env.JURISDICTION ? env.HOUSE.jurisdiction(env.JURISDICTION) : env.HOUSE).getByName(name(env));

/** Every public page as it was last seen. Visitors read it while the house is closed. */
async function keep(env, key, answer) {
  const tag = answer.headers.get('etag') ?? '', old = await env.STORE.head(key);
  if (old?.customMetadata?.tag === tag) return;
  const headers = JSON.stringify([...answer.headers].filter(([item]) => !['date', 'server', 'connection', 'content-length', 'transfer-encoding'].includes(item)));
  await env.STORE.put(key, await answer.arrayBuffer(), { customMetadata: { tag, headers } });
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url), read = request.method === 'GET' || request.method === 'HEAD', page = read && !url.search && `pages/${name(env)}${url.pathname}`;
    const work = house(env).fetch(request).catch(() => closed());
    let answer = await (page ? Promise.race([work, sleep(4000)]) : work);
    if (page && (!answer || answer.headers.has('x-house'))) {
      const old = await env.STORE.get(page);
      if (old) {
        ctx.waitUntil(work);
        const headers = new Headers(JSON.parse(old.customMetadata.headers));
        headers.set('cache-control', 'no-store');
        headers.set('x-house', 'copy');
        return new Response(request.method === 'HEAD' ? null : old.body, { headers });
      }
      answer = await work;
    }
    if (request.method === 'GET' && page && answer.status === 200 && /^public\b/.test(answer.headers.get('cache-control') ?? '')) ctx.waitUntil(keep(env, page, answer.clone()));
    return answer;
  },

  /** Somebody looks after the house every few minutes, so mails and the daily round do not wait for a visitor. */
  async scheduled(_event, env) {
    await house(env).look();
  },
};
