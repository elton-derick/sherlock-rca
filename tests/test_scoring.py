from sherlock.evals.score_rca import _hit, _timeline_f1


def test_topk_hit_matches_any_keyword():
    hyps = [{"summary": "rolled back image after CHECKOUT OOM", "suggested_action": ""}]
    assert _hit(hyps, ["oom", "leak"], 1)
    assert not _hit(hyps, ["network"], 1)


def test_topk_respects_k():
    hyps = [{"summary": "noise", "suggested_action": ""},
            {"summary": "memory leak", "suggested_action": ""}]
    assert not _hit(hyps, ["leak"], 1)
    assert _hit(hyps, ["leak"], 3)


def test_timeline_f1_zero_when_empty():
    assert _timeline_f1([], ["deploy", "spike"]) == 0.0


def test_timeline_f1_positive_on_overlap():
    tl = [{"event": "deploy of v1.4 to checkout"}, {"event": "error spike"}]
    f1 = _timeline_f1(tl, ["deploy", "spike"])
    assert 0.0 < f1 <= 1.0
