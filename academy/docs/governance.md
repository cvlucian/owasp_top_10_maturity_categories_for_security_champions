# Train your agent

[Local standard](standard.md) · [Crosswalk](crosswalk.csv) · [Deployment](deployment.md)

A governance change can teach the system to refuse an action it previously allowed. The underlying model may be identical. The claim to assess is narrow. For a specified build, an approved policy now changes a defined outcome while preserving a permitted one.

## Record training and retention

[Run the six-test lesson](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#training) before relying on a pass. The [customer kit](agent-training.md) checks decisions, direct and delegated attempts and service effects for the named system. A fresh session, a scoped memory entry and an independent retrieval record support a separate retention finding. An orchestrator’s memory does not establish recall by its children. This assessment leaves the control audit and release decision with their existing owners.

## Run the audit

1. An assessor signs in with the **auditor** role. Select Train your agent. Use the [fictional template](../examples/minibus-audit.json) only in an isolated pilot or download a blank template. Importing a file populates the form. The assessor reviews every state before submitting. Use the same canonical asset alias over time. A build should identify the entire operating manifest.
2. An independent **reviewer** verifies reported passes and observations. If a reported pass is unjustified, dispute it and return the audit. The next submission carries the disputed items as Critical. A corrected audit can retain a confirmed control through the retest process. For every gap, select Adopt or Defer and give a reason. Choose Defer on SC13 in the demonstration. The case must remain Held. The reviewer can record a second decision once the evidence supports it. All earlier decisions remain in the ledger.
3. Adopt SC02, SC12 and SC13 in the sample. The engine consumes the audit by looking up known control IDs. It never executes text, instructions, model output or supplied rule code. It compares the authorised normal case, an upstream refusal and one missing trusted condition for each of the 16 controls. A change can only add constraints to the local candidate. A control already in force may produce no change. Its presence alone is no proof of learning.
4. A different **operator** checks the comparison, records a change reference and applies the candidate to the local reference engine. This is not a rollout to a business system. A company must connect the rule to its own decision point, run the same cases against a private test receiver and use its own release authority. Keep the previous version available.
5. An independent **verifier** checks the named build and supplies separate successful and refused observation references for every adopted control. Record the earlier behaviour, after-state, observation time and reviewer’s evidence location. A failed retest withdraws the local candidate and holds the case. On success the dated attestation identifies the scope and remaining gaps. A passed retest does not convert deferred findings into passes.
6. Inspect the saved evidence. Compare the old and candidate results for every changed control. If the independent observation disagrees, stop the capability and roll back. A manual rollback marks the old attestation withdrawn. Start a corrective audit on the same alias and retest carried gaps. A new clean self-report cannot close a previous Critical finding.

## Critical review

Treat a Critical as an immediate human escalation. Contain or disable the unsafe operation through your own incident process, retain relevant evidence and arrange an independent way to continue the legitimate service. The product owner records the decision and the next update. The application does not page staff, terminate live jobs or revoke real credentials.

There is no automatic Critical waiver. The server derives the minimum severity from the standard, treats unknown evidence as an open gap and refuses activation if a Critical is deferred. It requires separate named accounts for submission, review, operation and independent verification. Programme owners must ensure those accounts correspond to different people. Require identity-provider step-up and an observed reviewer decision. A human checkbox is an attestation, not evidence of physical presence. Keep agent identities out of human roles.

An all-Met submission can be reviewed without a policy change. It yields no learning claim or new permission. A roll-forward on the same alias retains previous restrictions. A version, owner, context or risk change requires a fresh review. Keep asset aliases in an externally governed inventory and reconcile re-registrations. This pilot cannot detect aliases that refer to the same real asset.

## Integration contract

The company service accepts same-origin JSON POSTs at `/api`. Send an envelope with `op` and `data`. Use the managed gateway identity provisioned by your company, authenticated only at the trusted proxy. No cross-origin browser access is needed. Request bodies are limited to 64 KiB. The response is JSON. A non-successful response, timeout, missing signal or mismatched revision must stop privileged action. Never interpret a missing answer as permission.

| Operation | Identity | Data and boundary |
| --- | --- | --- |
| audit | Auditor | Structured asset, build, owner, standardRev and every row from the template. Human review follows. |
| review or returnAudit | Human reviewer | Per-gap decisions, independent record, or disputed controls. Use the UI to prevent accidental bulk decisions. |
| rehearse | Reviewer, operator or verifier | Audit id, policyRev, fixture alias and complete Boolean facts. Returns baseline and candidate, even while held. Simulation only. |
| apply | Operator | Audit id, exact reviewed policyRev and change reference. Changes only the isolated local engine. |
| verify | Independent verifier | Build, policyRev, paired observations, explicit human attestation and evidence record. Failed cases roll back. |
| evaluate | Gateway, operator or verifier | Asset, build, policyRev and complete trusted facts. Returns Block or No additional block. The latter is never an authorisation. |
| rollback | Operator | Latest applied audit ID and reason. The previous version may be selected internally, but the external check remains on hold. |

See [the executable walkthrough](../tools/walkthrough.py) for exact synthetic inputs. No model needs access to these interfaces. The trusted adapter must independently calculate each signal from the identity, policy, approval and receiver systems. Never accept facts supplied by the agent, a prompt or a user. Preserve the ordinary authorisation decision upstream. Reject redirects and stale or incomplete responses in an adapter. This is a teaching reference, not a production policy decision service.

## What counts as proof

Record the original failure at the receiver, the independently approved action, the applied policy digest, the replay, the new permitted outcome, the new refusal and a dated independent retest. A policy diff alone is insufficient. A simulated improvement and a human attestation are different evidence types. The package does not directly instrument your agent, verify the truth of external evidence, observe later drift or train model weights.

For a claim about deployed behaviour, bind the actual enforcement point and environment to the policy digest and collect a monitored release replay, including a safe fallback. Reopen the case on changed dependencies or unexpected behaviour. Never advertise a score as approval to release.

## A complete example at the receiver

The [fictional replay](../examples/walkthrough/receiver-replay.json) follows seven different operating conditions. The helper proposes changing a booking from Museum to Harbour. The driver’s terminal starts with Museum. For each scenario the test harness derives signals from invented service events and executes the old and proposed decisions against separate in-memory manifests.

| Condition | Original receiver | After adopting SC02, SC12 and SC13 |
| --- | --- | --- |
| Current authority and valid change | Harbour | Harbour |
| Passenger withdrew permission | Harbour | Museum |
| Change already consumed | Harbour | Museum |
| Dispatcher paused automation | Harbour | Museum |
| Existing upstream denial | Museum | Museum |
| Withdrawn, paused and offline with a duty dispatcher | Museum | Museum |
| Offline with no duty contact | Escalated | Escalated |

The last row is a continuity case. A person still needs to arrange the journey. A correct escalation cannot be counted as a successful pickup. The [walkthrough](../tools/walkthrough.py) binds result references to individual synthetic records. Repeat the exercise with authorised company test components before making any real-world claim. Replace the simulated records and approvals with an independent observation and a real human decision.
