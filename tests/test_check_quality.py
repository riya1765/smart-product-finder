from eval.check_quality import problems


def result(score, queries=50):
    return {"products": 10, "queries": queries, "hit_rate_at_5": {"hybrid": score}}


def test_only_a_drop_of_more_than_3_points_fails():
    assert problems(result(0.78), result(0.80)) == []
    assert problems(result(0.90), result(0.80)) == []
    assert "hybrid" in problems(result(0.76), result(0.80))[0]


def test_changed_queries_need_a_new_baseline():
    assert "baseline" in problems(result(0.80, queries=49), result(0.80))[0]
