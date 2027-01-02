"""Measure full allocation of mixed/fixed edges with unchanged benchmark inputs."""
from functools import partial

import bench_lsr_partner as bench
from lsr_partner import _refine

candidate = partial(_refine, assign_fixed=True)


def compare():
    return bench.compare(_refine, candidate)


def full_scale():
    return bench.full_scale(_refine, candidate)


if __name__ == "__main__":
    print(compare())
    print(full_scale())
