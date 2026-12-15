import pytest

from tvacc.agreement import alpha

# Krippendorff 2011 örneği: 4 gözlemci x 12 birim, eksik değerli (None)
D = [
    [1, 2, 3, 3, 2, 1, 4, 1, 2, None, None, None],
    [1, 2, 3, 3, 2, 2, 4, 1, 2, 5, None, 3],
    [None, 3, 3, 3, 2, 3, 4, 2, 2, 5, 1, None],
    [1, 2, 3, 3, 2, 4, 4, 1, 2, 5, 1, None],
]
U = [list(c) for c in zip(*D)]


def test_krippendorff_2011():
    assert alpha(U, "nominal") == pytest.approx(0.743, abs=1e-3)
    assert alpha(U, "interval") == pytest.approx(0.849, abs=1e-3)
    assert alpha(U, "ordinal") == pytest.approx(0.815, abs=1e-3)


def test_perfect():
    assert alpha([[1, 1], [3, 3], [5, 5, None]], "ordinal") == 1.0


def test_disagreement_negative():
    assert alpha([[1, 5], [5, 1], [1, 5], [5, 1]], "ordinal") < 0
