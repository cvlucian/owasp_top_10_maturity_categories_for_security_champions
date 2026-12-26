# Securi Fu · The Empty Chair 4

**54 teachers in 16 training types. One empty chair.**

Securi Fu is security training that you can talk to, for people and for AI agents. Every course is a teacher with a training type, one subject, a name and a character from an old play. Malvolio teaches phishing. Titania teaches hidden orders in documents. Juliet teaches an agent to check that its permission still counts. You follow the path on the page or simply talk, and the teacher tells you when you are done. The teachers read the news of their field, notice what learners get wrong and propose their own next edition. People, AI agents and pipelines learn the same lessons and sit the same exam.

![The first page of Securi Fu, white and green: the words “Security training you can talk to” next to Malvolio, who sits in a green theatre chair and looks at you. Below, the question “What do you want to learn?” with the first types of training](docs/house.webp)

## What it trains

You say what you do, choose a training type, and meet a few teachers who know it. Each teacher tells you first what you learn, why it matters and for whom it is.

| You say | Training type (teachers) | What you learn |
|---|---|---|
| I use a computer at work | **Security awareness** (6) | Recognise fakes before you act, use AI tools with care, and report in time. |
| I build software | **Application security** (4) | Close the gaps that let people see, change or pay what they should not. |
| I build software | **Secure coding** (12) | Know the traps of your language, check code that AI wrote, and rewrite old code safely. |
| I build software | **Secure design** (3) | Find the weak points of a plan, turn rules into tests, and choose cryptography that lasts. |
| I build software | **Supply chain security** (2) | Know what your software takes from outside, and act when a package turns bad. |
| I build software | **Data protection** (1) | Test, report and build with personal data without losing control of it. |
| I run systems | **DevSecOps** (4) | Build security into pipelines, approvals, scanners and coding agents. |
| I run systems | **Cloud security** (3) | Keep accounts, storage, settings and containers closed to strangers. |
| I run systems | **Network security** (1) | Decide what may pass, close old openings, and divide the inside into zones. |
| I run systems | **Identity and access** (2) | Give people, jobs and programs only the access that they need, and take it back. |
| I run systems | **Industrial security (OT)** (1) | Protect signals, pumps and machines that a computer controls. |
| I defend against attacks | **SecOps** (3) | Read alerts, recognise automated attacks and set traps for intruders. |
| I defend against attacks | **Incident response** (1) | Keep the traces, take back a bad release, and bring systems up in the right order. |
| I defend against attacks | **Offensive security** (1) | Order and run attack tests that stay inside their limits. |
| I work with AI agents | **AI security** (7) | Protect AI agents from hidden orders, and limit what they may do and remember. |
| I decide and report | **Governance, risk and compliance** (3) | Decide with numbers, findings and processes that hold in front of a board or an auditor. |

