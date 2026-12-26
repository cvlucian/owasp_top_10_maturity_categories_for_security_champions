# Security Champions 2.0

**A practical maturity model for the people who build, operate and secure software.**  
Lucian Corlan · Independent community project · 24 December 2026

A team withdraws a compromised dependency. Its registry refuses the package. A build worker still has a cached copy and is about to ship it. Who stops the release? What would prove the fix worked? Should the engineer who found the problem earn recognition?

I started working on this method to recognise the different ways engineers contribute to security. Today an assistant can write the patch, change the tests and ask a pipeline to release it. I still want to know **who authorised the change, what actually happened and who can put it right**.

This edition gives a Champion and a service owner a way to answer those questions. The Champion earns credit for independently reviewed work. The service owner sees the outstanding risk, even when the work earns full credit.

## <img src="securi-fu/web/brand/mark.svg" width="36" align="absmiddle" alt=""> Securi Fu · The Empty Chair 4

**54 teachers in 16 training types. One empty chair.** The next version of the Academy, made for securi.foo. Choose a training type, such as DevSecOps, cloud security, application security, SecOps or secure coding in your language. Every course is a teacher with one subject, a name and a face from an old play. Talk to one in your own words or follow the path, and the teacher tells you when you are done. The teachers follow the news, propose their own next edition and teach people, AI agents and pipelines. Ten of them also stand guard on your own machines.

