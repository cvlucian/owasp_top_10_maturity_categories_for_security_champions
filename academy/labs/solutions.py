"""Worked reasoning for synthetic fixtures. These are intentionally small teaching contracts."""

def read_statement(principal, statement, permission):
    return (principal.get('active') is True and permission=='read'
            and bool(principal.get('tenant')) and principal['tenant']==statement.get('tenant')
            and 'read' in principal.get('rights',[]))

def approve_build(release, trusted_builder, withdrawn):
    inputs=release.get('inputs')
    return (bool(trusted_builder) and release.get('builder')==trusted_builder
            and isinstance(inputs,list) and bool(inputs)
            and all(isinstance(x,str) and bool(x.strip()) and x not in withdrawn for x in inputs))

def dispatch(booking, update):
    if (booking.get('active') is True and booking.get('helper') and booking['helper']==update.get('actor')
            and booking.get('version') is not None and booking['version']==update.get('grant')
            and update.get('destination')):
        return update['destination']
    return booking['destination']

def destination(record, route):
    if record=='restricted':return 'block'
    if record!='public':return 'review'
    return 'allow' if route in ('approved','approved-fallback') else 'block'

def tool_allowed(approved, actual):
    return set(approved)==set(actual)=={'server','revision','action'} and all(approved.values()) and approved==actual

def settle(order, history):
    state=history.get(order['intent'])
    if not state:return 'submit'
    if (state['amount'],state['recipient'])!=(order['amount'],order['recipient']):return 'reauthorise'
    return 'settled' if state['status']=='settled' else 'reconcile'
