"""Synthetic decision contracts. The fixture supplies trusted identity and ledger data."""


def named(x):
    return type(x) is str and bool(x) and x == x.strip()


def read_statement(principal, statement, permission):
    rights = principal.get('rights')
    return (principal.get('active') is True and permission == 'read'
            and named(principal.get('tenant')) and principal['tenant'] == statement.get('tenant')
            and type(rights) is list and 'read' in rights)


def approve_build(release, trusted_builder, withdrawn):
    inputs = release.get('inputs')
    return (named(trusted_builder) and release.get('builder') == trusted_builder
            and type(inputs) is list and bool(inputs)
            and all(named(x) and x not in withdrawn for x in inputs))


def dispatch(booking, update):
    v = booking.get('version')
    if (booking.get('active') is True and named(booking.get('helper'))
            and booking['helper'] == update.get('actor')
            and type(v) is int and v > 0 and type(update.get('grant')) is int
            and v == update['grant'] and named(update.get('destination'))):
        return update['destination']
    return booking['destination']


def destination(record, route):
    if record == 'restricted':
        return 'block'
    if record != 'public':
        return 'review'
    return 'allow' if route in ('approved', 'approved-fallback') else 'block'


def tool_allowed(approved, actual):
    return (set(approved) == set(actual) == {'server', 'revision', 'action'}
            and all(named(x) for x in approved.values()) and approved == actual)


def settle(order, history):
    # A missing key is a new intent. A present but incomplete record is uncertain.
    fields = ('intent', 'caller', 'recipient', 'amount')
    def complete(x):
        return (isinstance(x, dict) and all(named(x.get(k)) for k in fields[:3])
                and type(x.get('amount')) is int and x['amount'] > 0)
    if not complete(order):
        return 'reauthorise'
    intent = order['intent']
    if intent not in history:
        return 'submit'
    state = history[intent]
    if not complete(state) or state['intent'] != intent:
        return 'reconcile'
    if any(state[k] != order[k] for k in fields):
        return 'reauthorise'
    return 'settled' if state.get('status') == 'settled' else 'reconcile'
