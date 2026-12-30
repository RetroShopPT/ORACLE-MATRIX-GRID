"""Paired reporting on preselected EXT.L slices. No files or model access."""
import json
from time import perf_counter_ns

from ext_exposure import exposure
from test_ext_exposure import sample
from v45_semantic_audit import overlap


def direct(train, target):
    return overlap(train, target, lambda _: None)["families"]["execute"]


def compare(train, validation, test):
    result = {}
    paths = (direct, exposure)
    for name, target in (("validation", validation), ("test", test)):
        initial = direct(train, target)
        current = exposure(train, target)
        if (initial["coarse"] != current["train_numeric_hits"]["rows"]
                or initial["rows"] != current["target_numeric"]):
            raise ValueError("numeric comparison changed")
        result[name] = {"base": initial, "ext": current}
    times = {fn.__name__: [] for fn in paths}
    for i in range(31):
        for fn in paths[::1 if i % 2 == 0 else -1]:
            start = perf_counter_ns()
            for target in (validation, test):
                fn(train, target)
            times[fn.__name__].append(perf_counter_ns() - start)
    result["ms_p50_p95"] = {
        key: [round(sorted(values)[j] / 1e6, 3) for j in (15, 29)]
        for key, values in times.items()
    }
    return result


if __name__ == "__main__":
    # Small public counterexample, independent of all reserved banks.
    print(json.dumps(compare([sample(0), sample(0xFFFF, True)],
                             [sample(0x10000), sample(65535)],
                             [sample(1, True), sample(2)])))
