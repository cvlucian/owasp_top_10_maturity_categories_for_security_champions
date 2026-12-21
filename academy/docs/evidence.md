# Training and assurance records

[Academy](../README.md) · [Deployment](deployment.md) · [Request process](requests.md)

A manager answers three questions separately. Who was required to learn? Who demonstrated the required behaviour? Which part of the service was verified in operation? This system addresses the first two. Service verification still needs a scoped exercise and its own evidence.

## Procedure for a review period

1. The accountable owner records the obligation, jurisdiction, risk, role population, date and approval of the syllabus. Include contractors, people changing roles, non-technical users and relevant suppliers. Reconcile against a dated human-resources or partner register. Approve exclusions and a compensating action privately. The built-in figures do not remove exceptions from the denominator.
2. Configure the company template and run a local rehearsal. Require an approved policy and a realistic scenario for the role. Set an initial deadline, annual or more frequent follow-up if appropriate, and change-triggered retraining. The suggested periods are editable examples.
3. Assign All staff plus the appropriate path. Preserve the exact content bundle and local profile. A form records the learner alias, policy acknowledgement, course fingerprint, answer choices, score, UTC submission, practical account and restricted evidence reference. The server grades the current questions. The public self-study page cannot issue a completion.
4. Require every item correct, including the local question and two-item evidence choice. The learner can correct mistakes and retry. Every attempt stays visible. A human reviewer must observe a new practical, check every criterion, inspect the evidence, confirm identity and record a decision. A returned demonstration requires a fresh submission. The assigned learner cannot approve it.
5. Reconcile weekly and at the reporting date. Notify the service owner of overdue or absent subjects through your own private channel. Set time for coached practice. Do not infer completion from attendance, token spend, a file download or a practice score.
6. Select the renewal option in Records to assign a fresh cycle within the configured dueDays window before expiry in UTC. Choose a deadline before the old pass expires. The latest valid receipt counts once until expiry. The roster report lists any unfinished renewal separately. After expiry, assign another cycle if one is not already open. A material change to a lesson, shared service context or policy supersedes affected records. Review assignment deltas before an update. Preserve prior snapshots for historical reporting.

## Audit sample

For one randomly selected learner, follow the private roster to the assignment, policy revision and dated attempt. Ask the reviewer to locate the original evidence and explain how the result met the rubric. Trace a failed attempt, corrective feedback and eventual renewal. Also sample someone absent from the system. Reconcile differences with new starters and leavers.

From Records, export the manager evidence JSON and assignment CSV. The CSV is a convenience extract. The authoritative copy is the controlled service record plus retained source evidence. Compare it to a roster with one line per subject, a due date and one or more paths joined with a plus sign. Use the [example](../examples/roster.csv) only with Northbank.

```sh
python3 tools/coverage.py academy-evidence.json examples/roster.csv --profile examples/northbank.json > coverage.json
python3 server.py verify
python3 server.py archive > restricted-events.json
```

The population tool de-duplicates shared courses per person. Its denominator is the number of required person-course pairs. It shows missing identities, active accounts absent from the roster, missing assignments, pending, expired and late completions. Use the approved roster due date for the comparison. Retain the full evidence file alongside the resulting fingerprint. The example walkthrough fixes the simulated clock at the editorial review date. The live service uses actual UTC. Use the [follow-up cases](transfer.md) to assess transfer separately.

## Standards mapping for the control owner

| Reference | What this release supports | What an organisation must still establish |
| --- | --- | --- |
| [NIST SP 800-50 Rev. 1](https://csrc.nist.gov/pubs/sp/800/50/r1/final) | Role analysis, accessible practice, feedback and evaluation | Risk-based plan, measured behaviour change and improvement over time |
| [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) AT-2, AT-3, AT-4 | General literacy, role-specific demonstrations and training history | Applicable control selections, frequencies, events, populations and retention |
| [NIST SSDF 1.1](https://csrc.nist.gov/pubs/sp/800/218/final) PO.2 | Developer, operator and leader paths with role evidence | Coverage of actual responsibilities, tools, languages and changing threats |
| [OWASP SAMM](https://owaspsamm.org/model/governance/education-and-guidance/) | Secure development learning and locally adapted guidance | Programme reach, practical use and measured improvement |
| [European Commission guidance on AI literacy](https://digital-strategy.ec.europa.eu/en/faqs/ai-literacy-questions-answers) | Contextual instruction on AI limitations, delegation, privacy, oversight and recovery | Review current law, jurisdiction, staff roles and system risk with the responsible owner. Do not infer universal training or certification requirements. |
| [ISO/IEC 42001](https://www.iso.org/standard/42001) | Input for competence, awareness, monitoring and improvement discussions | Apply the licensed standard, define scope, check management processes and assess conformity independently |

## Evidence boundaries and privacy

This is a private, single-organisation reference service. Inspect attestations against their references. It does not establish that anyone read each paragraph or sat a supervised exam. The answer sets are small and inspectable. Use independent observation and a fresh case. Do not advertise a pass as professional accreditation, regulatory compliance or a technical belt.

The log uses chained SHA-256 checksums with update and delete guards. A privileged administrator can replace the database. Export the head and an approved snapshot to separately controlled immutable storage. Use access reviews, backup drills and an independent time source. Exports are sensitive. The service retains records until the controller retires the archive. Before real use, document lawful basis, notice, permitted fields, redaction, retention, deletion, subject-access and legal-hold procedures. Use pseudonyms, keep the identity key separately, and rotate period databases only after carrying forward outstanding risks and obligations. There is no automated erasure or tamper-proof signature.
