import pytest

from langgrasp.eval.metrics import wilson_interval


def test_wilson_interval_matches_reference() -> None:
    # Reference values from Newcombe (1998), 81 successes in 263 trials.
    assert wilson_interval(81, 263) == pytest.approx((0.2553, 0.3662), abs=1e-4)


def test_wilson_interval_at_the_limits() -> None:
    low, high = wilson_interval(20, 20)
    assert 0.8 < low < 0.9
    assert high == pytest.approx(1.0)
    assert wilson_interval(0, 0) == (0.0, 1.0)
