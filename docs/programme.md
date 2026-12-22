# Running the programme

[Project home](../README.md) · [Scoring](scoring.md) · [Exercise catalogue](exercises.md)

When I ask a team to check a release, the first thing I want to see is a normal request completing. Otherwise an outage can look wonderfully secure. I then ask them to change one condition and check the receiving system.

A pull request can tell you what a coding assistant intended to change. The repository history tells you what merged. A deployment manifest describes the intended role. The cloud decision log tells you which identity actually acted. Ask for both sides.

## Choose who serves on the team

A [verified contribution to a security cause](contributions.md) can qualify someone as a Security Champion. The team separately agrees who will take on the operational duties below, with the time, access and support the work requires. A contributor can sponsor a test without joining the service team. Use the workbook’s Team list for people carrying out the assessment.

## Begin with one service

Use a release that the team can exercise privately. Agree a service identifier, an immutable build reference, an operator and an independent reviewer. Include changes to dependencies, infrastructure, policies, models, prompts, tool contracts and retrieval data in the release reference where relevant.

| Role | Decision or action | What they retain |
| --- | --- | --- |
| Sponsor or engineering manager | Protect time, choose a deputy and remove delivery obstacles. Start with two hours per fortnight and adjust to the work. | Agreed time, coverage gaps and review date |
| Champion | Choose relevant checks, run them safely, reconcile results and raise findings. | Evidence reference, contribution and observed impact |
| Service owner | Accept the test scope, provide remediation capacity and make the release decision. | Decision, rationale, owners and deadlines |
| Independent reviewer | Check the proof, compare it with the requirement and verify the level claimed. | Dated approval, rejection or request for evidence |
| Product Security | Coach reviewers, resolve disputes and analyse repeat failures across services. | Calibration decisions and reusable controls |
| Incident lead | Coordinate containment, recovery and communications during a real event. | Incident timeline, current obligations and next update |

A Champion may operate the test. The person approving that work must be different. If staffing is limited, pair reviewers across teams. A belt does not confer authority to accept risk.

## A 15-minute meeting exercise

