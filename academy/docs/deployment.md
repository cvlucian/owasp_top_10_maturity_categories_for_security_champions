# Deploy in your own environment

For single-file practice with your own policy, start with the [self-hosting guide](self-hosting.md). The [customer edition builder](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/#host) runs in the browser. Continue below for centrally managed assignments and evidence.

[Academy](../README.md) · [Evidence](evidence.md) · [Governance](governance.md)

The optional [GitHub profile check](ai-native.md#optional-github-profile) in the hosted reader has no role in private authentication. Use one organisation per isolated installation. Each gets its own process, profile, evidence volume, identity boundary and backup keys. A learning manager can see all learner assignments in that instance. Use separate installations when organisational units require strict separation.

## Local pilot

Use Python 3.11 or later. [Download the Academy package](https://cvlucian.github.io/owasp_top_10_maturity_categories_for_security_champions/Security_Champions_Academy_2026-12.zip) and unpack it. Run from the directory containing `server.py`. The following example uses a POSIX shell. Windows users can run Python using `py -3` and set environment variables in PowerShell with `$env:SC_DB` and `$env:SC_PROFILE`.

```sh
mkdir -p "$HOME/.sc-academy"
chmod 700 "$HOME/.sc-academy"
export SC_DB="$HOME/.sc-academy/pilot.sqlite3"
export SC_PROFILE="$PWD/examples/northbank.json"
python3 server.py check
python3 server.py init
python3 server.py user alex learner
python3 server.py user morgan learner
python3 server.py user head manager
python3 server.py user ruth reviewer
python3 server.py user auditor1 auditor
python3 server.py user operations operator
python3 server.py user tester verifier
python3 server.py serve
```

Open [the local service](http://127.0.0.1:8765/). Each user command prints a fresh, individual pilot key once. Store it privately. Repeating that command rotates the key. Use `python3 server.py disable alex learner` to disable a subject. Use fresh distinct people for real decisions. One person switching roles is suitable only for rehearsals.

1. As head, open Records. Assign Dispatcher to Alex and select a due date. Check which subjects remain unassigned.
2. As Alex, register a zero-budget request in Training needs. Open the assigned passenger course, check the local handbook rule, submit all answers and a fictional demonstration with evidence ID. Inspect Records.
3. As Ruth, find Review due in Records, check each criterion against the demonstration and either return it with feedback or approve. Alex can download the dated result. Head can export the evidence and manage the request.
4. For the separate agent workflow, follow [the agent review](governance.md). Refresh between different users’ actions. A refresh discards unsubmitted forms.
5. Stop the pilot with Ctrl+C. Reuse the same database and profile paths on restart. Keep instance data and exports outside the repository.

## Company context

Copy [Northbank](../examples/northbank.json) into a restricted configuration directory. Edit its plain data. Never put executable code, real incident details or credentials in a scenario. Course IDs are listed in [courses.json](../content/courses.json).

| Field | Effect |
| --- | --- |
| organisation, policy, report, service | Displayed during study. Use a real internal policy revision, actionable reporting route and service alias. A changed value changes the lesson fingerprints. |
| renewDays, dueDays | Renewal after human approval and suggested assignment window, in calendar days. Choose values from your obligations. |
| chair | Optional starting case, policy rule, decision owner and source of evidence used in The Empty Chair. See the [customer profile](../examples/harbour.json). |
| roles | Adds role paths as lists of course IDs. Include all-staff coverage separately when required. |
| overlays | A course-specific local brief, question, answer indices starting at zero, feedback, a practical prompt and extra review criterion. These add to core requirements. |

Run `python3 server.py check` with the profile configured. For an offline rehearsal use `python3 build.py --profile examples/northbank.json --out private-practice.html`. This embeds policy text and answers. Distribute only to the intended group. Keep the default community build separate. The corporate server withholds question keys from the learner view but the common question bank is public by design. Require a new observer-selected case for assessment.

## Production boundaries to establish

The bundled WSGI development listener binds only to loopback. For an internal service, use a maintained WSGI host with TLS terminated by the organisation’s authenticated reverse proxy. One stock WSGI entry point is `server:application`. Keep the application on a private socket or loopback in the same protected network namespace as its proxy. Deny direct access. Choose an approved WSGI package and pin its reviewed version in your own environment. Do not publish the source directory as a web root.

1. Provision immutable lower-case aliases from your identity directory. Use separate controlled accounts per person. Enforce strong sign-in, session termination and human step-up for reviewer, operator and verifier routes in the identity layer. Never put an agent behind a human subject. Authorise a service identity only for the gateway role.
2. Set `SC_PROXY_SECRET` to a new secret of at least 32 characters via a secret manager, `SC_ORIGIN` to the exact HTTPS origin without a trailing slash, and absolute SC_DB and SC_PROFILE paths in the WSGI environment. Proxy mode ignores individual pilot keys. Require all settings at startup in your deployment platform. An unset proxy secret selects local pilot mode. Use separate databases and do not distribute local keys for a production deployment.
3. The proxy must remove client copies of X-SC-Proxy and X-SC-User, inject its internal secret and the verified alias, and preserve and check Origin on POST. Never accept cross-origin browser calls. Reject missing or malformed identity before proxying. Restrict methods, paths, sizes, rates, timeouts and request logging. Disable caching of authenticated content. Do not log request bodies or identity secrets.
4. Mount the approved code and course bundle read-only. Keep the SQLite file and rollback journals on a private, encrypted local volume with restricted permissions. Limit writers to one instance. Plan load testing, recovery, vulnerability management, external audit-log retention and operational support. An administrator with database access is inside the trust boundary.
5. Exercise denial for wrong origins, expired access, deprovisioned people, cross-role requests, stale policies and vendor outages. Review the service with security, privacy, accessibility and compliance owners before using actual records. This release has no built-in federation, email, reminder service, HR connector, distributed datastore or accredited LMS certification.

## Recovery

Back up SQLite through its backup interface or take a consistent copy while stopped. Retain the matching release and profile by digest. Restore into an isolated test instance, run `python3 server.py verify` and compare the head against your separately retained checkpoint. Reconcile the active policy, revocations and pending changes before permitting use. Recovery must not revive old credentials or stale approvals.
