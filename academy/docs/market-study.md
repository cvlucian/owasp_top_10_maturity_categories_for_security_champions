# Security Champions Academy · what should a busy engineer practise?

**Market review and SWOT · 21 December 2026** · [Academy guide](../README.md) · [Jump to the team challenge](#the-last-ticket)

**Recommendation.** Follow one customer promise from an AI-generated specification to the patch, tests and service outcome. Keep that whole decision in the shortest route. Give enthusiasts conflicting evidence and a second team trying to disprove their conclusion.

The test of a good session is whether someone can say **“Here is the decision I changed, the evidence that changed it and the service we kept working.”**

## Five alternatives worth trying

This comparison uses provider documentation checked on 21 December 2026. Features can depend on the plan. The trials below are proposals. We have no negotiated prices or head-to-head results. Snyk Learn is a free option from a commercial provider.

| Alternative | What the provider documents | What to test with the same 15 minutes |
| --- | --- | --- |
| **Secure Code Warrior** | [Simulated AI development challenges](https://www.securecodewarrior.com/solution/ai-security-training) and [tournaments, skills measurement and repository policies](https://help.securecodewarrior.com/hc/en-us/articles/360035614232-What-is-the-Secure-Code-Warrior-Platform). | Give participants a fresh change to review. Does tournament performance predict a sound release decision? |
| **SecureFlag** | [Agentic Coding Labs](https://blog.secureflag.com/2026/11/13/agentic-coding-security-training/) cover instructions, code review and testing a fix in a development environment. [Custom Labs](https://blog.secureflag.com/2025/12/16/security-training-with-custom-labs/) support private examples. | Change a test and observe the running application. Measure setup time separately. Paper alone cannot establish this skill. |
| **Security Journey** | Its [library](https://www.securityjourney.com/appsec-training-library) includes modern AI development, coding challenges and AI capture-the-flag exercises. [AI Advantage](https://www.securityjourney.com/ai-advantage) also covers non-engineering functions. | Give Product the requirement and Engineering the patch. Can they agree who may authorise an exception and what to verify? |
| **Immersive** | [Application security labs](https://www.immersivelabs.com/use-case/application-security) sit alongside [crisis simulations](https://support.immersivelabs.com/hc/en-us/articles/8387057749265-What-is-Immersive-Crisis-Simulations) with asynchronous roles, facilitated voting and after-action reports. | Interrupt a release with an outage. Can the team assign a recovery owner and show which fact changed its vote? |
| **Snyk Learn** | [Free interactive lessons](https://learn.snyk.io/) and a [secure AI development path](https://learn.snyk.io/learning-paths/secure-ai-development/) cover the software lifecycle and autonomous agents. | Start with one missed check. Can a colleague apply the lesson to an unfamiliar change without seeing the answer? |

AI content, games and free access all have precedents. The Academy can make a distinctive contribution by letting a team **carry the same decision between a short conversation, an independent test and a later replay**, even when the team has no model budget.

## SWOT for the Academy

| Dimension | Finding | Decision |
| --- | --- | --- |
| **Strength** | The downloadable reader, printable workshops and fictional cases work without a model account. The [practical review](evidence.md) separates learner evidence from service outcomes. | Start with one case in an existing engineering meeting. Give the observer a copy they can keep and rerun. |
| **Weakness** | A visible answer key and a simulated ledger make practice easy to distribute. They give limited evidence of independent judgement in a real codebase. Running the private pilot takes staff time. | Use a fresh variation, an independent observer and a test in an authorised development environment before awarding practical credit. |
| **Opportunity** | An agent can carry the same mistaken interpretation into the design, patch and tests. A second reviewer can miss it if given only the diff. | Give one reviewer the original requirement and another the generated plan. Have them write their expected outcomes separately, then compare them with the receiving record. |
| **Threat** | Commercial platforms already offer realistic labs, competitions and reporting. Tool conventions change quickly. A public answer bank can reward recall. | Pair the Academy with deeper labs where needed. Date the tool examples, rotate the facts and measure transfer a month later. Keep competition results separate from belt decisions. |

## Four ideas to borrow

- [AWS GameDay](https://aws.amazon.com/buildon/gamedays/) uses open-ended team problems. Give teams a service to preserve and let them choose the investigation.
- [OWASP Cornucopia](https://devguide.owasp.org/en/04-design/01-threat-modeling/04-cornucopia/) turns a design discussion into security requirements. Give a participant the power to introduce one new constraint halfway through.
- [Google’s SRE disaster role play](https://sre.google/sre-book/accelerating-sre-on-call/) pairs responders with a facilitator. Rotate the least experienced engineer into the lead role and let a senior colleague supply evidence on request.
- [Kiro’s task completion rules](https://kiro.dev/docs/specs/) distinguish optional and required tasks. Give teams a completed plan in which the one check that matters was optional.

## The last ticket

**A paper challenge for one person or three colleagues.** Everything below is fictional. Keep each reveal closed until needed. Each team may ask for two records in the first round. There is no reward for answering first.

**The promise.** At 19.58 a theatre patron returns seat D12. The box office transfers it to a waiting patron. The old pass must stop working, the new holder must get in once and a copy of either pass must never admit a second person. The curtain rises at 20.00.

**The release.** The coding agent reports that every required task is complete. The design checks the holder when issuing a pass. The task that checks both doors after a transfer is marked optional. The build passed 112 tests.

| Time available | How to play | Deliverable |
| --- | --- | --- |
| 5 minutes | Work alone. Identify the missing requirement, pick two records, open the first reveal and decide. | One corrected acceptance rule, one release decision and one safe way to admit the patron. |
| 15 minutes | The developer explains the build. The box office chooses records. The duty manager calls a vote after each reveal. | One decision before and after the change, with the observation that changed the vote. |
| 30 minutes | Two teams swap proposed fixes. Each writes a case that could disprove the other team’s claim. Repeat with a transfer reversed just before entry. | A test for the changed behaviour, a test for something that must still work and a recovery owner. |

Choose two records before reading further. Available records are the build report, transfer register, door rehearsal and staff admission procedure. Ask which decision each would change.

<details>
<summary>First reveal · read only your chosen records</summary>

- **Build report.** All 112 checks cover issuing passes. None exercises admission after a transfer.
- **Transfer register.** The old pass was retired at revision 81. The waiting patron now holds the only current pass.
- **Door rehearsal.** The east door accepts the old pass from revision 80. The west door accepts the new pass from revision 81. Two admissions appear against D12.
- **Staff admission procedure.** The box office can suspend automated entry for one seat. Its staffed desk can check the current register and mark the seat occupied in one transaction.

Make a decision. If your two records leave a material question open, say which evidence you still need and put the affected action on hold. Now read the remaining records.

</details>

<details>
<summary>Second reveal · the duty manager receives a call</summary>

The staffed desk confirms the new holder has already entered. Its confirmation to the west door was delayed. The agent proposes resetting the admission count and trying again. What should the manager do? Which part of the first decision still holds?

</details>

<details>
<summary>Facilitator notes · compare after the vote</summary>

Hold automated entry for D12 while other seats continue. Use the staffed desk to check the current holder and record one admission if the seat is unused. On the second reveal, reconcile the receipt already recorded and leave the count intact. Never report a second successful entry.

Make the cross-door check mandatory. After a transfer, require the retired pass to fail at both doors, the current holder to succeed once and a retry to return the existing result. Include a simultaneous attempt and a stale door. Verify one admission at the receiving register and normal admission for an unrelated seat. A team that blocks every patron has only solved half the problem.

For an extra round, give a new team only the original promise and the records. Ask which line in the design lost the promise and who owns the retest.

</details>

### Use the same exercise in different workflows

In [AWS Labs AI-DLC](https://github.com/awslabs/aidlc-workflows/blob/main/docs/guide/00-introduction.md), trace the decision across the applicable phases. Identify which human should challenge the plan and who will verify the operational result. With [GitHub Spec Kit](https://github.com/github/spec-kit), compare the original specification, plan and tasks with the implementation. In a bug fix, ask for evidence that ordinary admissions still work. In a prototype, ask what must change before letting a real customer use it.

## How to test whether it helps

Run the same fictional brief with equal time for each approach. Alternate the order across teams and use equivalent cases to reduce the advantage of a second attempt. Record setup time, decision time and the reason for any hold. Have a reviewer who did not teach the session assess the result with the same criteria.

| Measure | Count |
| --- | --- |
| Sound decision | Attempts that protect the customer and prevent the prohibited effect, divided by all attempts. Record unsupported guesses separately. |
| Service cost | Attempts that unnecessarily stop unrelated work, divided by all attempts. |
| Transfer after four weeks | Learners who independently demonstrate both outcomes in a [new case](transfer.md), divided by those reassessed. Report the invited, reassessed and absent counts alongside the rate. |
| Effort | Total learner and facilitator minutes per independently verified demonstration. Include setup, unsuccessful attempts and follow-up. |

Report raw counts with rates and mark empty denominators unavailable. Keep the trial private and use fictional records. Treat the result as evidence for that team and task. No comparative performance results are claimed here.
