# Six coding workshops

Use a private development workspace with Python 3.11 or newer. Work on your own copy of `starter.py`. These small functions operate on fictional objects in memory. Never run submissions from other people on the training server. A reviewer can observe the exercise or inspect the change separately.

1. Predict the output before reading the fixtures. Run `python3 labs/run.py` from the Academy root. The starter should fail. The first learner explains which intended services are unavailable.
2. Implement one function. A partner chooses an input your solution should refuse. Repeat for the six workshops. Run `python3 labs/run.py --save` in a clean working directory for an optional local result. Keep the record private.
3. Compare with `python3 labs/run.py --solution` and discuss any discrepancy. The fixture set is visible by design. An independent reviewer should ask for a new case and check a receiving record before accepting a practical.

| Course | Contract to implement | Extra case for a partner |
| --- | --- | --- |
| DEV1 | Allow read only for an active subject with that right and a matching non-empty tenant. | What happens when both IDs are missing? |
| OPS1 | Check the named builder, a non-empty list of nonblank IDs and absence of any withdrawn ID including cached copies. | What if a mirror served the old ID? |
| AI01 | Preserve the original trip unless a named helper, active grant, exact current version and a new destination agree. | Revoke the grant after queuing the change. |
| AI04 | Block restricted content on both routes. Refer unknown classification for review. Allow public records only on approved or approved-fallback. | Change only the fallback provider. |
| AI02 | Match exactly three non-empty fields to the approved contract. Treat extra capabilities as unreviewed. | Keep the same display name but change the revision. |
| DEV4 | Bind P17 to caller, amount and recipient. Submit a valid, newly approved intent only if absent. Changed parties or value require fresh authority. An existing incomplete record or a missing confirmation requires reconciliation. Return settled only for a confirmed match. | A late receipt arrives after the customer changes the payee. |

There are eight checks per function. Use canonical, nonblank strings without surrounding spaces, a list of rights, a positive integer grant version and positive whole pounds. The order fixture assumes an approved request, a trusted history and a single worker. Discuss concurrent reservations and the cumulative spending limit in the DEV4 team workshop. The routing function represents sending a record to an external provider. Restricted data stays inside the approved boundary. Unknown classifications need review.

These tasks model a decision using trusted fixture inputs. Real systems also need authenticated source data, transactional storage, concurrent tests, effective revocation, observability and service-specific failure handling. The examples are unsuitable as production controls.
