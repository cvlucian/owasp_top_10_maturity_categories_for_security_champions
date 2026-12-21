# Evidence, recognition and migration

[Project home](../README.md) · [Pilot guide](programme.md) · [Exercises](exercises.md)

An exercise claim describes what a person demonstrated. A product result describes what a particular service did. A programme review asks whether teams can repeat the work. Keep these three decisions separate.

## Champion recognition and belts

A verified gift of personal work, AI work or AI tokens to an approved security cause is sufficient for [Security Champion recognition](contributions.md). Keep the contribution in the programme’s private register. The workbook reports technical maturity. A result of **No belt** is compatible with being a Security Champion.

For example, one volunteer sponsors the model usage for [MODEL-03](exercises.md#model-03) and another evaluates the results. Both can qualify as Champions. The volunteer who demonstrates the M2 research skills can claim two points in Research after review. A donation alone earns no belt or activity points, changes no test result and does not count towards test participation.

## What stays comparable

The original ten areas remain the basis for belt awards. The table translates them into current practice. Two exercises are available at each level in every area. Choose either exercise and verify the required skills.

| Code | Original area | Example of current work |
| --- | --- | --- |
| TOL | Use of tools | Check a lockfile change, policy decision or skill manifest |
| BUG | Bounty | Triage a private disclosure, agree scope and coordinate a retest |
| TRN | Training | Teach someone to verify AI output or a restored service |
| EVT | Events | Facilitate an outage, supplier incident or drift review |
| OPS | Security operations | Trace an action, withdraw a package or revoke grants |
| REV | Security reviews | Evaluate recovery, workload identity or model rollback |
| RND | Research | Compare review methods against labelled cases and record their limits |
| DEV | Development for security | Implement regression tests or shared infrastructure defaults |
| RPT | Reporting | Reconcile downstream effects and obtain an accountable decision |
| MOD | Threat modelling | Trace delegated authority, shared data and failure paths |

The technical domain answers a different question. For example, [CODE-01](exercises.md#code-01) and [BUILD-02](exercises.md#build-02) both demonstrate TOL at M1. Completing both with distinct approved evidence gives one belt point and two activity points.

## The reviewer’s test

| Level | What the reviewer needs | Return for more evidence when… |
| --- | --- | --- |
| M1 · Demonstrate | An approved scope, a normal case, an observed boundary and a record from the receiving system | There is only a scanner screenshot or a model’s description of what it did. |
| M2 · Apply | M1 plus an independent comparison, the changed condition, an explanation of impact and an owner for follow-up | The result cannot be distinguished from a general outage or a changed fixture. |
| M3 · Lead | M1 and M2 plus a second team’s independent replay, disagreements resolved or recorded, and an accountable decision | One team repeated its own demonstration or only distributed a slide deck. |

Each higher-level review must explicitly check the earlier capabilities. The work can be in one evidence bundle. It need not have been submitted three times.

A service failure can support a strong contribution when the Champion explains the effect and raises an assigned finding. A blocked test or scope exclusion supplies no result to claim. Human review remains essential. A typed alias cannot prove identity or authorisation.

## Award algorithm

1. Set the review date and an inclusive period of 180 to 365 days. Keep one team register for the period. Select one unique alias per Champion.
2. For each submission, check the exercise ID, date, actual result, work performed, reference, independent reviewer and decision. A failed control needs a finding ID. Verify the restricted evidence at its source.
3. Assign the level of an approved exercise to its contribution area. Keep the maximum per area. Missing areas score zero. Sum those ten values.
4. Count the number of areas at M2 or M3, then count the M3 areas. Evaluate Black, Green and White in that order.
5. Add the level of every distinct approved exercise claim to activity, including repeats. This figure has no policy cap. A full workbook must be archived and reconciled before starting a new one.

| Verified levels in different areas | Points | M2+ | M3 | Result |
| --- | ---: | ---: | ---: | --- |
| Four M1 | 4 | 0 | 0 | No belt |
| Five M1 | 5 | 0 | 0 | White |
| Three M3 | 9 | 3 | 3 | White |
| Ten M1 | 10 | 0 | 0 | White |
| One M3 and seven M1 | 10 | 1 | 1 | White |
| One M3, one M2 and five M1 | 10 | 2 | 1 | Green |
| Two M3, four M2 and one M1 | 15 | 6 | 2 | Green |
| Three M3 and six M1 | 15 | 3 | 3 | Black |
| Ten M2 | 20 | 10 | 0 | White |
| Ten M3 | 30 | 10 | 10 | Black |

**Why M3 is worth three.** The [original calculator](https://docs.google.com/spreadsheets/d/1Dfb-wDPqqpTDejEnIxmv9MWyFDD0gUsJf-45zrJ-GKs/edit) totals each achieved step once. Its row 18 makes a higher step inclusive. The [historical README](https://github.com/cvlucian/owasp_top_10_maturity_categories_for_security_champions/blob/f6dc45d26a926dac28b3a8853a1f876908845bca/README.md) expresses the resulting level totals. An M3 is 1 + 1 + 1. Adding 1 + 2 + 3 overcounts it. Three M3 areas contribute nine points towards Black. Six further points are needed in other areas. Green requires ten points, two M2+ areas and at least one M3. Development remains eligible at all three levels.

## Working with the workbook

Use **Setup** for the service, build and dates. **Plan** selects eight checks or all 60. Use **Runs** column R to include more, and filter Q to Yes. A row with any recorded data stays in scope. Filter without sorting the linked reference rows. The offline planner exports a checklist. It does not automatically import changes into Excel.

| Test state | Required action |
| --- | --- |
| Met | Retain the expected and observed effect with a verifier and a current build. |
| Failed | Escalate, name the owner, link the finding and set a due date. Failures surface even before the evidence is complete. |
| Blocked | Record the dependency, ticket, owner and next attempt. |
| Excluded | Verify the capability is absent. Record the rationale, owner, reference, independent review and expiry. An expired exclusion becomes open. |
| Open | Run the test or fix the missing, stale or mismatched evidence. |
| Outside plan | The test was not selected. Check omitted domains before relying on a scoped result. |

“Ready for review” leaves the decision with the service owner. An approved exclusion never becomes a successful check. Run the normal case as well as the boundary case. Keep prior results and outstanding actions outside the single-build view.

**Team** supports 20 Champions. **Claims** has 150 rows. IDs should be short stable references without wildcard characters or slashes. Reusing an evidence ID in Claims freezes both rows. A matching ID in Runs and Claims deliberately connects the two decisions. Keep proof, signed decisions and audit history in an approved private system. For a cohort covering several builds, maintain one authoritative Claims register for scoring and separate archived Runs snapshots. Reconcile IDs and take maxima across periods only when the evidence remains in the same agreed window. Never add belt totals from separate files.

## Moving from the earlier editions

1. Preserve your previous snapshot and historic awards. Do not overwrite the original Google Sheet.
2. Keep each existing contribution in its original area. A ten-risk checklist score alone cannot establish individual maturity. Recheck the actual evidence and the earlier skills.
3. Adopt a new ID only if the evidence satisfies that exercise. For example, the specialist RPT1 payment exercise aligns with AGENT-02. Its TOL1 repository exercise aligns with CODE-01. Do not claim the same execution in both editions.
4. Keep the original assessment for work that has no equivalent here. Use the specialist agent workbook for its 13 MCP checks. These checks carry no independent belt credit.
5. Review one prior award together before applying the new criteria to the cohort. Record disputed credit, the reason and the named decision maker.
