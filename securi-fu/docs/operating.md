# Running the house

This guide takes you from an empty server to an open house, and through the jobs that come later. All commands run in the folder `securi-fu/deploy` on the server.

## What you need

- A Linux server with Docker and its compose plugin. One processor and 2 GB of memory are enough to begin.
- The names `securi.foo` and `www.securi.foo` pointing to it (A and AAAA records), and the ports 80 and 443 open.
- A mail account for sending. Without mail nobody can sign in.

## The first start

```
cp env.example .env && chmod 600 .env        # then fill it in
docker compose build
docker compose run --rm web keys new         # the signing keys of the house
docker compose run --rm web check            # what is still missing
docker compose up -d
```

Choose the address in `HOST` well. It becomes a part of every certificate and signature, so a house cannot move to another address later. For trying things out, use a server and an address that you give up afterwards.

`check` also knocks at the mail server, compares the prices with Stripe and lists open gaps in the legal texts. Run it again until no line begins with `[stop]`.

Copy the signing keys to a safe, encrypted place outside the server, then delete the loose copy:

```
docker compose cp web:/data/keys/keys.json keys.json
```

Whoever has this file can sign certificates in your name. If you lose it, you need new keys.

| Service | What it does |
|---|---|
| `web` | the website, the API, MCP and A2A |
| `rounds` | sends mail every minute, makes the daily round at 05:00 UTC and keeps a copy of the database |
| `door` | Caddy. Gets the certificate for https and passes everything on to `web` |

All three have a read-only file system, limits for memory and processes, and almost none of the rights that a container usually has. The data live in the volume `house`. No service keeps a log of visitors.

If you put another proxy in the place of `door`, let it take in requests of up to 64 KB completely before it passes them on. nginx does so by itself. Otherwise a few slow visitors can keep the whole house busy.

### Signing in with Google and LinkedIn

People can always sign in with a link by email or a passkey. Google and LinkedIn are switched on as soon as their id and secret are set.

1. **Google.** Open the Google Cloud console, make a project, fill in the consent screen with the name, the logo and the address of your privacy page, and create an OAuth client of the type web application. Add `https://securi.foo/with/google/back` as an authorised redirect address. Put the client id and the secret into `SECURIFU_GOOGLE_ID` and `SECURIFU_GOOGLE_SECRET`. The scopes are `openid`, `email` and `profile`, which need no review by Google.
2. **LinkedIn.** Open the LinkedIn developer portal, create an app for your company page and ask for the product “Sign In with LinkedIn using OpenID Connect”. Add `https://securi.foo/with/linkedin/back` as an authorised redirect address. Put the client id and the secret into `SECURIFU_LINKEDIN_ID` and `SECURIFU_LINKEDIN_SECRET`.

What counts is the number that the service gives to a person, because an address can move on to somebody else. Google vouches for its own addresses and for the domains that it hosts. Everybody else gets one mail on the first visit and opens it in the same browser.

### Signing in with the service of a company

An organisation with the Enterprise plan connects its own service under Settings: any service that speaks OpenID Connect, for example Microsoft Entra ID, Okta or Google Workspace. The page shows the address that has to be allowed there. The owner can let the house open only through this service. People are added and removed with SCIM 2.0.

Secrets can also come from files: every setting has a twin that ends in `_FILE` and names the file to read, for example `SECURIFU_SMTP_PASSWORD_FILE`.

## Backstage

Sign in with an address from `SECURIFU_OWNERS` and open `/backstage`. There you

- read what a teacher wants to change, next to the old words, and say yes or no,
- give new teachers a chair: they come with a new version, stand there with subject, reason and every word of the file, and one button seats all those that you have ticked,
- set how much a teacher may do alone,
- withdraw an edition or a single certificate,
- set a plan by hand, for example for an Enterprise customer who pays by invoice,
- make the code for members of OWASP,
- see what `check` would say.

Every decision needs a recent sign-in and goes into the ledger with the number of your account.

## The daily round

