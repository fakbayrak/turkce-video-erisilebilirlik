from tvacc.compress_data import held, targets


def test_targets():
    assert targets(40) == [28, 20, 14]
    assert targets(10) == [7, 6]  # %35 -> 6'ya yükselir ve tekilleşir
    assert targets(6) == []


def test_held():
    assert held(20, 21, "a") and held(22, 21, "a")
    assert not held(25, 21, "a") and not held(21, 21, "")


def test_valid_and_label():
    from tvacc.compress_data import valid, kept_verb
    assert not valid("Adam koşuyor.", "")
    assert not valid("Adam koşuyor.", "Adam koşuyor.")
    assert not valid("Adam koşuyor.", "Adam çok hızlı koşuyor.")
    assert valid("Adam çok hızlı koşuyor.", "Adam koşuyor.")
    assert kept_verb("Adam çok hızlı koşuyor.", "Adam koşuyor.")
