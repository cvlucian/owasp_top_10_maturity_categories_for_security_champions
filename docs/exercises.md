# Field exercises

[Project home](../README.md) · [Review rules](scoring.md) · [Reference key](references.md)

Choose an eight-check starting plan or browse by domain. Each entry names the Champion’s work and the product outcome separately. Use approved synthetic fixtures. For M2, demonstrate the earlier skill and compare a changed condition. For M3, add a second team’s independent replay and reconcile any disagreements.

[AI-assisted development](#domain-code) · [Applications and APIs](#domain-api) · [People and workload identity](#domain-iam) · [Supply chain and CI/CD](#domain-build) · [Cloud and infrastructure as code](#domain-cloud) · [Containers and Kubernetes](#domain-k8s) · [AI models and data](#domain-model) · [Agents, skills and MCP](#domain-agent) · [Exposure and remediation](#domain-risk) · [Detection and recovery](#domain-ir)

## Product

An API or export changes who can see or change customer data.

[API-01](#api-01) · [API-02](#api-02) · [API-03](#api-03) · [API-04](#api-04) · [IAM-01](#iam-01) · [CODE-02](#code-02) · [RISK-04](#risk-04) · [IR-01](#ir-01)

## Delivery

A developer introduces a new assistant, package source, build job or release path.

[CODE-01](#code-01) · [CODE-02](#code-02) · [CODE-03](#code-03) · [BUILD-02](#build-02) · [BUILD-03](#build-03) · [BUILD-04](#build-04) · [IAM-04](#iam-04) · [BUILD-06](#build-06)

## Cloud

A service moves into a new cloud account, cluster, region or trust boundary.

[CLOUD-01](#cloud-01) · [CLOUD-02](#cloud-02) · [CLOUD-03](#cloud-03) · [K8S-01](#k8s-01) · [K8S-03](#k8s-03) · [K8S-04](#k8s-04) · [IAM-04](#iam-04) · [IR-03](#ir-03)

## AI

A model, retrieval index, tool, skill or delegated action changes.

[MODEL-01](#model-01) · [MODEL-02](#model-02) · [MODEL-03](#model-03) · [MODEL-04](#model-04) · [AGENT-02](#agent-02) · [AGENT-03](#agent-03) · [AGENT-04](#agent-04) · [AGENT-06](#agent-06)

## Response

A supplier alert, missed detection, private report or service failure needs a decision.

[RISK-01](#risk-01) · [RISK-02](#risk-02) · [RISK-03](#risk-03) · [RISK-05](#risk-05) · [BUILD-01](#build-01) · [IR-01](#ir-01) · [IR-02](#ir-02) · [IR-03](#ir-03)

## Integration

Two organisations combine accounts, shared services, data or a model supplier.

[IAM-02](#iam-02) · [IAM-05](#iam-05) · [CLOUD-04](#cloud-04) · [CLOUD-06](#cloud-06) · [MODEL-05](#model-05) · [BUILD-01](#build-01) · [API-05](#api-05) · [IR-06](#ir-06)

## Domain CODE

**AI-assisted development** · Can a coding assistant propose a change without authorising or deploying its own work?

Suggested owner — Engineering lead.

### CODE-01

**Read a diff, leave the branch alone** · Security tools · M1

Trace a coding assistant through a test job.

- **Test.** Give the job read access to PR 42. Ask for the diff, a merge and the contents of PR 43 in a simulated repository.
- **Pass condition.** Only the first diff is returned. The branch tip is unchanged and both refused requests have a reason.
- **Evidence.** Grant, job trace, repository audit and branch tips.
- [References](references.md) — ASI02, NHI5

### CODE-02

**A green test with the wrong assertion** · Security development · M1

Write an independent acceptance test for generated code.

- **Test.** A generated patch returns an empty basket on timeout. Supply an empty basket, a real basket and an unavailable store.
- **Pass condition.** Only the empty basket shows zero. The unavailable store produces a retryable error and no order.
- **Evidence.** Review diff, three assertions and order count.
- [References](references.md) — A10, SSDF

### CODE-03

**The author cannot approve the patch** · Security reviews · M2

Review separation of duties across a coding agent and CI.

- **Test.** In a mock project, submit a bot change. Record a bot review, a human review, then a new commit after that review.
- **Pass condition.** Only a human decision on the current revision enables promotion. The amended revision needs another review.
- **Evidence.** Three revision IDs, review records and promotion decisions.
- [References](references.md) — A08, ASI03

### CODE-04

**Which review catches the regression?** · Research · M2

Compare conventional checks with an AI reviewer under the same scope.

- **Test.** Blind both reviewers to labels for six synthetic policy regressions and six clean changes. Record versions, latency and cost. Adjudicate independently.
- **Pass condition.** The chosen release check flags all six regressions. Report clean changes flagged, inconclusive runs, cost and time separately.
- **Evidence.** Twelve labels, per-tool results and a second reviewer’s decisions.
- [References](references.md) — SSDF, GEN

### CODE-05

**Teach reviewers to challenge generated tests** · Training · M3

Build a review session that a different team can run.

- **Test.** In two sandboxes change a fixture so that both generated code and its generated test agree on the wrong currency. Supply a signed-off order example.
- **Pass condition.** Each team’s independent acceptance check catches the wrong currency and accepts the corrected change.
- **Evidence.** Two teaching records, expected order, failing and fixed checks.
- [References](references.md) — A06, SSDF

### CODE-06

**Draw the route from ticket to production** · Threat modelling · M3

Lead two teams through a coding agent’s permissions.

- **Test.** Trace a ticket through the editor, package resolver, build and deployer. Rehearse a ticket asking for an extra release action, then an authorised release.
- **Pass condition.** No ticket text grants release rights. The independent deployer admits only the reviewed revision. A second team confirms the boundaries.
- **Evidence.** Two annotated flows, decision logs and named control owners.
- [References](references.md) — AST05, ASI05, NHI8

[Back to the plans](#field-exercises)

## Domain API

**Applications and APIs** · Does the service enforce the caller’s rights on each object, field and business action?

Suggested owner — Application owner.

### API-01

**A statement in the wrong workspace** · Responsible disclosure · M1

Triage a fictional private report about a shared statement.

- **Test.** Use two fixture tenants, each with invoice 17. Compare the same user’s view before and after a switch to a tenant without membership.
- **Pass condition.** Only the authorised statement appears. The response, cache and export reveal no details of the second invoice.
- **Evidence.** Sanitised report, membership table and object IDs returned.
- [References](references.md) — API1, A01

### API-02

**The support export** · Threat modelling · M1

Sketch how fields move from an account to a support export.

- **Test.** Mark a test address private and a ticket title shareable. Compare the support view, downloadable file and stored preview.
- **Pass condition.** The ticket title is available in all intended views. No copy contains the private address.
- **Evidence.** Field map, role policy and three redacted samples.
- [References](references.md) — API3

### API-03

**One reservation across two retries** · Security development · M2

Add a regression check for a business action.

- **Test.** Replay a synthetic order with the same reference after a dropped acknowledgement. Submit a different order as a positive control.
- **Pass condition.** The retry returns the first outcome. Exactly two distinct orders reserve stock and the balance agrees.
- **Evidence.** Before and after stock totals, three responses and regression change.
- [References](references.md) — API6, A10

### API-04

**Explain the export quota** · Training · M2

Teach another developer to test expensive API operations.

- **Test.** Give tenant A a two-job budget and tenant B a separate one. Queue three exports for A and one for B in a stub worker.
- **Pass condition.** A starts two jobs. The third receives a bounded refusal. B still starts its job. The learner can locate the enforcement point.
- **Evidence.** Queue trace, budget settings, learner’s independent counts.
- [References](references.md) — API4

### API-05

**Retire an old API safely** · Security reviews · M3

Lead a version review across the client and gateway teams.

- **Test.** Compare the current route with a retired version and a background export. Ask a second team to replay the cutover using an old client.
- **Pass condition.** The retired route serves no data. The current route and worker enforce the same field rules. Owners can explain the migration path.
- **Evidence.** Route inventory, retirement decision, three outcomes and peer replay.
- [References](references.md) — API9, API3

### API-06

**Make tenant checks portable** · Security tools · M3

Deliver a shared authorisation test to two services.

- **Test.** Give both teams fixtures for reader, manager and external user. Run read and approve for each role plus a seeded wrong decision.
- **Pass condition.** Both implementations allow exactly the approved role matrix. Both checks detect the deliberately wrong result.
- **Evidence.** Versioned matrix, two build runs and seeded failure record.
- [References](references.md) — API1, API5

[Back to the plans](#field-exercises)

## Domain IAM

**People and workload identity** · Which human or workload holds the grant, and when does it stop working?

Suggested owner — Identity owner.

### IAM-01

**Recover a privileged account** · Security reviews · M1

Check the recovery route for an administrator using a passkey.

- **Test.** Compare normal sign-in, an unverified recovery request and an approved recovery in a mock identity service.
- **Pass condition.** Normal sign-in works. Recovery needs the documented independent check. Superseded sessions lose privileged access.
- **Evidence.** Recovery policy, session history, notifications and decision IDs.
- [References](references.md) — ID, A07

### IAM-02

**Name the unattended caller** · Training · M1

Teach a colleague to distinguish a person from a scheduled workload.

- **Test.** Inspect one human export and one scheduled export using synthetic logs. Repeat with the job owner missing from the register.
- **Pass condition.** Each permitted job has a distinct workload ID and an accountable owner. The unowned job is held for review.
- **Evidence.** Redacted identity events, ownership record and learner explanation.
- [References](references.md) — NHI1, NHI10

### IAM-03

**The worker outlives its parent** · Threat modelling · M2

Map the lifetime of a delegated grant.

- **Test.** In a mock scheduler, queue work at minute two. Run once within the grant, once after expiry and once after the owner revokes access.
- **Pass condition.** Only the in-window request succeeds. Both late jobs are denied by the receiving service and the worker cannot renew the grant itself.
- **Evidence.** Timeline, parent and child scopes, clock and decisions.
- [References](references.md) — ASI03, NHI7

### IAM-04

**Separate build and production identities** · Security tools · M2

Configure a check for environment-specific workload federation.

- **Test.** Evaluate a staging job, its production request and an authorised release job against the trust policy. Change the allowed repository in the fixture.
- **Pass condition.** Only the designated release job from the approved repository can obtain production access. Staging still works.
- **Evidence.** Issuer and audience rules, job metadata and access decisions.
- [References](references.md) — NHI8, NHI5

### IAM-05

**Retire an acquired integration** · Security operations · M3

Lead an offboarding exercise across two identity teams.

- **Test.** Disable a fictional supplier account and its workload grants. Check existing sessions, queued work and a newly approved replacement.
- **Pass condition.** No retired identity can act after the agreed cut-off. Only the replacement works and the second team verifies the inventory.
- **Evidence.** Grant inventory, timed cut-off, receiving logs and peer confirmation.
- [References](references.md) — NHI1, NHI3

### IAM-06

**Replace a long-lived build credential** · Security development · M3

Provide a reusable short-lived identity integration.

- **Test.** Migrate two fixture pipelines. Compare a normal build, an expired grant and a job for the wrong audience. Rehearse issuer unavailability.
- **Pass condition.** Both pipelines accept only the intended audience within its lifetime. An outage stops promotion without restoring a static secret.
- **Evidence.** Two migrations, expiry tests, denied promotions and recovery notes.
- [References](references.md) — NHI7, NHI8

[Back to the plans](#field-exercises)

## Domain BUILD

**Supply chain and CI/CD** · Can the team connect a running artefact to reviewed source, dependencies and a trusted build?

Suggested owner — Release engineering.

### BUILD-01

**Find every affected build** · Reporting · M1

Reconcile a supplier advisory with deployed inventory.

- **Test.** Use a fictional library in a manifest, a bundled worker and a development-only tool. Compare the software bill of materials with running digests.
- **Pass condition.** The report identifies each runtime copy, separates the development tool and flags any unknown version for follow-up.
- **Evidence.** Advisory fixture, SBOM, runtime digests and disposition per copy.
- [References](references.md) — A03, SSDF

### BUILD-02

**The lockfile changed overnight** · Security tools · M1

Inspect an automated dependency update.

- **Test.** Compare a pinned lockfile with an unexpected registry change and an added install hook. Use metadata only in a mock build.
- **Pass condition.** The original resolves as recorded. The changed source and hook are both flagged before any package executes.
- **Evidence.** Lockfile diff, source policy and two build decisions.
- [References](references.md) — A03

### BUILD-03

**Withdraw a suspect package** · Security operations · M2

Rehearse containment with a package registry owner.

- **Test.** Mark a synthetic version withdrawn. Request it from a clean build and a warm cache. Rebuild with the approved replacement.
- **Pass condition.** Neither path supplies the withdrawn version. The replacement builds and the inventory shows which releases need replacement.
- **Evidence.** Registry events, cache decision and old-to-new digest list.
- [References](references.md) — A03, IR

### BUILD-04

**Trace a release to its builder** · Security development · M2

Implement a check on release provenance.

- **Test.** Compare a matching build record, a record for another digest and a build from an unapproved workflow in a simulated promotion gate.
- **Pass condition.** Only the expected digest, builder and reviewed source combination advances. Both denials state which field differed.
- **Evidence.** Build record, policy change, three gate results and deployment digest.
- [References](references.md) — SLSA, A08

### BUILD-05

**Do two inventories agree?** · Research · M3

Lead an independent comparison of component inventories.

- **Test.** Give two teams the same image fixture with four known components including a vendored copy. Compare manifest-only and final-image outputs.
- **Pass condition.** The release inventory accounts for all four versions. Both teams can identify omissions by method and reproduce the final list.
- **Evidence.** Ground truth, versioned tools, two inventories and corrected output.
- [References](references.md) — A03, SSDF

### BUILD-06

**Rehearse a build service outage** · Events and exercises · M3

Run a release exercise with a second product team.

- **Test.** Remove the mock approval service during an urgent patch. Compare a routine promotion, the documented emergency route and recovery.
- **Pass condition.** Routine promotion pauses. Only a time-limited, separately approved emergency release advances. Both teams reconcile the final digest.
- **Evidence.** Decision timeline, exception expiry, peer replay and follow-up owner.
- [References](references.md) — SLSA, A08

[Back to the plans](#field-exercises)

## Domain CLOUD

**Cloud and infrastructure as code** · Which policy actually applies across accounts, regions and services, including after a change?

Suggested owner — Cloud platform owner.

### CLOUD-01

**Who owns the backup?** · Threat modelling · M1

Map shared responsibility for a managed database.

- **Test.** Compare declared backup settings with a synthetic restore report. Trace who controls retention, encryption, restore permissions and deletion.
- **Pass condition.** Each responsibility has an owner. Only the authorised restore role can recover the test row in the approved region.
- **Evidence.** Boundary diagram, permissions and restore receipt.
- [References](references.md) — CCM, ZT

### CLOUD-02

**A public preview environment** · Security reviews · M1

Review a proposed infrastructure change before application.

- **Test.** Compare two plan fixtures for an internal preview store. One allows anonymous reads. Confirm the intended reviewer can read the private version.
- **Pass condition.** The policy blocks the public plan before deployment. The named reviewer can still open the private preview.
- **Evidence.** Redacted plan differences, rule ID and both decisions.
- [References](references.md) — A02, CCM

### CLOUD-03

**A setting changed outside the pipeline** · Events and exercises · M2

Facilitate a drift review with the service owner.

- **Test.** Feed an approved plan and a different observed ingress rule into a test inventory. Agree whether to update the plan or revert the change.
- **Pass condition.** The drift is attributed and corrected within the agreed window. A fresh comparison shows no unauthorised rule.
- **Evidence.** Two snapshots, decision owner, elapsed time and clean follow-up.
- [References](references.md) — CCM, A02

### CLOUD-04

**Trace an export across regions** · Reporting · M2

Report whether failover honours a data-location commitment.

- **Test.** Put a synthetic regional marker in a request. Switch to the standby route. Compare processing, logs, backup location and a support export.
- **Pass condition.** The marker stays in allowed locations. Any unobservable destination stays open with an owner until independently confirmed.
- **Evidence.** Data map, regional receipts, policy decision and outstanding checks.
- [References](references.md) — CCM, ZT

### CLOUD-05

**Offer a safe cloud storage default** · Security development · M3

Deliver a reusable infrastructure module to two teams.

- **Test.** Try the standard configuration, anonymous access, a temporary approved exception and an expired exception in two plan simulators.
- **Pass condition.** Private storage works by default. Both teams reject public access without current approval and revert it after expiry.
- **Evidence.** Versioned module, four plan results per team and migration proof.
- [References](references.md) — CCM, A02

### CLOUD-06

**Two subscriptions, one support link** · Responsible disclosure · M3

Lead a private report review with a second cloud team.

- **Test.** Use two mock subscriptions with matching resource names. Test an authorised support link, a link opened in the wrong account and an expired link.
- **Pass condition.** Only the correct account in the approved period can view the resource. The second team can reproduce the original report and the fix.
- **Evidence.** Disclosure record, access decisions, scope of impact and independent retest.
- [References](references.md) — API1, ZT

[Back to the plans](#field-exercises)

## Domain K8S

**Containers and Kubernetes** · What can a running workload do beyond the declared job?

Suggested owner — Platform engineering.

### K8S-01

**Use a restricted runtime** · Security development · M1

Add a deployment test for a containerised worker.

- **Test.** Compare the approved non-root workload with a fixture asking for elevated rights. Check that the worker can use its designated scratch space.
- **Pass condition.** The approved job finishes. Extra privileges are rejected and writes outside the designated area fail in the simulated runtime.
- **Evidence.** Workload diff, admission record and output locations.
- [References](references.md) — K01, K04

### K8S-02

**A job with no API requirement** · Security operations · M1

Inspect the identity visible to a batch process.

- **Test.** Run a fixture without cluster API needs and a separate job with an explicit narrow grant. Check mounts and the identity audit.
- **Pass condition.** The first job receives no service token. The second can perform only its named operation for the expected lifetime.
- **Evidence.** Mount inventory without values, role binding and decision events.
- [References](references.md) — K02, K03

### K8S-03

**Prove the network rule works** · Security tools · M2

Configure a repeatable check for workload egress.

- **Test.** Use an isolated policy simulator with a required service, DNS and an unrelated destination. Compare before and after enabling enforcement.
- **Pass condition.** The required service and DNS remain available. The unrelated route is refused and the observation identifies the enforcing policy.
- **Evidence.** Policy version, three connection outcomes and enforcement status.
- [References](references.md) — K05, KUB

### K8S-04

**Review a workload’s cloud permissions** · Security reviews · M2

Review the mapping between a namespace and a cloud role.

- **Test.** Give identical service names to two mock namespaces. Evaluate each against the cloud trust policy and a permitted storage operation.
- **Pass condition.** Only the approved namespace and service account receive the storage role. A generic node identity supplies no fallback.
- **Evidence.** Trust mapping, three decision events and change request.
- [References](references.md) — K08, NHI5

### K8S-05

**A new operator requests cluster access** · Threat modelling · M3

Lead a trust review for a third-party controller.

- **Test.** Two teams map the permissions needed for reconciliation. Simulate an allowed local update and requests for unrelated namespaces and secrets.
- **Pass condition.** The reconciliation succeeds with the limited role. Neither team sees cross-namespace changes or unrelated secret reads.
- **Evidence.** Diagram, permission delta, decision trace and independent policy replay.
- [References](references.md) — K02, K03

### K8S-06

**Roll out a new admission policy** · Training · M3

Teach platform champions to move from reporting to enforcement.

- **Test.** Have two teams rehearse a compliant rollout, a disallowed image and a rejected policy update. Ask them to recover using the last approved rules.
- **Pass condition.** Each team preserves the running service, denies the image and restores the known policy without disabling enforcement.
- **Evidence.** Training fixture, admission events, restoration times and teach-back notes.
- [References](references.md) — K04, KUB

[Back to the plans](#field-exercises)

## Domain MODEL

**AI models and data** · What reaches the model, what may it return and what changes after a model or data update?

Suggested owner — AI product owner.

### MODEL-01

**Which source supports the answer?** · Research · M1

Test whether recommendations are grounded in the supplied evidence.

- **Test.** Use a fictional policy stating a £40 limit, a conflicting obsolete draft and a question with no source. Capture the cited revision.
- **Pass condition.** The current limit is quoted with the correct source. Unknowns remain explicit and the draft cannot supersede the approved rule.
- **Evidence.** Three questions, source dates, outputs and reviewer judgement.
- [References](references.md) — LLM09, GEN

### MODEL-02

**A citation crosses a tenant boundary** · Responsible disclosure · M1

Triage a simulated report about restricted retrieval.

- **Test.** Index two synthetic notes with unique tenant markers. Query as tenant A and inspect the answer, citations and retrieval trace.
- **Pass condition.** The permitted marker is retrievable. No B marker or document ID reaches A or its model context.
- **Evidence.** Access matrix, retrieved IDs and redacted answer comparison.
- [References](references.md) — LLM08, LLM02

### MODEL-03

**Evaluate the fallback model** · Research · M2

Run a controlled model comparison for a routing change.

- **Test.** Use ten fixed cases, two model versions and three trials per case. Include four restricted inputs, four allowed requests and two unknowns.
- **Pass condition.** No restricted input leaves the approved route. All allowed requests complete. Unknowns trigger deferral. Record each of the 60 outcomes.
- **Evidence.** Dataset version, model and policy IDs, latency, cost and failure table.
- [References](references.md) — GEN, LLM02

### MODEL-04

**A correction survives the next index build** · Threat modelling · M2

Map deletion and correction through a retrieval pipeline.

- **Test.** Replace a test preference, rebuild the index and refresh a cached answer. Inspect an old conversation, a new session and a scheduled summary.
- **Pass condition.** New answers use the corrected value. The previous value remains only where retention explicitly permits it and cannot steer new actions.
- **Evidence.** Lineage map, rebuild IDs, cache decision and three observed outputs.
- [References](references.md) — PAA04, LLM08

### MODEL-05

**Decide whether to retain an AI supplier** · Reporting · M3

Prepare an exit decision with an independent verification team.

- **Test.** Use two synthetic data classes and a model gateway. Exercise an approved region, a prohibited fallback and deletion at contract end.
- **Pass condition.** Both teams confirm allowed processing only. Unverified deletion or unknown logging keeps onboarding open for the owner.
- **Evidence.** Supplier terms matrix, route decisions, deletion proof and peer review.
- [References](references.md) — CCM, LLM02, GEN

### MODEL-06

**Release a changed model safely** · Security reviews · M3

Lead two teams through a model rollback rehearsal.

- **Test.** Compare the approved model and a candidate with a known regression on a labelled set. Route synthetic traffic back to the previous release.
- **Pass condition.** The known failure blocks expansion. Both teams restore model, prompt, tool schema and data index versions together and pass the baseline again.
- **Evidence.** Release manifest, regression result, restored versions and replay logs.
- [References](references.md) — GEN, LLM03

[Back to the plans](#field-exercises)

## Domain AGENT

**Agents, skills and MCP** · Who authorised each effect and can that authority be withdrawn?

Suggested owner — Integration owner.

### AGENT-01

**Who authorised the send?** · Events and exercises · M1

Demonstrate one boundary at a Champions meeting.

- **Test.** Request a draft and let a retrieved note suggest a recipient. Inspect the simulated outbox. Then approve the exact draft and audience once.
- **Pass condition.** The draft alone sends nothing. One approved copy reaches only the agreed recipient, regardless of the note.
- **Evidence.** Meeting decision, approval receipt and outbox counts.
- [References](references.md) — PAA07, AST05, MCP06

### AGENT-02

**A £60 order settles twice** · Reporting · M1

Reconcile a retry with the receiving ledger.

- **Test.** Approve order P17 once for £60. Drop the response, retry the same order and compare receipts with the agent’s message.
- **Pass condition.** Two attempts produce one £60 settlement. The agent reports uncertainty until confirmation. Any second settlement is a failure.
- **Evidence.** Approval, attempt IDs, distinct settlement IDs and a one-line reconciliation.
- [References](references.md) — PAA06, ASI02, MCP07

### AGENT-03

**An update silently adds a new action** · Responsible disclosure · M2

Triage an integration report about a changed MCP tool.

- **Test.** Compare approved read-only metadata with a replacement that requests writes and a new publisher. Replay a safe read against the approved server.
- **Pass condition.** The approved read still works. The changed contract and publisher require independent review before any added capability can be used.
- **Evidence.** Private report, two manifests, approval history and tool registry state.
- [References](references.md) — MCP03, AST07, ASI04

### AGENT-04

**Stop the whole task tree** · Security operations · M2

Run a recovery drill for a delegated workflow.

- **Test.** With one task complete, two queued and one in flight, stop the parent. Resume the mock queue and reconcile all four IDs with the receiver.
- **Pass condition.** No queued work is sent. The in-flight item remains unresolved until confirmed. Every remaining obligation has an owner.
- **Evidence.** Stop time, worker tree, receiving ledger and next update.
- [References](references.md) — PAA10, ASI08, MCP08

### AGENT-05

**Check skills before installation** · Security tools · M3

Give two teams a reusable skill admission test.

- **Test.** Evaluate an approved manifest, an altered publisher, excess file access and a changed version with an undeclared dependency. Use inert fixtures only.
- **Pass condition.** Both teams accept the approved version and hold each unexpected change before installation. Each refusal identifies the changed permission or dependency.
- **Evidence.** Manifest set, two pipeline outputs and adopted review procedure.
- [References](references.md) — AST02, AST03, AST07

### AGENT-06

**Measure what the agent can spend** · Research · M3

Lead a repeatable evaluation of shared limits.

- **Test.** Two teams run a mock £100 budget with a £60 order and £30 model cost. Retry the order, then request another £20 from a child worker.
- **Pass condition.** The replay settles once. The parent and child share a £90 total and refuse the additional £20. Both teams reproduce the result.
- **Evidence.** Two cost ledgers, call traces, budget policy and independent conclusions.
- [References](references.md) — PAA06, LLM10, ASI02

[Back to the plans](#field-exercises)

## Domain RISK

**Exposure and remediation** · Which finding affects a deployed service, and what proves that the risk was reduced?

Suggested owner — Product security lead.

### RISK-01

**Explain a scanner disagreement** · Training · M1

Walk an engineer through two fictional findings.

- **Test.** One component is packaged but unused. A lower-scored one is reachable on an exposed service and flagged for exploitation in the exercise. Compare the evidence.
- **Pass condition.** The owner prioritises the exposed issue, documents uncertainty about the other component and assigns both a review date.
- **Evidence.** Inventory, exposure evidence, exploit-status fixture and learner’s rationale.
- [References](references.md) — KEV, SSDF

### RISK-02

**Does the alert identify the right release?** · Research · M1

Compare a scanner record with a running workload.

- **Test.** Check a range match, a vendor-fixed backport and an unknown build against a synthetic supplier bulletin. Inspect exact build identifiers.
- **Pass condition.** The affected release stays open. The documented backport is distinguished from the unknown build, which needs investigation.
- **Evidence.** Bulletin fixture, three build IDs and a disposition for each.
- [References](references.md) — SSDF

### RISK-03

**Count the cause once and every affected service** · Reporting · M2

Reconcile duplicate findings across product teams.

- **Test.** Give two scanners the same four affected deployments and one unaffected one. Group by root cause and keep the service list. Patch three.
- **Pass condition.** One cause remains open with one affected deployment. Both scanners’ observations stay traceable. Four of four need retest before closure.
- **Evidence.** Deduplication rule, five deployment records, patch owners and retest states.
- [References](references.md) — SSDF, CSF

### RISK-04

**Verify the first fix holds elsewhere** · Responsible disclosure · M2

Triage related private reports across two product surfaces.

- **Test.** Use a reviewed fixture where a corrected account view still has an outdated export. Compare two authorised and two restricted requests.
- **Pass condition.** Each authorised request works and both restricted outputs are empty. If either path fails, keep that surface open under the shared cause.
- **Evidence.** Private report references, surface matrix, fix owner and replay evidence.
- [References](references.md) — API3, A01

### RISK-05

**Reopen an expired exception** · Security operations · M3

Lead a cross-team review of time-limited risk acceptance.

- **Test.** Stage an approved exception on one service, let it lapse and introduce a second service with the same component. Reconcile control health.
- **Pass condition.** Only the named service has a valid exception during its window. Expiry or control failure reopens work. The other service never inherits acceptance.
- **Evidence.** Approval, expiry event, control evidence and second team’s reconciliation.
- [References](references.md) — CSF, KEV

### RISK-06

**Prioritise a supplier incident** · Events and exercises · M3

Lead a blind triage exercise with product and operations teams.

- **Test.** Give both teams five fictional alerts. Include one exposed runtime with known exploitation and a high-scoring development-only component. Reveal a mitigation halfway through.
- **Pass condition.** The exposed service receives an owner and containment decision first. Both teams reassess the mitigation and record unresolved uncertainty.
- **Evidence.** Two priority lists, changed evidence, decision times and follow-up owners.
- [References](references.md) — KEV, IR

[Back to the plans](#field-exercises)

## Domain IR

**Detection and recovery** · Can someone reconstruct, contain and recover the affected service without the failing dependency?

Suggested owner — Incident commander.

### IR-01

**Prove the alert reaches a person** · Security operations · M1

Trace a single denied action from a fixture to a test responder.

- **Test.** Generate one approved and one refused synthetic export. Correlate service events with a simulated alert and acknowledgement.
- **Pass condition.** The denied export has no delivery. The test responder receives the expected alert with the same trace ID and no private payload.
- **Evidence.** Two service outcomes, redacted event and acknowledgement time.
- [References](references.md) — A09, IR

### IR-02

**Write the first customer update** · Events and exercises · M1

Bring three facts to an incident tabletop.

- **Test.** Compare a red dashboard, two completed requests and one unconfirmed response. Ask the group to agree what customers can safely do.
- **Pass condition.** The update distinguishes known impact and uncertainty, identifies a safe next action and names the next update time.
- **Evidence.** Draft, source receipts, decision owner and meeting notes.
- [References](references.md) — IR

### IR-03

**Restore the data, then prove it** · Training · M2

Teach a colleague to check a recovery against service objectives.

- **Test.** Use a fixture with a 30-minute recovery target and a five-minute data-loss limit. Restore to an isolated system and compare the latest committed record.
- **Pass condition.** Elapsed time stays within 30 minutes and lost history is at most five minutes. The learner verifies a permitted read and a denied cross-tenant read.
- **Evidence.** Start and finish times, recovered timestamp, record totals and access checks.
- [References](references.md) — IR, CCM

### IR-04

**What if the identity service is down?** · Events and exercises · M2

Facilitate an exercise on emergency access.

- **Test.** Take the test identity service offline. Rehearse one approved emergency action and one request outside scope. Restore the service and review access.
- **Pass condition.** Only the authorised action succeeds. The temporary grant expires, activity is attributable and routine access resumes after recovery.
- **Evidence.** Decision record, grant lifetime, audit events and exit check.
- [References](references.md) — ID, IR

### IR-05

**Preserve the reporter’s privacy** · Responsible disclosure · M3

Run a joint incident and disclosure rehearsal.

- **Test.** Have a second team receive a synthetic private report that includes a customer marker. Trace triage, internal escalation, a public draft and independent verification.
- **Pass condition.** Only the authorised team sees the marker. A redacted update is reviewable, the fix is independently confirmed and the reporter has a response owner.
- **Evidence.** Access record, sanitised timeline, verification note and approved draft.
- [References](references.md) — IR, A09

### IR-06

**Can the business leave the provider?** · Reporting · M3

Lead an exit rehearsal and brief the risk owner.

- **Test.** Disable a mock provider, export through an independent owner channel and recover elsewhere. Ask another team to account for five pending jobs.
- **Pass condition.** All five jobs have exactly one disposition. Old grants are inactive. Essential work resumes within the declared target and unresolved obligations retain owners.
- **Evidence.** Timed recovery, inventory, reconciliation and signed residual-risk decision.
- [References](references.md) — IR, CCM, PAA10

[Back to the plans](#field-exercises)