`docker compose logs rounds` shows one line a day: which feeds were read, what was published, what waits for you, how many reminders went out. The entry `wrong` is empty as long as every edition, every certificate and the ledger fit their signatures. If it is not, no teacher publishes on that day: see [when something does not fit](#when-something-does-not-fit). To start a round by hand, use the button backstage.

A lesson is never published from a feed alone. A feed can only bring a headline, and only from a host on the list in `company/feeds.json`.

You can add a feed to that list, in RSS or Atom. Give a general feed a `tag`, so that only the articles with this tag count: the GitHub Blog brings only what it marks as “Security”. Feeds move from time to time. The house does not follow them to another host. It names the new address backstage and in `check`, and you decide.

## Updates

```
git pull
docker compose build
docker compose up -d
```

Visitors wait for a second or two. People stay signed in, and an exam that has begun goes on.

New words in the teachers’ files do not go live with an update, and neither do new teachers. They wait backstage, like everything that comes from outside.

An image that is never built again gets no security fixes. Once a month, take over the new base images and packages:

```
docker buildx imagetools inspect python:3.13-slim-trixie --format '{{.Manifest.Digest}}'    # for the Dockerfile, twice
docker buildx imagetools inspect caddy:2-alpine --format '{{.Manifest.Digest}}'             # for compose.yaml
```

The first lines of the two `requirements` files show the command that renews the list of packages.

### Bringing live lessons back into the files

The teachers change while the house is open. Before you release a new version, fetch their words:

```
docker compose exec web python -m securifu company save --to /data/lessons
docker compose cp web:/data/lessons/. ../company/teachers/
```

Look at the difference with `git diff`, then commit it.

## Copies

`rounds` keeps one copy for each of the last seven days in `/data/copies`. They help after a mistake, not after the loss of the server. So fetch them regularly to another place:

```
docker compose cp web:/data/copies ./copies
```

The copies hold personal data and no signing keys. Store them encrypted, and delete them after the time that the privacy text names.

To put one back:

```
docker compose exec -T web python -m securifu restore - < copies/academy-2027-01-10.db
docker compose restart web rounds
```

The house may stay open. First the command looks whether the copy fits its signatures. Then it takes from today what a copy must not undo:

- What was withdrawn, removed or closed stays so: keys, certificates, editions, members, agents, accounts.
- What changed through the house stays as it is today: addresses, roles, keepers, plans, sign-in services.
- What the house has signed since stays: the editions of the teachers, and each certificate with the exam behind it.

Everything else is as it was in the copy. What came later is gone, for example new accounts, new keys and assignments. The command says how much that is, and it names customers who pay and are not in the copy. The database from before stays in `/data/copies` for 30 days.

Sometimes the removals were the mistake. With `--exactly` the copy comes back as it is. Then withdrawn keys work again and closed accounts are back, so take away once more what has to go.

### A machine that loses its disk

Containers at a cloud provider forget everything when they stop. For them, `serve` can do the whole work alone: set `SECURIFU_VAULT` to a place that keeps things by name over HTTP, and `SECURIFU_VAULT_KEY` to the result of `openssl rand -hex 32`. Then one container runs the website and the rounds, and sends everything that is new to that place every few seconds, locked with your key. When it starts on an empty disk, it brings the house back from there first. If anything about that is unclear, it does not start, so nothing is written over.

[The house at Cloudflare](cloudflare.md) is set up like this. The place is a small Worker in front of an R2 bucket, in `deploy/cloudflare/house/index.js`. The head of `securifu/vault.py` says what such a place has to do.

### When the server is lost

You need the signing keys from your safe, the last copy and your `.env`. On the new server:

```
docker compose build
docker compose run --rm -T --entrypoint sh web -c 'umask 077; mkdir -p /data/keys; cat > /data/keys/keys.json' < keys.json
docker compose up -d
docker compose exec -T web python -m securifu restore - < academy-2027-01-10.db
docker compose restart web rounds
```

The new server cannot know what was withdrawn or removed after that copy, so do that once more by hand. Then point the names to the new server. Rehearse all this once before you open.

## New signing keys

Change the keys once a year, when somebody with access leaves, and at once when a key may be stolen.

```
docker compose exec web python -m securifu keys change      # add --stolen when the old keys were stolen or lost
```

The house may stay open. The website and the rounds take the new keys by themselves. Copy the new file to your safe place, like the first one.

The command first looks whether everything fits its old signatures. If something does not, it changes nothing, because new keys would only sign the mistake as well. Then it signs the prompt book again.

Without `--stolen`, older certificates stay valid, because the old public key stays on the list. With `--stolen` the old key comes off the list. The house signs its certificates again, and everybody who downloaded one needs a new download. The same file protects the secrets of your customers’ sign-in services, so ask them for new ones.

Houses that follow yours need the new fingerprint, which the command prints.

## Mail

Port 465 is encrypted from the first byte, any other port with STARTTLS. Mail that cannot be sent is tried again after 1, 5 and 25 minutes, 2 and 10 hours. The text of a mail is deleted once it is sent.

Ask your mail provider for SPF, DKIM and DMARC records for the sending domain. Otherwise sign-in links end up in the spam folder.

## Payments

Stripe takes a company, and also [a person who has none](https://support.stripe.com/questions/selling-on-stripe-without-a-separate-business-entity). Whoever sells stands under `seller` in `company/plans.json`, with a name, an address and a contact address that customers may see. A person sells with all that they own, so ask an accountant first.

1. Create four recurring prices in Stripe, in pounds: Individual £8.00 a month, Individual £72.00 a year, a full chair in Business by the year with graduated steps (£144.00 for each of the first 49, £96.00 from the 50th and £60.00 from the 200th), and a staff chair for £24.00 a year. The quantity is the number of chairs. Put the ids into `.env`.
2. Add a webhook for `https://securi.foo/stripe` with the events `checkout.session.completed`, `customer.subscription.created`, `customer.subscription.updated` and `customer.subscription.deleted`. Put its signing secret into `.env`.
3. Switch on the customer portal in Stripe. There customers change cards, see invoices and cancel. The number of chairs changes in the house itself, under Manage, because the house knows how many are taken. Leave the change of quantities off in the portal.
4. Switch on Google Pay in the dashboard of Stripe, under Settings, Payments, Payment methods, and Apple Pay if you like. Cards have to be on as well. The payment page then shows both by itself to everybody whose browser knows a card in them. You need no code, no account at Google and no registration of your domain, because the page belongs to Stripe. Once a day the house asks Stripe what is on, and the website promises nothing else.
5. Decide with your accountant whether the prices include VAT. Write the sentence into `vat_note` in `company/plans.json`. With `SECURIFU_STRIPE_TAX=on`, Stripe Tax calculates it. But then Stripe offers Google Pay and Apple Pay only to customers whose shipping address it knows, and our payment page asks for none.

   Or let Stripe be the seller. With [Managed Payments](https://docs.stripe.com/payments/managed-payments) it sells for you under the name Link, writes the invoices, pays the VAT in more than 80 countries, and handles refunds and disputes. That costs 3.5% on top of the normal fee, and Stripe looks at your account before it says yes. Give each product a tax code that fits, set `SECURIFU_STRIPE_MANAGED=on`, and leave Stripe Tax off. The pages then say from whom people buy.
6. Set `approved` to `true` in `company/plans.json`, build, and run `check`. It asks Stripe whether the four prices are the ones on the website, and whether Google Pay is on.

The secret key in `SECURIFU_STRIPE_KEY` can be a restricted one. It needs the right to write checkout sessions, subscriptions and sessions of the customer portal, and to read prices and payment method configurations.

To see the button of Google Pay, use a browser that is signed in to a Google account with a real card, and no private window. With a test key you see it as well, and no money moves.

Enterprise is not sold online. It is Business plus £6,000 a year, and you set it by hand backstage, with the number of full and staff chairs and the last day.

On the page with the prices, visitors can ask for a mail when the plans open. Whoever opens the link in the first mail is on that list. Backstage shows how many wait. The first daily round after step 6 sends one mail to each of them and forgets the wish.

Card data never touch the house. What a customer has paid for is read from Stripe itself, not from the message. After a failed payment, a plan lives on for five days.

## Members of OWASP

Members of OWASP get the Individual licence for a year without paying. There are two ways, and both work without a payment service:

1. **By address.** Whoever signs in with an address that ends in `owasp.org` gets it at once. OWASP offers such an address to its members. Whoever signs in with it again later gets a full year from that day. One mailbox gives one licence, however many accounts it opens.
2. **By code.** Not every member has such an address. Backstage, under “Members of OWASP”, you make a code and give it to somebody at OWASP, who passes it on to members. The house keeps only a digest of the code, so copy it when you see it. It counts for a year, and a new code ends the old one. Backstage shows how many people have used it.

A plan that somebody pays for stays as it is. The text and the address are in `company/plans.json` under `members`. Remove this part, and the whole offer disappears from the website.

## The author model

Without it, teachers follow the news, notice misses and answer questions with the words of their lessons. With it, they also draft changes to a lesson and answer freely. A second reading by a separate request looks for mistakes, and a person still has the last word on lessons and rules.

Do you need it? Not for the lessons, the exams and the news. Its best use are open questions. People ask far more than a list can hold, and without the model a teacher then offers the questions that it knows. We would switch it on for a public website. When somebody is in trouble, the answer comes from the house in any case and not from the model.

Set `WITH_AUTHOR=yes` and `SECURIFU_AUTHOR=on` in `.env`, add an `ANTHROPIC_API_KEY`, and build. On your own machine:

```
python3 -m pip install anthropic
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
SECURIFU_AUTHOR=on python3 -m securifu serve
```

- `SECURIFU_STUDY` and `SECURIFU_ANSWERS` limit the drafts in one round and the answers in one day. Set a spending limit in the Claude Console as well.
- The default model is `claude-opus-5-6`. It needs an account with 30 days of data retention. Under zero data retention, set `SECURIFU_MODEL=claude-opus-5-5`.
- When the model declines a request for safety reasons, the API may answer with another Claude model (`fallbacks`). Security topics can cause that.
- Questions from learners go to the provider of the model. Say so in the privacy text before you switch it on.

## A house for one organisation

An Enterprise customer can run a house of their own:

```
SECURIFU_PRIVATE=yes
SECURIFU_OWNERS=ana@example.com
```

There is no public sign-up, nothing is sold, and every seat has every feature. Members come by invitation, single sign-on or SCIM.

Such a house can follow securi.foo:

```
SECURIFU_UPSTREAM=https://securi.foo
SECURIFU_UPSTREAM_KEY=sha256:…
```

The key is the fingerprint of the signing keys. Get it by phone or on paper, not from the website that it protects. Once a day the house checks the whole signed book and offers each new edition backstage. Nothing changes without your yes, and your own changes to a lesson stay.

For teachers of your own, see [the teachers](teachers.md#a-teacher-of-your-own).

### Without a network

Customers with a paid plan download the offline edition under Settings: one zip file with the software, the website and the lessons of that day. `python3 start.py` opens the house on the computer where it lies. It holds the fingerprint of the academy that it came from, and asks there for new editions over MCP:

```
python3 start.py update                     # from https://securi.foo/mcp
python3 start.py update --save new.sfu      # into a file, on a computer with a network
python3 start.py update --from new.sfu      # from that file, on a computer without one
```

The updates come as MCP resources, `securifu://promptbook/…` for the signed book and `securifu://teacher/…/editions/…` for a lesson. So any MCP client can read them too. The house takes an edition only when both signatures fit and the entry continues the book that it knows. In this edition new lessons go live at once, because `SECURIFU_UPSTREAM_TAKE=yes` is set. In a house with an owner who wants to say yes to each one, leave that out.

## When something goes wrong

| What happened | What to do |
|---|---|
| A lesson says something wrong | Backstage, “Withdraw an edition”. The one before comes back. People with a certificate from it get a mail, and the teacher needs your yes for everything from then on. |
| A certificate went to the wrong person | Backstage, “Withdraw a certificate”. Its page and the public status list say so at once. |
| A signing key is out | `keys change --stolen`, then tell your customers and the houses that follow you. |
| Nobody gets mail | `docker compose exec web python -m securifu check` shows the answer of the mail server. |
| The entry `wrong` in the daily line is not empty | [When something does not fit](#when-something-does-not-fit) |
| A teacher’s page says that the chair is empty today | The same. Its lesson is not the one that the house signed. |
| The server is gone | [When the server is lost](#when-the-server-is-lost) |

### When something does not fit

The house compares its records with their signatures once a day. If they differ, somebody or something changed the database from outside: a person with access, a script or a damaged disk. Until it fits again, no teacher publishes. A teacher whose lesson was changed goes back to the last edition with a good signature. If there is none, its page says that the chair is empty.

1. Keep the database for the investigation, and fetch the file:

   ```
   docker compose exec web python -m securifu backup /data/copies/strange.db
   docker compose cp web:/data/copies/strange.db .
   ```

2. Find out who can reach the server, and close that way first. Whoever could read the signing keys may have them: `keys change --stolen`, after step 3.
3. Put the last good copy back, as above. The command refuses a copy that does not fit. Read its report. A changed address or role that nobody can explain is a sign of an attack too.
4. Delete `strange.db` when nobody needs it any more. It holds personal data.
