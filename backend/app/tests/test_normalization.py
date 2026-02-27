from pytest import approx

from app.services.normalization import minmax, zscore


def test_zscore_normalization() -> None:
    values = [1.0, 2.0, 3.0]
    normalized = zscore(values)

    assert normalized[0] == approx(-1.22474487, rel=1e-6)
    assert normalized[1] == approx(0.0, abs=1e-8)
    assert normalized[2] == approx(1.22474487, rel=1e-6)


def test_minmax_normalization_centered() -> None:
    values = [10.0, 20.0, 30.0]
    normalized = minmax(values)

    assert normalized == approx([-1.0, 0.0, 1.0], abs=1e-8)
