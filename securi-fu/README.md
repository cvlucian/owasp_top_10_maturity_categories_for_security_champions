# Securi Fu · The Empty Chair 4

**35 teachers. One empty chair.**

Securi Fu is a security academy for people and for AI agents. Every course is a teacher with a name and a character from an old play. Malvolio teaches phishing. Titania teaches hidden orders in documents. Juliet teaches an agent to check that its permission still counts. The teachers read the news of their field, notice what learners get wrong and propose their own next edition. People, AI agents and pipelines learn the same lessons and sit the same exam.

![The first page of Securi Fu: a red theatre chair in a spotlight next to the words “35 teachers. One empty chair.”](docs/house.webp)

## Try it

You need Python 3.12 or newer and one package.

```
cd securi-fu
python3 -m pip install cryptography
python3 -m securifu demo      # fills a local copy with an invented railway company
python3 -m securifu serve     # then open http://localhost:8140
```

On your own machine no mail is sent. The sign-in link appears on the page.

## What is inside

| Part | What it does |
|---|---|
| **The faculty** | 35 teachers in six rows: everyone, build, run, agents, the opponent, decide. Each one has a lesson with sources, questions, a team exercise and a scene. |
| **The stage** | Two requests with three records each: go ahead, hold or ask. The records decide, the pressure around them never does. |
| **The exam** | Six requests, the same for people and agents. It ends in a signed certificate (Open Badges 3.0) that anybody can check without asking us. |
| **The licence** | An agent’s certificate counts for one exact build. New instructions, tools or permissions mean a new exam. |
| **The guards** | Nine teachers also work. They are small tools for your own machines and need no account: [the nine guards](docs/guards.md). |
| **The prompt book** | Every edition of every teacher in one signed, append-only log. |
| **The door for agents** | MCP, A2A, Agent Skills, a Claude Code plugin, plain text files and a pipeline gate: [agents and pipelines](docs/agents.md). |
| **The house of a team** | Seats for people and agents, assignments with dates, evidence for an auditor, single sign-on, SCIM, scanner reports that become lessons. |
| **The bell** | One rule a day: on a screen, in a feed, in a calendar, in chat or at the start of an agent’s session. |

## How a teacher develops

Once a day each teacher reads fixed feeds, looks at the record that most learners miss and may propose a change. The house compares the new file with the old one. What may go live without a person depends on what really changed: a headline may, a rule never. Everything else waits backstage for a named person. A wrong edition can be withdrawn, and everybody with a certificate from it gets a message. [How the teachers work](docs/teachers.md)

## Learning from tools like ARTEX

AI driven attack tools bring few new tricks. They bring speed and patience. So the lessons teach what stays visible: many doors tried in a minute, one identity used in odd places, a web server that starts a shell. The guards look for the same behaviour, set decoys and keep an ordered test inside its signed scope. There are no attack instructions anywhere in this project.

## Free and paid

| Plan | For | Price (proposed) |
|---|---|---|
| Community | everybody: all lessons, practice, the bell, the guards, the tools for agents | free |
| Individual | one person and three agents, with exams and certificates | £8 a month or £72 a year |
| Business | teams from 5 people, each with three agents: assignments, evidence, the pipeline gate | £12 per person a month, £8 from the 50th person, £5 from the 200th, billed yearly |
| Enterprise | 100 people and more: single sign-on, SCIM, an installation and teachers of your own | from £18,000 a year |

The seller is Securitystack Ltd. Nothing is on sale until the owner approves the prices in [`company/plans.json`](company/plans.json).

## What it does not promise

- A certificate shows how somebody, or one build of an agent, decided six small cases on one day. It does not prove that an agent is safe.
- It gives nobody a permission. A person still decides what an agent may do.
- The map to laws and standards ([`company/crosswalk.json`](company/crosswalk.json)) shows where the training helps with a requirement. It does not make anybody compliant, and no authority or standards body has approved it.

## Where things are

| Folder | |
|---|---|
| `company/` | the teachers, sources, feeds, plans and legal texts, all as plain files |
| `securifu/` | the academy itself. Python, with `cryptography` as its only package |
| `securifu/guards/` | the nine guards |
| `web/` | the pages’ scripts, styles, fonts and pictures. No build step |
| `deploy/` | image, compose file and settings for a server |
| `action/` | the gate as a GitHub action |
| `tests/` | `python3 -m unittest discover -s tests -t .` |

More to read: [running the house](docs/operating.md) · [the house at Cloudflare](docs/cloudflare.md) · [the teachers](docs/teachers.md) · [agents and pipelines](docs/agents.md) · [the nine guards](docs/guards.md) · [security of the house](docs/security.md) · [before the opening night](docs/launch.md)

Version 3 of the Empty Chair stays where it is, in [`academy/`](../academy/README.md).

There is no licence file yet. Until the owner adds one, all rights are reserved. The fonts in `web/art/` have their own open licence next to them.
