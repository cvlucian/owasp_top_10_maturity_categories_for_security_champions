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

All three run without extra rights, with a read-only file system. The data live in the volume `house`. No service keeps a log of visitors.

Secrets can also come from files: every setting has a twin that ends in `_FILE` and names the file to read, for example `SECURIFU_SMTP_PASSWORD_FILE`.

## Backstage

Sign in with an address from `SECURIFU_OWNERS` and open `/backstage`. There you

- read what a teacher wants to change, next to the old words, and say yes or no,
- set how much a teacher may do alone,
- withdraw an edition or a single certificate,
- set a plan by hand, for example for an Enterprise customer who pays by invoice,
- see what `check` would say.

Every decision needs a recent sign-in and goes into the ledger with your name.

## The daily round

`docker compose logs rounds` shows one line a day: which feeds were read, what was published, what waits for you, how many reminders went out. The entry `wrong` is empty as long as the ledger and the prompt book hold together. To start a round by hand, use the button backstage.

A lesson is never published from a feed alone. A feed can only bring a headline, and only from a host on the list in `company/feeds.json`.

## Updates

```
git pull
docker compose build
docker compose up -d
```

Visitors wait for a second or two. People stay signed in, and an exam that has begun goes on.

New words in the teachers’ files do not go live with an update. They wait backstage, like everything that comes from outside.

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

The copies hold personal data and no signing keys. Store them encrypted. The privacy text has to say how long you keep them.

To put one back:

```
docker compose exec -T web sh -c 'cat > /data/copies/back.db' < copies/academy-2027-01-10.db
docker compose exec web python -m securifu restore /data/copies/back.db
```

The house may stay open. The state from before is kept next to the copy. Certificates that were issued after the copy are then unknown to the house.

### When the server is lost

You need the signing keys from your safe, the last copy and your `.env`. On the new server:

```
docker compose build
docker compose run --rm -T --entrypoint sh web -c 'umask 077; mkdir -p /data/keys; cat > /data/keys/keys.json' < keys.json
docker compose up -d
docker compose exec -T web sh -c 'umask 077; mkdir -p /data/copies; cat > /data/copies/back.db' < academy-2027-01-10.db
docker compose exec web python -m securifu restore /data/copies/back.db
```

Then point the names to the new server. Rehearse this once before you open.

## New signing keys

Change the keys once a year, when somebody with access leaves, and at once when a key may be stolen.

```
docker compose stop web rounds
docker compose run --rm web keys change      # add --stolen when the old keys were stolen or lost
docker compose start web rounds
```

The prompt book is signed again. Without `--stolen`, older certificates stay valid, because the old public key stays on the list. With `--stolen` the old key comes off the list: the house signs its certificates again, and everybody who downloaded one needs a new download. The same file protects the secrets of your customers’ sign-in services, so ask them for new ones. Houses that follow yours need the new fingerprint, which the command prints.

## Mail

Port 465 is encrypted from the first byte, any other port with STARTTLS. Mail that cannot be sent is tried again after 1, 5 and 25 minutes, 2 and 10 hours. The text of a mail is deleted once it is sent.

Ask your mail provider for SPF, DKIM and DMARC records for the sending domain. Otherwise sign-in links end up in the spam folder.

## Payments

1. Create three recurring prices in Stripe, in pounds: Individual £8.00 a month, Individual £72.00 a year, Business £36.00 a year for each chair. Put their ids into `.env`.
2. Add a webhook for `https://securi.foo/stripe` with the events `checkout.session.completed`, `customer.subscription.created`, `customer.subscription.updated` and `customer.subscription.deleted`. Put its signing secret into `.env`.
3. Switch on the customer portal in Stripe. There customers change cards and chairs, or cancel.
4. Decide with your accountant whether the prices include VAT. Write the sentence into `vat_note` in `company/plans.json`. With `SECURIFU_STRIPE_TAX=on`, Stripe Tax calculates it.
5. Set `approved` to `true` in `company/plans.json`, build, and run `check`. It asks Stripe whether the three prices are the ones on the website.

Card data never touch the house. What a customer has paid for is read from Stripe itself, not from the message. After a failed payment, a plan lives on for five days.

## The author model

Without it, teachers follow the news, notice misses and answer questions with the words of their lessons. With it, they also draft changes to a lesson and answer freely. A second reading by a separate request looks for mistakes, and a person still has the last word on lessons and rules.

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

## When something goes wrong

| What happened | What to do |
|---|---|
| A lesson says something wrong | Backstage, “Withdraw an edition”. The one before comes back. People with a certificate from it get a mail, and the teacher needs your yes for everything from then on. |
| A certificate went to the wrong person | Backstage, “Withdraw a certificate”. Its page and the public status list say so at once. |
| A signing key is out | `keys change --stolen`, then tell your customers and the houses that follow you. |
| Nobody gets mail | `docker compose exec web python -m securifu check` shows the answer of the mail server. |
| The entry `wrong` in the daily line is not empty | Somebody changed the database from outside. Keep a copy for the investigation, then restore the last good one. |
| The server is gone | [When the server is lost](#when-the-server-is-lost) |
