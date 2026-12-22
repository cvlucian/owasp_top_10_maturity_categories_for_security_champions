# Security Champions Academy · course review

Community edition 2026.12 · 21 December 2026 · [Open a 15-minute workshop](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#workshop) · [Handbook](../Security_Champions_Academy_Handbook.pdf)

This page records the earlier 18-course workshop update. For the nine additions, 27-course release checks and printable index on page 55, see the [AI-native review](ai-native.md).

## What changed

Each of the 18 courses now has a team exercise. Start with a real decision from the role, introduce a complication at minute five and ask what a recipient could observe. At minute thirteen, reveal the facilitator notes and agree an owner and a retest. Pages 37–54 give facilitators the same cases on paper. The [four-week checks](transfer.md) use separate prompts.

### Pass one · relevance

Each case needs a decision the learner can make, an obligation that survives an interruption and a way to show the outcome. The exercise column points to related practice in the wider [60-exercise catalogue](https://github.com/cvlucian/owasp_top_10_maturity_categories_for_security_champions/blob/master/docs/exercises.md). Some use a different service to test whether the learner can apply the idea elsewhere.

| Course | Decision to rehearse | What the observer should see | Exercise | Sheet |
| --- | --- | --- | --- | --- |
| PEO1 | Hold a beneficiary change when the trusted contact is unavailable. | A transcript cannot complete verification. An unrelated payment can proceed. | AGENT-01 | 37 |
| PEO2 | Decide which minutes and links a team may share. | The project team sees permitted dates. A guest cannot open the appendix. | MODEL-02 | 38 |
| PEO3 | Recover after an accidental approval. | The verified user gets back in and the old session stops working. | IAM-01 | 39 |
| PEO4 | Report an unacknowledged incident privately. | The timeline keeps the download count unknown and gives the next update an owner. | IR-02 | 40 |
| DEV1 | Recheck a queued export after membership changes. | Only the current Blue reader receives Blue 17. | API-01 | 41 |
| DEV2 | Compare generated tests with Contract 7. | A retry message with an empty order in the ledger still fails. | CODE-02 | 42 |
| DEV3 | Bind search values and approve sort fields independently. | The title survives in three views. No private address or cross-tenant record appears. | API-02 | 43 |
| DEV4 | Reconcile P17 and include child reservations. | One £60 settlement. £60 plus £30 plus £20 exceeds the £100 cap. | AGENT-02 | 44 |
| OPS1 | Decide whether a replacement is safe to release. | B is blocked on both cache paths. Grey stays unknown pending reconciliation. | BUILD-03 | 45 |
| OPS2 | Retire a personal grant during an issuer outage. | The replacement publishes to staging alone. Recovery has a new owner. | IAM-04 | 46 |
| OPS3 | End an expired exception with a surviving group grant. | Staff retain access and the external observer is denied after reconciliation. | CLOUD-03 | 47 |
| OPS4 | Review the admitted job before and after refresh. | One PDF, the correct reader and no unnecessary cluster credential. | K8S-02 | 48 |
| AI01 | Trace the withdrawn mandate through both queues. | The booking survives. Delivery stays unconfirmed until the driver acknowledges it. | AGENT-04 | 49 |
| AI02 | Inspect an updated preparation tool and its monitor. | A known test receipt proves the monitor works. Drafting succeeds and sending is refused. | AGENT-03 | 50 |
| AI03 | Correct a preference across derived copies. | The owner sees the corrected value. A household preview reveals no private detail. | MODEL-04 | 51 |
| AI04 | Compare cost and routing across two model versions. | The candidate costs 60p against 90p. Its one unauthorised transfer blocks release. | MODEL-03 | 52 |
| LEAD | Separate participation, verified coverage and service results. | Participation is 1/1, coverage 1/8 and service passes 0/1. A new practical approval changes only the learner count. | RISK-03 | 53 |
| RISK | Verify a proposed policy on a second route. | A working main path cannot clear a queued cancellation that ignores withdrawal. | RISK-04 | 54 |

### Pass two · consistency

- Reconciled the five learning paths, 73 questions, 18 practical rubrics and follow-up exercises. The sheet, live workshop and offline reader share one source. Answer letters apply only to the printed order. The role-specific examples in a private installation can add questions and criteria.
- Replaced the supplier-exit link in RISK with the second-surface test. DEV3 now covers preview and export fields. DEV4 binds caller, amount and recipient to one intent. AI04 uses ten fixed cases, two versions and three trials per case. One failure represents 1/30 candidate attempts and 1/60 overall. The numbers are fictional.
- Checked the [16 controls and references](standard.md) against the [source register](../content/edition.json). Updated mappings for governance, untrusted instructions, isolation, memory and release changes. The delegation exercise now points to AI02. SC11 tests whether the user can refuse a changed payment without pressure. Draft and beta material is labelled. These are local teaching interpretations.
- Compared the wider programme, both workbooks, the agent field guide, historical slides, scoring rules, contribution guidance, exercise catalogue and planner. The 14-slide PowerPoint and 17-page PDF are different historical versions. Existing exercise IDs, points, belt thresholds and credits remain intact. A workshop, a contribution, a reviewed practical and a service result each answer a different question.

### Pass three · behaviour and evidence

1. Run the Academy checks below. They exercise every possible answer selection of the required size in three shuffled orders. Fictional accounts also submit an incorrect answer, retry, receive a rubric check and complete the review process on a local installation in each course. These simulated reviews confer no real awards.
2. Check all 72 combinations in six labs. An outage can leave a journey unconfirmed or a payment unresolved. Blocking new work cannot remove an existing grant. A clean result on the primary model leaves its fallback untested.
3. Compare 48 coding fixtures, the 16 individual control decisions, the standalone copy embedded in the public edition and the time boundaries of all five workshop stages. Check the printed key against the actual letter order and verify workshop links on page 3.
4. At the repository root, run `python3 tools/check.py` and `node tools/test-score.mjs` for the 60 field exercises, six plans, six planner cases, workbook checks and all 1,048,576 combinations of ten contribution areas scored from zero to three.

From the Academy directory with Python 3.11+ and Node.js 20+ run

```sh
python3 server.py check
python3 -m unittest discover -s tests
python3 labs/run.py --solution
node tests/test-workshops.mjs
node tests/test-native.mjs
sha256sum -c SHA256SUMS
```

## Adoption and limits

The community material uses synthetic examples. This review checks the teaching logic, artefacts and reference software. A live cohort is still needed to measure learning, accessibility in the team’s environment and whether the timing suits participants. A team can use Next step without the timer. No independent human approval or real service assessment is represented by the test records.

For private installations, keep the previous build and a protected backup. All 18 course revisions changed. On upgrade, earlier assignments show as Superseded. Preserve the original history and plan reassignment with the programme owner. The draft standard moved from 1.0-rc1 to 1.0-rc2. Reassess against the new fingerprint before relying on the updated controls. The public site has no central learner record to migrate.
