import math

from eval.compare_modes import choose_cut_off
from eval.metrics_graded import hit_rate, ndcg, reciprocal_rank


def test_only_a_fully_correct_result_is_a_hit():
    assert hit_rate([1, 1, 0]) == 0
    assert hit_rate([0, 0, 0, 0, 2]) == 1
    assert hit_rate([0, 0, 0, 0, 0, 2]) == 0  # sixth place does not count


def test_reciprocal_rank():
    assert reciprocal_rank([1, 2]) == 0.5
    assert reciprocal_rank([0, 1]) == 0


def test_ndcg_by_hand():
    assert ndcg([2, 1], [2, 1, 0]) == 1  # best possible order
    # (1 + 3/log2(3)) / (3 + 1/log2(3))
    assert math.isclose(ndcg([1, 2], [2, 1]), (1 + 3 / math.log2(3)) / (3 + 1 / math.log2(3)))
    assert ndcg([0], [0]) == 0


def test_cut_off_separates_the_two_groups():
    assert 0.3 < choose_cut_off(real=[0.5, 0.6], impossible=[0.2, 0.3]) < 0.5
