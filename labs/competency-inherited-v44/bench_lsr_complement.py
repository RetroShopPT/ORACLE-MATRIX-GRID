"""Reproduce the partner benchmark on the same fixtures, without model data."""
from bench_lsr_partner import compare, full_scale
from lsr_partner import _refine


def prior(order, width, scores):
    return _refine(order, width, scores, assign_fixed=True)


if __name__ == "__main__":
    from lsr_complement import _intersect
    print(compare(prior, _intersect))
    print(full_scale(prior, _intersect))
