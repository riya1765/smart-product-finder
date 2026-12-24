from eval.metrics import percentile, precision_at_k, reciprocal_rank


def test_metrics_on_small_examples():
    assert precision_at_k(["a", "x", "b", "c"], {"a", "b", "c"}) == 2 / 3  # fourth place does not count
    assert precision_at_k(["a"], {"a"}) == 1 / 3  # two places stayed empty
    assert reciprocal_rank(["x", "a"], {"a"}) == 0.5
    assert reciprocal_rank(["x"], {"a"}) == 0
    assert percentile([10, 20, 30, 40], 50) == 20
    assert percentile(list(range(1, 101)), 95) == 95
