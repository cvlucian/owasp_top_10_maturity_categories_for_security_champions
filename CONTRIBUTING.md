# Contributing to Security Champions

To support a security cause with your time, work produced by AI or AI tokens, use the [contribution guide](docs/contributions.md). Arrange the gift privately with the recipient. This repository welcomes original exercises and contains no facility for transferring credits.

## Contributing an exercise

Start with a change you have had to review. Replace all real data with a small fictional case that another team can reproduce safely. A useful proposal shows a permitted action, a boundary and an independent way of checking the result.

## Proposal checklist

- Identify the customer or operator affected and the decision they delegated.
- Choose one technical domain and one contribution area. State the level and the earlier skills a reviewer should check.
- Give the smallest safe fixture, test steps, a measurable pass condition and the minimum evidence to keep.
- Explain how a general outage could produce a misleading result. Add a positive control.
- Provide an authoritative link and a short original explanation of its relevance. Check reuse terms before including content from elsewhere.
- Ask a second team to try the exercise. Include the disagreement that most improved the test.

Public contributions must use original, fictional material. See [safe reporting](SECURITY.md) for genuine issues. Avoid uploading completed assessment files, commercial material, screenshots from live systems or private reports.

## Academy courses and workshops

Follow the [editorial cycle](academy/docs/monthly.md). Give each course a role, question, testable outcome, practical criterion and a related field exercise. Keep the 15-minute team case distinct from the four-week follow-up. Add a facilitator guide that explains both the permitted action and the prevented effect. Run the [Academy checks](academy/docs/course-review.md) and review the printed sheet and the public and offline reader together.

Review the [AI-native map and release tests](academy/docs/ai-native.md) for changes to a workflow, simulated case or optional profile. Verify that an anonymous learner can finish and export a complete example without a model or account.

## Project maintenance

The versioned catalogue in [data/catalogue.json](data/catalogue.json) contains domains, contribution areas, exercises, starter plans, cases and references. The exercise ID is persistent within this edition. The two-digit suffix identifies the exercise within a domain. The `level` field determines maturity. Never infer it from the suffix.

1. Discuss structural changes before renumbering or removing IDs. The current edition has ten domains and two options for each area and level. Preserve past evidence references when changing content.
2. Edit the catalogue and the [source notes](docs/references.md) where relevant. The downloadable HTML contains the readable application code and an embedded copy of the JSON.
3. Run `python3 tools/check.py --refresh` to update [the exercise guide](docs/exercises.md) and the embedded catalogue. The command also checks the workbook and will flag content differences. It does not overwrite the spreadsheet.
4. For workbook changes, use a fresh copy, update the affected exercise, plan and source entries and all dependent links, then recalculate. Keep registers empty. The release check expects the distribution file’s original worksheet order and plain string storage. Some editors rewrite strings and cached formula values. Review the exported file before replacing the existing one.
5. Run the checks below from the repository root with Python 3.10+ and Node.js 20+. They use the standard libraries and require no network access. Review scripts before running contributed code.

```sh
python3 tools/check.py
node tools/test-score.mjs
```

The first checks catalogue integrity, exercise coverage, local links, planner data, the workbook and its empty fields. The second compares the planner’s score calculation with the method for every possible ten-area profile. Neither check validates rendering or replaces independent review.

## Before a release

Open the planner locally. Choose each plan, add and remove a test, try a case, check the exported checklist and inspect print preview at wide and narrow widths. Confirm no service requests are needed. Rehearse the [workbook example](docs/programme.md) in a disposable copy. Check duplicate evidence, self-review, a wrong build, an expired exclusion and a failed test after a plan switch. Do not commit test data.

Check all changed paths, release notes, source credits and download links. Preserve the historic materials and their notices. Explain any changes to the score calculation and the effect on previous awards.
