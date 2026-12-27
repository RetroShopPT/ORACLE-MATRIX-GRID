"""Opt-in correlation for paired token evaluation across unordered transports.

Not a model adapter or GRID dispatcher. The producer must preserve the ticket
from submission to completion; assigning tickets after collection cannot
detect misassociation. Only the prompt and opaque ticket leave this wrapper.
"""
from uuid import uuid4

from diagnostic_pairs import run_token_pairs


def run_keyed_token_pairs(rows, generate_keyed, check, **config):
    """Reuse the strict positional scorer after restoring verified batch order.

    generate_keyed(arm, requests) receives a tuple of (ticket, prompt) pairs.
    It returns (responses, timing), where responses is a list/tuple of
    (ticket, token_sequence) pairs in any order. An unknown, duplicate,
    missing or malformed ticket fails the entire evaluation, never retries.
    Tickets are unique per invocation and batch, including between arms.
    Neither raw tokens nor correlation tickets are added to the report.
    This guards attribution errors, not an untrusted producer that returns
    a valid ticket attached to the wrong payload.
    """
    return run_token_pairs(rows, ordered_keyed_generator(generate_keyed), check, **config)


def ordered_keyed_generator(generate_keyed):
    """Restore batch order with the same strict, per-run opaque tickets."""
    prefix = uuid4().hex
    batch = 0

    def generate(arm, prompts):
        nonlocal batch
        requests = tuple((f"{prefix}:{batch}:{i}", prompt)
                         for i, prompt in enumerate(prompts))
        batch += 1
        responses, timing = generate_keyed(arm, requests)
        if type(responses) not in (list, tuple) or len(responses) != len(requests):
            raise ValueError("invalid keyed batch length")
        expected = {ticket for ticket, _ in requests}
        matched = {}
        for pair in responses:
            if type(pair) not in (list, tuple) or len(pair) != 2:
                raise ValueError("invalid keyed response")
            ticket, sequence = pair
            if type(ticket) is not str or ticket not in expected or ticket in matched:
                raise ValueError("invalid keyed response identity")
            matched[ticket] = sequence
        # Exact cardinality and unique membership imply full coverage.
        return [matched[ticket] for ticket, _ in requests], timing

    return generate