Secure coding has a teacher for each of these languages: Python, JavaScript and TypeScript, Java and Kotlin, C# and .NET, Go, PHP, C and C++, Rust, and mobile apps in Swift and Kotlin. **Nathan the Wise** trains the way out of old code. He says whether a rewrite pays, reads your code base as [a guard](docs/guards.md#before-a-rewrite), and proposes a language for each part: proven ones, young ones such as Gleam and Mojo, and experiments such as [Rattle](https://github.com/anthropics/rattle). And for each kind of part he writes a brief for a small language that nobody has made yet.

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
| **The faculty** | 54 teachers. Each one has a training type, a profile card, a lesson with sources, questions, a team exercise and a scene. The teachers for code show a real mistake and the better lines. |
| **The talk** | A teacher explains, asks, answers questions in between and says when the training is done. When something has really happened, it leaves the lesson and says whom to call first. It understands free words without a language model, and nothing leaves the house: [how that works](docs/teachers.md#how-a-teacher-understands-you). |
| **Your place next to AI** | An interactive part for people: forecasts from Gartner and MIT on who does which work until 2030, and a short game that shows where you contribute most. |
| **The stage** | Two requests with three records each: go ahead, hold or ask. The records decide, the pressure around them never does. |
| **The exam** | Six requests, the same for people and agents. It ends in a signed certificate (Open Badges 3.0) that anybody can check without asking us. |
| **The licence** | An agent’s certificate counts for one exact build. New instructions, tools or permissions mean a new exam. |
| **The guards** | Ten teachers also work. They are small tools for your own machines and need no account: [the ten guards](docs/guards.md). |
| **The prompt book** | Every edition of every teacher in one signed, append-only log. |
| **The door for agents** | MCP, A2A, Agent Skills, a Claude Code plugin, plain text files and a pipeline gate: [agents and pipelines](docs/agents.md). One page with a step each for Claude, ChatGPT and Grok Build, which was called Cursor until November 2026. |
| **The house of a team** | Seats for people and agents, assignments with dates that can be taken back, evidence that an auditor can check in the browser, sign-in with Google, LinkedIn, a passkey or the company’s own service, SCIM, scanner reports that become lessons. |
| **The offline edition** | The whole house in one file, for networks without internet. It takes new lessons over MCP from `securi.foo/mcp`, or from a file that somebody carries in. |
| **The bell** | One rule a day: on a screen, in a feed, in a calendar, in chat or at the start of an agent’s session. |

## How a teacher develops

Once a day each teacher reads fixed feeds, looks at the record that most learners miss and may propose a change. The house compares the new file with the old one. What may go live without a person depends on what really changed: a headline may, a rule never. Everything else waits backstage for a named person. A wrong edition can be withdrawn, and everybody with a certificate from it gets a message. [How the teachers work](docs/teachers.md)

## Learning from tools like ARTEX

AI driven attack tools bring few new tricks. They bring speed and patience. So the lessons teach what stays visible: many doors tried in a minute, one identity used in odd places, a web server that starts a shell. The guards look for the same behaviour, set decoys and keep an ordered test inside its signed scope. Laertes teaches how to order a test with such a tool, and why it needs a machine of its own: in late 2026 a scanned website could take over a copy of ARTEX. There are no attack instructions anywhere in this project.

## Free and paid

| Plan | For | Price (proposed) |
|---|---|---|
| Community, offered through OWASP | everybody: all lessons, practice, the bell, the guards, the tools for agents | free |
| Individual | one person and three agents, with exams and certificates | £8 a month or £72 a year, free for members of OWASP |
| Business, full chair | people who build, run or decide about software: all 54 teachers, three agents, assignments, evidence, the pipeline gate | £12 a month, £8 from the 50th chair, £5 from the 200th, billed yearly |
| Business, staff chair | everybody else: the six teachers for everyone, with exams and reminders | £2 a month, billed yearly |
| Enterprise | 100 people and more: single sign-on, SCIM, an installation and teachers of your own | Business plus £6,000 a year for the whole organisation |

So a company with 30 developers and 170 others pays £8,400 a year with Business. That is £3.50 a month for each person.

Nobody sells yet. Nothing is on sale until the owner names a seller and approves the prices in [`company/plans.json`](company/plans.json).

## What it does not promise

- A certificate shows how somebody, or one build of an agent, decided six small cases on one day. It does not prove that an agent is safe.
- It gives nobody a permission. A person still decides what an agent may do.
- The map to laws and standards ([`company/crosswalk.json`](company/crosswalk.json)) shows where the training helps with a requirement. It does not make anybody compliant, and no authority or standards body has approved it.

## Where things are

| Folder | |
|---|---|
| `company/` | the teachers, their training types (`programme.json`), sources, feeds, plans and legal texts, all as plain files |
| `securifu/` | the academy itself. Python, with `cryptography` as its only package |
| `securifu/guards/` | the ten guards |
| `web/` | the pages’ scripts, styles, fonts and pictures. No build step |
| `deploy/` | image, compose file and settings for a server, and the house at Cloudflare |
| `studio/` | how the figures, the turning chair and the word map were made. You only need it to change them |
| `action/` | the gate as a GitHub action |
| `tests/` | `python3 -m unittest discover -s tests -t .` |

More to read: [running the house](docs/operating.md) · [the house at Cloudflare](docs/cloudflare.md) · [the teachers](docs/teachers.md) · [agents and pipelines](docs/agents.md) · [the ten guards](docs/guards.md) · [security of the house](docs/security.md) · [before the opening night](docs/launch.md)

Version 3 of the Empty Chair stays where it is, in [`academy/`](../academy/README.md).

OWASP is a registered trademark of the OWASP Foundation, Inc. The Foundation does not endorse or recommend any product.

There is no licence file yet. Until the owner adds one, all rights are reserved. The fonts in `web/art/` have their own open licence next to them.
