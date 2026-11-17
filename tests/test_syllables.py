from tvacc.gaps import count_syllables, number_to_words


def test_plain_words():
    assert count_syllables("Kadın kapıdan giriyor.") == 8
    assert count_syllables("İki çocuk oturuyor") == 8


def test_numbers():
    assert number_to_words(0) == "sıfır"
    assert number_to_words(3) == "üç"
    assert number_to_words(1000) == "bin"
    assert number_to_words(1990) == "bin dokuz yüz doksan"
    assert number_to_words(2026) == "iki bin yirmi altı"
    assert number_to_words(105) == "yüz beş"
    assert count_syllables("3 kişi") == 3  # üç ki-şi
    assert count_syllables("3,5 metre") == 6  # üç vir-gül beş met-re


def test_abbreviations():
    assert count_syllables("TV") == 2  # te-ve
    assert count_syllables("PTT önünde") == 6  # pe-te-te ö-nün-de
    assert count_syllables("ANKARA") == 3  # ünlülü büyük harf sözcük gibi okunur
