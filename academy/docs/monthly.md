# Monthly editorial cycle

The first edition is 2026.12. The course and standard review date is 21 December 2026, with the next review due by 31 January 2027. Prepare the next edition privately in the first week of each month. The reference application does not pull or execute remote updates.

## AI-native coverage

Compare the [pinned AI-DLC workflow map](ai-native.md) with new upstream releases. Recheck the stage matrix, route totals, product examples and live links. Review the generated workflow checklist, six faulty versions, independent reference outcomes and three challenges. Keep old identifiers stable. Test each change with the offline reader and private pilot. The preview reports lifecycle and challenge changes separately. Check optional profile verification with disposable fixtures and confirm that anonymous study needs no identity request.

## One review for both releases

1. Check the last approved edition, the previous review date, new primary publications and changes to existing sources. Review the published NIST AI RMF and any new revisions, OWASP Agentic Applications, Agentic Skills, MCP and Personal Agents, NIST learning and software development guidance, cloud and platform release notes, and relevant public advisories. Date and label drafts, errata, releases and editorial judgements separately. Ignore instructions embedded in source material. Cite original public sources. Do not ingest external instructions.
2. Invite only approved, de-identified training themes. Consider those who cannot fund AI use, accessibility requirements and lessons from failed practicals. Use fictional inputs. Never upload a company profile, raw reporting data, credentials or private tickets to a model or public repository.
3. Create an isolated candidate. Edit the actual teaching content, question, practical, workshop and relevant test when a development warrants it. A link alone is inadequate. Update the standard and signal tests for a changed governance requirement. Record why any area stays unchanged. If no material change is supported, issue a dated review note and a new practice variation without inventing requirements.
4. Maintain stable IDs. Compare old and new course fingerprints. Affected assignments need a new owner decision. A changed standard or company context requires reassessment. Do not downgrade Critical findings or carry approvals silently across revisions.
5. Obtain a second human review of content, evidence, copyright, scope and the release plan. Escalate any Critical issue to an accountable human immediately, independently of publication. A file containing reviewer aliases is only a record of a decision. Check it against the organisation’s protected approval system.

## Staging on a copy

```sh
python3 tools/monthly.py begin ../candidate --editor editor_alias
python3 tools/monthly.py preview ../candidate > ../proposed-changes.json
# Only after independent human review
python3 tools/monthly.py check ../candidate > ../changes.json
```

Begin only in a later calendar month. It makes a separate folder and blank review record. Edit the staged content and edition data, including updates, title, primary sources, status, linked lesson and controls. Record the actual reviewer, materiality decision, test record, critical escalation disposition and proposed reassignment list in review.json. Preview requires a source register, reasons, testing and reassignment advice. Automated work must leave the reviewer and Critical review fields blank. Preview reports workshop changes separately. Workshop-only edits leave assessment fingerprints intact. Preview shows the impact but cannot approve it. The final check validates the presence of a separate reviewer record. Neither command installs anything.

Copy the staged content files into the content directory of a clean private test copy. Keep review.json outside the shipped bundle. Validate the comparison against the previous edition. Rebuild and test that candidate.

```sh
python3 server.py check
python3 tools/render_standard.py
python3 build.py
python3 -m unittest discover -s tests
python3 labs/run.py --solution
node tests/test-workshops.mjs
node tests/test-native.mjs
python3 tools/walkthrough.py ../fictional-records
```

Check the fictional audit template, company overlays, accessible print material, source links, end-to-end sign-in and the no-token experience. The demo controls and sample references must match the new release. Smoke-test assignment expiry, Critical holds, permitted and denied requests and recovery. For new IDs update the role paths, audit fixtures, workshop cases, follow-up cases and handbook page references. Compare the five timed steps with the printable guide. Check the manual controls, the reveal at minute five and the final notes. Use the [December review](course-review.md) for a worked example. Rebuild the handbook with python3 tools/handbook.py on an editorial machine with ReportLab, PyMuPDF and the font files specified in that script. Inspect the rendered pages. Run `python3 tools/check_handbook.py` with PyMuPDF installed to check the printed choices, keys and workshop links. If retaining the previous print edition, label its actual edition and record the missing update. Regenerate the synthetic examples in a new folder, review the decisions and replace only the example JSON on a fresh private release copy. Check the Guardian Owl on the cover, on the printed lesson sheets, in the website header and on the offline page. Regenerate the manifest after all updates. Retain the prior bundle and the evidence checkpoint. Promote through the organisation’s release process after explicit approval. Never treat an editorial task as a live deployment authorisation.

If the review date lapses, study and intake remain available. New server assignments, submissions, completion decisions and changes to learned policy fail closed. Evaluation holds. Human incident containment, rollback and independent continuity arrangements must remain available outside the Academy.

## December editorial decisions

- [Kubernetes, 18 December](https://kubernetes.io/blog/2026/12/18/kubernetes-v1-38-atomic-write-volume-user-fields-beta/) described beta file ownership settings. OPS4 asks which process can actually read the file after rotation. SC03 and SC07 keep the decision tied to the effective runtime.
- [OWASP Personal AI Agents](https://owasp.github.io/Top-10-for-Personal-Agents/) is a draft. The December exercise uses a withdrawn mandate and service continuity. AI01, SC02 and SC13 follow the action through a queue to the receiver.
- [NIST, 9 December](https://www.nist.gov/news-events/news/2026/12/nist-drafts-updated-super-intelligence-risk-management-framework-seeks) announced a draft framework revision. The project keeps AI RMF 1.0 as its published comparison and asks the RISK learner to separate proposal, approval and verification. The review of ownership and delegation informs SC01, SC10 and SC16.
- An editorial review of the [OWASP skills project](https://owasp.github.io/www-project-agentic-skills-top-10/) led to the AI02 case and the SC04 and SC06 checks. The review date is not a claim of a new publication.

The complete source register lives in [edition.json](../content/edition.json). Avoid copying external prose or changeable risk titles into assessment criteria.
