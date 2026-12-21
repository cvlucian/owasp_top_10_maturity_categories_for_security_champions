"""Replace each incomplete decision with your own implementation. Synthetic records only."""

def read_statement(principal, statement, permission):
    """DEV1. An active member with read rights may see only their own tenant's statement."""
    return False

def approve_build(release, trusted_builder, withdrawn):
    """OPS1. A trusted builder must supply a nonempty input list, with valid IDs and no withdrawn entry."""
    return False

def dispatch(booking, update):
    """AI01. Keep the original booking unless the current helper has a live matching grant."""
    return booking['destination']

def destination(record, route):
    """AI04. Return 'allow', 'review' or 'block' based on the supplied classification."""
    return 'block'

def tool_allowed(approved, actual):
    """AI02. All three fields (server, revision, action) must match the reviewed contract."""
    return False

def settle(order, history):
    """DEV4. Return 'submit', 'reconcile', 'settled' or 'reauthorise' for an intent bound to caller, amount and recipient."""
    return 'reconcile'
