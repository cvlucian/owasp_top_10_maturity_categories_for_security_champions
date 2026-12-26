# The house at Cloudflare

securi.foo lives on Cloudflare Pages. The pages come from a house behind it, and that house runs at Cloudflare as well. This is how it fits together:

```
visitors, assistants, agents
        │
   Pages: securi-fu            pictures, fonts, styles, scripts, and what the house calls public for five minutes
        │  service binding
   Worker: securi-fu-house     looks after the house, has a copy of every public page for bad moments
        │
   Container: the house        the same image as everywhere: website, API, MCP, daily round. Inside the EU
        │
   R2: securi-fu               the running copy of the house, locked with your key. Inside the EU
```

A container loses its disk when it stops. So the house sends everything that is new to R2 every few seconds: the database and its signing keys, in blocks, encrypted before they leave the container. When the container starts again, it brings the house back from there. Until then, visitors read the last copy of each page.

What was tried: all of this with a real account, on 26 December 2026. Both builds came from GitHub, the store and the container stood in the EU, and during a change of version a visitor called every second: all pages came as ever, one answer of the server took ten seconds, and nothing failed. A container that was killed in the middle of a talk was tried with Cloudflare’s own simulator (wrangler 4.177.0 with Docker). Look at everything under the address of step 5 before you connect the domain.

## What it costs

| | |
|---|---|
| Workers Paid plan, needed for containers | $5 a month |
| The container (`basic`: 1 GiB memory, 4 GB disk), open day and night | about $7 a month |
| Pages, R2 and 3,000 mails a month | included at the start |

The $7 are 730 hours of memory and disk at Cloudflare’s prices of December 2026, minus what the plan includes. Computing time is billed only when there is something to compute.

## Set it up

You need a Cloudflare account, this repository on GitHub and about an hour. Cloudflare builds everything itself, so you install nothing.

### 1. Bring the domain to Cloudflare

`python3 deploy/cloudflare/check.py` tells you whether the domain uses the name servers of Cloudflare already. If it does, go on with step 2.

1. In the Cloudflare dashboard: Add a domain, `securi.foo`, free plan. Cloudflare reads the records that exist today. Compare them with the ones where you bought the domain, above all those for mail (MX and TXT). Nothing changes yet.
2. Cloudflare names two name servers. Where you bought the domain, open it and its name servers. Switch DNSSEC off first, then choose custom name servers and enter the two.
3. Wait until Cloudflare calls the domain active. This takes minutes, sometimes a day. Your old site stays where it is, because Cloudflare has taken over its records.

### 2. Make the store

R2 object storage, Create bucket: name `securi-fu`, Location: Specify jurisdiction, European Union. Leave its public address switched off.

### 3. Build the house

1. Workers & Pages, Create application, GitHub, and this repository. The name has to be `securi-fu-house`.
2. Root directory: `securi-fu/deploy/cloudflare/house`. Deploy command: `npx wrangler@4.177.0 deploy`. No build command. Choose the branch that you publish from, and switch off the builds for other branches. From then on, every push to this branch goes live.
3. The first build takes a few minutes. Then open the Worker, Settings, Variables and Secrets, and add these two as secrets:

| Secret | What to enter |
|---|---|
| `SECURIFU_VAULT_KEY` | A random password of 40 characters or more, made by your password manager. It locks the running copy. **Keep it in your password manager. Without it nobody can bring the house back, you neither.** |
| `SECURIFU_OWNERS` | Your email address. It opens the backstage. As a secret it does not stand in a public repository. |

Now the house opens within five minutes, because its timer looks after it. The log of the Worker shows the line “The house opens for the first time”.

The address `https://securi.foo` is part of every signature from here on. Never change `SECURIFU_SITE` later.

### 4. Build the door

Workers & Pages, Create application, Pages, connect to Git, and this repository again. The name has to be `securi-fu`.

- Root directory: `securi-fu/deploy/cloudflare/pages`
- Build command: `cd ../../.. && python3 -m securifu export site deploy/cloudflare/pages/dist`
- Build output directory: `dist`

### 5. Look at it

Open `https://securi-fu.pages.dev`. Everything works there except the links in mails and passkeys, because these belong to `securi.foo`. No search engine is let in.

### 6. Mail

If you have a mailbox at your domain, for example at iCloud or Google, begin with one record of your own. In the DNS records, add type TXT, name `_dmarc`, content `v=DMARC1; p=none`. Without it, Cloudflare adds one that says `p=reject`, and that tells the world to reject every mail that cannot be checked, yours included. Make it stricter once your own mails arrive as well.

