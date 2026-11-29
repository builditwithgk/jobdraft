from jobdraft import scoring
from jobdraft.constants import DEFAULT_WEIGHTS, DIMENSIONS


def test_weights_add_up_to_one():
    assert abs(sum(DEFAULT_WEIGHTS.values()) - 1) < 1e-9


def test_unknown_dimensions_give_their_weight_to_the_rest():
    scores = dict.fromkeys(DIMENSIONS)
    scores.update(role_alignment=100, must_have_skills=50)
    result = scoring.compute(scores, DEFAULT_WEIGHTS)
    assert result.rounded == 70.0
    assert result.coverage == 0.5 and result.trusted and result.partial_data


def test_low_coverage_is_not_trusted():
    scores = dict.fromkeys(DIMENSIONS)
    scores["location_fit"] = 100
    result = scoring.compute(scores, DEFAULT_WEIGHTS)
    assert result.value == 100 and not result.trusted


def test_nothing_assessed_is_no_score_rather_than_zero():
    assert scoring.compute(dict.fromkeys(DIMENSIONS), DEFAULT_WEIGHTS).value is None
