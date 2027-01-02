"""Synthetic benchmark of adjacent LSR receipts, with independent external pins."""
from statistics import median
from time import perf_counter_ns

from lsr_receipts import verify
import test_lsr_receipts as fixtures


def series():
    fixture = fixtures.Receipts()
    fixture.setUp()
    for i in range(3, 30):
        fixture.step(i)
    data = tuple(map(fixtures.raw, fixture.blocks))
    pins = tuple(map(fixtures.pin, data))
    for n in range(2, 31):
        yield (fixture.x, fixture.spec, data[:n]), dict(
            prior_pins=pins[:n-1], prior_tip=fixture.rows[n-2]["sha256"],
            new_pin=pins[n-1], new_tip=fixture.rows[n-1]["sha256"],
            plan_hash="1"*64, batch=4)


def twice(xs, spec, receipts, *, prior_pins, prior_tip, new_pin, new_tip, plan_hash, batch):
    if not prior_pins or len(receipts) != len(prior_pins)+1:
        raise ValueError("not a single extension")
    verify(xs, spec, receipts[:-1], pins=prior_pins, anchor=prior_tip,
           plan_hash=plan_hash, batch=batch)
    return verify(xs, spec, receipts, pins=(*prior_pins, new_pin),
                  anchor=new_tip, plan_hash=plan_hash, batch=batch)


def compare(*methods):
    examples = list(series())
    expected = [twice(*args, **kw) for args, kw in examples]
    timings = {fn: [] for fn in methods}
    for i in range(24):
        for fn in (methods if i % 2 == 0 else methods[::-1]):
            start = perf_counter_ns()
            values = [fn(*args, **kw) for args, kw in examples]
            elapsed = (perf_counter_ns() - start) / 1e6
            if values != expected:
                raise ValueError("different result")
            timings[fn].append(elapsed)
    for fn, durations in timings.items():
        print(fn.__name__, "ms per 29 transitions", round(median(durations), 3),
              "p95", round(sorted(durations)[22], 3))


if __name__ == "__main__":
    from lsr_extension import extension
    compare(twice, extension)
