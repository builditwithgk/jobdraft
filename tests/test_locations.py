import pytest

from jobdraft import locations


@pytest.mark.parametrize(
    "where, score",
    [("Berlin", 100), ("Remote (EU)", 100), ("Amsterdam, Netherlands", 55), ("London", 0), ("Oslo", 25)],
)
def test_tiers(where, score):
    assert locations.fit(where, ["Berlin", "Remote"], ["Amsterdam"], ["London"])[0] == score


def test_unstated_location_is_unknown():
    assert locations.fit("", ["Berlin"], [], [])[0] is None


def test_whole_words_only():
    assert not locations.matches_any("Indianapolis, Indiana", ["India"])
    assert locations.matches_any("Pune, India", ["India"])


def test_spellings_agree_and_can_be_added():
    assert locations.matches_any("Bengaluru", ["Bangalore"])
    assert locations.matches_any("Muenchen", ["Munich"], {"muenchen": "munich"})


def test_preference_beats_a_broad_exclusion():
    assert locations.fit("Remote, Europe", ["Remote"], [], ["Europe"])[0] == 100
