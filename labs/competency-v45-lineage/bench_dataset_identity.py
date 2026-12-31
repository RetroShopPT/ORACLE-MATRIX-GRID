"""One fixed synthetic fixture per mode. Alternate order after warming up."""
from statistics import median
from time import perf_counter_ns

from dataset_identity import reconcile
from test_dataset_identity import fixture, make_rows, sha


def run():
    rows = list(make_rows())
    raw, pin = fixture(rows)
    file_pin = sha(raw)
    modes = [
        lambda: sha(raw) == pin,
        lambda: reconcile(raw, file_sha256=file_pin, ordered_sha256=pin)["identity_verified"],
    ]
    times = [[], []]
    for i in range(-2, 20):
        for index in (i % 2, 1 - i % 2):
            start = perf_counter_ns()
            answer = modes[index]()
            elapsed = (perf_counter_ns()-start)/1e6
            if answer is not bool(index):
                raise RuntimeError("unexpected classification")
            if i >= 0:
                times[index].append(elapsed)
    for name, measurements in zip(("raw comparison", "scoped check"), times):
        print(name, "ms P50/P95", round(median(measurements), 3),
              round(sorted(measurements)[18], 3))


if __name__ == "__main__":
    run()