[See what is inside](securi-fu/README.md) · [Try it on your machine](securi-fu/README.md#try-it) · [How the teachers develop](securi-fu/docs/teachers.md) · [Agents and pipelines](securi-fu/docs/agents.md) · [The ten guards](securi-fu/docs/guards.md)

Version 3 below stays free and online.

## <picture><source media="(prefers-color-scheme: dark)" srcset="academy/web/brand/SCA-Owl-reverse.svg"><img src="academy/web/brand/SCA-Owl-primary.svg" width="36" align="absmiddle" alt=""></picture> Security Champions Academy

[**Start learning for free**](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/) · [Teaching handbook](academy/Security_Champions_Academy_Handbook.pdf) · [Offline practice, code and company guide](academy/README.md)

**The Empty Chair 3.0**  
**Security is everyone’s responsibility. We are all in that chair.**

[Choose a scenario](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#scenarios) or [customise your Academy](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#customise). Try the five-minute solo exercise or bring a team. Change the lighting and reading layout, then choose a role for your next decision. Use **Pass the chair** to share your setup without sharing your answers.

**The Empty Chair uses zero AI tokens.** Each session replacing our three-turn example saves approximately 1,400 tokens. [Calculate the saving](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#savings) using your own chat totals. [Build a customer edition](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#host) with your policies, decision owners, evidence and escalation routes. [Host it yourself](academy/docs/self-hosting.md) on any static HTML service that permits JavaScript, or run the single file offline.

**[Can your agent remember what it learned?](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#training)** A pass completes training for that version and behaviour. Check a fresh task, an independent service record and the relevant memory entry. A system can pass without proving recall. [Run the customer test kit](academy/docs/agent-training.md) with an agent, orchestrator or automated workflow.

**Your Champion is away. A customer hasn’t scanned in. Would you sell their seat again?** Play [The Empty Chair](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#chair/d12) alone or [with a team](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#chair/d12/team). Test a changed connector in [The Agent Audition](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#audition/d12), then work backwards from a second ticket in [The Inquiry](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#inquiry/d12). The [facilitator guide](academy/docs/empty-chair.md) covers all nine roles, four cases, independent observation and a four-week handover.

In a separate engineering challenge, a coding agent reports 112 passing tests. Two people have a green light for seat D12. The curtain rises in two minutes. [Decide who gets in](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#challenge/ticket/5/0) or [find six faulty patches with five tests](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#trial).

[Choose an AI-DLC v2 workflow](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#engineering/feature) · [Study the nine AI-native lessons](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#path/AI-native%20engineering) · [Curriculum checks](academy/docs/ai-native.md) · [Market comparison and SWOT](academy/docs/market-study.md)

A passenger withdraws permission to change his Sunday lift. The booking screen is correct, but the driver’s tablet is offline. [What will the driver actually see?](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#lab)

The Academy gives staff, developers, platform engineers, AI builders and decision makers 27 short courses, 27 team workshops, three release challenges and six decision labs. No sign-in or AI budget is needed. [Optional GitHub profile verification](academy/docs/ai-native.md#optional-github-profile) lets learners add a handle to a local practice record. [Train your agent](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#agent) lets you rehearse changes against 16 governance controls. Teams can run a [private pilot](academy/docs/deployment.md) with their own scenarios, reviewers and training records.

[**Run a 15-minute workshop**](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#workshop) in a team meeting. Pick any course. Ask for a decision, reveal one new fact, then agree what would prove the outcome. Each [facilitator sheet](academy/Security_Champions_Academy_Handbook.pdf#page=37) includes space for an owner and a retest date. [Review the original 18 courses](academy/docs/course-review.md).

## Why Security Champions will always matter

A society can ask every citizen to look out for their neighbour without asking every citizen to join the police. We entrust the police with particular duties because some people will deliberately harm others. Much of what makes a neighbourhood safe, though, is the quiet concern its residents show for one another.

I see the Security Champion in that civic tradition. An engineer can walk into a meeting and leave ten minutes later as the team’s Champion. Their technical knowledge has scarcely changed. **Their answer to the question *‘Is it my place to speak up?’* may have changed profoundly.**

In the final minutes before a release, that change can be enough for someone to ask, *‘Have we checked what’s still in the build worker’s cache?’* The team has made a commitment too. *We asked for your judgement. We owe you the time to exercise it and a fair hearing when the answer is inconvenient.*

I believe the role should be a mark of trust, conferred selectively. The colleague who makes sure a customer can use the service with a screen reader and the one who keeps it running at three in the morning have equally important duties. We all benefit when each has the time to honour them.

However much of our work we entrust to AI, the people who depend on our software will seldom be in the room when we decide to ship it. For as long as that is true, I want someone there who feels personally bound to speak for their safety.

**My favourite sign of progress comes a few releases later, when the Champion is on holiday and somebody else asks about the cache.**

## Who protects a world of abundance?

We are inviting people to let machines take care of their everyday needs so that they can spend more time with one another. I believe that future will demand **more protection than the world we live in today**. Who is paying attention during the hour we have just given people back?

[Read my essay on security, a community minibus and the freedom to leave your phone in the hall.](docs/abundance.md)

One way to share that abundance is to give some of it away. **You can qualify as a Security Champion by donating your time, work produced with AI or AI tokens to an approved security cause.** Any one of the three is enough once the contribution has been independently verified. [See how to contribute](docs/contributions.md).

## Start with a real change

| If you have… | Start here | Leave with |
| --- | --- | --- |
| 5 minutes | [Open the exercise catalogue](docs/exercises.md) | A test, expected outcome and evidence list |
| 15 minutes | [Download the offline planner](downloads/Security_Champions_2.0.html?raw=true) | A printable review plan, six practice cases and a belt calculator |
| A team review | [Download the assessment workbook](downloads/Security_Champions_2.0.xlsx?raw=true) | Separate records for contributions, test results and follow-up |
| A programme to run | [Use the 90-day playbook](docs/programme.md) | A pilot, reviewer calibration and measures of progress |

Save the HTML file and open it in a browser with JavaScript enabled. It runs without a server, sign-in or installation. Download your plan before closing the tab. In Excel, start on **START.HERE** and work in a private copy.

### Choose a starting plan

Each plan selects eight exercises. Add checks for the other boundaries the change touches. The catalogue contains **60 exercises across ten technical domains**.

| Plan | Typical trigger | First question |
| --- | --- | --- |
| [Product](docs/exercises.md#product) | An API or customer export changes | Can a permitted user see another tenant’s records? |
| [Delivery](docs/exercises.md#delivery) | A coding assistant or dependency enters the build | Can the author also approve the change? |
| [Cloud](docs/exercises.md#cloud) | A region, cluster or cloud role changes | What can the running workload actually reach? |
| [AI](docs/exercises.md#ai) | A model, index, tool or skill is replaced | What reaches the fallback provider or downstream service? |
| [Response](docs/exercises.md#response) | A supplier alert or outage disrupts a service | Which deployed copies or transactions still need action? |
| [Integration](docs/exercises.md#integration) | A supplier joins or two businesses combine | Which inherited permissions and obligations survive the move? |

## Two decisions from one exercise

In [BUILD-03](docs/exercises.md#build-03) a Champion tests a clean runner and a warm cache. The clean runner uses the replacement. The cache still serves the withdrawn package.

| Decision | What the team records |
| --- | --- |
| Product assurance | **Failed.** Hold the affected build, identify deployed copies and assign a retest to release engineering. |
| Champion recognition | **Security operations, M2.** Award two points in this area if a reviewer verifies the investigation, the underlying M1 skill and the tracked finding. |

That separation matters. A programme that rewards only green results makes it harder to surface bad news.

## How recognition works

You can be a Security Champion without a belt. The ten original areas still determine which belt a person earns. The technical domains describe the system being checked. Each area has two practical options at each level.

- **M1 · Demonstrate.** Show the agreed boundary and an independent record of the effect.
- **M2 · Apply.** Change one condition, compare the results, explain the cause and arrange a retest.
- **M3 · Lead.** Give a second team the exercise. Reconcile their independent result and obtain a decision from the accountable owner.

| Belt | Minimum points | Required depth |
| --- | ---: | --- |
| White | 5 | Any combination |
| Green | 10 | Two areas at M2 or above, including at least one at M3 |
| Black | 15 | At least three distinct M3 areas |

Count the highest verified level once per area, up to 30 points. Three M3s give nine points. Six more points in other areas bring the total to fifteen. Repeat work contributes to activity separately. [See the scoring rules, worked examples and migration guide](docs/scoring.md).

## Run it safely

Use authorised environments, dummy identities and fictional business records. Keep results, evidence, incident details and completed workbooks private. Route real reports through the affected organisation’s private reporting channel.

[Reference map](docs/references.md) · [Contributing](CONTRIBUTING.md) · [Safe reporting](SECURITY.md) · [Version history](CHANGELOG.md) · [Machine-readable catalogue](data/catalogue.json)

## Earlier work and credits

The 2020 Security Champions presentation was delivered by Lucian Corlan and Gareth Dixon. The 14-slide [PowerPoint](https://github.com/cvlucian/owasp_top_10_maturity_categories_for_security_champions/blob/321f274072dc00b576b60db4258d4297b1184740/OWASP%20SC.pptx) and the 17-page [PDF](https://github.com/cvlucian/owasp_top_10_maturity_categories_for_security_champions/blob/321f274072dc00b576b60db4258d4297b1184740/OWASP%20SC.pdf) are distinct historical versions. The [calculator](https://docs.google.com/spreadsheets/d/1Dfb-wDPqqpTDejEnIxmv9MWyFDD0gUsJf-45zrJ-GKs/edit) and [historical project description](https://github.com/cvlucian/owasp_top_10_maturity_categories_for_security_champions/blob/f6dc45d26a926dac28b3a8853a1f876908845bca/README.md) remain available.

For a deeper review of personal AI agents, use the [specialist workbook](https://github.com/cvlucian/owasp_top_10_maturity_categories_for_security_champions/blob/321f274072dc00b576b60db4258d4297b1184740/ai-agent-security/Lucian_Corlan_AI_Agent_Security_Champions.xlsx?raw=true) and [fillable workshop guide](https://github.com/cvlucian/owasp_top_10_maturity_categories_for_security_champions/blob/321f274072dc00b576b60db4258d4297b1184740/ai-agent-security/Lucian_Corlan_Agent_Security_Field_Guide.pdf?raw=true). They include the PAA10 crosswalk and 13 dedicated MCP checks. [See the 1.0 introduction](https://github.com/cvlucian/owasp_top_10_maturity_categories_for_security_champions/blob/321f274072dc00b576b60db4258d4297b1184740/README.md).

Existing notices and rights remain with their respective holders. The OWASP and other references inform this independent project. No official certification or endorsement is implied.
