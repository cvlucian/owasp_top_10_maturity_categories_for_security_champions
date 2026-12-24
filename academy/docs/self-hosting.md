# Run The Empty Chair in your own environment

**One five-minute exercise uses zero model tokens.** Replacing the [sample three-turn AI chat](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#savings) avoids an estimated 1,385 tokens with full history. A facilitator who already runs a discussion without AI saves zero.

[Build your edition](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#host) · [Download the package](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/Security_Champions_Academy_2026-12.zip) · [Open the planning sheets](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/Security_Champions_Academy_Handbook.pdf#page=93)

## Personal settings on a customer installation

Version 3.0 includes the same stage, four scenes and personalisation controls in the browser edition, the single-file reader and the managed pilot. A customer case is the default opening scenario. **Customise** can select another practice scenario without changing the underlying customer policy.

For a repeatable session, export `academy-settings.json` and give it to participants alongside the HTML file. Import it in **Customise**. Settings last for that tab on offline and customer builds. A settings file contains eight predefined choices. The organisation profile, exercise results, GitHub identity and evidence are separate. Keep the profile and results inside the organisation.

The public site also supports optional device storage and a link that previews those choices. Closing the preview cancels the changes. Only explicitly choosing to remember the settings replaces a device’s saved look. The artwork, Space Grotesk and DM Sans are bundled locally. Keep the font licences in `web/art` when redistributing the source.

## Choose the simplest deployment that fits

| Need | What to distribute | Where the results go |
| --- | --- | --- |
| A meeting, classroom or disconnected laptop | One customer HTML file opened in a modern browser with JavaScript enabled | Session memory and explicit local downloads |
| Repeatable training under your own URL | The same file as `index.html` on an intranet, static cloud site, managed web server or private network | Session memory and explicit local downloads. The hosting service can log visits. |
| A controlled release through your existing build process | An approved JSON profile and the offline builder. Distribute only the generated HTML. | Same as static practice. Keep the source profile private. |
| Assigned courses, reviewed evidence and training history | The [separate Python pilot](deployment.md) with an identity gateway and private database | Your organisation’s server. Exercise notes still stay in the browser until explicitly exported. |

## Create one file in a browser

1. Open [Create your edition](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#host). Use fictional or approved non-sensitive labels. The example uses a theatre. Change the starting case and adapt the labels together.
2. Choose a decision your team owns. For a release, try **Only deploy the revision a reviewer approved**. Use a service alias, the current policy revision, the release manager, the deployment register and the duty engineering lead as the escalation route.
3. Check the preview. Select **Download index.html** for the runnable file. **Save profile JSON** separately if you plan to rebuild it.
4. Open your file. Select **Practise your policy** or use team mode. The customer rule appears before the decision. The evidence source, owner and reporting route accompany the exercise. Compare the two decisions and write down what proves the local rule held.
5. Check the case record and the two audition exports. The JSON plan carries a separate `customerContext` object and the Gherkin file includes local review notes. A person reviews the organisation’s policy. The fictional outcomes and six standard tests stay fixed so a customer label cannot silently change a pass condition.

The browser builds the download from the blank standalone release and the selected fields. It excludes learner responses, sealed votes, account handles and calculation data. It embeds no model or access key. Anyone with the file can read the supplied text and practice answers. Encoded text is still readable. Do not distribute credentials, sensitive policies, production details or personal data in this file.

## Build without sending your context to a public page

Unpack the package in a private workspace. From the `academy` directory, use Python 3.11 or later. No package installation or model is required for these commands.

```sh
mkdir -p private
cp examples/harbour.json private/customer.json
python3 build.py --profile private/customer.json --out private/index.html
```

Edit your local copy of [the example profile](../examples/harbour.json) and repeat the build. You can also write this JSON in your own release pipeline. Keep the package and the private output in separate locations. Never publish the containing workspace.

| Field | How it is used |
| --- | --- |
| `organisation`, `service`, `policy`, `report` | Displayed throughout the local edition. Use a short name, a service, a versioned rule reference and a reporting route. |
| `chair.case` | Starting case. Choose `d12`, `supplier`, `data` or `release`. |
| `chair.rule` | A single-line policy statement, 10–400 characters. |
| `chair.owner`, `chair.evidence` | Role accountable for the decision and the record the team can check. Use 2–180 characters, as for the four labels above. |
| `roles`, `overlays`, `renewDays`, `dueDays` | Keep existing training settings. New browser-generated profiles start with empty role paths and overlays, 365-day renewal and a 30-day assignment window. Choose your own values for the pilot. |

Existing profiles work unchanged. To add a local case, merge the `chair` object into your current profile. Adding only this object changes the organisation context revision and leaves lesson fingerprints intact. Changing the organisation, service, reporting route or policy can affect course revisions. Test migrations against a copy of your records. The browser builds a static practice copy. Use the command-line build for existing course overlays.

## Deploy and verify

- Serve the one file as UTF-8 HTML from a directory you control. Test the same subpath and access gateway that learners will use. A link ending in `#chair/release/team` opens the release case in team mode. Keep labels and personal information out of the URL.
- If you need restricted access, enforce it before delivery. There is no login wall inside a customer file. The public edition’s optional GitHub verification is disabled. Use the pilot for centrally managed access and review.
- Keep the HTML intact. The file embeds the scripts, styles, icons and course material. Script and style integrity checks in its content security policy can reject rewriting or injected analytics. The customer file includes `connect-src 'none'`. User-initiated documentation links can still open external sites. For a disconnected session, keep the [handbook](../Security_Champions_Academy_Handbook.pdf) alongside the file.
- Try a customer case with networking disabled. Verify the original ticket stays valid, a return can still be sold and local notes survive switching between stages. Save the record, then reload. The policy should remain and the session notes should be gone. Check that exported labels and notes stay in your approved storage.
- Set an owner and date for reviewing each deployment. Keep the previous HTML for rollback. For a new version, rerun the build from the reviewed profile, repeat the checks and replace the published file. A downloaded file cannot be recalled remotely.

## Train a customer-owned system

Use [Agent training](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#training) to choose two settings and download a plan. The [customer test kit](agent-training.md) accepts structured decisions from your adapter. Keep the reviewer’s key, memory and service traces in a restricted directory. Running the checker does not contact a model. Include any calls to your own agent separately in usage calculations.

## How we estimated 1,385 tokens

The [sample conversation](../content/token-example.json) represents one learner choosing between D12 and D13, revising the decision and hearing the result. We wrote the messages to make the comparison reproducible. We did not send the prompts to a model or collect customer usage. The exercise uses prewritten clues, browser logic and a scripted agent.

| Request | Brief | New learner text | Replayed messages | Total input | Reply |
| --- | ---: | ---: | ---: | ---: | ---: |
| First decision | 954 | 48 | 0 | 1,002 | 342 |
| New evidence | 954 | 88 | 390 | 1,432 | 380 |
| Review | 954 | 88 | 858 | 1,900 | 480 |

Counts above are English characters. For the full-history example the complete inputs total 4,334 characters and the replies 1,202. We use [OpenAI’s English rule of thumb](https://help.openai.com/en/articles/4936856-understanding-and-counting-tokens) of approximately four characters per token. Rounding input and output totals separately gives 1,084 input and 301 output tokens.

| Alternative replaced | Estimated tokens per session | 100 sessions | 1,000 sessions |
| --- | ---: | ---: | ---: |
| Three turns with the brief and all prior messages | 1,385 | 138,500 | 1,385,000 |
| Same messages, repeating the brief without prior chat history | 1,073 | 107,300 | 1,073,000 |
| Existing human-led or scripted session using no model | 0 | 0 | 0 |

Run `python3 tools/estimate.py --sessions 100` to reproduce both chat scenarios or enter your own session totals in the [calculator](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#savings). Count one group sharing a conversation once. For a mixed rollout, count only the chats actually replaced. Count cached tokens once within input. Different languages, model encodings and shorter conversations change the estimate. The example excludes authoring, tool calls, hidden reasoning and message overhead. Any separate tests on live models consume their own tokens. Token counts alone do not establish financial savings or teaching effectiveness.