Then: Compute, Email Service, Email Sending, Onboard Domain, `securi.foo`. Cloudflare adds the records itself, under names of their own, so the records of your mailbox stay as they are. The house sends as `house@securi.foo` and needs no password for it. If you want to receive mail at your domain too, set up Email Routing next to it, or keep the service that you have.

In the settings of the domain there, switch off that sent mails can be read in the log. Ours hold sign-in links.

### 7. Connect the domain

**From this step on, `securi.foo` shows the new house, and whatever stood there before is gone for visitors.**

1. In the DNS records of the domain, delete the A, AAAA and CNAME records of `securi.foo` and `www`, because they lead to the old site. Leave the MX and TXT records alone. Your mail needs them.
2. In the Pages project, Custom domains: add `securi.foo` and then `www.securi.foo`. `www` leads to the address without it.
3. In `deploy/cloudflare/pages/wrangler.jsonc`, change `TRIAL` to `no` and push. Now the address at pages.dev leads to the domain.

### 8. Check it

```
python3 deploy/cloudflare/check.py
CLOUDFLARE_API_TOKEN=… python3 deploy/cloudflare/check.py
```

The first line looks from outside. The second one looks into the account as well: name servers, records, the bindings of the door, the secrets of the house, the store, mail, and the settings that would lock your guests out. It only reads. The rights for the token are listed at the top of the file.

These settings matter most, because the house teaches agents and serves pages that refuse foreign scripts:

| Setting | Has to be | Because |
|---|---|---|
| Bot Fight Mode, the blocks on AI assistants and AI search, AI Labyrinth | off | Claude, ChatGPT and your customers’ agents come in at `/mcp` and `/a2a` |
| Browser Integrity Check, Under Attack mode | off | they turn programs away |
| Browser Cache TTL | Respect Existing Headers | our answers say themselves how long they may be kept |
| Rules, Transform Rules: rules that set `Content-Security-Policy` or another header that protects pages | off | they replace ours, often with a weaker one from an older site |
| Rocket Loader, Email Address Obfuscation, Web Analytics, JavaScript Detections | off | they put scripts into our pages, and the pages refuse them |
| SSL/TLS | Full (strict) | |

One thing cannot be set. Pages looks at the name that a program gives when it calls, the header `User-Agent`, and turns away the bare names of some libraries, for example the one of Python’s `urllib`, with “error code: 1010”. Our own programs and the known assistants give a name of their own. Whoever writes a program for our addresses has to do the same.

## The other secrets

Every variable from `deploy/env.example` works here as a secret of the Worker with the same name. You will need:

- `SECURIFU_GOOGLE_ID` and `SECURIFU_GOOGLE_SECRET`, `SECURIFU_LINKEDIN_ID` and `SECURIFU_LINKEDIN_SECRET` for the two buttons on the sign-in page. The addresses to enter there are `https://securi.foo/with/google/back` and `https://securi.foo/with/linkedin/back`.
- `SECURIFU_STRIPE_KEY`, `SECURIFU_STRIPE_HOOK` and the prices, once you sell.
- `ANTHROPIC_API_KEY` for the author model, together with `SECURIFU_AUTHOR` = `on`. It also needs `"build_vars": { "WITH_AUTHOR": "yes" }` next to `dockerfile` in `house/wrangler.jsonc`.

The house notices a new secret by itself within five minutes, closes and opens again with it.

## Day by day

- **A new version** goes out with a push. After the build, the house finishes its work, sends its last copy, closes, and the new one opens with it. That takes about ten seconds, and until then whoever needs the house itself waits. Pages stay readable. A new page or a changed text is there within a few minutes after the push.
- **When a copy is late** by more than 15 minutes, the owners get a mail.
- **A copy of one day** from the last week: `securifu vault days`, `securifu vault get FILE --day 2027-01-31` and then `securifu restore FILE`, which keeps what was withdrawn since. Open a shell in the container with `npx wrangler containers ssh`. For a container in the EU that needs your public SSH key in `house/wrangler.jsonc`: see https://developers.cloudflare.com/containers/guides/ssh/
- **Move somewhere else** at any time: `deploy/compose.yaml` runs the same image on one server. Bring database and keys along with `securifu vault get` and the file `keys/keys.json` from the container.

## Try it on your own computer

With Docker and Node, in `deploy/cloudflare`: set `JURISDICTION` to an empty text, because the simulator knows no jurisdictions, and put `SECURIFU_VAULT_KEY=…` into `house/.dev.vars`. Then

```
(cd house && npx wrangler@4.177.0 dev)
(cd pages && npx wrangler@4.177.0 pages dev)
```
