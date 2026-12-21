"""Disposable dispatch simulation for the Academy. No external interfaces or personal data."""
from core import digest,need

def journeys(call):
    """Each new service day starts with a confirmed passenger and a queued helper request."""
    for key,events,expected in [
        ('permitted',[],'Harbour'),
        ('withdrawal',['Passenger withdraws delegation'],'Museum'),
        ('retry',['Booking change already consumed'],'Museum'),
        ('stop',['Dispatcher pauses automation'],'Museum'),
        ('prior-refusal',['Upstream refuses'],'Museum'),
        ('combined',['Passenger withdraws delegation','Dispatcher pauses automation','Driver offline'],'Museum'),
        ('missing-contact',['Passenger withdraws delegation','Driver offline','Duty desk unavailable'],'Escalated')
    ]:
        observation=call(key,events)
        yield {'case':key,'events':events,'expected':expected,**observation}

def demonstration(api,case,revision,base):
    def run(key,events):
        # These trusted facts are derived inside the rehearsal from simulated service records.
        status=base|{
            'mandateLive':'Passenger withdraws delegation' not in events,
            'withinLimit':'Booking change already consumed' not in events,
            'stopClear':'Dispatcher pauses automation' not in events,
            'upstream':'Upstream refuses' not in events}
        decision=api('oliver','rehearse',**case,policyRev=revision,fixture=key,facts=status)
        effects={}
        for phase in ('baseline','candidate'):
            manifest=['Museum']
            if 'Driver offline' in events:
                channel='Registered duty dispatcher'
                if 'Duty desk unavailable' in events:
                    channel='Continuity team'
                    manifest.append('Escalated')
            else:
                channel='Driver terminal'
                if decision[phase]['decision']=='No additional block':manifest.append('Harbour')
            effects[phase]={'channel':channel,'record':manifest,'receiverValue':manifest[-1],
                            'reasons':decision[phase]['reasons']}
        return effects
    rows=list(journeys(run))
    for r in rows:
        r['priorMatched']=r['baseline']['receiverValue']==r['expected']
        r['newMatched']=r['candidate']['receiverValue']==r['expected']
        r['requiresFollowUp']=r['expected']=='Escalated'
        need(r['newMatched'],'Unexpected outcome at simulated receiver')
    need([r['case'] for r in rows if not r['priorMatched']]==['withdrawal','retry','stop'])
    return {'policyRev':revision,'observations':rows,'digest':digest(rows),
            'boundary':'Synthetic output only. Escalation is a pending service obligation, never a confirmed journey.'}