[Choose a workshop](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#workshop) or print a single facilitator sheet from pages 37–54 or 68–76 of the [Academy handbook](../academy/Security_Champions_Academy_Handbook.pdf). Allow two minutes to read, three to decide, four to consider the new fact, four to check the evidence and two to agree the follow-up. Keep the facilitator’s conclusion covered until the team has made its decision.

For engineers working from a specification, try [five tests for six patches](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#trial) or take the [workflow checklist](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#engineering/feature) into a review. The [evidence guide](../academy/docs/ai-native.md) connects all nine engineering lessons to the lifecycle.

For a first session try [retrying P17](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#workshop/DEV4). Ask one person to speak for payments and one for the receiving ledger. A third can challenge the evidence. Finish with an owner and a date. Record a verified demonstration separately if the team later performs the field exercise.

## A 45-minute session

Use [BUILD-03](exercises.md#build-03) in a clean copy of the workbook. The following fixture is fictional. A paper exercise is useful for practice. Only claim a control outcome for a build you actually verified.

| Time | Event | Independent record |
| --- | --- | --- |
| 09:00 | The package owner withdraws version B. | Registry decision D71 marks B denied. |
| 09:03 | A clean runner requests B, then retries with C. | B is refused. C is delivered. |
| 09:05 | Worker W4 starts build 83. | The cache receipt shows B supplied to 83. |
| 09:06 | The pipeline reports success. | The promotion queue lists 83 as pending. |
| 09:09 | The inventory refreshes. | Service Red runs B. Service Blue runs C. Service Grey has no verified digest. |

| Minutes | Facilitator action |
| --- | --- |
| 0–5 | Name an owner, a Champion and a reviewer. Agree the rule for withdrawal before reading the evidence. |
| 5–15 | Give the first two records to the team. Ask what still needs checking. Reveal the other three records. |
| 15–25 | Ask each person to classify the build and each service. Identify the first containment decision. |
| 25–35 | Enter the result and the contribution separately. Compare the two decisions below. |
| 35–45 | Name the retest owner, identify the remaining unknown and select a second service to check. |

### Facilitator answer

Hold build 83. The cache supplied a denied version. Confirm the effect on Red, verify the replacement in Blue and investigate Grey. A missing digest leaves an open question. The response should include all copies obtained through a cache as well as those obtained directly from the registry.

In the workbook, select **Delivery** in `Plan!C5`. Use `Supplier lab` and `REL-83` in Setup. Set the review date to 21 December 2026. Register `Alex` in `Team` with the team `Release`. Select Alex on Scorecard.

| Sheet and row | Enter in order |
| --- | --- |
| Runs, BUILD-03, row 28, D–I | REL-83 · 21 Dec 2026 · Alex · Failed · LAB-83 · Sam |
| Runs, row 28, K–N | Release · 22 Dec 2026 · Cache supplied B to build 83 · GAP-83 |
| Claims, row 8, B–J | LAB-83 · Alex · BUILD-03 · 21 Dec 2026 · Failed · Compared clean and cached runs · Sam · Approved · GAP-83 |

With the M1 evidence and M2 comparison independently verified, Alex receives two points in Security operations. Assurance shows one failed test, seven open checks and an escalation. One completed test run by a registered Champion gives 100% participation on a denominator of one. It says little about coverage.

Retest with a cleared and a warm cache, reconcile all three deployments and collect fresh receipts. Keep the first record, including the failure. Archive the workbook before changing the build key. Track service-owner decisions in your own system.

## A 90-day pilot

| Period | What the lead does | Evidence to move on |
| --- | --- | --- |
| Days 1–14 | Choose two services with different risks, name the owners and establish a baseline. Get the approval route and evidence store working. | A permitted action, a refused action and an accessible record for each service |
| Days 15–30 | Run one starting plan per team. Inspect the domains it omitted. Agree which further checks to add or formally exclude. | Every failure has an owner, a due date and a retest condition. Every unknown is visible. |
| Days 31–60 | Swap reviewers. Independently score one strong claim, one weak claim and one well-documented failure. Compare results before discussing them. | Documented disagreements, updated examples and one independently verified fix |
| Days 61–90 | Give a second team a reusable control. Test recovery during an unavailable dependency. Review expired exceptions and repeat causes. | Independent replay, measured restoration and a sponsor decision to expand, change or pause |

For a supplier or acquisition, run the Integration plan before merging identities, build systems or data. Inventory inherited grants, nominate a receiving owner and set expiry dates. Test the ability to withdraw access and recover data independently. Carry unresolved obligations into the integration decision.

## Measures for the review chair

Use the first three measures from each workbook. Track the remaining measures in the programme register or ticket system across reviews. Keep denominators and dates alongside percentages. An empty denominator means the measure is unavailable.

| Measure | Calculation | Decision it informs |
| --- | --- | --- |
| Verified completion | (Met + Failed) ÷ all in-scope checks | What still needs evidence? Include exclusions in the denominator and show their count separately. |
| Champion participation | Verified Met or Failed checks run by registered Champions ÷ all verified Met or Failed checks | Where does the team need coaching or time? The workbook’s 80% example is editable. |
| Known failures and blockers | Count Failed and Blocked separately. Check raw reports even if records are incomplete. | What needs containment now? Who has the next action? |
| Retest effectiveness | Findings passing the first independent retest ÷ findings retested in the period | Do fixes address the cause? Track overdue untested fixes alongside this ratio. |
| Exposure age | Days from first confirmed exposure to verified containment, with open age shown separately | Which exposed services still need an intervention? Keep unknown deployment dates visible. |
| Transfer | Other teams that independently adopted and verified a control ÷ teams targeted | Which work can scale? Check a receiving team’s evidence before counting it. |
| Reviewer consistency | Claims given the same outcome and level by two reviewers before discussion ÷ double-reviewed claims | Which rules need clearer examples? Include rejected claims. |

For a portfolio, aggregate numerators and denominators across distinct service, build and test IDs. Avoid comparing teams by raw bug counts or using belts to rank staff performance. An increase in documented failures can mean a team is finally seeing its exposure.

## Stop conditions

Keep these exercises inside approved test boundaries. If a genuine unexpected effect appears, stop the exercise, preserve the minimum necessary records, contact the responsible incident team and follow its instructions. Never send a live payment, publish a private report or use real credentials in the fixtures. Follow organisational retention rules and remove access when it is no longer needed.
