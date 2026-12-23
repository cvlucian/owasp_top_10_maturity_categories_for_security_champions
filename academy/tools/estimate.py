"""Reproduce the illustrative token estimate. No model, tokenizer or API required."""
import argparse
import json
from pathlib import Path

FIXTURE = Path(__file__).resolve().parents[1] / 'content' / 'token-example.json'


def estimate(example, history=True):
    """Count message text only. Round the input and output columns separately."""
    brief = len(example['brief'])
    prior = 0
    rows = []
    for turn in example['turns']:
        user = len(turn['learner'])
        reply = len(turn['facilitator'])
        rows.append((brief + (prior if history else 0) + user, reply))
        prior += user + reply
    incoming, outgoing = [(sum(col) + 2) // 4 for col in zip(*rows)]
    return {'characters': rows, 'input': incoming, 'output': outgoing, 'total': incoming + outgoing}


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--sessions', type=int, default=1, help='Equivalent AI chats replaced')
    args = p.parse_args()
    if args.sessions < 0:
        p.error('Use a non-negative count.')
    example = json.loads(FIXTURE.read_text(encoding='utf-8'))
    print('Estimated at four English characters per token. The Empty Chair uses zero model tokens.')
    for history in (True, False):
        result = estimate(example, history)
        print('Full history' if history else 'Repeat brief only', result)
        print('Estimated tokens avoided for', args.sessions, 'chats:', result['total'] * args.sessions)
