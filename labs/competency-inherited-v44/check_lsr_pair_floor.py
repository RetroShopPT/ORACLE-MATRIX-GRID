"""Optional independent check via a capacitated maximum flow."""
import random
from lsr_pairs import controls
from lsr_pair_floor import _minimum
from scipy.sparse import lil_matrix
from scipy.sparse.csgraph import maximum_flow


def reference(xs, counts):
    # Source -> blocks -> operand pairs -> sink, one unit per distinct pair.
    pairs = {x//2 for x in xs}
    edges = lil_matrix((332, 332), dtype="int32")
    index = {x: i+31 for i,x in enumerate(sorted(pairs))}
    for i, count in enumerate(counts):
        edges[0,i+1] = count
        for x in xs[i*20:(i+1)*20]:
            edges[i+1,index[x//2]] = 1
    for v in index.values():
        edges[v,331] = 1
    return sum(counts) - maximum_flow(edges.tocsr(), 0, 331).flow_value


if __name__ == "__main__":
    rng = random.Random(55063)
    for i in range(100):
        xs = controls([], 300, 41000+i)
        counts = [rng.randrange(21) for _ in range(30)]
        if reference(xs, counts) != _minimum(xs, 20, counts):
            raise SystemExit("divergence")
    print("100/100")
