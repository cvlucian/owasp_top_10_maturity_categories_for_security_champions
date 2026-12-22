# AI-native engineering at Security Champions Academy

**Engineering edition 2026.12.2** · 21 December 2026 · [Hosted on GitHub Pages](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/) · [Interactive workflow guide](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#engineering/feature) · [Teaching handbook, page 55](../Security_Champions_Academy_Handbook.pdf#page=55)

You ask an agent to improve ticket returns. It makes reselling faster and all 112 checks pass. At 19.58, two scanners at different doors give the green light for the same seat. The omitted check was the one the customer needed.

## Choose a session

| Time | What to try | What you can take away |
| --- | --- | --- |
| 5 minutes | [The last ticket](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#challenge/ticket/5/0) | Make one decision in each phase. Identify the customer promise, the missing acceptance test and a fallback. |
| 10 minutes | [Beat the green build](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#trial) | Choose five acceptance tests. Predict each result, detect six faulty implementations and keep a correct one. Export a Gherkin feature file. |
| 15 minutes | [The missing orbit](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#challenge/orbit/15/0) | Inspect two records, repair the policy, test the receiver and act on a late incident report. |
| 15 minutes | [Run the specification workshop](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#workshop/DLC3) | Group version for two or three people. Record a decision, the test that might change it, a named owner and a retest date. |
| 30 minutes | [The final pit stop](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#challenge/pit/30/0) | Swap roles, challenge a second team, recheck the shared cap and explain the changed decision. |
| 30 / 39 / 33 minutes | [Specification](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#path/Spec-driven%20change), [agent-led delivery](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#path/Agent-led%20delivery) or [release](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#path/Safe%20release) | Develop a particular skill in depth. The lessons overlap. |
| 90 minutes | [All nine lessons](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#path/AI-native%20engineering) | Work through nine independent practicals, 36 marked decisions and the full workflow map. |

These are suggested times. All three stories have 5, 15 and 30-minute versions. The shortest practises a complete release decision. Allow more time to demonstrate a real change. No model, paid service or coding agent is required.

## First check · who makes the decision?

Begin at DLC2 when pairing interactively or working from a prompt, including exploratory “vibe coding”. Move to DLC3 before a prototype touches real users. Teams working from specifications can begin at DLC3. A maintainer delegating a background pull request can start at DLC6. Platform engineers providing environments, permissions and automated checks can start at DLC7.

| Lesson and workshop | Method | Inspect this artefact | Related practice | Paper lesson / team |
| --- | --- | --- | --- | --- |
| [DLC1](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC1) · [team](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#workshop/DLC1) | AWS AI-DLC v2 and scope changes | The change boundary, person who can approve it and reason to stop. | [CODE-06](https://github.com/cvlucian/owasp_top_10_maturity_categories_for_security_champions/blob/d04b3aaa8a3d102b73ad48016044b849464d890d/docs/exercises.md#code-06) | 56 / 68 |
| [DLC2](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC2) · [team](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#workshop/DLC2) | Prompt-led work and AI pair programming | Current revision, context, effective tools and a refused out-of-scope action. | [CODE-01](https://github.com/cvlucian/owasp_top_10_maturity_categories_for_security_champions/blob/d04b3aaa8a3d102b73ad48016044b849464d890d/docs/exercises.md#code-01) | 57 / 69 |
| [DLC3](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC3) · [team](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#workshop/DLC3) | Spec Kit, Kiro and behaviour-driven development | An acceptance example traced from requirement to mandatory task and receiver. | [API-06](https://github.com/cvlucian/owasp_top_10_maturity_categories_for_security_champions/blob/d04b3aaa8a3d102b73ad48016044b849464d890d/docs/exercises.md#api-06) | 58 / 70 |
| [DLC4](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC4) · [team](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#workshop/DLC4) | Test-first bug fixes, BDD and property checks | Initial failure, corrected behaviour and a preserved example written independently. | [CODE-05](https://github.com/cvlucian/owasp_top_10_maturity_categories_for_security_champions/blob/d04b3aaa8a3d102b73ad48016044b849464d890d/docs/exercises.md#code-05) | 59 / 71 |
| [DLC5](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC5) · [team](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#workshop/DLC5) | Multi-agent work, Units and Bolts | A dependency and a joined test after authority expires. | [IAM-03](https://github.com/cvlucian/owasp_top_10_maturity_categories_for_security_champions/blob/d04b3aaa8a3d102b73ad48016044b849464d890d/docs/exercises.md#iam-03) | 60 / 72 |
| [DLC6](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC6) · [team](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#workshop/DLC6) | Delegated pull requests and asynchronous agents | A fresh decision on the actual revision, including test and workflow changes. | [CODE-03](https://github.com/cvlucian/owasp_top_10_maturity_categories_for_security_champions/blob/d04b3aaa8a3d102b73ad48016044b849464d890d/docs/exercises.md#code-03) | 61 / 73 |
| [DLC7](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC7) · [team](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#workshop/DLC7) | Harness engineering and supply chain controls | A rejected dependency change and an approved alternative from a clean build. | [BUILD-02](https://github.com/cvlucian/owasp_top_10_maturity_categories_for_security_champions/blob/d04b3aaa8a3d102b73ad48016044b849464d890d/docs/exercises.md#build-02) | 62 / 74 |
| [DLC8](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC8) · [team](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#workshop/DLC8) | Evaluation-driven review | A blind comparison with misses, false alarms, elapsed time and cost. | [CODE-04](https://github.com/cvlucian/owasp_top_10_maturity_categories_for_security_champions/blob/d04b3aaa8a3d102b73ad48016044b849464d890d/docs/exercises.md#code-04) | 63 / 75 |
| [DLC9](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC9) · [team](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#workshop/DLC9) | Progressive delivery, containment and recovery | A stop trigger, matched release components and independent replays after rollback. | [MODEL-06](https://github.com/cvlucian/owasp_top_10_maturity_categories_for_security_champions/blob/d04b3aaa8a3d102b73ad48016044b849464d890d/docs/exercises.md#model-06) | 64 / 76 |

The [original 18-course review](course-review.md) covers general staff, development, operations, agent products and governance. The nine additions address building software **with** agents. Teams building agents that also write code can combine the engineering route with the [AI builder path](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#path/AI%20builder).

## Second check · trace one requirement across the lifecycle

Give a reviewer the customer promise without the generated plan. Ask for acceptance examples before showing the model’s output.

| Artefact | What the engineer should be able to defend |
| --- | --- |
| Customer promise R7 | A queued export reaches only a person who still holds the original active grant for that workspace at delivery. Missing evidence holds the delivery for rechecking. |
| Acceptance examples | Keep the grant active and the recipient receives the file. Revoke before delivery and no file arrives. Rejoin with a new grant and the old queue entry remains ineligible. |
| Design | Check the current grant on every attempt at the delivery boundary. A status box on the request screen proves only that a request was made. |
| Work plan | T9 is required. Link R7, both components, the cross-workspace case, the retry check and the receiver observation. Revisit the plan if a new route appears. |
| Independent check | Run allowed, refused and unknown cases against the reviewed revision. Compare the destination record with the expected result. Inspect changes to the tests as carefully as changes to the worker. |
| Operation | A disallowed delivery stops expansion. Preserve permitted service through a verified fallback, reconcile queued work, restore compatible components and add the missed case to the next run. |

[Choose a workflow](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#engineering/feature) to export a Markdown checklist. Stage numbers follow the pinned AWS Labs workflow. Labels and prompts are Academy interpretations. A planned stage can be conditional. Scope, depth and test strategy are separate decisions. The three setup steps are included in these totals.

| Workflow | Planned stages | What the team must still decide |
| --- | --- | --- |
| [Feature](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#engineering/feature) | 33 | Ask the service owner to agree the promise before work splits. Test the integrated result before expanding traffic. |
| [Express](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#engineering/express) | 10 | Confirm the change really is narrow. Review the diff and deployment identity even where a separate design or CI stage is absent. |
| [Classic](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#engineering/classic) | 18 | Identify the operational owner separately. A successful build leaves deployment and recovery to another process. |
| [Enterprise](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#engineering/enterprise) | 33 | Keep the full decision trail. Identify the independent approval owner for each significant change and verify recovery across teams. |
| [MVP](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#engineering/mvp) | 23 | Define the first safe user group and manual fallback. Arrange the operational checks separately before serving real traffic. |
| [Proof of concept](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#engineering/poc) | 8 | Keep data fictional, tools restricted and resources temporary. Stop and replan before customer use. |
| [Bugfix](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#engineering/bugfix) | 9 | Keep evidence of the failure, the corrected run and the things that must remain unchanged. Own monitoring beyond this route. |
| [Refactor](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#engineering/refactor) | 10 | Compare the old and new behaviours on the same allowed, refused and unknown cases. A new audience is a scope change. |
| [Infrastructure](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#engineering/infra) | 15 | Read effective permissions after provisioning, exercise a safe reversal and confirm the application still works. |
| [Security patch](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#engineering/security-patch) | 10 | Confirm the affected versions and owner. Retest a clean baseline, the corrected case, deployed copies and rollback. |
| [Workshop](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#engineering/workshop) | 26 | Use a disposable project. Rotate the reviewer, ask for a receiver observation and never treat a class result as production approval. |

### Printable crosswalk

Use pages 78–80 for the full checklist. Profiles can omit whole phases. If a decision moves outside the chosen workflow, name the person who will take it. These checks are teaching aids. Only your organisation can authorise changes.

| Stage | Academy review action | Evidence | Course |
| --- | --- | --- | --- |
| 0.1 · Initialization | Create an isolated workspace and identify who may change its instructions. | Workspace alias, task owner and allowed inputs | [DLC2](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC2) |
| 0.2 · Initialization | List the tools and persistent instructions that actually load. Remove unrelated access. | Observed tool grants and failed out-of-scope read | [DLC2](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC2) |
| 0.3 · Initialization | Record the starting revision, decision owner and safe point to resume from. | Baseline and audit reference | [DLC2](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC2) |
| 1.1 · Ideation | Name the user, the useful effect and one outcome they have not authorised. | A one-sentence customer promise | [DLC1](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC1) |
| 1.2 · Ideation | Compare building with buying. Which option moves customer data elsewhere? | Two choices, recipients and trust assumptions | [DLC1](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC1) |
| 1.3 · Ideation | Which constraint could invalidate this approach, including who may see the data? | A named constraint and a safe fallback | [DLC1](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC1) |
| 1.4 · Ideation | State what the agent may change and what requires another decision. | Included, excluded and stop conditions | [DLC1](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC1) |
| 1.5 · Ideation | Who can propose, independently accept and reverse a change when agents work in parallel? | Decision owners and deputy | [DLC5](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC5) |
| 1.6 · Ideation | Sketch what a refused or uncertain action looks like without revealing private information. | A useful empty state and a safe error | [DLC3](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC3) |
| 1.7 · Ideation | Ask the owner to approve the intended behaviour and the smallest safe release. | Versioned brief with unresolved questions | [DLC1](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC1) |
| 2.1 · Inception | Trace the current behaviour through workers, cached views and the final receiver. | A current flow and a preserved example | [DLC4](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC4) |
| 2.2 · Inception | Separate established team rules from conventions inferred by an agent. | Validated rules and exceptions | [DLC7](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC7) |
| 2.3 · Inception | Express the promise as an allowed, a refused and an uncertain example. | Stable requirement ID with expected outcomes | [DLC3](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC3) |
| 2.4 · Inception | Which former member or bystander could still be affected by the story? | Current, revoked and indirect actors | [DLC3](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC3) |
| 2.5 · Inception | Check who can see a linked file, an export and a preview after a permission change. | Audience and field map per view | [DLC3](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC3) |
| 2.6 · Inception | Which service decides ownership when two systems disagree? | Named authority and conflict rule | [DLC5](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC5) |
| 2.7 · Inception | Split independent work and identify the rule that must survive integration. | Unit dependency and story map | [DLC5](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC5) |
| 2.8 · Inception | Specify what receivers do with expired, missing or incompatible authority. | Versioned interface and denial examples | [DLC5](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC5) |
| 2.9 · Inception | Order the work so dependent Units meet in a tested delivery increment. | Sequence, integration gate and owner | [DLC5](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC5) |
| 3.1 · Construction | Trace one requirement through normal use, refusal, cancellation and retry. | A state transition with a forbidden effect | [DLC3](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC3) |
| 3.2 · Construction | Choose measurable privacy, cost, availability and correctness limits before testing. | Thresholds and the release stop rule | [DLC8](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC8) |
| 3.3 · Construction | Choose where the system enforces the restriction if the assistant ignores it. | Independent control and useful refusal | [DLC7](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC7) |
| 3.4 · Construction | Review actual environment, workload identity, tools and egress for each step. | Permissions by environment and recovery path | [DLC7](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC7) |
| 3.5 · Construction | Compare generated code, tests, dependencies and workflow changes against the task. | Complete reviewed diff at one revision | [DLC6](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC6) |
| 3.6 · Construction | Make the old behaviour fail an independent example. Run integrated checks across Units. | Failing and fixed traces plus an unchanged case | [DLC4](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC4) |
| 3.7 · Construction | Which identity executes the change? Check that the author cannot approve a changed build. | Approved revision and build provenance | [DLC6](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC6) |
| 4.1 · Operation | Bind the deployment to reviewed inputs and write the stop and reversal conditions. | Source, build identity and rollback owner | [DLC6](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC6) |
| 4.2 · Operation | Observe actual access and configuration after the plan is applied. | Allowed job and refused environment change | [DLC7](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC7) |
| 4.3 · Operation | Limit initial exposure and verify the destination sees exactly the intended result. | Canary version and receiving record | [DLC9](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC9) |
| 4.4 · Operation | Correlate a refusal with a working alert and an acknowledgement without logging payloads. | Trace ID, delivery count and alert receipt | [DLC9](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC9) |
| 4.5 · Operation | Contain the affected path, reconcile queued work and retain a safe route for valid users. | Incident owner, next update and service status | [DLC9](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC9) |
| 4.6 · Operation | Compare costs, delays and failures on the same workload, including restricted cases. | Per-case timings, costs, failures and unknowns | [DLC8](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC8) |
| 4.7 · Operation | Turn the failure into a regression test and run it on the restored baseline. | Restored versions, retest and follow-up date | [DLC9](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#DLC9) |

## Third check · can a learner distinguish success from a convincing failure?

In **Beat the green build**, choose exactly five of ten events and commit to an expected result for each. A test with a wrong expectation cannot eliminate a patch. A full result must match the reference and distinguish every faulty implementation. Of 252 possible sets, 33 work with correct expectations. A saved feature file documents examples. Supply step definitions in your own authorised test environment before running it.

In the three release challenges, the learner can change three independent policies with three choices each. The receiver simulations exercise 27 configurations per case. Each case has one configuration that meets all of its stated obligations. These simplified models replay selected events. They cannot prove a production system's concurrency, isolation or recovery properties.

Try the cases without revealing the debrief. Record the service kept working, the unwanted effect refused and what would disprove the decision. A month later, use a different [transfer case](transfer.md) with a second observer. The [commercial comparison and SWOT](market-study.md) proposes a controlled comparison.

## Fourth check · test the release across formats

From the Academy directory run the following after rebuilding the reader and handbook.

~~~
python3 server.py check
python3 -m unittest discover -s tests
node tests/test-workshops.mjs
node tests/test-native.mjs
python3 labs/run.py --solution
python3 tools/check_handbook.py
~~~

The checks compare course IDs and assignments, correct and incorrect selections, independent reviews, print keys and sheets, the workflow matrix, all challenge time budgets and both orders of the later decisions. They test every policy combination and five-test set. The static reader embedded in the hosted page must exactly match the standalone file. The optional identity checks use synthetic GitHub responses, including stale and invalid cases. They do not verify a live account.

For the separate private pilot, compare revision fingerprints before upgrading. The existing 18 lesson records and control set were retained from the workshop update. The nine new lessons need explicit assignment. Build the hosted page with `python3 build.py --hosted --out index.html`. Publish the index and all four companion files written alongside it by this command (two favicons, the home screen icon and the preview image), together with the standalone HTML, PDF, public package and Pages marker. Keep credentials, local profiles, records and review exports out of both branches.

## Optional GitHub profile

[Open GitHub sign-in](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#github) if you want to add your handle to a practice record. Anonymous study is the default. The page generates a one-use code in this tab. Create a new secret Gist on GitHub containing only that code, paste the Gist URL in the Academy and verify within ten minutes. Never paste credentials, company material or somebody else’s code. **A secret Gist is unlisted and can be read by anyone who has its URL. Delete it on GitHub when done, including after an abandoned attempt.**

The browser reads that Gist ID from GitHub’s public API only when you request verification. The Academy checks the time, file, code and account name and keeps the handle in this tab. There is no OAuth token, repository access, central account, progress sync or verified qualification. The handle labels a local, editable export. It never authorises access. The offline reader has no account feature. The private server uses its own authentication. See [GitHub’s Gist guidance](https://docs.github.com/en/get-started/writing-on-github/editing-and-sharing-content-with-gists/creating-gists) and [API reference](https://docs.github.com/en/rest/gists/gists#get-a-gist).

## Primary sources

- [AWS Labs · AI-DLC v2.12.0 stages](https://github.com/awslabs/aidlc-workflows/blob/v2.12.0/docs/guide/04-phases-and-stages.md)
- [AWS Labs · stage and profile matrix](https://github.com/awslabs/aidlc-workflows/blob/v2.12.0/docs/guide/05-scopes-and-depth.md#stage-by-scope-matrix)
- [AWS Labs · workflow profiles](https://github.com/awslabs/aidlc-workflows/blob/v2.12.0/docs/guide/workflow-profiles.md)
- [GitHub Spec Kit](https://github.com/github/spec-kit)
- [Kiro · feature specifications](https://kiro.dev/docs/specs/feature-specs/)
- [Kiro · bug fix specifications](https://kiro.dev/docs/specs/bugfix-specs/)
- [OWASP · secure coding with AI](https://cheatsheetseries.owasp.org/cheatsheets/Secure_Coding_with_AI_Cheat_Sheet.html)
- [GitHub · agent review](https://docs.github.com/en/copilot/how-tos/copilot-on-github/use-copilot-agents/review-copilot-output)
- [OpenAI · harness engineering](https://openai.com/index/harness-engineering/)
- [Anthropic · agent evaluations](https://www.anthropic.com/research/demystifying-evals-for-ai-agents)
- [Martin Fowler · test-driven development](https://martinfowler.com/bliki/TestDrivenDevelopment.html)
- [Cucumber · Gherkin reference](https://cucumber.io/docs/gherkin/reference/)
- [Kiro · correctness properties](https://kiro.dev/docs/specs/correctness/)
- [Kiro · specs and task execution](https://kiro.dev/docs/specs/)

Independent community teaching by Lucian Corlan. References to OWASP, AWS Labs and tool maintainers identify sources. No affiliation, certification or endorsement is implied.
