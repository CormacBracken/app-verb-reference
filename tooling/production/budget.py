"""Maintainer-authorized, separate external API caps; receipts retain history."""
from tooling.corpus.common import read
from pathlib import Path

POLICY = Path(__file__).with_name('ticket-budgets.json')


def ticket_cap(ticket):
    return read(POLICY)['capsUSD'][ticket]


def remaining(directory, ticket):
    ledger = read(directory/'paid-usage.json')
    known = {call['name'] for call in ledger['calls']}
    charged = ledger['priorTicketSpendUSD'] + sum(
        call.get('actualCostUSD',call['reservedMaxCostUSD']) for call in ledger['calls'])
    charged += sum(float(path.read_text()) for path in directory.glob('*.reserved')
                   if path.stem not in known)
    return ticket_cap(ticket) - charged
